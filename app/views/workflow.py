"""
Workflow-related views for the OrgMatrix application.
Includes document workflow management, approval tasks, and routing functionality.
"""

from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse, reverse_lazy
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.decorators import login_required
from django.db.models import Q, Count
from django.http import JsonResponse
from django.utils import timezone
from django.views.generic import ListView, DetailView, CreateView, UpdateView, DeleteView, View
from django.views.decorators.http import require_POST

from ..models import (
    Document, Person, DocumentWorkflow, WorkflowStep, 
    DocumentWorkflowInstance, WorkflowAssignment, ApprovalTask
)
from ..workflow_forms import (
    DocumentWorkflowForm, WorkflowStepForm, ApprovalTaskForm, QuickWorkflowForm
)
from .base import get_person_for_user

class WorkflowListView(LoginRequiredMixin, ListView):
    """View for listing document workflows"""
    model = DocumentWorkflow
    template_name = 'app/workflow_list.html'
    context_object_name = 'workflows'
    paginate_by = 20
    
    def get_queryset(self):
        return DocumentWorkflow.objects.filter(is_active=True).order_by('name')

class WorkflowDetailView(LoginRequiredMixin, DetailView):
    """View for displaying workflow details"""
    model = DocumentWorkflow
    template_name = 'app/workflow_detail.html'
    context_object_name = 'workflow'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        workflow = self.object
        
        # Get workflow steps
        context['steps'] = workflow.steps.all().order_by('step_order')
        
        # Get workflow instances (recent activity)
        context['recent_instances'] = workflow.instances.all()[:10]
        
        return context

class WorkflowCreateView(LoginRequiredMixin, CreateView):
    """View for creating new workflows"""
    model = DocumentWorkflow
    form_class = DocumentWorkflowForm
    template_name = 'app/workflow_form.html'
    
    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['created_by'] = get_person_for_user(self.request.user)
        return kwargs
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['title'] = 'Create New Workflow'
        return context
    
    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, f'Workflow "{self.object.name}" created successfully.')
        return response
    
    def get_success_url(self):
        return reverse('workflow_detail', kwargs={'pk': self.object.pk})

@login_required
def document_route_view(request, document_id):
    """View for routing a document through a workflow"""
    document = get_object_or_404(Document, pk=document_id)
    person = get_person_for_user(request.user)
    
    if request.method == 'POST':
        form = QuickWorkflowForm(
            request.POST, 
            document=document, 
            initiated_by=person
        )
        if form.is_valid():
            instance = form.save()
            messages.success(
                request, 
                f'Document "{document.title}" has been routed for approval to {len(form.cleaned_data["approvers"])} people.'
            )
            return redirect('document_detail', pk=document.pk)
        else:
            messages.error(request, 'Error routing document. Please check the form.')
    else:
        form = QuickWorkflowForm(document=document, initiated_by=person)
    
    context = {
        'document': document,
        'form': form,
        'title': f'Route Document: {document.title}',
    }
    return render(request, 'app/document_route_form.html', context)

@login_required
def approval_task_list_view(request):
    """View for listing approval tasks assigned to the current user"""
    person = get_person_for_user(request.user)
    
    # Get approval tasks assigned to this person
    tasks = ApprovalTask.objects.filter(
        assigned_to=person,
        status__in=['pending', 'in_progress']
    ).select_related(
        'workflow_assignment__workflow_instance__document',
        'workflow_assignment__workflow_step'
    ).order_by('due_date', '-priority')
    
    # Separate overdue and upcoming tasks
    overdue_tasks = [task for task in tasks if task.is_overdue]
    upcoming_tasks = [task for task in tasks if not task.is_overdue]
    
    context = {
        'overdue_tasks': overdue_tasks,
        'upcoming_tasks': upcoming_tasks,
        'total_tasks': len(tasks),
    }
    return render(request, 'app/approval_task_list.html', context)

@login_required
def approval_task_detail_view(request, task_id):
    """View for reviewing and handling an approval task"""
    task = get_object_or_404(ApprovalTask, pk=task_id)
    person = get_person_for_user(request.user)
    
    # Ensure the task is assigned to the current user
    if task.assigned_to != person:
        messages.error(request, 'You are not authorized to view this approval task.')
        return redirect('approval_task_list')
    
    document = task.document
    workflow_instance = task.workflow_assignment.workflow_instance
    
    context = {
        'task': task,
        'document': document,
        'workflow_instance': workflow_instance,
        'workflow': workflow_instance.workflow,
        'assignment': task.workflow_assignment,
    }
    
    return render(request, 'app/approval_task_detail.html', context)

@login_required
def handle_approval_task(request, task_id, action):
    """Handle approval or rejection of a task"""
    task = get_object_or_404(ApprovalTask, pk=task_id)
    person = get_person_for_user(request.user)
    
    # Ensure the task is assigned to the current user
    if task.assigned_to != person:
        messages.error(request, 'You are not authorized to handle this approval task.')
        return redirect('approval_task_list')
    
    # Ensure the task is still pending
    if task.status != 'pending':
        messages.warning(request, 'This task has already been completed.')
        return redirect('approval_task_detail', task_id=task.pk)
    
    if request.method == 'POST':
        form = ApprovalTaskForm(request.POST, instance=task, action=action)
        if form.is_valid():
            form.save()
            action_text = 'approved' if action == 'approve' else 'rejected'
            messages.success(
                request, 
                f'Document "{task.document.title}" has been {action_text}.'
            )
            return redirect('approval_task_list')
        else:
            messages.error(request, 'Error processing approval. Please check the form.')
    else:
        form = ApprovalTaskForm(instance=task, action=action)
    
    context = {
        'task': task,
        'form': form,
        'action': action,
        'document': task.document,
        'title': f'{"Approve" if action == "approve" else "Reject"} Document: {task.document.title}',
    }
    
    return render(request, 'app/approval_task_form.html', context)

class WorkflowInstanceListView(LoginRequiredMixin, ListView):
    """View for listing workflow instances"""
    model = DocumentWorkflowInstance
    template_name = 'app/workflow_instance_list.html'
    context_object_name = 'instances'
    paginate_by = 20
    
    def get_queryset(self):
        queryset = DocumentWorkflowInstance.objects.all().select_related(
            'document', 'workflow', 'initiated_by'
        ).order_by('-initiated_at')
        
        # Filter by status if provided
        status = self.request.GET.get('status')
        if status:
            queryset = queryset.filter(status=status)
        
        # Filter by priority if provided
        priority = self.request.GET.get('priority')
        if priority:
            queryset = queryset.filter(priority=priority)
        
        return queryset
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        
        # Add filter options
        context['status_choices'] = DocumentWorkflowInstance.STATUS_CHOICES
        context['priority_choices'] = [
            ('low', 'Low'),
            ('normal', 'Normal'), 
            ('high', 'High'),
            ('urgent', 'Urgent'),
        ]
        
        # Current filter values
        context['current_status'] = self.request.GET.get('status', '')
        context['current_priority'] = self.request.GET.get('priority', '')
        
        return context

class WorkflowInstanceDetailView(LoginRequiredMixin, DetailView):
    """View for displaying workflow instance details"""
    model = DocumentWorkflowInstance
    template_name = 'app/workflow_instance_detail.html'
    context_object_name = 'instance'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        instance = self.object
        
        # Get all assignments for this instance
        context['assignments'] = instance.assignments.all().select_related(
            'workflow_step', 'assigned_to'
        ).order_by('workflow_step__step_order')
        
        # Get approval tasks
        context['approval_tasks'] = ApprovalTask.objects.filter(
            workflow_assignment__workflow_instance=instance
        ).select_related('assigned_to').order_by('due_date')
        
        return context

@login_required
@require_POST
def cancel_workflow_instance(request, instance_id):
    """Cancel a workflow instance"""
    instance = get_object_or_404(DocumentWorkflowInstance, pk=instance_id)
    person = get_person_for_user(request.user)
    
    # Only the initiator can cancel the workflow
    if instance.initiated_by != person:
        messages.error(request, 'You are not authorized to cancel this workflow.')
        return redirect('workflow_instance_detail', pk=instance.pk)
    
    # Can only cancel if not completed
    if instance.status in ['completed', 'cancelled']:
        messages.warning(request, 'This workflow has already been completed or cancelled.')
        return redirect('workflow_instance_detail', pk=instance.pk)
    
    # Cancel the workflow
    instance.status = 'cancelled'
    instance.completed_at = timezone.now()
    instance.save()
    
    # Cancel all pending approval tasks
    pending_tasks = ApprovalTask.objects.filter(
        workflow_assignment__workflow_instance=instance,
        status='pending'
    )
    pending_tasks.update(status='completed', completed_at=timezone.now())
    
    # Reset document status
    instance.document.status = 'draft'
    instance.document.save()
    
    messages.success(request, f'Workflow for "{instance.document.title}" has been cancelled.')
    return redirect('workflow_instance_detail', pk=instance.pk)

@login_required
def workflow_dashboard_view(request):
    """Dashboard view showing workflow statistics and activity"""
    person = get_person_for_user(request.user)
    
    # Get user's approval tasks
    pending_tasks = ApprovalTask.objects.filter(
        assigned_to=person,
        status='pending'
    ).count()
    
    overdue_tasks = ApprovalTask.objects.filter(
        assigned_to=person,
        status='pending',
        due_date__lt=timezone.now()
    ).count()
    
    # Get workflows initiated by user
    initiated_workflows = DocumentWorkflowInstance.objects.filter(
        initiated_by=person
    ).count()
    
    active_workflows = DocumentWorkflowInstance.objects.filter(
        initiated_by=person,
        status__in=['pending', 'in_progress']
    ).count()
    
    # Recent activity
    recent_tasks = ApprovalTask.objects.filter(
        assigned_to=person
    ).select_related(
        'workflow_assignment__workflow_instance__document'
    ).order_by('-created_at')[:5]
    
    recent_initiated = DocumentWorkflowInstance.objects.filter(
        initiated_by=person
    ).select_related('document', 'workflow').order_by('-initiated_at')[:5]
    
    context = {
        'pending_tasks': pending_tasks,
        'overdue_tasks': overdue_tasks,
        'initiated_workflows': initiated_workflows,
        'active_workflows': active_workflows,
        'recent_tasks': recent_tasks,
        'recent_initiated': recent_initiated,
    }
    
    return render(request, 'app/workflow_dashboard.html', context)

@login_required
def workflow_analytics_view(request):
    """Analytics view for workflow performance"""
    # Workflow completion statistics
    total_instances = DocumentWorkflowInstance.objects.count()
    completed_instances = DocumentWorkflowInstance.objects.filter(status='completed').count()
    rejected_instances = DocumentWorkflowInstance.objects.filter(status='rejected').count()
    
    completion_rate = (completed_instances / total_instances * 100) if total_instances > 0 else 0
    rejection_rate = (rejected_instances / total_instances * 100) if total_instances > 0 else 0
    
    # Average approval time (for completed workflows)
    from django.db.models import Avg, F
    avg_approval_time = DocumentWorkflowInstance.objects.filter(
        status='completed',
        completed_at__isnull=False
    ).aggregate(
        avg_time=Avg(F('completed_at') - F('initiated_at'))
    )['avg_time']
    
    # Top approvers by volume
    top_approvers = Person.objects.annotate(
        approval_count=Count('approval_tasks', filter=Q(approval_tasks__status='completed'))
    ).order_by('-approval_count')[:10]
    
    # Workflow types usage
    workflow_usage = DocumentWorkflow.objects.annotate(
        usage_count=Count('instances')
    ).order_by('-usage_count')[:10]
    
    context = {
        'total_instances': total_instances,
        'completed_instances': completed_instances,
        'rejected_instances': rejected_instances,
        'completion_rate': round(completion_rate, 1),
        'rejection_rate': round(rejection_rate, 1),
        'avg_approval_time': avg_approval_time,
        'top_approvers': top_approvers,
        'workflow_usage': workflow_usage,
    }
    
    return render(request, 'app/workflow_analytics.html', context)
