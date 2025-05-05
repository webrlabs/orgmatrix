"""
Person-related views for the OrgMatrix application.
"""

from django.contrib.auth.mixins import LoginRequiredMixin
from django.urls import reverse, reverse_lazy
from django.contrib import messages
from django.db.models import Q
from django.views.generic import ListView, DetailView, UpdateView, DeleteView

from ..models import Person, Match, Task, TaskMatch

class PersonListView(LoginRequiredMixin, ListView): # Add LoginRequiredMixin
    """View for listing all personnel profiles"""
    model = Person
    template_name = 'app/person_list.html'
    context_object_name = 'people'
    paginate_by = 10
    
    def get_queryset(self):
        query = self.request.GET.get('q', '')
        queryset = Person.objects.all().order_by('name')
        
        if query:
            # Using _skills instead of skills because skills is a property
            # and searching for the query string in the JSON stored in _skills
            queryset = queryset.filter(
                Q(name__icontains=query) | 
                Q(email__icontains=query) | 
                Q(_skills__icontains=query)  # Use _skills and simple string contains search
            )
            
        return queryset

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
    form_class = None  # Will be set below
    template_name = 'app/person_form.html'
    
    def get_success_url(self):
        return reverse('person_detail', kwargs={'pk': self.object.pk})
    
    def form_valid(self, form):
        messages.success(self.request, f'Profile for {form.instance.name} updated successfully.')
        return super().form_valid(form)

    # Import PersonEditForm inside the class to avoid circular imports
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        # Import here to avoid circular imports
        from ..forms import PersonEditForm
        self.__class__.form_class = PersonEditForm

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
