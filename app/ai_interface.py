from dataclasses import dataclass
from typing import List, Optional, Dict, Any, Union
from datetime import date

from django.db.models import Q
from django.shortcuts import render
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from django.contrib.auth.decorators import login_required
import json
import asyncio

from pydantic import BaseModel, Field
from pydantic_ai import Agent as agent, RunContext

from app.models import Project, Task, Person, TaskAssignment, Milestone, Deliverable


# ====== MODEL DEFINITIONS ======

@dataclass
class OrgMatrixDependencies:
    """Dependencies for the OrgMatrix agent"""
    user_id: Optional[int] = None


class ProjectInfo(BaseModel):
    """Project information model for structured output"""
    id: int = Field(description="Project ID")
    title: str = Field(description="Project title")
    description: str = Field(description="Project description")
    progress: int = Field(description="Project progress percentage", ge=0, le=100)
    start_date: Optional[date] = Field(description="Project start date")
    end_date: Optional[date] = Field(description="Project end date")


class TaskInfo(BaseModel):
    """Task information model for structured output"""
    id: int = Field(description="Task ID")
    title: str = Field(description="Task title")
    description: str = Field(description="Task description")
    status: str = Field(description="Task status")
    project_id: int = Field(description="ID of the project this task belongs to")
    project_title: str = Field(description="Title of the project this task belongs to")
    start_date: date = Field(description="Task start date")
    end_date: date = Field(description="Task end date")
    assignees: List[str] = Field(description="List of people assigned to this task", default_factory=list)


class PersonInfo(BaseModel):
    """Person information model for structured output"""
    id: int = Field(description="Person ID")
    name: str = Field(description="Person name")
    email: str = Field(description="Person email")
    position: Optional[str] = Field(description="Person position")
    skills: List[str] = Field(description="Person skills", default_factory=list)


class TaskCreationResult(BaseModel):
    """Result of task creation operation"""
    success: bool = Field(description="Whether the task was created successfully")
    task_id: Optional[int] = Field(description="ID of the created task if successful")
    message: str = Field(description="Success or error message")


class AgentResponse(BaseModel):
    """Generic response model for the agent"""
    message: str = Field(description="Response message to the user")
    data: Optional[Dict[str, Any]] = Field(description="Additional data related to the response", default=None)


# ====== AGENT DEFINITION ======

# Create the agent
org_matrix_agent = agent(
    'openai:gpt-4o',
    deps_type=OrgMatrixDependencies,
    output_type=AgentResponse,
    system_prompt="""
    You are OrgMatrix Assistant, a helpful AI for managing projects, tasks, and team members.
    You can provide information about projects, tasks, and people, as well as help users manage these entities.
    
    Always respond in a professional and helpful manner. If you're unsure about something, admit it rather than making up information.
    
    When performing operations like creating or updating entities, be sure to validate the input data and provide clear feedback on the results.
    """
)


# ====== AGENT TOOLS ======

@org_matrix_agent.tool
async def list_projects(ctx: RunContext[OrgMatrixDependencies]) -> List[ProjectInfo]:
    """
    List all available projects in the system.
    """
    projects = Project.objects.all()
    return [
        ProjectInfo(
            id=project.id,
            title=project.title,
            description=project.description,
            progress=project.progress,
            start_date=project.start_date,
            end_date=project.end_date
        )
        for project in projects
    ]


@org_matrix_agent.tool
async def get_project(ctx: RunContext[OrgMatrixDependencies], project_id: int) -> Optional[ProjectInfo]:
    """
    Get detailed information about a specific project by ID.
    
    Args:
        project_id: The ID of the project to retrieve
    
    Returns:
        Project information or None if not found
    """
    try:
        project = Project.objects.get(id=project_id)
        return ProjectInfo(
            id=project.id,
            title=project.title,
            description=project.description,
            progress=project.progress,
            start_date=project.start_date,
            end_date=project.end_date
        )
    except Project.DoesNotExist:
        return None


@org_matrix_agent.tool
async def search_projects(ctx: RunContext[OrgMatrixDependencies], query: str) -> List[ProjectInfo]:
    """
    Search projects by title or description.
    
    Args:
        query: Search query to match against project titles and descriptions
    
    Returns:
        List of matching projects
    """
    projects = Project.objects.filter(
        Q(title__icontains=query) | Q(description__icontains=query)
    )
    return [
        ProjectInfo(
            id=project.id,
            title=project.title,
            description=project.description,
            progress=project.progress,
            start_date=project.start_date,
            end_date=project.end_date
        )
        for project in projects
    ]


@org_matrix_agent.tool
async def list_project_tasks(ctx: RunContext[OrgMatrixDependencies], project_id: int) -> List[TaskInfo]:
    """
    List all tasks for a specific project.
    
    Args:
        project_id: The ID of the project to list tasks for
    
    Returns:
        List of tasks for the project
    """
    try:
        project = Project.objects.get(id=project_id)
        tasks = Task.objects.filter(project=project)
        return [
            TaskInfo(
                id=task.id,
                title=task.title,
                description=task.description,
                status=task.status,
                project_id=project.id,
                project_title=project.title,
                start_date=task.start_date,
                end_date=task.end_date,
                assignees=[assignment.person.name for assignment in task.assignments.all()]
            )
            for task in tasks
        ]
    except Project.DoesNotExist:
        return []


@org_matrix_agent.tool
async def list_people(ctx: RunContext[OrgMatrixDependencies]) -> List[PersonInfo]:
    """
    List all people in the system.
    
    Returns:
        List of people
    """
    people = Person.objects.all()
    return [
        PersonInfo(
            id=person.id,
            name=person.name,
            email=person.email,
            position=person.position,
            skills=person.skills
        )
        for person in people
    ]


@org_matrix_agent.tool
async def get_person(ctx: RunContext[OrgMatrixDependencies], person_id: int) -> Optional[PersonInfo]:
    """
    Get detailed information about a specific person by ID.
    
    Args:
        person_id: The ID of the person to retrieve
    
    Returns:
        Person information or None if not found
    """
    try:
        person = Person.objects.get(id=person_id)
        return PersonInfo(
            id=person.id,
            name=person.name,
            email=person.email,
            position=person.position,
            skills=person.skills
        )
    except Person.DoesNotExist:
        return None


@org_matrix_agent.tool
async def search_people(ctx: RunContext[OrgMatrixDependencies], query: str) -> List[PersonInfo]:
    """
    Search people by name, email, or position.
    
    Args:
        query: Search query to match against person names, emails, and positions
    
    Returns:
        List of matching people
    """
    people = Person.objects.filter(
        Q(name__icontains=query) | Q(email__icontains=query) | Q(position__icontains=query)
    )
    return [
        PersonInfo(
            id=person.id,
            name=person.name,
            email=person.email,
            position=person.position,
            skills=person.skills
        )
        for person in people
    ]


@org_matrix_agent.tool
async def create_task(
    ctx: RunContext[OrgMatrixDependencies], 
    project_id: int, 
    title: str, 
    description: str, 
    start_date: date, 
    end_date: date, 
    assignee_ids: Optional[List[int]] = None
) -> TaskCreationResult:
    """
    Create a new task for a project.
    
    Args:
        project_id: The ID of the project to create the task for
        title: Task title
        description: Task description
        start_date: Task start date
        end_date: Task end date
        assignee_ids: Optional list of person IDs to assign to this task
    
    Returns:
        Result of the task creation operation
    """
    try:
        project = Project.objects.get(id=project_id)
        
        # Create the task
        task = Task.objects.create(
            project=project,
            title=title,
            description=description,
            status='not_started',
            start_date=start_date,
            end_date=end_date
        )
        
        # Assign people to the task if provided
        if assignee_ids:
            for person_id in assignee_ids:
                try:
                    person = Person.objects.get(id=person_id)
                    TaskAssignment.objects.create(
                        person=person,
                        task=task,
                        hours_allocated=0  # Default allocation
                    )
                except Person.DoesNotExist:
                    # Skip invalid person IDs
                    pass
        
        return TaskCreationResult(
            success=True,
            task_id=task.id,
            message=f"Task '{title}' created successfully for project '{project.title}'."
        )
    
    except Project.DoesNotExist:
        return TaskCreationResult(
            success=False,
            task_id=None,
            message=f"Project with ID {project_id} does not exist."
        )
    except Exception as e:
        return TaskCreationResult(
            success=False,
            task_id=None,
            message=f"An error occurred while creating the task: {str(e)}"
        )


@org_matrix_agent.tool
async def update_task_status(
    ctx: RunContext[OrgMatrixDependencies], 
    task_id: int, 
    status: str
) -> Dict[str, Union[bool, str]]:
    """
    Update the status of a task.
    
    Args:
        task_id: The ID of the task to update
        status: New status (must be one of: 'not_started', 'in_progress', 'completed', 'blocked')
    
    Returns:
        Result of the operation
    """
    valid_statuses = ['not_started', 'in_progress', 'completed', 'blocked']
    
    if status not in valid_statuses:
        return {
            "success": False,
            "message": f"Invalid status. Must be one of: {', '.join(valid_statuses)}"
        }
    
    try:
        task = Task.objects.get(id=task_id)
        task.status = status
        task.save()
        
        return {
            "success": True,
            "message": f"Task '{task.title}' status updated to '{status}'."
        }
    
    except Task.DoesNotExist:
        return {
            "success": False,
            "message": f"Task with ID {task_id} does not exist."
        }
    except Exception as e:
        return {
            "success": False,
            "message": f"An error occurred while updating the task: {str(e)}"
        }


@org_matrix_agent.tool
async def assign_person_to_task(
    ctx: RunContext[OrgMatrixDependencies], 
    task_id: int, 
    person_id: int,
    hours_allocated: int = 0
) -> Dict[str, Union[bool, str]]:
    """
    Assign a person to a task.
    
    Args:
        task_id: The ID of the task
        person_id: The ID of the person to assign
        hours_allocated: Number of hours allocated for this assignment
    
    Returns:
        Result of the operation
    """
    try:
        task = Task.objects.get(id=task_id)
        person = Person.objects.get(id=person_id)
        
        # Check if the assignment already exists
        assignment, created = TaskAssignment.objects.get_or_create(
            task=task,
            person=person,
            defaults={"hours_allocated": hours_allocated}
        )
        
        if not created:
            assignment.hours_allocated = hours_allocated
            assignment.save()
            message = f"Updated assignment of {person.name} to task '{task.title}' with {hours_allocated} hours."
        else:
            message = f"Assigned {person.name} to task '{task.title}' with {hours_allocated} hours."
        
        return {
            "success": True,
            "message": message
        }
    
    except Task.DoesNotExist:
        return {
            "success": False,
            "message": f"Task with ID {task_id} does not exist."
        }
    except Person.DoesNotExist:
        return {
            "success": False,
            "message": f"Person with ID {person_id} does not exist."
        }
    except Exception as e:
        return {
            "success": False,
            "message": f"An error occurred while assigning the person to the task: {str(e)}"
        }


# ====== HELPER FUNCTIONS ======

async def run_agent_query(query, user_id=None):
    """
    Run a query through the agent.
    
    Args:
        query: The user query to process
        user_id: Optional user ID for context
    
    Returns:
        Agent response
    """
    deps = OrgMatrixDependencies(user_id=user_id)
    result = await org_matrix_agent.run(query, deps=deps)
    return result.output


# ====== VIEWS ======

@login_required
def chat_interface(request):
    """
    Render the chat interface for interacting with the OrgMatrix AI Agent.
    """
    context = {
        'title': 'OrgMatrix AI Assistant',
    }
    return render(request, 'app/chat_interface.html', context)


@login_required
@csrf_exempt
@require_POST
async def process_chat_message(request):
    """
    Process a chat message sent to the AI Agent and return the response.
    This is an async view that will run the agent query asynchronously.
    """
    try:
        data = json.loads(request.body)
        user_message = data.get('message', '').strip()
        
        if not user_message:
            return JsonResponse({
                'success': False,
                'message': 'Please provide a message.'
            }, status=400)
        
        # Get the user ID for context
        user_id = request.user.id if request.user.is_authenticated else None
        
        # Process the message through our agent
        response = await run_agent_query(user_message, user_id=user_id)
        
        return JsonResponse({
            'success': True,
            'message': response.message,
            'data': response.data
        })
    
    except json.JSONDecodeError:
        return JsonResponse({
            'success': False,
            'message': 'Invalid JSON payload.'
        }, status=400)
    
    except Exception as e:
        # Log the error
        import logging
        logging.error(f"Error processing chat message: {str(e)}")
        
        return JsonResponse({
            'success': False,
            'message': f"An error occurred while processing your message: {str(e)}"
        }, status=500)
