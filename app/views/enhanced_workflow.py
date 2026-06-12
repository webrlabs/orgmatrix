import logging
from django.views.generic import (
    ListView, DetailView, CreateView, UpdateView, DeleteView, View
)
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.contrib.auth.decorators import login_required
from django.urls import reverse
from django.shortcuts import redirect, get_object_or_404
from django.contrib import messages
from django.db import transaction

from ..models import DocumentWorkflow, WorkflowStep, DocumentWorkflowInstance
from ..enhanced_workflow_forms import (
    AIActionStepForm, ApprovalStepForm, ConditionalStepForm, NotificationStepForm
)
from .base import get_person_for_user

logger = logging.getLogger(__name__)

# Step types offered in the workflow builder. ('document_upload' exists in the
# engine but has no resume UI yet, so it is not offered here.)
BUILDER_STEP_TYPES = [
    ('ai_action', 'AI Action'),
    ('approval', 'Approval'),
    ('conditional', 'Conditional Branch'),
    ('notification', 'Notification'),
]

STEP_FORM_CLASSES = {
    'ai_action': AIActionStepForm,
    'approval': ApprovalStepForm,
    'conditional': ConditionalStepForm,
    'notification': NotificationStepForm,
}


class EnhancedWorkflowTemplateListView(LoginRequiredMixin, ListView):
    """View for listing workflow templates that can be reused"""
    model = DocumentWorkflow
    template_name = 'app/workflow_template_list.html'
    context_object_name = 'templates'

    def get_queryset(self):
        return DocumentWorkflow.objects.filter(
            is_template=True
        ).order_by('name')


# Fields copied verbatim from a template step onto the cloned step. The new
# step's `workflow` FK and `pk` are set separately during the copy.
_STEP_CLONE_FIELDS = (
    'name', 'description', 'step_order', 'step_type', 'is_required',
    'days_to_complete', 'auto_escalate', 'escalation_days', 'parallel_group',
    'assignee', 'notification_recipients', 'notification_subject',
    'notification_message', 'ai_prompt', 'ai_system_prompt',
    'ai_context_mapping', 'ai_max_tokens', 'ai_temperature',
    'upload_file_types', 'upload_required', 'condition_logic',
)


@login_required
def workflow_template_use(request, pk):
    """Instantiate a reusable workflow template into a new editable workflow.

    Deep-copies the template DocumentWorkflow and all of its WorkflowSteps into
    a fresh, non-template workflow owned by the current user, then redirects to
    the builder for the new workflow. This backs the "Use Template" / "Clone"
    actions on the template list. An optional ?name= overrides the new name.
    """
    template = get_object_or_404(DocumentWorkflow, pk=pk, is_template=True)
    person = get_person_for_user(request.user)

    new_name = (request.POST.get('name') or request.GET.get('name') or '').strip()
    if not new_name:
        new_name = f"{template.name} (Copy)"

    with transaction.atomic():
        new_workflow = DocumentWorkflow.objects.create(
            name=new_name,
            description=template.description,
            workflow_type=template.workflow_type,
            is_active=True,
            is_template=False,
            created_by=person,
        )

        for step in template.steps.all().order_by('step_order'):
            WorkflowStep.objects.create(
                workflow=new_workflow,
                **{field: getattr(step, field) for field in _STEP_CLONE_FIELDS},
            )

    messages.success(
        request,
        f'Created workflow "{new_workflow.name}" from template "{template.name}".'
    )
    return redirect('enhanced_workflow_builder', pk=new_workflow.pk)


def workflow_builder_entry(request):
    """No-argument entry point for the workflow builder navigation link.

    Opens the builder for the most recently updated workflow, or sends the
    user to create one first.
    """
    workflow = DocumentWorkflow.objects.order_by('-updated_at').first()
    if workflow:
        return redirect('enhanced_workflow_builder', pk=workflow.pk)
    messages.info(request, "Create a workflow first, then open it in the builder.")
    return redirect('workflow_create')


class EnhancedWorkflowDetailView(LoginRequiredMixin, DetailView):
    """The workflow builder: view a workflow and manage its steps"""
    model = DocumentWorkflow
    template_name = 'app/enhanced_workflow_builder.html'
    context_object_name = 'workflow'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['steps'] = self.object.steps.all().order_by('step_order')
        context['step_types'] = BUILDER_STEP_TYPES
        context['executions'] = DocumentWorkflowInstance.objects.filter(
            workflow=self.object
        ).order_by('-initiated_at')[:5]
        return context


class EnhancedWorkflowStepCreateView(LoginRequiredMixin, CreateView):
    """View for adding a step to a workflow"""
    model = WorkflowStep
    template_name = 'app/enhanced_workflow_step_form.html'

    def dispatch(self, request, *args, **kwargs):
        self.workflow = get_object_or_404(DocumentWorkflow, pk=kwargs.get('workflow_id'))
        self.step_type = request.GET.get('type', 'ai_action')
        if self.step_type not in STEP_FORM_CLASSES:
            self.step_type = 'ai_action'
        return super().dispatch(request, *args, **kwargs)

    def get_form_class(self):
        return STEP_FORM_CLASSES[self.step_type]

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        form_class = self.get_form_class()
        # Only AI and conditional forms accept these extra kwargs
        if form_class is AIActionStepForm:
            kwargs['user'] = self.request.user
            kwargs['workflow'] = self.workflow
        elif form_class is ConditionalStepForm:
            kwargs['workflow'] = self.workflow
        return kwargs

    def get_initial(self):
        initial = super().get_initial()
        next_order = self.workflow.steps.count() + 1
        initial['step_order'] = next_order
        initial['is_required'] = True

        if self.step_type == 'ai_action':
            initial['name'] = f"AI Analysis Step {next_order}"
            initial['ai_max_tokens'] = 2000
            initial['ai_temperature'] = 0.7
        elif self.step_type == 'approval':
            initial['name'] = f"Document Approval Step {next_order}"
            initial['days_to_complete'] = 3
        elif self.step_type == 'conditional':
            initial['name'] = f"Conditional Branch Step {next_order}"
        elif self.step_type == 'notification':
            initial['name'] = f"Notification Step {next_order}"
            initial['notification_subject'] = "Workflow Update: {{workflow.name}}"
            initial['notification_message'] = "This is an automated notification from the workflow system."

        return initial

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['workflow'] = self.workflow
        context['step_type'] = self.step_type
        context['title'] = f'Add {self.step_type.replace("_", " ").title()} Step'
        context['submit_text'] = 'Add Step'

        if self.step_type == 'ai_action':
            context['available_variables'] = _available_variables(self.workflow)
        elif self.step_type == 'conditional':
            context['steps'] = self.workflow.steps.all().order_by('step_order')

        return context

    def form_valid(self, form):
        form.instance.workflow = self.workflow
        form.instance.step_type = self.step_type

        with transaction.atomic():
            # Make room if inserting before existing steps
            if form.instance.step_order <= self.workflow.steps.count():
                steps_to_update = self.workflow.steps.filter(
                    step_order__gte=form.instance.step_order
                )
                for step in steps_to_update:
                    step.step_order += 1
                    step.save()

            response = super().form_valid(form)

        messages.success(self.request, f"Step '{form.instance.name}' added successfully")
        return response

    def get_success_url(self):
        return reverse('enhanced_workflow_builder', kwargs={'pk': self.workflow.id})


class EnhancedWorkflowStepUpdateView(LoginRequiredMixin, UpdateView):
    """View for updating a workflow step"""
    model = WorkflowStep
    template_name = 'app/enhanced_workflow_step_form.html'

    def get_form_class(self):
        return STEP_FORM_CLASSES.get(self.object.step_type, AIActionStepForm)

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        form_class = self.get_form_class()
        if form_class is AIActionStepForm:
            kwargs['user'] = self.request.user
            kwargs['workflow'] = self.object.workflow
        elif form_class is ConditionalStepForm:
            kwargs['workflow'] = self.object.workflow
        return kwargs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['workflow'] = self.object.workflow
        context['step_type'] = self.object.step_type
        context['title'] = f'Edit {self.object.step_type.replace("_", " ").title()} Step'
        context['submit_text'] = 'Save Changes'

        if self.object.step_type == 'ai_action':
            context['available_variables'] = _available_variables(
                self.object.workflow, before_order=self.object.step_order
            )
        elif self.object.step_type == 'conditional':
            context['steps'] = self.object.workflow.steps.all().order_by('step_order')

        return context

    def form_valid(self, form):
        original_step_order = self.object.step_order
        new_step_order = form.cleaned_data['step_order']

        with transaction.atomic():
            if original_step_order != new_step_order:
                if new_step_order > original_step_order:
                    steps_to_update = self.object.workflow.steps.filter(
                        step_order__gt=original_step_order,
                        step_order__lte=new_step_order
                    ).exclude(id=self.object.id)
                    for step in steps_to_update:
                        step.step_order -= 1
                        step.save()
                else:
                    steps_to_update = self.object.workflow.steps.filter(
                        step_order__gte=new_step_order,
                        step_order__lt=original_step_order
                    ).exclude(id=self.object.id)
                    for step in steps_to_update:
                        step.step_order += 1
                        step.save()

            response = super().form_valid(form)

        messages.success(self.request, f"Step '{form.instance.name}' updated successfully")
        return response

    def get_success_url(self):
        return reverse('enhanced_workflow_builder', kwargs={'pk': self.object.workflow.id})


class EnhancedWorkflowStepDeleteView(LoginRequiredMixin, DeleteView):
    """View for deleting a workflow step"""
    model = WorkflowStep
    template_name = 'app/enhanced_workflow_step_confirm_delete.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['workflow'] = self.object.workflow
        return context

    def form_valid(self, form):
        step = self.object
        workflow = step.workflow
        step_order = step.step_order

        with transaction.atomic():
            step.delete()
            # Close the gap in step ordering
            for later_step in workflow.steps.filter(step_order__gt=step_order):
                later_step.step_order -= 1
                later_step.save()

        messages.success(self.request, "Step deleted successfully")
        return redirect('enhanced_workflow_builder', pk=workflow.id)


def _available_variables(workflow, before_order=None):
    """Variables available for AI prompt templates within a workflow."""
    variables = [
        {'name': 'document.title', 'description': 'The title of the document'},
        {'name': 'document.description', 'description': 'The description of the document'},
        {'name': 'document.status', 'description': 'The current status of the document'},
        {'name': 'document.created_at', 'description': 'The creation date of the document'},
        {'name': 'workflow.name', 'description': 'The name of the workflow'},
        {'name': 'workflow.description', 'description': 'The description of the workflow'},
        {'name': 'execution.id', 'description': 'The unique ID of this execution'},
        {'name': 'execution.started_at', 'description': 'When this execution started'},
    ]

    steps = workflow.steps.all().order_by('step_order')
    if before_order is not None:
        steps = steps.filter(step_order__lt=before_order)

    for step in steps:
        variables.append({
            'name': f"step_{step.id}.output",
            'description': f"Output from step: {step.name} ({step.step_type})"
        })

    return variables
