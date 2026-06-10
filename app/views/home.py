from django.shortcuts import render
from django.contrib.auth.decorators import login_required

from app.models import Person, Project, Document, Task

@login_required
def home(request):
    """Home page view"""
    context = {
        'total_people': Person.objects.count(),
        'total_projects': Project.objects.count(),
        'total_documents': Document.objects.count(),
        'recent_projects': Project.objects.order_by('-created_at')[:5],
    }

    # Surface the signed-in employee's own open tasks for a work-focused landing.
    person = getattr(request.user, 'profile', None)
    if person:
        context['my_tasks'] = (
            Task.objects.filter(assignments__person=person)
            .exclude(status='completed')
            .select_related('project')
            .order_by('end_date')
            .distinct()[:6]
        )
        context['person'] = person

    return render(request, 'app/home.html', context)
