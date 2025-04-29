"""
Milestone and deliverable-related views for the OrgMatrix application.
"""

from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from django.contrib import messages
from django.views.generic import CreateView, UpdateView, DeleteView

from ..models import Milestone, Deliverable, Project
from ..forms import MilestoneForm, DeliverableForm

# Milestone Management Views
class MilestoneCreateView(CreateView):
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

class MilestoneUpdateView(UpdateView):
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

class MilestoneDeleteView(DeleteView):
    """View for deleting a milestone"""
    model = Milestone
    template_name = 'app/milestone_confirm_delete.html'
    
    def get_success_url(self):
        return reverse('project_detail', kwargs={'pk': self.object.project.pk})
    
    def delete(self, request, *args, **kwargs):
        milestone = self.get_object()
        messages.success(request, f'Milestone "{milestone.title}" deleted successfully.')
        return super().delete(request, *args, **kwargs)

# Deliverable Management Views
class DeliverableCreateView(CreateView):
    """View for creating a new deliverable"""
    model = Deliverable
    form_class = DeliverableForm
    template_name = 'app/deliverable_form.html'
    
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
        messages.success(self.request, f'Deliverable "{form.instance.title}" created successfully.')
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

class DeliverableUpdateView(UpdateView):
    """View for editing a deliverable"""
    model = Deliverable
    form_class = DeliverableForm
    template_name = 'app/deliverable_form.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['project'] = self.object.project
        return context
    
    def get_success_url(self):
        return reverse('project_detail', kwargs={'pk': self.object.project.pk})
    
    def form_valid(self, form):
        messages.success(self.request, f'Deliverable "{form.instance.title}" updated successfully.')
        return super().form_valid(form)

class DeliverableDeleteView(DeleteView):
    """View for deleting a deliverable"""
    model = Deliverable
    template_name = 'app/deliverable_confirm_delete.html'
    
    def get_success_url(self):
        return reverse('project_detail', kwargs={'pk': self.object.project.pk})
    
    def delete(self, request, *args, **kwargs):
        deliverable = self.get_object()
        messages.success(request, f'Deliverable "{deliverable.title}" deleted successfully.')
        return super().delete(request, *args, **kwargs)
