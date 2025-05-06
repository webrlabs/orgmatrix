from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.urls import reverse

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

@login_required
def profile_view(request):
    """Redirects the logged-in user to their profile page."""
    try:
        # Assuming the related name on the User model for the Person link is 'profile'
        person = request.user.profile 
    except Person.DoesNotExist:
        # Handle cases where a User might exist without a Person profile
        # This could happen if registration process is interrupted or data inconsistency
        messages.error(request, "Your profile could not be found. Please contact support.")
        # Redirect to home or another appropriate page
        return redirect('home') 
        
    # Redirect to the person_detail view using the person's ID
    return redirect(reverse('person_detail', kwargs={'pk': person.pk}))
