"""
Deliverable related views for the OrgMatrix application.
"""

from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, UpdateView, DeleteView, DetailView

from ..models import Deliverable, Project
from ..forms import DeliverableForm


@login_required
@require_POST
def deliverable_toggle(request, pk):
    """
    Advance / set a deliverable's status.

    The Deliverable model has no dedicated status column (only a ``delivered``
    boolean), and no schema changes are permitted, so this toggles ``delivered``
    and returns a human-readable status string derived from it.

    POST-only, login-required. Returns JsonResponse {ok, status} so the
    detail/list page can update the badge in place. An optional POST 'status'
    of 'delivered'/'pending' (or 'done'/'open') sets an explicit value instead
    of toggling.
    """
    deliverable = get_object_or_404(Deliverable, pk=pk)

    requested = (request.POST.get('status') or '').strip().lower()
    if requested in ('delivered', 'done', 'complete', 'completed'):
        deliverable.delivered = True
    elif requested in ('pending', 'open', 'not_delivered', 'in_progress'):
        deliverable.delivered = False
    else:
        deliverable.delivered = not deliverable.delivered

    deliverable.save(update_fields=['delivered', 'updated_at'])
    status = 'delivered' if deliverable.delivered else 'pending'
    return JsonResponse({'ok': True, 'status': status, 'delivered': deliverable.delivered})

# Deliverable Management Views
class DeliverableCreateView(LoginRequiredMixin, CreateView):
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

class DeliverableUpdateView(LoginRequiredMixin, UpdateView):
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

class DeliverableDeleteView(LoginRequiredMixin, DeleteView):
    """View for deleting a deliverable"""
    model = Deliverable
    template_name = 'app/deliverable_confirm_delete.html'
    
    def get_success_url(self):
        return reverse('project_detail', kwargs={'pk': self.object.project.pk})
    
    def delete(self, request, *args, **kwargs):
        deliverable = self.get_object()
        messages.success(request, f'Deliverable "{deliverable.title}" deleted successfully.')
        return super().delete(request, *args, **kwargs)

class DeliverableDetailView(LoginRequiredMixin, DetailView):
    """View for displaying deliverable details"""
    model = Deliverable
    template_name = 'app/deliverable_detail.html'
    context_object_name = 'deliverable'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['project'] = self.object.project
        return context
