"""
Milestone related views for the OrgMatrix application.
"""

from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, UpdateView, DeleteView, DetailView

from ..models import Milestone, Project
from ..forms import MilestoneForm


@login_required
@require_POST
def milestone_toggle(request, pk):
    """
    Toggle a milestone's completion flag.

    POST-only, login-required. Returns JsonResponse {ok, completed} so the
    detail/list page can flip the badge in place without a reload.
    """
    milestone = get_object_or_404(Milestone, pk=pk)
    milestone.completed = not milestone.completed
    milestone.save(update_fields=['completed', 'updated_at'])
    return JsonResponse({'ok': True, 'completed': milestone.completed})

# Milestone Management Views
class MilestoneCreateView(LoginRequiredMixin, CreateView):
    """View for creating a new milestone"""
    model = Milestone
    form_class = MilestoneForm
    template_name = 'app/milestone_form.html'
    
    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        if 'project_id' in self.kwargs:
            kwargs['project'] = get_object_or_404(Project, pk=self.kwargs['project_id'])
        return kwargs
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        if 'project_id' in self.kwargs:
            context['project'] = get_object_or_404(Project, pk=self.kwargs['project_id'])
        return context
    
    def get_success_url(self):
        return reverse('project_detail', kwargs={'pk': self.object.project.pk})
    
    def form_valid(self, form):
        messages.success(self.request, f'Milestone "{form.instance.title}" created successfully.')
        return super().form_valid(form)
    
    def form_invalid(self, form):
        # Log form errors to help with debugging
        for field, errors in form.errors.items():
            for error in errors:
                messages.error(self.request, f"{field}: {error}")
        if form.non_field_errors():
            for error in form.non_field_errors():
                messages.error(self.request, f"Error: {error}")
        return super().form_invalid(form)

class MilestoneUpdateView(LoginRequiredMixin, UpdateView):
    """View for editing a milestone"""
    model = Milestone
    form_class = MilestoneForm
    template_name = 'app/milestone_form.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['project'] = self.object.project
        return context
    
    def get_success_url(self):
        return reverse('project_detail', kwargs={'pk': self.object.project.pk})
    
    def form_valid(self, form):
        messages.success(self.request, f'Milestone "{form.instance.title}" updated successfully.')
        return super().form_valid(form)

class MilestoneDeleteView(LoginRequiredMixin, DeleteView):
    """View for deleting a milestone"""
    model = Milestone
    template_name = 'app/milestone_confirm_delete.html'
    
    def get_success_url(self):
        return reverse('project_detail', kwargs={'pk': self.object.project.pk})
    
    def delete(self, request, *args, **kwargs):
        milestone = self.get_object()
        messages.success(request, f'Milestone "{milestone.title}" deleted successfully.')
        return super().delete(request, *args, **kwargs)

class MilestoneDetailView(LoginRequiredMixin, DetailView):
    """View for displaying milestone details"""
    model = Milestone
    template_name = 'app/milestone_detail.html'
    context_object_name = 'milestone'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['project'] = self.object.project 
        return context
