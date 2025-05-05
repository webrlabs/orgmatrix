import os
import tempfile
from django.shortcuts import render, redirect
from django.contrib import messages
from django.contrib.auth.decorators import login_required

from app.models import Person
from app.forms import ResumeUploadForm
from app.nlp_resume_parser import create_person_from_resume
from app.llm.resume_parser import create_person_from_resume_llm

@login_required # Add login required decorator
def upload_resume(request):
    """View for uploading and parsing resumes"""
    # Get the person profile associated with the logged-in user
    try:
        person = request.user.profile
    except Person.DoesNotExist:
        # Create a Person profile if it doesn't exist (should ideally be created during registration)
        # Use user's email if available, otherwise fallback might be needed
        person = Person.objects.create(
            user=request.user,
            name=request.user.get_full_name() or request.user.username, # Use full name or username
            email=request.user.email
        )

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
                # Process resume using the chosen parser
                if use_llm:
                    # Assuming create_person_from_resume_llm returns a dictionary of data
                    person_data = create_person_from_resume_llm(temp_file_path) 
                    parser_type = "LLM-enhanced"
                else:
                    # Assuming create_person_from_resume returns a dictionary of data
                    person_data = create_person_from_resume(temp_file_path)
                    parser_type = "standard NLP"
                
                # Delete the temporary file
                os.unlink(temp_file_path)
                
                # Update the person object with extracted data and save the file reference
                if person_data:
                    person.name = person_data.get('name', person.name)
                    # Ensure email isn't overwritten if already set from User model
                    # person.email = person_data.get('email', person.email) 
                    person.skills = person_data.get('skills', person.skills)
                    person.education = person_data.get('education', person.education)
                    person.experience = person_data.get('experience', person.experience)
                    person.resume_file = resume_file # Save the actual file object
                    person.save()
                    
                    messages.success(request, f'Successfully parsed resume for {person.name} using {parser_type} parser')
                    return redirect('person_detail', pk=person.pk)
                else:
                    # If parsing failed but we have a person object, still save the file? Or error?
                    # Let's assume parsing failure means we don't save anything new.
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
        
    return render(request, 'app/upload_resume.html', {'form': form, 'person': person})
