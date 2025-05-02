"""
Base views for the OrgMatrix application.
Contains common views used throughout the application.
"""

import os
import tempfile
from django.shortcuts import render, redirect
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth import login
from django.contrib import messages

from ..models import Person
from ..forms import ResumeUploadForm
from ..nlp_resume_parser import create_person_from_resume
from ..llm.resume_parser import create_person_from_resume_llm

def home(request):
    """Home page view"""
    # Check if tables exist before trying to count
    context = {}
    try:
        context['total_people'] = Person.objects.count()
        context['total_projects'] = Person.objects.count()
    except Exception as e:
        # In case of database errors (missing tables, etc.)
        context['setup_message'] = "Database is being set up. Please try again in a few moments."
        context['error'] = str(e)
    
    return render(request, 'app/home.html', context)

def upload_resume(request):
    """View for uploading and parsing resumes"""
    if request.method == 'POST':
        form = ResumeUploadForm(request.POST, request.FILES)
        if form.is_valid():
            resume_file = request.FILES['resume_file']
            use_llm = form.cleaned_data.get('use_llm', False)
            
            # Save file to a temporary location for processing
            with tempfile.NamedTemporaryFile(delete=False) as temp_file:
                for chunk in resume_file.chunks():
                    temp_file.write(chunk)
                temp_file_path = temp_file.name
            
            try:
                # Process resume and create Person record based on parser choice
                if use_llm:
                    person = create_person_from_resume_llm(temp_file_path, resume_file)
                    parser_type = "LLM-enhanced"
                else:
                    person = create_person_from_resume(temp_file_path, resume_file)
                    parser_type = "standard NLP"
                
                # Delete the temporary file
                os.unlink(temp_file_path)
                
                if person:
                    messages.success(request, f'Successfully parsed resume for {person.name} using {parser_type} parser')
                    return redirect('person_detail', pk=person.pk)
                else:
                    messages.error(request, 'Failed to parse resume. Please check the file and try again.')
            except Exception as e:
                messages.error(request, f'Error processing resume: {str(e)}')
                
                # Delete the temporary file
                if os.path.exists(temp_file_path):
                    os.unlink(temp_file_path)
                
        else:
            for field, errors in form.errors.items():
                for error in errors:
                    messages.error(request, f'{error}')
    else:
        form = ResumeUploadForm()
        
    return render(request, 'app/upload_resume.html', {'form': form})

def register(request):
    """View for user registration"""
    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect('home')
    else:
        form = UserCreationForm()
    return render(request, 'app/register.html', {'form': form})
