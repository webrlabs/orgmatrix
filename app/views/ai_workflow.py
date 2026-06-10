import json
import logging
from django.views.generic import CreateView, FormView
from django.contrib.auth.mixins import LoginRequiredMixin
from django.urls import reverse_lazy
from django.shortcuts import redirect, get_object_or_404
from django.contrib import messages
from django.db import transaction
from django.utils import timezone

from ..models import Document, DocumentWorkflow, DocumentWorkflowInstance, Person, WorkflowStep
from ..enhanced_workflow_models import (
    AIPromptTemplate, EnhancedWorkflowExecution, AIActionResult
)
from ..enhanced_workflow_forms import AIPromptTestForm
from ..llm.executor import get_llm_executor

logger = logging.getLogger(__name__)


class AIPromptTestView(LoginRequiredMixin, FormView):
    """
    View for testing AI prompts with sample data before using them in workflows.
    """
    template_name = 'app/ai_prompt_test.html'
    form_class = AIPromptTestForm
    success_url = reverse_lazy('ai_prompt_test')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['templates'] = AIPromptTemplate.objects.filter(
            is_public=True
        ).order_by('name')

        # For result display
        result_id = self.request.GET.get('result')
        if result_id:
            try:
                result = AIActionResult.objects.get(id=result_id)
                context['result'] = result
            except (AIActionResult.DoesNotExist, ValueError):
                pass

        return context

    def form_valid(self, form):
        """Process the form submission and run the LLM"""
        prompt_template = form.cleaned_data['prompt_template']
        system_prompt = form.cleaned_data['system_prompt']
        max_tokens = form.cleaned_data['max_tokens']
        temperature = form.cleaned_data['temperature']
        context_json = form.cleaned_data['context_json']
        document = form.cleaned_data.get('document')

        # Add document content to context if provided
        if document:
            context_json['document_title'] = document.title
            context_json['document_description'] = document.description
            context_json['document_abstract'] = document.abstract or ""

            # If document has been processed by LLM before
            if document.is_llm_processed:
                context_json['document_summary'] = document.summary or ""
                if document.key_points:
                    context_json['document_key_points'] = document.key_points

        executor = get_llm_executor()

        rendered_prompt = executor.render_prompt_with_context(
            prompt_template, context_json
        )

        result = executor.execute_prompt(
            prompt=rendered_prompt,
            system_prompt=system_prompt,
            max_tokens=max_tokens,
            temperature=temperature
        )

        # Save the result to display later (no step_execution: ad-hoc test)
        test_result = AIActionResult.objects.create(
            step_execution=None,
            prompt_template=prompt_template,
            rendered_prompt=rendered_prompt,
            system_prompt=system_prompt or "",
            result_text=result.get("text", ""),
            model_name=result.get("model", "unknown"),
            token_count=result.get("tokens", 0) or 0
        )

        # Store context for potential saving as template
        self.request.session['last_prompt_template'] = prompt_template
        self.request.session['last_system_prompt'] = system_prompt
        self.request.session['last_context_json'] = json.dumps(context_json)

        return redirect(f"{self.success_url}?result={test_result.id}")


class AIPromptTemplateCreateView(LoginRequiredMixin, CreateView):
    """View for saving a reusable AI prompt template"""
    model = AIPromptTemplate
    template_name = 'app/ai_prompt_template_form.html'
    fields = ['name', 'description', 'prompt_template', 'system_prompt', 'is_public']
    success_url = reverse_lazy('ai_prompt_test')

    def get_initial(self):
        """Pre-populate from session if available (last tested prompt)"""
        initial = super().get_initial()

        if 'last_prompt_template' in self.request.session:
            initial['prompt_template'] = self.request.session.get('last_prompt_template')

        if 'last_system_prompt' in self.request.session:
            initial['system_prompt'] = self.request.session.get('last_system_prompt')

        return initial

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        messages.success(self.request, f"Prompt template '{form.instance.name}' saved.")
        return super().form_valid(form)


class QuickAIWorkflowView(LoginRequiredMixin, FormView):
    """
    View for creating and executing a single-step AI workflow on the fly.
    Useful for one-off document analysis without creating a full workflow.
    """
    template_name = 'app/quick_ai_workflow.html'
    form_class = AIPromptTestForm
    success_url = reverse_lazy('quick_ai_workflow')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['templates'] = AIPromptTemplate.objects.filter(
            is_public=True
        ).order_by('name')

        # Get recent documents for quick selection
        context['recent_documents'] = Document.objects.filter(
            uploader__user=self.request.user
        ).order_by('-created_at')[:10]

        # For result display
        execution_id = self.request.GET.get('execution')
        if execution_id:
            try:
                execution = EnhancedWorkflowExecution.objects.get(id=execution_id)
                context['execution'] = execution

                ai_result = AIActionResult.objects.filter(
                    step_execution__workflow_execution=execution
                ).first()
                if ai_result:
                    context['ai_result'] = ai_result

            except (EnhancedWorkflowExecution.DoesNotExist, ValueError):
                pass

        return context

    def form_valid(self, form):
        """Process the form and create a quick workflow"""
        prompt_template = form.cleaned_data['prompt_template']
        system_prompt = form.cleaned_data['system_prompt']
        max_tokens = form.cleaned_data['max_tokens']
        temperature = form.cleaned_data['temperature']
        document = form.cleaned_data.get('document')

        if not document:
            messages.error(self.request, "A document is required for quick workflows.")
            return self.form_invalid(form)

        person = get_object_or_404(Person, user=self.request.user)

        with transaction.atomic():
            # Create a new workflow with a single AI step
            workflow_name = f"Quick Analysis: {document.title[:30]}"
            workflow = DocumentWorkflow.objects.create(
                name=workflow_name,
                description=f"Quick AI analysis workflow created on {timezone.now().strftime('%Y-%m-%d %H:%M')}",
                workflow_type='series',
                is_active=False,  # one-off workflow
                is_template=False,
                created_by=person
            )

            WorkflowStep.objects.create(
                workflow=workflow,
                name="AI Analysis",
                description="AI analysis of document",
                step_order=1,
                step_type='ai_action',
                is_required=True,
                days_to_complete=1,
                ai_prompt=prompt_template,
                ai_system_prompt=system_prompt or "",
                ai_max_tokens=max_tokens,
                ai_temperature=temperature
            )

            instance = DocumentWorkflowInstance.objects.create(
                workflow=workflow,
                document=document,
                initiated_by=person,
                status='pending',
                priority='normal'
            )

            # Execute the workflow
            from ..workflow_engine import WorkflowExecutionEngine
            engine = WorkflowExecutionEngine(workflow_instance_id=instance.id)
            engine.start_execution()

        return redirect(f"{self.success_url}?execution={engine.execution.id}")
