from django.shortcuts import render, redirect
from django.contrib import messages
from django.contrib.auth import login

from app.models import Person
from app.forms import UserRegistrationForm

def register(request):
    """View for user registration"""
    if request.method == 'POST':
        form = UserRegistrationForm(request.POST) # Use the new form
        if form.is_valid():
            # Create user
            user = form.save()
            
            # Create associated person profile
            person = Person.objects.create(
                user=user,
                name=form.cleaned_data['name'],
                email=form.cleaned_data['email']
            )
            
            # Log the user in
            login(request, user)
            
            # Redirect to resume upload
            messages.success(request, f'Account created for {user.username}. Please upload your resume to complete your profile.')
            return redirect('upload_resume') # Redirect to resume upload
    else:
        form = UserRegistrationForm() # Use the new form
    return render(request, 'app/register.html', {'form': form})
