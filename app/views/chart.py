"""
Chart-related views for the OrgMatrix application.
Includes organization chart and project Gantt chart views.
"""

import json
from django.shortcuts import render, get_object_or_404
from django.http import JsonResponse, HttpResponseBadRequest
from django.utils import timezone
from django.contrib.auth.decorators import login_required
from django.views.decorators.csrf import csrf_exempt
from datetime import datetime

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
def project_gantt_data(request, project_id): # Changed pk to project_id
    """API view to return JSON data for Gantt chart"""
    project = get_object_or_404(Project, pk=project_id) # Changed pk to project_id
    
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


@login_required
@csrf_exempt # DHTMLX Gantt DataProcessor sends POST requests
def gantt_item_handler(request, project_id):
    """Handles CRUD operations for Gantt items (Tasks, Milestones, Deliverables)"""
    if request.method != 'POST':
        return JsonResponse({'action': 'error', 'message': 'Invalid request method'}, status=405)

    action = request.POST.get("!nativeeditor_status")
    gantt_id_str = request.POST.get("id")
    item_type = request.POST.get("item_type") # Sent from frontend
    
    # Helper to parse ID
    def parse_db_id(gantt_id_str, type_prefix):
        if gantt_id_str.startswith(type_prefix):
            try:
                return int(gantt_id_str.split('_')[1])
            except (IndexError, ValueError):
                return None
        # For newly created items, gantt_id might not have prefix yet or be temporary
        if gantt_id_str.startswith("gantt_"): # DHTMLX temporary ID
            return None # Indicates a new item
        try:
            return int(gantt_id_str) # If plain ID is sent for existing items
        except ValueError:
            return None


    project = get_object_or_404(Project, pk=project_id)

    try:
        if action == "inserted":
            name = request.POST.get("text", "New Item")
            
            # Dates from DHTMLX are strings like "2023-10-26"
            # DHTMLX sends start_date and end_date for tasks, or start_date and duration.
            # For milestones/deliverables, it's start_date (duration 0).
            
            raw_start_date = request.POST.get("start_date")
            
            if not raw_start_date:
                return JsonResponse({'action': 'error', 'message': 'Start date is required.'}, status=400)

            start_date = datetime.strptime(raw_start_date.split(" ")[0], "%Y-%m-%d").date()

            new_item = None
            db_id = None
            response_tid_prefix = ""

            if item_type == "task":
                raw_end_date = request.POST.get("end_date")
                if not raw_end_date:
                     # DHTMLX might send duration instead of end_date
                    duration_str = request.POST.get("duration")
                    if duration_str:
                        duration = int(duration_str)
                        end_date = start_date + timezone.timedelta(days=max(0, duration -1)) # Duration 1 means same day
                    else:
                        return JsonResponse({'action': 'error', 'message': 'End date or duration is required for tasks.'}, status=400)
                else:
                    end_date = datetime.strptime(raw_end_date.split(" ")[0], "%Y-%m-%d").date()

                status = request.POST.get("status", "not_started")
                new_item = Task.objects.create(
                    project=project, 
                    title=name, 
                    start_date=start_date, 
                    end_date=end_date,
                    status=status
                )
                response_tid_prefix = "task_"
            elif item_type == "milestone":
                new_item = Milestone.objects.create(project=project, title=name, date=start_date)
                response_tid_prefix = "milestone_"
            elif item_type == "deliverable":
                new_item = Deliverable.objects.create(project=project, title=name, due_date=start_date)
                response_tid_prefix = "deliverable_"
            else:
                return JsonResponse({'action': 'error', 'message': 'Invalid item type'}, status=400)
            
            db_id = new_item.id
            return JsonResponse({"action": "inserted", "tid": f"{response_tid_prefix}{db_id}"})

        elif action == "updated":
            db_id = None
            if item_type == "task": db_id = parse_db_id(gantt_id_str, "task_")
            elif item_type == "milestone": db_id = parse_db_id(gantt_id_str, "milestone_")
            elif item_type == "deliverable": db_id = parse_db_id(gantt_id_str, "deliverable_")

            if db_id is None:
                return JsonResponse({'action': 'error', 'message': f'Invalid ID format for update: {gantt_id_str}'}, status=400)

            name = request.POST.get("text")
            raw_start_date = request.POST.get("start_date")
            start_date = datetime.strptime(raw_start_date.split(" ")[0], "%Y-%m-%d").date() if raw_start_date else None

            if item_type == "task":
                task = get_object_or_404(Task, pk=db_id, project=project)
                if name: task.title = name
                if start_date: task.start_date = start_date
                
                raw_end_date = request.POST.get("end_date")
                if raw_end_date:
                    task.end_date = datetime.strptime(raw_end_date.split(" ")[0], "%Y-%m-%d").date()
                else: # Handle duration if end_date is not sent
                    duration_str = request.POST.get("duration")
                    if duration_str and start_date:
                        duration = int(duration_str)
                        task.end_date = start_date + timezone.timedelta(days=max(0, duration-1))

                status = request.POST.get("status")
                if status: task.status = status
                task.save()
            elif item_type == "milestone":
                milestone = get_object_or_404(Milestone, pk=db_id, project=project)
                if name: milestone.title = name
                if start_date: milestone.date = start_date
                # DHTMLX might send 'completed' status via progress or a custom field
                # For now, we assume completion is handled elsewhere or not via direct Gantt update
                milestone.save()
            elif item_type == "deliverable":
                deliverable = get_object_or_404(Deliverable, pk=db_id, project=project)
                if name: deliverable.title = name
                if start_date: deliverable.due_date = start_date # DHTMLX uses start_date for milestone-like items
                deliverable.save()
            else:
                return JsonResponse({'action': 'error', 'message': 'Invalid item type for update'}, status=400)
            return JsonResponse({"action": "updated"})

        elif action == "deleted":
            db_id = None
            if item_type == "task": db_id = parse_db_id(gantt_id_str, "task_")
            elif item_type == "milestone": db_id = parse_db_id(gantt_id_str, "milestone_")
            elif item_type == "deliverable": db_id = parse_db_id(gantt_id_str, "deliverable_")

            if db_id is None:
                return JsonResponse({'action': 'error', 'message': f'Invalid ID format for delete: {gantt_id_str}'}, status=400)

            if item_type == "task":
                Task.objects.filter(pk=db_id, project=project).delete()
            elif item_type == "milestone":
                Milestone.objects.filter(pk=db_id, project=project).delete()
            elif item_type == "deliverable":
                Deliverable.objects.filter(pk=db_id, project=project).delete()
            else:
                return JsonResponse({'action': 'error', 'message': 'Invalid item type for delete'}, status=400)
            return JsonResponse({"action": "deleted"})
        
        else:
            return JsonResponse({'action': 'error', 'message': f'Unknown action: {action}'}, status=400)

    except Project.DoesNotExist:
        return JsonResponse({'action': 'error', 'message': 'Project not found'}, status=404)
    except (Task.DoesNotExist, Milestone.DoesNotExist, Deliverable.DoesNotExist):
        return JsonResponse({'action': 'error', 'message': 'Item not found'}, status=404)
    except ValueError as e: # Catches date parsing errors etc.
        return JsonResponse({'action': 'error', 'message': f'Invalid data: {str(e)}'}, status=400)
    except Exception as e:
        # Log the exception e
        return JsonResponse({'action': 'error', 'message': f'An unexpected error occurred: {str(e)}'}, status=500)


@login_required
@csrf_exempt # DHTMLX Gantt DataProcessor sends POST requests
def gantt_link_handler(request, project_id):
    """Handles CRUD operations for Gantt links (Task Dependencies)"""
    if request.method != 'POST':
        return JsonResponse({'action': 'error', 'message': 'Invalid request method'}, status=405)

    action = request.POST.get("!nativeeditor_status")
    gantt_id_str = request.POST.get("id") # ID of the link itself

    # Helper to parse task ID from prefixed Gantt ID (e.g., "task_123")
    def parse_task_id_from_gantt(gantt_task_id_str):
        if gantt_task_id_str and gantt_task_id_str.startswith("task_"):
            try:
                return int(gantt_task_id_str.split('_')[1])
            except (IndexError, ValueError):
                return None
        return None # Not a valid task ID for dependency

    try:
        project = get_object_or_404(Project, pk=project_id) # Ensure project context

        if action == "inserted":
            source_gantt_id = request.POST.get("source") # e.g., task_1
            target_gantt_id = request.POST.get("target") # e.g., task_2
            # DHTMLX type for links: 0=finish_to_start, 1=start_to_start, 2=finish_to_finish, 3=start_to_finish
            # link_type = request.POST.get("type") # Our model doesn't store type, assumes finish_to_start

            source_task_id = parse_task_id_from_gantt(source_gantt_id)
            target_task_id = parse_task_id_from_gantt(target_gantt_id)

            if not source_task_id or not target_task_id:
                return JsonResponse({'action': 'error', 'message': 'Dependencies can only be between tasks.'}, status=400)

            source_task = get_object_or_404(Task, pk=source_task_id, project=project)
            target_task = get_object_or_404(Task, pk=target_task_id, project=project)
            
            # Note: DHTMLX sends source -> target. Our model is task (target) depends_on (source).
            # So, DHTMLX source is our depends_on, DHTMLX target is our task.
            dependency = TaskDependency.objects.create(task=target_task, depends_on=source_task)
            return JsonResponse({"action": "inserted", "tid": f"dependency_{dependency.id}"})

        elif action == "updated":
            # TaskDependency model doesn't have fields that are typically updated via Gantt.
            # If link type were stored, it could be updated here.
            # For now, we just acknowledge.
            # db_id = gantt_id_str # This would be dependency_X
            return JsonResponse({"action": "updated"})

        elif action == "deleted":
            # gantt_id_str for links is typically the db id without prefix, e.g. "123"
            # or it could be "dependency_123" if we send it like that from project_gantt_data
            # project_gantt_data sends "dependency_X"
            link_db_id_str = gantt_id_str
            if gantt_id_str.startswith("dependency_"):
                 link_db_id_str = gantt_id_str.split('_')[1]
            
            try:
                link_db_id = int(link_db_id_str)
                TaskDependency.objects.get(pk=link_db_id, task__project=project).delete() # Ensure link belongs to project
                return JsonResponse({"action": "deleted"})
            except (ValueError, TaskDependency.DoesNotExist, IndexError):
                 return JsonResponse({'action': 'error', 'message': f'Invalid or non-existent link ID for delete: {gantt_id_str}'}, status=400)
        
        else:
            return JsonResponse({'action': 'error', 'message': f'Unknown link action: {action}'}, status=400)

    except Project.DoesNotExist:
        return JsonResponse({'action': 'error', 'message': 'Project not found'}, status=404)
    except Task.DoesNotExist:
        return JsonResponse({'action': 'error', 'message': 'Source or target task for dependency not found'}, status=404)
    except Exception as e:
        # Log the exception e
        return JsonResponse({'action': 'error', 'message': f'An unexpected error occurred in link handler: {str(e)}'}, status=500)
