from dataclasses import dataclass
from typing import List, Optional, Dict, Any, Union
from datetime import date, datetime
import asyncio

from django.db.models import Q
from pydantic import BaseModel, Field
from pydantic_ai import Agent, RunContext
from asgiref.sync import sync_to_async

from app.models import Project, Task, Person, TaskAssignment, Milestone, Deliverable, Match, TaskDependency, TaskMatch, WorkLog, DocumentTag, Document, DocumentApproval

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


class MilestoneInfo(BaseModel):
    """Milestone information model for structured output"""
    id: int = Field(description="Milestone ID")
    project_id: int = Field(description="ID of the project this milestone belongs to")
    project_title: str = Field(description="Title of the project this milestone belongs to")
    title: str = Field(description="Milestone title")
    description: Optional[str] = Field(description="Milestone description")
    milestone_date: date = Field(description="Milestone date")
    completed: bool = Field(description="Whether the milestone is completed")


class DeliverableInfo(BaseModel):
    """Deliverable information model for structured output"""
    id: int = Field(description="Deliverable ID")
    project_id: int = Field(description="ID of the project this deliverable belongs to")
    project_title: str = Field(description="Title of the project this deliverable belongs to")
    title: str = Field(description="Deliverable title")
    description: Optional[str] = Field(description="Deliverable description")
    due_date: date = Field(description="Deliverable due date")
    delivered: bool = Field(description="Whether the deliverable is delivered")


class MatchInfo(BaseModel):
    """Match information model for structured output"""
    id: int = Field(description="Match ID")
    person_id: int = Field(description="Person ID")
    person_name: str = Field(description="Name of the person")
    project_id: int = Field(description="Project ID")
    project_title: str = Field(description="Title of the project")
    score: float = Field(description="Match score")


class TaskDependencyInfo(BaseModel):
    """Task dependency information model for structured output"""
    id: int = Field(description="Dependency ID")
    task_id: int = Field(description="ID of the task that has a dependency")
    task_title: str = Field(description="Title of the task that has a dependency")
    depends_on_task_id: int = Field(description="ID of the task it depends on")
    depends_on_task_title: str = Field(description="Title of the task it depends on")


class TaskMatchInfo(BaseModel):
    """Task match information model for structured output"""
    id: int = Field(description="Task Match ID")
    person_id: int = Field(description="Person ID")
    person_name: str = Field(description="Name of the person")
    task_id: int = Field(description="Task ID")
    task_title: str = Field(description="Title of the task")
    score: float = Field(description="Match score for the task")


class WorkLogInfo(BaseModel):
    """Work log information model for structured output"""
    id: int = Field(description="Work log ID")
    task_assignment_id: int = Field(description="ID of the task assignment")
    person_name: str = Field(description="Name of the person who logged work")
    task_title: str = Field(description="Title of the task")
    project_title: str = Field(description="Title of the project for the task")
    log_date: date = Field(description="Date of work log")
    hours_worked: float = Field(description="Hours worked")
    notes: Optional[str] = Field(description="Notes for the work log")


class DocumentTagInfo(BaseModel):
    """Document tag information model for structured output"""
    id: int = Field(description="Tag ID")
    name: str = Field(description="Tag name")
    description: Optional[str] = Field(description="Tag description")


class DocumentInfo(BaseModel):
    """Document information model for structured output"""
    id: int = Field(description="Document ID")
    title: str = Field(description="Document title")
    description: Optional[str] = Field(description="Document description")
    status: str = Field(description="Document status")
    document_type: str = Field(description="Type of document")
    project_id: Optional[int] = Field(description="ID of the related project")
    project_title: Optional[str] = Field(description="Title of the related project")
    task_id: Optional[int] = Field(description="ID of the related task")
    task_title: Optional[str] = Field(description="Title of the related task")
    milestone_id: Optional[int] = Field(description="ID of the related milestone")
    milestone_title: Optional[str] = Field(description="Title of the related milestone")
    uploader_id: int = Field(description="ID of the person who uploaded the document")
    uploader_name: str = Field(description="Name of the person who uploaded the document")
    tags: List[str] = Field(description="List of tag names associated with the document", default_factory=list)
    version: Optional[str] = Field(description="Document version")
    keywords: List[str] = Field(description="List of keywords", default_factory=list)
    authors: List[str] = Field(description="List of authors", default_factory=list)
    abstract: Optional[str] = Field(description="Document abstract")
    publication_date: Optional[str] = Field(description="Publication date")
    publication_venue: Optional[str] = Field(description="Publication venue")
    doi: Optional[str] = Field(description="Digital Object Identifier (DOI)")
    url: Optional[str] = Field(description="URL related to the document")
    summary: Optional[str] = Field(description="LLM-generated summary")
    key_points: List[str] = Field(description="LLM-generated key points", default_factory=list)
    takeaways: List[str] = Field(description="LLM-generated takeaways", default_factory=list)
    is_llm_processed: bool = Field(description="Flag indicating if LLM processing is done")
    created_at: datetime = Field(description="Creation timestamp")
    updated_at: datetime = Field(description="Last update timestamp")


class DocumentApprovalInfo(BaseModel):
    """Document approval information model for structured output"""
    id: int = Field(description="Approval ID")
    document_id: int = Field(description="ID of the document being approved")
    document_title: str = Field(description="Title of the document being approved")
    requested_by_id: int = Field(description="ID of the person who requested approval")
    requested_by_name: str = Field(description="Name of the person who requested approval")
    reviewed_by_id: Optional[int] = Field(description="ID of the person who reviewed")
    reviewed_by_name: Optional[str] = Field(description="Name of the person who reviewed")
    status: str = Field(description="Approval status")
    comments: Optional[str] = Field(description="Review comments")
    requested_at: datetime = Field(description="Timestamp of approval request")
    reviewed_at: Optional[datetime] = Field(description="Timestamp of review")


class StaffingCandidate(BaseModel):
    """A single ranked staffing candidate with score and matching skills"""
    person_id: int = Field(description="Person ID")
    person_name: str = Field(description="Name of the candidate")
    position: Optional[str] = Field(description="Candidate's position/title", default=None)
    score: float = Field(description="Match score (0.0 - 1.0); higher is a better fit")
    matching_skills: List[str] = Field(
        description="Skills the candidate has that the project/task requires",
        default_factory=list,
    )
    missing_skills: List[str] = Field(
        description="Required skills the candidate is missing",
        default_factory=list,
    )
    allocated_hours: int = Field(
        description="Hours already allocated to this person across all assignments",
        default=0,
    )
    capacity_hours_per_week: int = Field(
        description="The person's weekly capacity in hours",
        default=0,
    )
    is_over_allocated: bool = Field(
        description="Whether the person is already allocated beyond their weekly capacity",
        default=False,
    )


class StaffingRecommendation(BaseModel):
    """Ranked staffing candidates for a project or task, for proposing assignments"""
    target_type: str = Field(description="Either 'project' or 'task'")
    target_id: int = Field(description="ID of the project or task")
    target_title: str = Field(description="Title of the project or task")
    required_skills: List[str] = Field(
        description="Skills required by the project or task",
        default_factory=list,
    )
    candidates: List[StaffingCandidate] = Field(
        description="Ranked candidates, best fit first",
        default_factory=list,
    )
    message: str = Field(description="Human-readable note about the result")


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


@org_matrix_agent.tool
async def list_project_milestones(ctx: RunContext[OrgMatrixDependencies], project_id: int) -> List[MilestoneInfo]:
    """
    List all milestones for a specific project.
    Args:
        project_id: The ID of the project to list milestones for.
    Returns:
        List of milestones for the project.
    """
    @sync_to_async
    def get_project_milestones_sync(pid):
        try:
            project = Project.objects.get(id=pid)
            milestones = Milestone.objects.filter(project=project)
            return [
                MilestoneInfo(
                    id=m.id,
                    project_id=project.id,
                    project_title=project.title,
                    title=m.title,
                    description=m.description,
                    milestone_date=m.date,
                    completed=m.completed
                ) for m in milestones
            ]
        except Project.DoesNotExist:
            return []
    return await get_project_milestones_sync(project_id)

@org_matrix_agent.tool
async def get_milestone(ctx: RunContext[OrgMatrixDependencies], milestone_id: int) -> Optional[MilestoneInfo]:
    """
    Get detailed information about a specific milestone by ID.
    Args:
        milestone_id: The ID of the milestone to retrieve.
    Returns:
        Milestone information or None if not found.
    """
    @sync_to_async
    def get_milestone_by_id_sync(mid):
        try:
            milestone = Milestone.objects.select_related('project').get(id=mid)
            return MilestoneInfo(
                id=milestone.id,
                project_id=milestone.project.id,
                project_title=milestone.project.title,
                title=milestone.title,
                description=milestone.description,
                milestone_date=milestone.date,
                completed=milestone.completed
            )
        except Milestone.DoesNotExist:
            return None
    return await get_milestone_by_id_sync(milestone_id)


@org_matrix_agent.tool
async def list_project_deliverables(ctx: RunContext[OrgMatrixDependencies], project_id: int) -> List[DeliverableInfo]:
    """
    List all deliverables for a specific project.
    Args:
        project_id: The ID of the project to list deliverables for.
    Returns:
        List of deliverables for the project.
    """
    @sync_to_async
    def get_project_deliverables_sync(pid):
        try:
            project = Project.objects.get(id=pid)
            deliverables = Deliverable.objects.filter(project=project)
            return [
                DeliverableInfo(
                    id=d.id,
                    project_id=project.id,
                    project_title=project.title,
                    title=d.title,
                    description=d.description,
                    due_date=d.due_date,
                    delivered=d.delivered
                ) for d in deliverables
            ]
        except Project.DoesNotExist:
            return []
    return await get_project_deliverables_sync(project_id)

@org_matrix_agent.tool
async def get_deliverable(ctx: RunContext[OrgMatrixDependencies], deliverable_id: int) -> Optional[DeliverableInfo]:
    """
    Get detailed information about a specific deliverable by ID.
    Args:
        deliverable_id: The ID of the deliverable to retrieve.
    Returns:
        Deliverable information or None if not found.
    """
    @sync_to_async
    def get_deliverable_by_id_sync(did):
        try:
            deliverable = Deliverable.objects.select_related('project').get(id=did)
            return DeliverableInfo(
                id=deliverable.id,
                project_id=deliverable.project.id,
                project_title=deliverable.project.title,
                title=deliverable.title,
                description=deliverable.description,
                due_date=deliverable.due_date,
                delivered=deliverable.delivered
            )
        except Deliverable.DoesNotExist:
            return None
    return await get_deliverable_by_id_sync(deliverable_id)


@org_matrix_agent.tool
async def list_matches(ctx: RunContext[OrgMatrixDependencies], person_id: Optional[int] = None, project_id: Optional[int] = None) -> List[MatchInfo]:
    """
    List matches between people and projects.
    Can be filtered by person_id or project_id.
    Args:
        person_id: Optional ID of the person to filter matches for.
        project_id: Optional ID of the project to filter matches for.
    Returns:
        List of match information.
    """
    @sync_to_async
    def get_matches_sync(p_id, pr_id):
        filters = Q()
        if p_id:
            filters &= Q(person_id=p_id)
        if pr_id:
            filters &= Q(project_id=pr_id)
        
        matches = Match.objects.filter(filters).select_related('person', 'project')
        return [
            MatchInfo(
                id=m.id,
                person_id=m.person.id,
                person_name=m.person.name,
                project_id=m.project.id,
                project_title=m.project.title,
                score=m.score
            ) for m in matches
        ]
    return await get_matches_sync(person_id, project_id)

@org_matrix_agent.tool
async def get_match(ctx: RunContext[OrgMatrixDependencies], match_id: int) -> Optional[MatchInfo]:
    """
    Get detailed information about a specific match by ID.
    Args:
        match_id: The ID of the match to retrieve.
    Returns:
        Match information or None if not found.
    """
    @sync_to_async
    def get_match_by_id_sync(mid):
        try:
            match_obj = Match.objects.select_related('person', 'project').get(id=mid)
            return MatchInfo(
                id=match_obj.id,
                person_id=match_obj.person.id,
                person_name=match_obj.person.name,
                project_id=match_obj.project.id,
                project_title=match_obj.project.title,
                score=match_obj.score
            )
        except Match.DoesNotExist:
            return None
    return await get_match_by_id_sync(match_id)


@org_matrix_agent.tool
async def list_task_dependencies(ctx: RunContext[OrgMatrixDependencies], task_id: int) -> List[TaskDependencyInfo]:
    """
    List all dependencies for a specific task (i.e., tasks that this task depends on).
    Args:
        task_id: The ID of the task to list dependencies for.
    Returns:
        List of task dependency information.
    """
    @sync_to_async
    def get_task_dependencies_sync(tid):
        try:
            task = Task.objects.get(id=tid)
            dependencies = TaskDependency.objects.filter(task=task).select_related('depends_on', 'depends_on__project')
            return [
                TaskDependencyInfo(
                    id=dep.id,
                    task_id=task.id,
                    task_title=task.title,
                    depends_on_task_id=dep.depends_on.id,
                    depends_on_task_title=dep.depends_on.title
                ) for dep in dependencies
            ]
        except Task.DoesNotExist:
            return [] 
    return await get_task_dependencies_sync(task_id)

@org_matrix_agent.tool
async def get_task_dependency(ctx: RunContext[OrgMatrixDependencies], dependency_id: int) -> Optional[TaskDependencyInfo]:
    """
    Get detailed information about a specific task dependency by ID.
    Args:
        dependency_id: The ID of the task dependency to retrieve.
    Returns:
        Task dependency information or None if not found.
    """
    @sync_to_async
    def get_dependency_by_id_sync(dep_id):
        try:
            dependency = TaskDependency.objects.select_related('task', 'task__project', 'depends_on', 'depends_on__project').get(id=dep_id)
            return TaskDependencyInfo(
                id=dependency.id,
                task_id=dependency.task.id,
                task_title=dependency.task.title,
                depends_on_task_id=dependency.depends_on.id,
                depends_on_task_title=dependency.depends_on.title
            )
        except TaskDependency.DoesNotExist:
            return None
    return await get_dependency_by_id_sync(dependency_id)


@org_matrix_agent.tool
async def list_task_matches(ctx: RunContext[OrgMatrixDependencies], person_id: Optional[int] = None, task_id: Optional[int] = None) -> List[TaskMatchInfo]:
    """
    List matches between people and tasks.
    Can be filtered by person_id or task_id.
    Args:
        person_id: Optional ID of the person to filter task matches for.
        task_id: Optional ID of the task to filter task matches for.
    Returns:
        List of task match information.
    """
    @sync_to_async
    def get_task_matches_sync(p_id, t_id):
        filters = Q()
        if p_id:
            filters &= Q(person_id=p_id)
        if t_id:
            filters &= Q(task_id=t_id)
        
        task_matches = TaskMatch.objects.filter(filters).select_related('person', 'task', 'task__project')
        return [
            TaskMatchInfo(
                id=tm.id,
                person_id=tm.person.id,
                person_name=tm.person.name,
                task_id=tm.task.id,
                task_title=tm.task.title,
                score=tm.score
            ) for tm in task_matches
        ]
    return await get_task_matches_sync(person_id, task_id)

@org_matrix_agent.tool
async def get_task_match(ctx: RunContext[OrgMatrixDependencies], task_match_id: int) -> Optional[TaskMatchInfo]:
    """
    Get detailed information about a specific task match by ID.
    Args:
        task_match_id: The ID of the task match to retrieve.
    Returns:
        Task match information or None if not found.
    """
    @sync_to_async
    def get_task_match_by_id_sync(tmid):
        try:
            task_match_obj = TaskMatch.objects.select_related('person', 'task', 'task__project').get(id=tmid)
            return TaskMatchInfo(
                id=task_match_obj.id,
                person_id=task_match_obj.person.id,
                person_name=task_match_obj.person.name,
                task_id=task_match_obj.task.id,
                task_title=task_match_obj.task.title,
                score=task_match_obj.score
            )
        except TaskMatch.DoesNotExist:
            return None
    return await get_task_match_by_id_sync(task_match_id)


@org_matrix_agent.tool
async def list_work_logs(ctx: RunContext[OrgMatrixDependencies], task_id: Optional[int] = None, person_id: Optional[int] = None, task_assignment_id: Optional[int] = None) -> List[WorkLogInfo]:
    """
    List work logs. Can be filtered by task_id, person_id, or task_assignment_id.
    Args:
        task_id: Optional ID of the task to filter work logs for.
        person_id: Optional ID of the person to filter work logs for.
        task_assignment_id: Optional ID of the task assignment to filter work logs for.
    Returns:
        List of work log information.
    """
    @sync_to_async
    def get_work_logs_sync(tid, pid, taid):
        filters = Q()
        if taid:
            filters &= Q(task_assignment_id=taid)
        if tid:
            filters &= Q(task_assignment__task_id=tid)
        if pid:
            filters &= Q(task_assignment__person_id=pid)
            
        work_logs = WorkLog.objects.filter(filters).select_related(
            'task_assignment__person', 
            'task_assignment__task',
            'task_assignment__task__project'
        )
        return [
            WorkLogInfo(
                id=wl.id,
                task_assignment_id=wl.task_assignment.id,
                person_name=wl.task_assignment.person.name,
                task_title=wl.task_assignment.task.title,
                project_title=wl.task_assignment.task.project.title,
                log_date=wl.date,
                hours_worked=float(wl.hours_worked), 
                notes=wl.notes
            ) for wl in work_logs
        ]
    return await get_work_logs_sync(task_id, person_id, task_assignment_id)

@org_matrix_agent.tool
async def get_work_log(ctx: RunContext[OrgMatrixDependencies], work_log_id: int) -> Optional[WorkLogInfo]:
    """
    Get detailed information about a specific work log by ID.
    Args:
        work_log_id: The ID of the work log to retrieve.
    Returns:
        Work log information or None if not found.
    """
    @sync_to_async
    def get_work_log_by_id_sync(wlid):
        try:
            work_log = WorkLog.objects.select_related(
                'task_assignment__person', 
                'task_assignment__task',
                'task_assignment__task__project'
            ).get(id=wlid)
            return WorkLogInfo(
                id=work_log.id,
                task_assignment_id=work_log.task_assignment.id,
                person_name=work_log.task_assignment.person.name,
                task_title=work_log.task_assignment.task.title,
                project_title=work_log.task_assignment.task.project.title,
                log_date=work_log.date,
                hours_worked=float(work_log.hours_worked),
                notes=work_log.notes
            )
        except WorkLog.DoesNotExist:
            return None
    return await get_work_log_by_id_sync(work_log_id)


@org_matrix_agent.tool
async def list_document_tags(ctx: RunContext[OrgMatrixDependencies]) -> List[DocumentTagInfo]:
    """
    List all document tags.
    Returns:
        List of document tag information.
    """
    @sync_to_async
    def get_document_tags_sync():
        tags = DocumentTag.objects.all()
        return [
            DocumentTagInfo(
                id=tag.id,
                name=tag.name,
                description=tag.description
            ) for tag in tags
        ]
    return await get_document_tags_sync()

@org_matrix_agent.tool
async def get_document_tag(ctx: RunContext[OrgMatrixDependencies], tag_id: int) -> Optional[DocumentTagInfo]:
    """
    Get detailed information about a specific document tag by ID.
    Args:
        tag_id: The ID of the document tag to retrieve.
    Returns:
        Document tag information or None if not found.
    """
    @sync_to_async
    def get_tag_by_id_sync(tid):
        try:
            tag = DocumentTag.objects.get(id=tid)
            return DocumentTagInfo(
                id=tag.id,
                name=tag.name,
                description=tag.description
            )
        except DocumentTag.DoesNotExist:
            return None
    return await get_tag_by_id_sync(tag_id)


@org_matrix_agent.tool
async def list_documents(ctx: RunContext[OrgMatrixDependencies], 
                         project_id: Optional[int] = None, 
                         task_id: Optional[int] = None,
                         tag_name: Optional[str] = None) -> List[DocumentInfo]:
    """
    List documents, optionally filtered by project, task, or tag name.
    Args:
        project_id: Optional ID of the project to filter documents for.
        task_id: Optional ID of the task to filter documents for.
        tag_name: Optional name of a tag to filter documents for.
    Returns:
        List of document information.
    """
    @sync_to_async
    def get_documents_sync(proj_id, tsk_id, tg_name):
        filters = Q()
        if proj_id:
            filters &= Q(project_id=proj_id)
        if tsk_id:
            filters &= Q(task_id=tsk_id)
        if tg_name:
            filters &= Q(tags__name__iexact=tg_name)

        documents = Document.objects.filter(filters).select_related(
            'project', 'task', 'task__project', 'milestone', 'milestone__project', 'uploader'
        ).prefetch_related('tags').distinct()
        
        results = []
        for doc in documents:
            results.append(DocumentInfo(
                id=doc.id,
                title=doc.title,
                description=doc.description,
                status=doc.status,
                document_type=doc.document_type,
                project_id=doc.project.id if doc.project else None,
                project_title=doc.project.title if doc.project else None,
                task_id=doc.task.id if doc.task else None,
                task_title=doc.task.title if doc.task else None,
                milestone_id=doc.milestone.id if doc.milestone else None,
                milestone_title=doc.milestone.title if doc.milestone else None,
                uploader_id=doc.uploader.id,
                uploader_name=doc.uploader.name,
                tags=[tag.name for tag in doc.tags.all()],
                version=doc.version,
                keywords=doc.keywords, 
                authors=doc.authors,   
                abstract=doc.abstract,
                publication_date=doc.publication_date,
                publication_venue=doc.publication_venue,
                doi=doc.doi,
                url=doc.url,
                summary=doc.summary,
                key_points=doc.key_points, 
                takeaways=doc.takeaways, 
                is_llm_processed=doc.is_llm_processed,
                created_at=doc.created_at,
                updated_at=doc.updated_at
            ))
        return results
    return await get_documents_sync(project_id, task_id, tag_name)

@org_matrix_agent.tool
async def get_document(ctx: RunContext[OrgMatrixDependencies], document_id: int) -> Optional[DocumentInfo]:
    """
    Get detailed information about a specific document by ID.
    Args:
        document_id: The ID of the document to retrieve.
    Returns:
        Document information or None if not found.
    """
    @sync_to_async
    def get_document_by_id_sync(doc_id):
        try:
            doc = Document.objects.select_related(
                'project', 'task', 'task__project', 'milestone', 'milestone__project', 'uploader'
            ).prefetch_related('tags').get(id=doc_id)
            
            return DocumentInfo(
                id=doc.id,
                title=doc.title,
                description=doc.description,
                status=doc.status,
                document_type=doc.document_type,
                project_id=doc.project.id if doc.project else None,
                project_title=doc.project.title if doc.project else None,
                task_id=doc.task.id if doc.task else None,
                task_title=doc.task.title if doc.task else None,
                milestone_id=doc.milestone.id if doc.milestone else None,
                milestone_title=doc.milestone.title if doc.milestone else None,
                uploader_id=doc.uploader.id,
                uploader_name=doc.uploader.name,
                tags=[tag.name for tag in doc.tags.all()],
                version=doc.version,
                keywords=doc.keywords,
                authors=doc.authors,
                abstract=doc.abstract,
                publication_date=doc.publication_date,
                publication_venue=doc.publication_venue,
                doi=doc.doi,
                url=doc.url,
                summary=doc.summary,
                key_points=doc.key_points,
                takeaways=doc.takeaways,
                is_llm_processed=doc.is_llm_processed,
                created_at=doc.created_at,
                updated_at=doc.updated_at
            )
        except Document.DoesNotExist:
            return None
    return await get_document_by_id_sync(document_id)


@org_matrix_agent.tool
async def list_document_approvals(ctx: RunContext[OrgMatrixDependencies], document_id: Optional[int] = None, requested_by_id: Optional[int] = None) -> List[DocumentApprovalInfo]:
    """
    List document approvals. Can be filtered by document_id or requested_by_id.
    Args:
        document_id: Optional ID of the document to list approvals for.
        requested_by_id: Optional ID of the person who requested approvals.
    Returns:
        List of document approval information.
    """
    @sync_to_async
    def get_document_approvals_sync(doc_id, req_by_id):
        filters = Q()
        if doc_id:
            filters &= Q(document_id=doc_id)
        if req_by_id:
            filters &= Q(requested_by_id=req_by_id)
            
        approvals = DocumentApproval.objects.filter(filters).select_related(
            'document', 'requested_by', 'reviewed_by'
        )
        return [
            DocumentApprovalInfo(
                id=appr.id,
                document_id=appr.document.id,
                document_title=appr.document.title,
                requested_by_id=appr.requested_by.id,
                requested_by_name=appr.requested_by.name,
                reviewed_by_id=appr.reviewed_by.id if appr.reviewed_by else None,
                reviewed_by_name=appr.reviewed_by.name if appr.reviewed_by else None,
                status=appr.status,
                comments=appr.comments,
                requested_at=appr.requested_at,
                reviewed_at=appr.reviewed_at
            ) for appr in approvals
        ]
    return await get_document_approvals_sync(document_id, requested_by_id)

@org_matrix_agent.tool
async def get_document_approval(ctx: RunContext[OrgMatrixDependencies], approval_id: int) -> Optional[DocumentApprovalInfo]:
    """
    Get detailed information about a specific document approval by ID.
    Args:
        approval_id: The ID of the document approval to retrieve.
    Returns:
        Document approval information or None if not found.
    """
    @sync_to_async
    def get_approval_by_id_sync(appr_id):
        try:
            approval = DocumentApproval.objects.select_related(
                'document', 'requested_by', 'reviewed_by'
            ).get(id=appr_id)
            return DocumentApprovalInfo(
                id=approval.id,
                document_id=approval.document.id,
                document_title=approval.document.title,
                requested_by_id=approval.requested_by.id,
                requested_by_name=approval.requested_by.name,
                reviewed_by_id=approval.reviewed_by.id if approval.reviewed_by else None,
                reviewed_by_name=approval.reviewed_by.name if approval.reviewed_by else None,
                status=approval.status,
                comments=approval.comments,
                requested_at=approval.requested_at,
                reviewed_at=approval.reviewed_at
            )
        except DocumentApproval.DoesNotExist:
            return None
    return await get_approval_by_id_sync(approval_id)


def _matching_skills(person_skills, required_skills):
    """
    Return (matching, missing) skill lists by comparing a person's skills
    against a set of required skills, case-insensitively.
    """
    person_set = {str(s).strip().lower(): str(s).strip() for s in (person_skills or []) if str(s).strip()}
    matching = []
    missing = []
    for req in (required_skills or []):
        req_clean = str(req).strip()
        if not req_clean:
            continue
        if req_clean.lower() in person_set:
            matching.append(req_clean)
        else:
            missing.append(req_clean)
    return matching, missing


@org_matrix_agent.tool
async def recommend_staffing_for_project(
    ctx: RunContext[OrgMatrixDependencies],
    project_id: int,
    limit: int = 5,
) -> StaffingRecommendation:
    """
    Recommend the best people to staff on a project, ranked by their precomputed
    Match score. For each candidate this returns the match score, which of the
    project's required skills they have (matching_skills), which they lack
    (missing_skills), and their current allocation, so you can propose
    assignments and explain your reasoning.

    Args:
        project_id: The ID of the project to staff.
        limit: Maximum number of candidates to return (default 5).

    Returns:
        A StaffingRecommendation with ranked candidates.
    """
    @sync_to_async
    def get_recommendation_sync(pid, lim):
        try:
            project = Project.objects.get(id=pid)
        except Project.DoesNotExist:
            return StaffingRecommendation(
                target_type="project",
                target_id=pid,
                target_title="",
                required_skills=[],
                candidates=[],
                message=f"Project with ID {pid} does not exist.",
            )

        required_skills = project.required_skills
        capped = max(1, min(int(lim or 5), 25))
        matches = (
            Match.objects.filter(project=project)
            .select_related("person")
            .order_by("-score")[:capped]
        )

        candidates = []
        for m in matches:
            person = m.person
            matching, missing = _matching_skills(person.skills, required_skills)
            candidates.append(StaffingCandidate(
                person_id=person.id,
                person_name=person.name,
                position=person.position,
                score=m.score,
                matching_skills=matching,
                missing_skills=missing,
                allocated_hours=person.allocated_hours,
                capacity_hours_per_week=person.capacity_hours_per_week,
                is_over_allocated=person.is_over_allocated,
            ))

        if candidates:
            message = f"Found {len(candidates)} ranked candidate(s) for project '{project.title}'."
        else:
            message = (
                f"No Match rows exist for project '{project.title}'. "
                "Run the matching process to generate candidate scores."
            )

        return StaffingRecommendation(
            target_type="project",
            target_id=project.id,
            target_title=project.title,
            required_skills=required_skills,
            candidates=candidates,
            message=message,
        )

    return await get_recommendation_sync(project_id, limit)


@org_matrix_agent.tool
async def recommend_staffing_for_task(
    ctx: RunContext[OrgMatrixDependencies],
    task_id: int,
    limit: int = 5,
) -> StaffingRecommendation:
    """
    Recommend the best people to staff on a task, ranked by their precomputed
    TaskMatch score. For each candidate this returns the match score, which of
    the task's required skills they have (matching_skills), which they lack
    (missing_skills), and their current allocation, so you can propose
    assignments and explain your reasoning.

    Args:
        task_id: The ID of the task to staff.
        limit: Maximum number of candidates to return (default 5).

    Returns:
        A StaffingRecommendation with ranked candidates.
    """
    @sync_to_async
    def get_recommendation_sync(tid, lim):
        try:
            task = Task.objects.select_related("project").get(id=tid)
        except Task.DoesNotExist:
            return StaffingRecommendation(
                target_type="task",
                target_id=tid,
                target_title="",
                required_skills=[],
                candidates=[],
                message=f"Task with ID {tid} does not exist.",
            )

        # A task may define its own required skills; fall back to the project's.
        required_skills = task.required_skills or (task.project.required_skills if task.project else [])
        capped = max(1, min(int(lim or 5), 25))
        matches = (
            TaskMatch.objects.filter(task=task)
            .select_related("person")
            .order_by("-score")[:capped]
        )

        candidates = []
        for m in matches:
            person = m.person
            matching, missing = _matching_skills(person.skills, required_skills)
            candidates.append(StaffingCandidate(
                person_id=person.id,
                person_name=person.name,
                position=person.position,
                score=m.score,
                matching_skills=matching,
                missing_skills=missing,
                allocated_hours=person.allocated_hours,
                capacity_hours_per_week=person.capacity_hours_per_week,
                is_over_allocated=person.is_over_allocated,
            ))

        if candidates:
            message = f"Found {len(candidates)} ranked candidate(s) for task '{task.title}'."
        else:
            message = (
                f"No TaskMatch rows exist for task '{task.title}'. "
                "Run the matching process to generate candidate scores."
            )

        return StaffingRecommendation(
            target_type="task",
            target_id=task.id,
            target_title=task.title,
            required_skills=required_skills,
            candidates=candidates,
            message=message,
        )

    return await get_recommendation_sync(task_id, limit)


# Helper function to run the agent
async def run_agent_query(query, chat_history=None, user_id=None, page_context: str = None):
    """
    Run a query through the agent.

    Args:
        query: The user query to process
        chat_history: Optional list of previous messages
                     (e.g., [{"role": "user", "content": "..."}, {"role": "assistant", "content": "..."}])
        user_id: Optional user ID for context
        page_context: Optional short plain-text summary of the record the user is
                     currently viewing in the UI. When provided, it is added as a
                     preamble so the model knows what "this" refers to. When None,
                     behavior is unchanged.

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

    # Prepend the current-page context so the model can resolve references like
    # "this", "here", or "who's assigned" to the record on screen.
    if page_context:
        full_prompt = (
            "The user is currently viewing the following record in the app. "
            "Use it to resolve references like \"this\", \"here\", or \"it\". "
            "You may call tools to fetch more detail using the IDs below.\n"
            f"<current_page>\n{page_context}\n</current_page>\n\n"
            f"{full_prompt}"
        )

    result = await org_matrix_agent.run(full_prompt, deps=deps)
    return result.output
