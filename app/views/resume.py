import os
import tempfile

from django.shortcuts import render, redirect
from django.contrib import messages
from django.contrib.auth.decorators import login_required

from app.models import Person
from app.forms import ResumeUploadForm
from app.llm.resume_parser import extract_resume_data, ResumeParseError

ALLOWED_EXTENSIONS = {'.pdf', '.docx', '.doc', '.txt'}


@login_required
def upload_resume(request):
    """Upload a resume and populate the user's profile using the LLM parser."""
    # Resolve the logged-in user's Person profile (create one if missing).
    try:
        person = request.user.profile
    except Person.DoesNotExist:
        person = Person.objects.create(
            user=request.user,
            name=request.user.get_full_name() or request.user.username,
            email=request.user.email,
        )

    if request.method == 'POST':
        form = ResumeUploadForm(request.POST, request.FILES)
        if form.is_valid():
            resume_file = request.FILES['resume_file']
            ext = os.path.splitext(resume_file.name)[1].lower()

            if ext not in ALLOWED_EXTENSIONS:
                messages.error(request, 'Unsupported file type. Please upload a PDF, DOCX, or TXT file.')
                return render(request, 'app/upload_resume.html', {'form': form, 'person': person})

            # Write to a temp file, preserving the extension so text extraction
            # can pick the right reader (PDF / DOCX / TXT).
            temp_path = None
            try:
                with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as tmp:
                    for chunk in resume_file.chunks():
                        tmp.write(chunk)
                    temp_path = tmp.name

                data = extract_resume_data(temp_path, ext)

                # Apply extracted content to the profile. We keep the account's
                # existing email/identity and only fill in profile content; the
                # user can review and edit on the profile page afterwards.
                name = (data.get('name') or '').strip()
                if name and name.lower() != 'unknown name':
                    person.name = name
                if data.get('skills'):
                    person.skills = data['skills']
                if data.get('education'):
                    person.education = data['education']
                if data.get('experience'):
                    person.experience = data['experience']
                person.resume_file = resume_file  # store the actual uploaded file
                person.save()

                messages.success(
                    request,
                    f'Resume parsed for {person.name}. Review and edit the extracted details below.'
                )
                return redirect('person_detail', pk=person.pk)

            except ResumeParseError as e:
                messages.error(request, f'Could not parse the resume: {e}')
            except Exception as e:
                messages.error(request, f'Unexpected error processing the resume: {e}')
            finally:
                if temp_path and os.path.exists(temp_path):
                    os.unlink(temp_path)
        else:
            for field, errors in form.errors.items():
                for error in errors:
                    messages.error(request, f'{error}')
    else:
        form = ResumeUploadForm()

    return render(request, 'app/upload_resume.html', {'form': form, 'person': person})
