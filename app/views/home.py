from django.shortcuts import render

from app.models import Person, Project

def home(request):
    """Home page view"""
    return render(request, 'app/home.html', {
        'total_people': Person.objects.count(),
        'total_projects': Project.objects.count(),
    })
