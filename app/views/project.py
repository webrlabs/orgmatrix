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
    
    def get_queryset(self):
        query = self.request.GET.get('q', '')
        queryset = Project.objects.all().order_by('-created_at')
        
        if query:
            # Using _required_skills instead of required_skills because required_skills is a property
            queryset = queryset.filter(
                Q(title__icontains=query) | 
                Q(description__icontains=query) | 
                Q(_required_skills__icontains=query)  # Use _required_skills and string contains search
            )
            
        return queryset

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
