"""
Matching algorithm functions for OrgMatrix.
These functions compute match scores between people and projects/tasks.
"""

from django.shortcuts import redirect
from django.contrib import messages
from django.contrib.auth.decorators import login_required

from ..models import Person, Project, Match, Task, TaskMatch

def compute_match_score(person_skills, required_skills):
    """
    Compute match score between person skills and required skills based on skill overlap.
    Returns a float between 0 and 1.
    
    Args:
        person_skills: List of skills possessed by a person
        required_skills: List of skills required by a project or task
        
    Returns:
        Float between 0 and 1 representing the match score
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
    Compute match scores for all people against a specific project.
    Creates or updates Match objects.
    
    Args:
        project: Project object to compute matches for
        
    Returns:
        Boolean indicating success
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
    Compute match scores for all people against a specific task.
    Creates or updates TaskMatch objects.
    
    Args:
        task: Task object to compute matches for
        
    Returns:
        Boolean indicating success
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

@login_required
def compute_all_matches(request):
    """
    Admin view to recompute all matches between people and projects and tasks.
    
    Args:
        request: HttpRequest object
        
    Returns:
        HttpResponseRedirect to home page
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
