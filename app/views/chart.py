"""
Chart-related views for the OrgMatrix application.
Includes organization chart and project Gantt chart views.
"""

import json
from django.shortcuts import render, get_object_or_404
from django.http import JsonResponse
from django.utils import timezone
from django.contrib.auth.decorators import login_required

from ..models import Person, Project, Task, Milestone, Deliverable, TaskDependency

@login_required # Add login required decorator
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

@login_required # Add login required decorator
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

@login_required # Add login required decorator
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
