"""
Matching algorithm functions for OrgMatrix.
These functions compute match scores between people and projects/tasks.
"""

from urllib.parse import urlparse

from django.shortcuts import redirect, get_object_or_404
from django.urls import reverse
from django.contrib import messages
from django.contrib.auth.decorators import login_required

from ..models import Person, Project, Match, Task, TaskMatch


def _safe_redirect_target(request, fallback):
    """
    Resolve where to send the user after a match recompute.

    Honors an explicit ?next= param, then the HTTP_REFERER header, falling back
    to the provided fallback URL (an object's detail page). Only same-host
    relative paths are accepted to avoid open-redirects.
    """
    candidates = [
        request.GET.get('next'),
        request.META.get('HTTP_REFERER'),
    ]
    host = request.get_host()
    for candidate in candidates:
        if not candidate:
            continue
        parsed = urlparse(candidate)
        # Accept relative URLs, or absolute URLs pointing at this same host.
        if not parsed.netloc or parsed.netloc == host:
            # Rebuild a relative path (drop scheme/host) so we never redirect off-site.
            target = parsed.path or ''
            if parsed.query:
                target = f'{target}?{parsed.query}'
            if target:
                return target
    return fallback

# Map of common skill abbreviations/aliases to their canonical form.
# Keys and values are stored lowercase; normalization lowercases/strips first.
SKILL_SYNONYMS = {
    'js': 'javascript',
    'ts': 'typescript',
    'py': 'python',
    'ml': 'machine learning',
    'ai': 'artificial intelligence',
    'dl': 'deep learning',
    'nlp': 'natural language processing',
    'k8s': 'kubernetes',
    'tf': 'terraform',
    'gcp': 'google cloud platform',
    'pm': 'project management',
    'db': 'database',
    'sql': 'sql',
    'postgres': 'postgresql',
    'react.js': 'react',
    'reactjs': 'react',
    'node': 'node.js',
    'nodejs': 'node.js',
    'c sharp': 'c#',
    'csharp': 'c#',
    'golang': 'go',
}


def normalize_skill(skill):
    """
    Normalize a single skill string for comparison.

    Lowercases, strips surrounding whitespace, collapses internal whitespace,
    and maps known abbreviations/aliases to a canonical form via SKILL_SYNONYMS.

    Args:
        skill: A raw skill string

    Returns:
        The normalized skill string
    """
    if not skill:
        return ''
    cleaned = ' '.join(str(skill).strip().lower().split())
    return SKILL_SYNONYMS.get(cleaned, cleaned)


def normalize_skills(skills):
    """Normalize a list of skills, dropping any that become empty."""
    return {normalize_skill(s) for s in skills if normalize_skill(s)}


def compute_match_score(person_skills, required_skills):
    """
    Compute match score between person skills and required skills based on skill overlap.
    Returns a float between 0 and 1.

    Skills are normalized (lowercased/stripped + synonym mapping) before comparison
    so that, e.g., "JS" matches "javascript" and "Py" matches "python".

    Args:
        person_skills: List of skills possessed by a person
        required_skills: List of skills required by a project or task

    Returns:
        Float between 0 and 1 representing the match score
    """
    if not required_skills:
        return 0.0

    # Normalize skills for case-insensitive, synonym-aware matching
    person_skills_norm = normalize_skills(person_skills)
    required_skills_norm = normalize_skills(required_skills)

    if not required_skills_norm:
        return 0.0

    # Find overlapping skills
    matching_skills = person_skills_norm.intersection(required_skills_norm)

    # Calculate score as ratio of matched skills to required skills
    score = len(matching_skills) / len(required_skills_norm)

    # Keep score safely within [0, 1]
    return max(0.0, min(1.0, score))


def compute_availability(person):
    """
    Report a person's capacity vs. allocated hours.

    This is a non-breaking helper for views/reporting; it does NOT affect the
    stored Match.score. Returns a dict describing availability.

    Args:
        person: Person object

    All hour figures are WEEKLY so they are comparable to capacity_hours_per_week:
    `allocated` is the prorated weekly workload (each task's hours spread over its
    duration). Returns a dict describing availability.

    Args:
        person: Person object

    Returns:
        dict with capacity, allocated (weekly), remaining (clamped at >= 0),
        is_over_allocated, and utilization (allocated/capacity, may exceed 1.0).
    """
    capacity = person.capacity_hours_per_week or 0
    allocated = person.allocated_hours_per_week
    remaining = capacity - allocated
    utilization = (allocated / capacity) if capacity else 0.0
    return {
        'capacity': capacity,
        'allocated': allocated,
        'remaining': max(0, remaining),
        'is_over_allocated': person.is_over_allocated,
        'utilization': utilization,
    }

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

    After computing, redirect back to the referring page (?next= param or
    HTTP_REFERER), falling back to the home page.

    Args:
        request: HttpRequest object

    Returns:
        HttpResponseRedirect back to the referrer (or home)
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
    return redirect(_safe_redirect_target(request, reverse('home')))


@login_required
def compute_project_matches(request, pk):
    """
    Recompute matches for a SINGLE project, then redirect back to where the
    user came from (?next= or HTTP_REFERER), falling back to the project's
    detail page.

    Wired as URL name ``compute_matches_for_project`` (takes a pk).

    Args:
        request: HttpRequest object
        pk: Primary key of the Project to recompute

    Returns:
        HttpResponseRedirect back to the referrer (or the project detail page)
    """
    project = get_object_or_404(Project, pk=pk)
    compute_matches_for_project(project)
    messages.success(request, f'Recomputed matches for project "{project.title}".')
    fallback = reverse('project_detail', kwargs={'pk': project.pk})
    return redirect(_safe_redirect_target(request, fallback))


@login_required
def compute_task_matches(request, pk):
    """
    Recompute matches for a SINGLE task, then redirect back to where the user
    came from (?next= or HTTP_REFERER), falling back to the task's detail page.

    Wired as URL name ``compute_matches_for_task`` (takes a pk).

    Args:
        request: HttpRequest object
        pk: Primary key of the Task to recompute

    Returns:
        HttpResponseRedirect back to the referrer (or the task detail page)
    """
    task = get_object_or_404(Task, pk=pk)
    compute_matches_for_task(task)
    messages.success(request, f'Recomputed matches for task "{task.title}".')
    fallback = reverse('task_detail', kwargs={'pk': task.pk})
    return redirect(_safe_redirect_target(request, fallback))
