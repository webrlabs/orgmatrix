import logging
from django.views.generic import ListView, DetailView, View
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import redirect, get_object_or_404
from django.contrib import messages
from django.db import transaction
from django.utils import timezone

from ..models import DocumentWorkflow, Person
from ..enhanced_workflow_models import EnhancedWorkflowExecution, AIActionResult
from ..workflow_engine import WorkflowExecutionEngine

logger = logging.getLogger(__name__)


class WorkflowExecutionListView(LoginRequiredMixin, ListView):
    """View for listing workflow executions"""
    model = EnhancedWorkflowExecution
    template_name = 'app/workflow_execution_list.html'
    context_object_name = 'executions'
    paginate_by = 20

    def get_queryset(self):
        """Return executions filtered by user or status"""
        queryset = EnhancedWorkflowExecution.objects.all()

        workflow_id = self.request.GET.get('workflow')
        status = self.request.GET.get('status')
        user_id = self.request.GET.get('user')

        if workflow_id:
            queryset = queryset.filter(
                workflow_instance__workflow_id=workflow_id
            )

        if status:
            queryset = queryset.filter(status=status)

        if user_id:
            queryset = queryset.filter(
                workflow_instance__initiated_by__user_id=user_id
            )

        # Filter by current user if not staff
        if not self.request.user.is_staff:
            person = Person.objects.filter(user=self.request.user).first()
            if person:
                queryset = queryset.filter(
                    workflow_instance__initiated_by=person
                )

        return queryset.order_by('-started_at')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        context['workflows'] = DocumentWorkflow.objects.filter(is_active=True)
        context['status_choices'] = [
            {'value': 'pending', 'label': 'Pending'},
            {'value': 'running', 'label': 'Running'},
            {'value': 'completed', 'label': 'Completed'},
            {'value': 'failed', 'label': 'Failed'},
            {'value': 'cancelled', 'label': 'Cancelled'}
        ]

        context['current_filters'] = {
            'workflow': self.request.GET.get('workflow', ''),
            'status': self.request.GET.get('status', ''),
            'user': self.request.GET.get('user', '')
        }

        return context


class WorkflowExecutionDetailView(LoginRequiredMixin, DetailView):
    """View for viewing workflow execution details"""
    model = EnhancedWorkflowExecution
    template_name = 'app/workflow_execution_detail.html'
    context_object_name = 'execution'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        context['step_logs'] = self.object.step_execution_logs.all().order_by('step_order')

        # Auto-refresh the page while the execution is running
        context['auto_refresh'] = self.object.status == 'running'

        # Add AI results for steps that have them
        context['ai_results'] = {}
        for step_log in context['step_logs']:
            try:
                ai_result = AIActionResult.objects.get(step_execution=step_log)
                context['ai_results'][step_log.id] = ai_result
            except AIActionResult.DoesNotExist:
                pass

        context['workflow'] = self.object.workflow_instance.workflow
        context['document'] = self.object.workflow_instance.document

        context['visualization'] = self._get_visualization_data()

        return context

    def _get_visualization_data(self):
        """
        Generate visualization data for the workflow execution timeline.
        Returns a list of steps with their status, duration, and position.
        """
        step_logs = self.object.step_execution_logs.all().order_by('step_order')
        total_steps = step_logs.count()

        if total_steps == 0:
            return []

        completed_logs = step_logs.filter(status='completed')
        total_duration = sum(log.duration for log in completed_logs) or 1

        visualization = []
        cumulative_duration = 0

        for i, log in enumerate(step_logs):
            position = (cumulative_duration / total_duration) * 100 if total_duration > 0 else 0
            width = (log.duration / total_duration) * 100 if total_duration > 0 and log.duration > 0 else 5

            if log.status in ['running', 'not_started']:
                remaining_width = 100 - position
                remaining_steps = total_steps - i
                width = remaining_width / remaining_steps if remaining_steps > 0 else 5

            visualization.append({
                'id': str(log.id),
                'name': log.step.name,
                'type': log.step.step_type,
                'status': log.status,
                'position': position,
                'width': min(width, 100 - position),
                'duration': log.duration_formatted if log.status == 'completed' else None,
                'step_order': log.step_order
            })

            if log.status == 'completed':
                cumulative_duration += log.duration

        return visualization


class WorkflowExecutionCancelView(LoginRequiredMixin, View):
    """View for cancelling a workflow execution"""

    def post(self, request, execution_id):
        execution = get_object_or_404(EnhancedWorkflowExecution, pk=execution_id)

        if execution.status not in ['pending', 'running']:
            messages.error(request, "Cannot cancel a completed or failed execution")
            return redirect('workflow_execution_detail', pk=execution.id)

        person = Person.objects.filter(user=request.user).first()
        if not (request.user.is_staff or (person and person == execution.workflow_instance.initiated_by)):
            messages.error(request, "You don't have permission to cancel this execution")
            return redirect('workflow_execution_detail', pk=execution.id)

        with transaction.atomic():
            execution.status = 'cancelled'
            execution.completed_at = timezone.now()
            execution.save()

            running_steps = execution.step_execution_logs.filter(status='running')
            for step in running_steps:
                step.status = 'failed'
                step.error_message = "Execution cancelled by user"
                step.completed_at = timezone.now()
                step.save()

            execution.workflow_instance.status = 'cancelled'
            execution.workflow_instance.save()

        messages.success(request, "Workflow execution cancelled successfully")
        return redirect('workflow_execution_detail', pk=execution.id)


class WorkflowExecutionRetryView(LoginRequiredMixin, View):
    """View for retrying a failed workflow execution"""

    def post(self, request, execution_id):
        execution = get_object_or_404(EnhancedWorkflowExecution, pk=execution_id)

        if execution.status != 'failed':
            messages.error(request, "Can only retry failed executions")
            return redirect('workflow_execution_detail', pk=execution.id)

        with transaction.atomic():
            execution.status = 'running'
            execution.error_message = ''
            execution.save()

            engine = WorkflowExecutionEngine(workflow_instance_id=execution.workflow_instance.id)
            engine.execution = execution
            engine._execute_next_step()

        messages.success(request, "Workflow execution restarted successfully")
        return redirect('workflow_execution_detail', pk=execution.id)
