"""
Person-related views for the OrgMatrix application.
"""

from django.contrib.auth.mixins import LoginRequiredMixin
from django.urls import reverse, reverse_lazy
from django.contrib import messages
from django.db.models import Q
from django.views.generic import ListView, DetailView, UpdateView, DeleteView

from ..models import Person, Match, Task, TaskMatch
from ..forms import PersonForm

class PersonListView(LoginRequiredMixin, ListView): # Add LoginRequiredMixin
    """View for listing all personnel profiles"""
    model = Person
    template_name = 'app/person_list.html'
    context_object_name = 'people'
    paginate_by = 10

    # Whitelist of fields the list may be sorted by. Keys are the values that
    # appear in the ?sort= querystring; values are the real model fields. A
    # leading '-' on the requested sort flips to descending. The Person model
    # has no status/availability/role field, so those filters are intentionally
    # omitted (no schema changes).
    SORT_FIELDS = {
        'name': 'name',
        'email': 'email',
        'position': 'position',
        'capacity': 'capacity_hours_per_week',
        'created': 'created_at',
        'updated': 'updated_at',
    }
    DEFAULT_SORT = 'name'

    def get_queryset(self):
        query = self.request.GET.get('q', '')
        queryset = Person.objects.all()

        if query:
            # Using _skills instead of skills because skills is a property
            # and searching for the query string in the JSON stored in _skills
            queryset = queryset.filter(
                Q(name__icontains=query) |
                Q(email__icontains=query) |
                Q(_skills__icontains=query)  # Use _skills and simple string contains search
            )

        # Sorting: validate the requested field against the whitelist, honoring
        # an optional '-' prefix for descending order. Fall back to the default.
        sort = self.request.GET.get('sort', '') or self.DEFAULT_SORT
        descending = sort.startswith('-')
        sort_key = sort[1:] if descending else sort
        model_field = self.SORT_FIELDS.get(sort_key)
        if model_field:
            order_by = ('-' if descending else '') + model_field
        else:
            # Unknown/unsafe sort value: fall back to the default ordering.
            order_by = self.SORT_FIELDS[self.DEFAULT_SORT]
            sort = self.DEFAULT_SORT
        self._current_sort = sort

        return queryset.order_by(order_by)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['current_search'] = self.request.GET.get('q', '')
        context['current_sort'] = getattr(self, '_current_sort', self.DEFAULT_SORT)
        context['sort_fields'] = list(self.SORT_FIELDS.keys())
        return context

class PersonDetailView(LoginRequiredMixin, DetailView):
    """View for displaying a person's profile details"""
    model = Person
    template_name = 'app/person_detail.html'
    context_object_name = 'person'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['project_matches'] = Match.objects.filter(person=self.object).order_by('-score')[:5]
        context['task_matches'] = TaskMatch.objects.filter(person=self.object).order_by('-score')[:5]
        
        # Get tasks either via direct assignment or through TaskAssignment
        direct_tasks = Task.objects.filter(assigned_to=self.object)
        assigned_tasks = Task.objects.filter(assignments__person=self.object)
        
        # Combine and remove duplicates
        context['assigned_tasks'] = (direct_tasks | assigned_tasks).distinct().order_by('start_date')
        
        return context

class PersonUpdateView(LoginRequiredMixin, UpdateView):
    """View for editing a person's profile"""
    model = Person
    form_class = PersonForm
    template_name = 'app/person_form.html'

    def get_success_url(self):
        return reverse('person_detail', kwargs={'pk': self.object.pk})

    def form_valid(self, form):
        messages.success(self.request, f'Profile for {form.instance.name} updated successfully.')
        return super().form_valid(form)

class PersonDeleteView(LoginRequiredMixin, DeleteView):
    """View for deleting a person's profile"""
    model = Person
    success_url = reverse_lazy('person_list')
    template_name = 'app/person_confirm_delete.html'
    
    def delete(self, request, *args, **kwargs):
        person = self.get_object()
        messages.success(request, f'Profile for {person.name} deleted successfully.')
        # Delete related matches
        Match.objects.filter(person=person).delete()
        return super().delete(request, *args, **kwargs)
