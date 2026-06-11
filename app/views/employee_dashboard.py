"""
Enhanced dashboard-related views for the OrgMatrix application.
Includes employee dashboard with approval tasks and work hour logging functionality.
"""

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Sum
from django.utils import timezone

from ..models import Person, TaskAssignment, ApprovalTask
from ..forms import WorkLogForm

@login_required
def employee_dashboard(request, pk):
    """Enhanced view for displaying an employee's dashboard with approval tasks"""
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
    
    # Get approval tasks for this person
    pending_approval_tasks = ApprovalTask.objects.filter(
        assigned_to=person,
        status__in=['pending', 'in_progress']
    ).select_related(
        'workflow_assignment__workflow_instance__document',
        'workflow_assignment__workflow_step'
    ).order_by('due_date')
    
    # Separate overdue and upcoming approval tasks
    overdue_approval_tasks = []
    upcoming_approval_tasks = []
    
    for task in pending_approval_tasks:
        if task.is_overdue:
            overdue_approval_tasks.append(task)
        else:
            upcoming_approval_tasks.append(task)
    
    # Count total approval tasks completed
    total_approval_tasks_completed = ApprovalTask.objects.filter(
        assigned_to=person,
        status='completed'
    ).count()
    
    # Recent approval activity
    recent_approval_tasks = ApprovalTask.objects.filter(
        assigned_to=person
    ).select_related(
        'workflow_assignment__workflow_instance__document'
    ).order_by('-completed_at')[:5]
    
    context = {
        'person': person,
        'tasks_by_status': tasks_by_status,
        'total_hours_allocated': total_hours_allocated,
        'total_hours_worked': total_hours_worked,

        # Capacity vs. allocation (weekly)
        'capacity_hours_per_week': person.capacity_hours_per_week,
        'allocated_hours': person.allocated_hours,
        'allocated_hours_per_week': person.allocated_hours_per_week,
        'is_over_allocated': person.is_over_allocated,
        'fte_percentage': fte_percentage,
        'task_completion_rate': task_completion_rate,
        'skill_gaps': skill_gaps,
        'work_log_form': work_log_form,
        'previous_projects': previous_projects,
        
        # Approval task data
        'pending_approval_tasks': pending_approval_tasks,
        'overdue_approval_tasks': overdue_approval_tasks,
        'upcoming_approval_tasks': upcoming_approval_tasks,
        'total_approval_tasks_completed': total_approval_tasks_completed,
        'recent_approval_tasks': recent_approval_tasks,
        'approval_tasks_count': len(pending_approval_tasks),
        'overdue_count': len(overdue_approval_tasks),
    }
    
    return render(request, 'app/employee_dashboard.html', context)

@login_required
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
