import os
import tempfile
import json
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse, reverse_lazy
from django.contrib import messages
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth import login
from django.core.paginator import Paginator
from django.db.models import Q, Sum, Count, Case, When, IntegerField, F
from django.http import HttpResponse, JsonResponse
from django.views.generic import ListView, DetailView, CreateView, UpdateView, DeleteView
# from django.contrib.auth.decorators import login_required
# from django.contrib.auth.mixins import LoginRequiredMixin
from django.conf import settings
from django.utils import timezone
from decimal import Decimal

from .models import Person, Project, Match, Task, Milestone, Deliverable, TaskMatch, TaskDependency, TaskAssignment, WorkLog
from .forms import ResumeUploadForm, ProjectForm, PersonEditForm, TaskForm, MilestoneForm, DeliverableForm, TaskAssignmentInlineFormSet, WorkLogForm
from .nlp_resume_parser import create_person_from_resume
from .llm.resume_parser import create_person_from_resume_llm

def home(request):
    """Home page view"""
    return render(request, 'app/home.html', {
        'total_people': Person.objects.count(),
        'total_projects': Project.objects.count(),
    })

def upload_resume(request):
    """View for uploading and parsing resumes"""
    if request.method == 'POST':
        form = ResumeUploadForm(request.POST, request.FILES)
        if form.is_valid():
            resume_file = request.FILES['resume_file']
            use_llm = form.cleaned_data.get('use_llm', False)
            
            # Save file to a temporary location for processing
            with tempfile.NamedTemporaryFile(delete=False) as temp_file:
                for chunk in resume_file.chunks():
                    temp_file.write(chunk)
                temp_file_path = temp_file.name
            
            try:
                # Process resume and create Person record based on parser choice
                if use_llm:
                    person = create_person_from_resume_llm(temp_file_path, resume_file)
                    parser_type = "LLM-enhanced"
                else:
                    person = create_person_from_resume(temp_file_path, resume_file)
                    parser_type = "standard NLP"
                
                # Delete the temporary file
                os.unlink(temp_file_path)
                
                if person:
                    messages.success(request, f'Successfully parsed resume for {person.name} using {parser_type} parser')
                    return redirect('person_detail', pk=person.pk)
                else:
                    messages.error(request, 'Failed to parse resume. Please check the file and try again.')
            except Exception as e:
                messages.error(request, f'Error processing resume: {str(e)}')
                
                # Delete the temporary file
                if os.path.exists(temp_file_path):
                    os.unlink(temp_file_path)
                
        else:
            for field, errors in form.errors.items():
                for error in errors:
                    messages.error(request, f'{error}')
    else:
        form = ResumeUploadForm()
        
    return render(request, 'app/upload_resume.html', {'form': form})

class PersonListView(ListView):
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

class PersonDetailView(DetailView):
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

class PersonUpdateView(UpdateView):
    """View for editing a person's profile"""
    model = Person
    form_class = PersonEditForm
    template_name = 'app/person_form.html'
    
    def get_success_url(self):
        return reverse('person_detail', kwargs={'pk': self.object.pk})
    
    def form_valid(self, form):
        messages.success(self.request, f'Profile for {form.instance.name} updated successfully.')
        return super().form_valid(form)

class PersonDeleteView(DeleteView):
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

class ProjectListView(ListView):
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

class ProjectCreateView(CreateView):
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

class ProjectDetailView(DetailView):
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

class ProjectUpdateView(UpdateView):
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

def compute_match_score(person_skills, required_skills):
    """
    Compute match score between person skills and required skills based on skill overlap
    Returns a float between 0 and 1
    """
    if not required_skills:
        return 0.0
        
    # Convert skills to lowercase for case-insensitive matching
    person_skills_lower = [skill.lower() for skill in person_skills]
    required_skills_lower = [skill.lower() for skill in required_skills]
    
    # Find overlapping skills
    matching_skills = set(person_skills_lower).intersection(set(required_skills_lower))
    
    # Calculate score as ratio of matched skills to required skills
    score = len(matching_skills) / len(required_skills_lower)
    
    return score

def compute_matches_for_project(project):
    """
    Compute match scores for all people against a specific project
    Creates or updates Match objects
    """
    # Get all people
    people = Person.objects.all()
    
    for person in people:
        # Compute match score
        score = compute_match_score(person.skills, project.required_skills)
        
        # Create or update match
        Match.objects.update_or_create(
            person=person,
            project=project,
            defaults={'score': score}
        )
        
    return True

def compute_matches_for_task(task):
    """
    Compute match scores for all people against a specific task
    Creates or updates TaskMatch objects
    """
    # Get all people
    people = Person.objects.all()
    
    for person in people:
        # Compute match score
        score = compute_match_score(person.skills, task.required_skills)
        
        # Create or update match
        TaskMatch.objects.update_or_create(
            person=person,
            task=task,
            defaults={'score': score}
        )
    
    return True

def compute_all_matches(request):
    """
    Admin view to recompute all matches between people and projects and tasks
    """
    # Get all projects and tasks
    projects = Project.objects.all()
    tasks = Task.objects.all()
    
    # Compute matches for each project
    for project in projects:
        compute_matches_for_project(project)
    
    # Compute matches for each task
    for task in tasks:
        compute_matches_for_task(task)
    
    messages.success(request, f'Recomputed matches for {projects.count()} projects and {tasks.count()} tasks')
    return redirect('home')

# Organizational Chart View
def org_chart_view(request):
    """View for displaying the organizational chart"""
    try:
        # Get all people with their supervisors
        people = Person.objects.select_related('supervisor').all()
        
        print(f"Found {len(people)} people for org chart")
        
        # Use hardcoded example data if no people
        if not people:
            return render(request, 'app/org_chart.html', {
                'people': [],
                'chart_data': json.dumps([
                    [{'v': 'CEO', 'f': 'CEO<div style="color:red; font-style:italic">Chief Executive Officer</div>'}, '', 'CEO'],
                    [{'v': 'COO', 'f': 'COO<div style="color:red; font-style:italic">Chief Operations Officer</div>'}, 'CEO', 'COO'],
                    [{'v': 'CTO', 'f': 'CTO<div style="color:red; font-style:italic">Chief Technology Officer</div>'}, 'CEO', 'CTO'],
                    [{'v': 'CFO', 'f': 'CFO<div style="color:red; font-style:italic">Chief Financial Officer</div>'}, 'CEO', 'CFO'],
                    [{'v': 'VP_ENG', 'f': 'VP Engineering<div style="color:red; font-style:italic">VP Engineering</div>'}, 'CTO', 'VP Engineering']
                ])
            })
        
        # Structure data for the organizational chart
        chart_data = []
        
        # Build the chart data
        for person in people:
            # Create a unique ID for each person
            person_id = person.email
            
            # Get supervisor ID
            supervisor_id = person.supervisor.email if person.supervisor else ''
            
            # Format name and position
            position = person.position or "No Position"
            formatted_name = f'{person.name}<div style="color:red; font-style:italic">{position}</div>'
            
            # Add properly formatted row to chart data
            chart_data.append([
                {'v': person_id, 'f': formatted_name},
                supervisor_id,
                person.name
            ])
            
            print(f"Added {person.name} with supervisor: {supervisor_id}")
        
        # Convert to JSON for the template
        chart_data_json = json.dumps(chart_data)
        
        # Return the template with data
        return render(request, 'app/org_chart.html', {
            'people': people,
            'chart_data': chart_data_json
        })
    except Exception as e:
        # Log the error
        print(f"Error in org_chart_view: {str(e)}")
        
        # Provide fallback data
        return render(request, 'app/org_chart.html', {
            'people': [],
            'chart_data': json.dumps([
                [{'v': 'CEO', 'f': 'CEO<div style="color:red; font-style:italic">Chief Executive Officer</div>'}, '', 'CEO'],
                [{'v': 'COO', 'f': 'COO<div style="color:red; font-style:italic">Chief Operations Officer</div>'}, 'CEO', 'COO'],
                [{'v': 'CTO', 'f': 'CTO<div style="color:red; font-style:italic">Chief Technology Officer</div>'}, 'CEO', 'CTO'],
                [{'v': 'CFO', 'f': 'CFO<div style="color:red; font-style:italic">Chief Financial Officer</div>'}, 'CEO', 'CFO'],
                [{'v': 'VP_ENG', 'f': 'VP Engineering<div style="color:red; font-style:italic">VP Engineering</div>'}, 'CTO', 'VP Engineering']
            ])
        })

# Task Management Views
class TaskCreateView(CreateView):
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

class TaskUpdateView(UpdateView):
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

class TaskDetailView(DetailView):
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

class TaskDeleteView(DeleteView):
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

# Gantt Chart View
def project_gantt_view(request, pk):
    """View for displaying Gantt chart for a project"""
    project = get_object_or_404(Project, pk=pk)
    
    # Get all project tasks, milestones, and deliverables
    tasks = Task.objects.filter(project=project).order_by('start_date')
    milestones = Milestone.objects.filter(project=project).order_by('date')
    deliverables = Deliverable.objects.filter(project=project).order_by('due_date')
    
    # Calculate overall date range for the chart
    date_range = {
        'min': None,
        'max': None
    }
    
    # Update with project dates
    if project.start_date:
        date_range['min'] = project.start_date
    if project.end_date:
        date_range['max'] = project.end_date
    
    # If no project dates, use today as fallback
    if not date_range['min']:
        date_range['min'] = timezone.now().date()
    if not date_range['max']:
        date_range['max'] = date_range['min'] + timezone.timedelta(days=30)
    
    return render(request, 'app/project_gantt.html', {
        'project': project,
        'tasks': tasks,
        'milestones': milestones,
        'deliverables': deliverables,
        'date_range': date_range,
    })

def project_gantt_data(request, pk):
    """API view to return JSON data for Gantt chart"""
    project = get_object_or_404(Project, pk=pk)
    
    # Get all project tasks, milestones, and deliverables
    tasks = Task.objects.filter(project=project).order_by('start_date')
    milestones = Milestone.objects.filter(project=project).order_by('date')
    deliverables = Deliverable.objects.filter(project=project).order_by('due_date')
    
    # Get task dependencies
    task_dependencies = TaskDependency.objects.filter(task__project=project)
    
    # Prepare data for Gantt chart
    gantt_data = {
        'tasks': [],
        'milestones': [],
        'deliverables': [],
        'dependencies': []
    }
    
    # Process tasks
    for task in tasks:
        # Get all assignees for the task to determine roles
        assignments = task.assignments.select_related('person').all()
        assignees = [
            {
                'id': assignment.person.id,
                'name': assignment.person.name,
                'hours': assignment.hours_allocated
            } for assignment in assignments
        ]
        
        task_data = {
            'id': f'task_{task.id}',
            'name': task.title,
            'start': task.start_date.isoformat(),
            'end': task.end_date.isoformat(),
            'status': task.status,
            'assigned_to': task.assigned_to.name if task.assigned_to else None,
            'assignees': assignees,
            'is_overdue': task.is_overdue,
            'days_remaining': task.days_remaining
        }
        gantt_data['tasks'].append(task_data)
    
    # Process milestones
    for milestone in milestones:
        milestone_data = {
            'id': f'milestone_{milestone.id}',
            'name': milestone.title,
            'date': milestone.date.isoformat(),
            'completed': milestone.completed,
            'is_overdue': milestone.is_overdue
        }
        gantt_data['milestones'].append(milestone_data)
    
    # Process deliverables
    for deliverable in deliverables:
        deliverable_data = {
            'id': f'deliverable_{deliverable.id}',
            'name': deliverable.title,
            'date': deliverable.due_date.isoformat(),
            'delivered': deliverable.delivered,
            'is_overdue': deliverable.is_overdue
        }
        gantt_data['deliverables'].append(deliverable_data)
    
    # Process dependencies
    for dependency in task_dependencies:
        dependency_data = {
            'id': f'dependency_{dependency.id}',
            'source': f'task_{dependency.depends_on.id}',
            'target': f'task_{dependency.task.id}'
        }
        gantt_data['dependencies'].append(dependency_data)
    
    # Add current date for the current date line
    gantt_data['current_date'] = timezone.now().date().isoformat()
    
    return JsonResponse(gantt_data)

def register(request):
    """View for user registration"""
    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect('home')
    else:
        form = UserCreationForm()
    return render(request, 'app/register.html', {'form': form})

def employee_dashboard(request, pk):
    """View for displaying an employee's dashboard"""
    person = get_object_or_404(Person, pk=pk)
    
    # Get task assignments for this person
    task_assignments = TaskAssignment.objects.filter(
        person=person
    ).select_related('task', 'task__project')
    
    # Group tasks by status
    tasks_by_status = {
        'not_started': [],
        'in_progress': [],
        'completed': [],
        'blocked': []
    }
    
    total_hours_allocated = 0
    total_hours_worked = 0
    
    # Process task assignments
    for assignment in task_assignments:
        task = assignment.task
        tasks_by_status[task.status].append({
            'assignment': assignment,
            'task': task,
            'project': task.project,
            'hours_allocated': assignment.hours_allocated,
            'hours_worked': assignment.work_logs.aggregate(Sum('hours_worked'))['hours_worked__sum'] or 0,
        })
        
        # Sum up totals
        total_hours_allocated += assignment.hours_allocated
        hours_worked = assignment.work_logs.aggregate(Sum('hours_worked'))['hours_worked__sum'] or 0
        total_hours_worked += hours_worked
    
    # Calculate FTE (assuming 40-hour work week)
    fte_percentage = (total_hours_worked / (40 * 52)) * 100 if total_hours_worked > 0 else 0
    
    # Calculate task completion rate
    all_tasks = sum(len(tasks) for tasks in tasks_by_status.values())
    completed_tasks = len(tasks_by_status['completed'])
    task_completion_rate = (completed_tasks / all_tasks * 100) if all_tasks > 0 else 0
    
    # Identify skill gaps
    # 1. Collect all required skills from assigned projects and tasks
    required_skills = set()
    for assignment in task_assignments:
        # Add project skills
        required_skills.update([s.lower() for s in assignment.task.project.required_skills])
        # Add task skills
        required_skills.update([s.lower() for s in assignment.task.required_skills])
    
    # 2. Compare with person's skills
    person_skills = [s.lower() for s in person.skills]
    skill_gaps = [skill for skill in required_skills if skill not in person_skills]
    
    # Get work logs for adding new entries
    work_log_form = WorkLogForm(person=person)
    
    # Previous (completed) projects
    previous_projects = set()
    for assignment in task_assignments:
        if assignment.task.status == 'completed':
            previous_projects.add(assignment.task.project)
    
    context = {
        'person': person,
        'tasks_by_status': tasks_by_status,
        'total_hours_allocated': total_hours_allocated,
        'total_hours_worked': total_hours_worked,
        'fte_percentage': fte_percentage,
        'task_completion_rate': task_completion_rate,
        'skill_gaps': skill_gaps,
        'work_log_form': work_log_form,
        'previous_projects': previous_projects,
    }
    
    return render(request, 'app/employee_dashboard.html', context)

def log_work_hours(request, pk):
    """View for logging work hours"""
    person = get_object_or_404(Person, pk=pk)
    
    if request.method == 'POST':
        form = WorkLogForm(request.POST, person=person)
        if form.is_valid():
            work_log = form.save()
            messages.success(request, 'Work hours logged successfully.')
            return redirect('employee_dashboard', pk=person.pk)
        else:
            messages.error(request, 'Error logging work hours. Please check the form.')
    else:
        form = WorkLogForm(person=person)
    
    return render(request, 'app/log_work_hours.html', {
        'form': form,
        'person': person
    })
