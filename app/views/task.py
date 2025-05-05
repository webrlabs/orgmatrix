"""
Task-related views for the OrgMatrix application.
"""

from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.contrib import messages
from django.views.generic import CreateView, UpdateView, DetailView, DeleteView
from django.contrib.auth.decorators import login_required # Import login_required
from django.contrib.auth.mixins import LoginRequiredMixin # Import LoginRequiredMixin
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.views.decorators.csrf import csrf_protect
import json

from ..models import Task, Project, TaskMatch
from ..forms import TaskForm, TaskAssignmentInlineFormSet
from .matching import compute_matches_for_task

class TaskCreateView(LoginRequiredMixin, CreateView): # Add LoginRequiredMixin
    """View for creating a new task"""
    model = Task
    form_class = TaskForm
    template_name = 'app/task_form.html'
    
    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        if 'project_id' in self.kwargs:
            kwargs['project'] = get_object_or_404(Project, pk=self.kwargs['project_id'])
        return kwargs
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        if 'project_id' in self.kwargs:
            context['project'] = get_object_or_404(Project, pk=self.kwargs['project_id'])
        
        # Add the assignment formset to the context
        if self.request.POST:
            context['assignment_formset'] = TaskAssignmentInlineFormSet(
                self.request.POST, instance=self.object)
        else:
            context['assignment_formset'] = TaskAssignmentInlineFormSet(instance=self.object)
            
        return context
    
    def get_success_url(self):
        return reverse('project_detail', kwargs={'pk': self.object.project.pk})
    
    def form_valid(self, form):
        # Get the context data, which includes the assignment formset
        context = self.get_context_data()
        assignment_formset = context['assignment_formset']
        
        # Check if both form and formset are valid
        if form.is_valid() and assignment_formset.is_valid():
            # Save the task
            self.object = form.save()
            
            # Save the assignment formset
            assignment_formset.instance = self.object
            assignment_formset.save()
            
            # For backward compatibility, set assigned_to to the first assignee if any
            if self.object.assignments.exists():
                first_assignment = self.object.assignments.first()
                self.object.assigned_to = first_assignment.person
                self.object.save()
            
            messages.success(self.request, f'Task "{form.instance.title}" created successfully.')
            
            # Run matching algorithm for the new task
            compute_matches_for_task(self.object)
            
            return super().form_valid(form)
        else:
            # If the formset is invalid, re-render the form
            return self.form_invalid(form)
    
    def form_invalid(self, form):
        # Log form errors to help with debugging
        for field, errors in form.errors.items():
            for error in errors:
                messages.error(self.request, f"{field}: {error}")
        if form.non_field_errors():
            for error in form.non_field_errors():
                messages.error(self.request, f"Error: {error}")
        return super().form_invalid(form)

class TaskUpdateView(LoginRequiredMixin, UpdateView): # Add LoginRequiredMixin
    """View for editing a task"""
    model = Task
    form_class = TaskForm
    template_name = 'app/task_form.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['project'] = self.object.project
        
        # Add the assignment formset to the context
        if self.request.POST:
            context['assignment_formset'] = TaskAssignmentInlineFormSet(
                self.request.POST, instance=self.object)
        else:
            context['assignment_formset'] = TaskAssignmentInlineFormSet(instance=self.object)
            
        return context
    
    def get_success_url(self):
        return reverse('project_detail', kwargs={'pk': self.object.project.pk})
    
    def form_valid(self, form):
        # Get the context data, which includes the assignment formset
        context = self.get_context_data()
        assignment_formset = context['assignment_formset']
        
        # Check if both form and formset are valid
        if form.is_valid() and assignment_formset.is_valid():
            # Save the task
            self.object = form.save()
            
            # Save the assignment formset
            assignment_formset.instance = self.object
            assignment_formset.save()
            
            # For backward compatibility, set assigned_to to the first assignee if any
            if self.object.assignments.exists():
                first_assignment = self.object.assignments.first()
                self.object.assigned_to = first_assignment.person
                self.object.save()
            
            messages.success(self.request, f'Task "{form.instance.title}" updated successfully.')
            
            # Re-run matching algorithm for the updated task
            compute_matches_for_task(self.object)
            
            return super().form_valid(form)
        else:
            # If the formset is invalid, re-render the form
            return self.form_invalid(form)

class TaskDetailView(LoginRequiredMixin, DetailView): # Add LoginRequiredMixin
    """View for displaying task details and matches"""
    model = Task
    template_name = 'app/task_detail.html'
    context_object_name = 'task'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['matches'] = TaskMatch.objects.filter(task=self.object).order_by('-score')[:10]
        
        # Calculate total hours for display
        total_hours = sum(assignment.hours_allocated for assignment in self.object.assignments.all())
        context['total_hours'] = total_hours
        
        return context

class TaskDeleteView(LoginRequiredMixin, DeleteView): # Add LoginRequiredMixin
    """View for deleting a task"""
    model = Task
    template_name = 'app/task_confirm_delete.html'
    
    def get_success_url(self):
        return reverse('project_detail', kwargs={'pk': self.object.project.pk})
    
    def delete(self, request, *args, **kwargs):
        task = self.get_object()
        project_id = task.project.id
        messages.success(request, f'Task "{task.title}" deleted successfully.')
        return super().delete(request, *args, **kwargs)

@login_required # Add login_required decorator
@require_POST
@csrf_protect
def update_task_status(request, task_id):
    """
    API endpoint to update a task's status via AJAX.
    Used by the drag-and-drop functionality in the employee dashboard.
    
    Args:
        request: HttpRequest object
        task_id: ID of the task to update
        
    Returns:
        JsonResponse with success/error status
    """
    task = get_object_or_404(Task, id=task_id)
    
    try:
        # Parse the JSON data from the request body
        data = json.loads(request.body)
        new_status = data.get('status')
        
        # Validate the status
        valid_statuses = ['not_started', 'in_progress', 'completed', 'blocked']
        if new_status not in valid_statuses:
            return JsonResponse({
                'success': False,
                'error': f'Invalid status. Must be one of: {", ".join(valid_statuses)}'
            }, status=400)
        
        # Update the task status
        task.status = new_status
        task.save()
        
        return JsonResponse({
            'success': True,
            'task_id': task.id,
            'status': task.status
        })
    except json.JSONDecodeError:
        return JsonResponse({
            'success': False,
            'error': 'Invalid JSON in request body'
        }, status=400)
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)
