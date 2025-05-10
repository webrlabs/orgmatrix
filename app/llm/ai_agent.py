from dataclasses import dataclass
from typing import List, Optional, Dict, Any, Union
from datetime import date
import asyncio

from django.db.models import Q
from pydantic import BaseModel, Field
from pydantic_ai import Agent, RunContext
from asgiref.sync import sync_to_async

from app.models import Project, Task, Person, TaskAssignment, Milestone, Deliverable

from ..llm.provider import get_llm_provider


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


# Create the agent
provider = ':'.join(get_llm_provider())
org_matrix_agent = Agent(
    provider,
    deps_type=OrgMatrixDependencies,
    output_type=AgentResponse,
    system_prompt="""
    You are OrgMatrix Assistant, a helpful AI for managing projects, tasks, and team members.
    You can provide information about projects, tasks, and people, as well as help users manage these entities.
    
    Always respond in a professional and helpful manner. If you're unsure about something, admit it rather than making up information.
    
    When performing operations like creating or updating entities, be sure to validate the input data and provide clear feedback on the results.
    """
)


@org_matrix_agent.tool
async def list_projects(ctx: RunContext[OrgMatrixDependencies]) -> List[ProjectInfo]:
    """
    List all available projects in the system.
    """
    @sync_to_async
    def get_projects():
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
    
    return await get_projects()


@org_matrix_agent.tool
async def get_project(ctx: RunContext[OrgMatrixDependencies], project_id: int) -> Optional[ProjectInfo]:
    """
    Get detailed information about a specific project by ID.
    
    Args:
        project_id: The ID of the project to retrieve
    
    Returns:
        Project information or None if not found
    """
    @sync_to_async
    def get_project_by_id(pid):
        try:
            project = Project.objects.get(id=pid)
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
    
    return await get_project_by_id(project_id)


@org_matrix_agent.tool
async def search_projects(ctx: RunContext[OrgMatrixDependencies], query: str) -> List[ProjectInfo]:
    """
    Search projects by title or description.
    
    Args:
        query: Search query to match against project titles and descriptions
    
    Returns:
        List of matching projects
    """
    @sync_to_async
    def search_projects_by_query(q):
        projects = Project.objects.filter(
            Q(title__icontains=q) | Q(description__icontains=q)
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
    
    return await search_projects_by_query(query)


@org_matrix_agent.tool
async def list_project_tasks(ctx: RunContext[OrgMatrixDependencies], project_id: int) -> List[TaskInfo]:
    """
    List all tasks for a specific project.
    
    Args:
        project_id: The ID of the project to list tasks for
    
    Returns:
        List of tasks for the project
    """
    @sync_to_async
    def get_project_tasks(pid):
        try:
            project = Project.objects.get(id=pid)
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
    
    return await get_project_tasks(project_id)


@org_matrix_agent.tool
async def list_people(ctx: RunContext[OrgMatrixDependencies]) -> List[PersonInfo]:
    """
    List all people in the system.
    
    Returns:
        List of people
    """
    @sync_to_async
    def get_people():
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
    
    return await get_people()


@org_matrix_agent.tool
async def get_person(ctx: RunContext[OrgMatrixDependencies], person_id: int) -> Optional[PersonInfo]:
    """
    Get detailed information about a specific person by ID.
    
    Args:
        person_id: The ID of the person to retrieve
    
    Returns:
        Person information or None if not found
    """
    @sync_to_async
    def get_person_by_id(pid):
        try:
            person = Person.objects.get(id=pid)
            return PersonInfo(
                id=person.id,
                name=person.name,
                email=person.email,
                position=person.position,
                skills=person.skills
            )
        except Person.DoesNotExist:
            return None
    
    return await get_person_by_id(person_id)


@org_matrix_agent.tool
async def search_people(ctx: RunContext[OrgMatrixDependencies], query: str) -> List[PersonInfo]:
    """
    Search people by name, email, or position.
    
    Args:
        query: Search query to match against person names, emails, and positions
    
    Returns:
        List of matching people
    """
    @sync_to_async
    def search_people_by_query(q):
        people = Person.objects.filter(
            Q(name__icontains=q) | Q(email__icontains=q) | Q(position__icontains=q)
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
    
    return await search_people_by_query(query)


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
    @sync_to_async
    def create_task_sync(pid, ttl, desc, s_date, e_date, a_ids):
        try:
            project = Project.objects.get(id=pid)
            
            # Create the task
            task = Task.objects.create(
                project=project,
                title=ttl,
                description=desc,
                status='not_started',
                start_date=s_date,
                end_date=e_date
            )
            
            # Assign people to the task if provided
            if a_ids:
                for person_id in a_ids:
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
                message=f"Task '{ttl}' created successfully for project '{project.title}'."
            )
        
        except Project.DoesNotExist:
            return TaskCreationResult(
                success=False,
                task_id=None,
                message=f"Project with ID {pid} does not exist."
            )
        except Exception as e:
            return TaskCreationResult(
                success=False,
                task_id=None,
                message=f"An error occurred while creating the task: {str(e)}"
            )
    
    return await create_task_sync(project_id, title, description, start_date, end_date, assignee_ids)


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
    
    @sync_to_async
    def update_status_sync(tid, sts):
        try:
            task = Task.objects.get(id=tid)
            task.status = sts
            task.save()
            
            return {
                "success": True,
                "message": f"Task '{task.title}' status updated to '{sts}'."
            }
        
        except Task.DoesNotExist:
            return {
                "success": False,
                "message": f"Task with ID {tid} does not exist."
            }
        except Exception as e:
            return {
                "success": False,
                "message": f"An error occurred while updating the task: {str(e)}"
            }
    
    return await update_status_sync(task_id, status)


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
    @sync_to_async
    def assign_person_sync(tid, pid, hours):
        try:
            task = Task.objects.get(id=tid)
            person = Person.objects.get(id=pid)
            
            # Check if the assignment already exists
            assignment, created = TaskAssignment.objects.get_or_create(
                task=task,
                person=person,
                defaults={"hours_allocated": hours}
            )
            
            if not created:
                assignment.hours_allocated = hours
                assignment.save()
                message = f"Updated assignment of {person.name} to task '{task.title}' with {hours} hours."
            else:
                message = f"Assigned {person.name} to task '{task.title}' with {hours} hours."
            
            return {
                "success": True,
                "message": message
            }
        
        except Task.DoesNotExist:
            return {
                "success": False,
                "message": f"Task with ID {tid} does not exist."
            }
        except Person.DoesNotExist:
            return {
                "success": False,
                "message": f"Person with ID {pid} does not exist."
            }
        except Exception as e:
            return {
                "success": False,
                "message": f"An error occurred while assigning the person to the task: {str(e)}"
            }
    
    return await assign_person_sync(task_id, person_id, hours_allocated)


# Helper function to run the agent
async def run_agent_query(query, chat_history=None, user_id=None):
    """
    Run a query through the agent.
    
    Args:
        query: The user query to process
        chat_history: Optional list of previous messages 
                     (e.g., [{"role": "user", "content": "..."}, {"role": "assistant", "content": "..."}])
        user_id: Optional user ID for context
    
    Returns:
        Agent response
    """
    deps = OrgMatrixDependencies(user_id=user_id)
    
    # Format chat history if provided
    full_prompt = query
    if chat_history and isinstance(chat_history, list) and len(chat_history) > 0:
        history_text = ""
        for message in chat_history:
            role = message.get("role", "user")
            content = message.get("content", "")
            history_text += f"{role.capitalize()}: {content}\n\n"
        
        # Append the current query with clear separator
        full_prompt = f"{history_text}User: {query}"
    
    result = await org_matrix_agent.run(full_prompt, deps=deps)
    return result.output
