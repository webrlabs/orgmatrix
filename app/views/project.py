"""
Project-related views for the OrgMatrix application.
"""

from django.urls import reverse
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Q
from django.views.generic import ListView, DetailView, CreateView, UpdateView

from ..models import Project, Match, Task, Milestone, Deliverable
from ..forms import ProjectForm
from .matching import compute_matches_for_project

class ProjectListView(LoginRequiredMixin, ListView):
    """View for listing all projects"""
    model = Project
    template_name = 'app/project_list.html'
    context_object_name = 'projects'
    paginate_by = 10

    # Whitelist of safe sortable fields. Keys appear in the ?sort= querystring;
    # values are the real model fields. A leading '-' flips to descending. The
    # Project model has no status field, so a project-status filter is omitted
    # (no schema changes); date-range filters below use the real start_date.
    SORT_FIELDS = {
        'title': 'title',
        'start': 'start_date',
        'end': 'end_date',
        'created': 'created_at',
        'updated': 'updated_at',
    }
    DEFAULT_SORT = '-created'

    def get_queryset(self):
        query = self.request.GET.get('q', '')
        queryset = Project.objects.all()

        if query:
            # Using _required_skills instead of required_skills because required_skills is a property
            queryset = queryset.filter(
                Q(title__icontains=query) |
                Q(description__icontains=query) |
                Q(_required_skills__icontains=query)  # Use _required_skills and string contains search
            )

        # Optional date-range filter on the project's start_date (backed fields).
        start_from = self.request.GET.get('start_from', '')
        if start_from:
            queryset = queryset.filter(start_date__gte=start_from)
        start_to = self.request.GET.get('start_to', '')
        if start_to:
            queryset = queryset.filter(start_date__lte=start_to)
        self._current_start_from = start_from
        self._current_start_to = start_to

        # Sorting: validate against the whitelist, honoring an optional '-'
        # prefix for descending order. Fall back to the default ordering.
        sort = self.request.GET.get('sort', '') or self.DEFAULT_SORT
        descending = sort.startswith('-')
        sort_key = sort[1:] if descending else sort
        model_field = self.SORT_FIELDS.get(sort_key)
        if model_field:
            order_by = ('-' if descending else '') + model_field
        else:
            # Unknown/unsafe sort value: fall back to the default.
            default = self.DEFAULT_SORT
            default_desc = default.startswith('-')
            default_field = self.SORT_FIELDS[default[1:] if default_desc else default]
            order_by = ('-' if default_desc else '') + default_field
            sort = default
        self._current_sort = sort

        return queryset.order_by(order_by)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['current_search'] = self.request.GET.get('q', '')
        context['current_sort'] = getattr(self, '_current_sort', self.DEFAULT_SORT)
        context['sort_fields'] = list(self.SORT_FIELDS.keys())
        context['current_start_from'] = getattr(self, '_current_start_from', '')
        context['current_start_to'] = getattr(self, '_current_start_to', '')
        return context

class ProjectCreateView(LoginRequiredMixin, CreateView):
    """View for creating a new project"""
    model = Project
    form_class = ProjectForm
    template_name = 'app/project_form.html'
    
    def get_success_url(self):
        return reverse('project_detail', kwargs={'pk': self.object.pk})
    
    def form_valid(self, form):
        messages.success(self.request, f'Project {form.instance.title} created successfully.')
        response = super().form_valid(form)
        
        # Run matching algorithm for the new project
        compute_matches_for_project(self.object)
        
        return response

class ProjectDetailView(LoginRequiredMixin, DetailView):
    """View for displaying project details and matches"""
    model = Project
    template_name = 'app/project_detail.html'
    context_object_name = 'project'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['matches'] = Match.objects.filter(project=self.object).order_by('-score')[:10]
        
        # Get project tasks, milestones, and deliverables
        context['tasks'] = Task.objects.filter(project=self.object).order_by('start_date')
        context['milestones'] = Milestone.objects.filter(project=self.object).order_by('date')
        context['deliverables'] = Deliverable.objects.filter(project=self.object).order_by('due_date')
        
        # Get task statistics
        tasks = Task.objects.filter(project=self.object)
        context['task_stats'] = {
            'total': tasks.count(),
            'completed': tasks.filter(status='completed').count(),
            'in_progress': tasks.filter(status='in_progress').count(),
            'not_started': tasks.filter(status='not_started').count(),
            'blocked': tasks.filter(status='blocked').count(),
        }
        
        return context

class ProjectUpdateView(LoginRequiredMixin, UpdateView):
    """View for editing a project"""
    model = Project
    form_class = ProjectForm
    template_name = 'app/project_form.html'
    
    def get_success_url(self):
        return reverse('project_detail', kwargs={'pk': self.object.pk})
    
    def form_valid(self, form):
        messages.success(self.request, f'Project {form.instance.title} updated successfully.')
        response = super().form_valid(form)
        
        # Re-run matching algorithm for the updated project
        compute_matches_for_project(self.object)
        
        return response
