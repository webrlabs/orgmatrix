from django import forms
from .models import Person, Project, Task, Milestone, Deliverable, TaskAssignment

class ResumeUploadForm(forms.Form):
    """Form for uploading resume files"""
    resume_file = forms.FileField(
        label='Upload Resume (PDF)',
        help_text='Maximum file size: 5MB',
        widget=forms.FileInput(attrs={'accept': 'application/pdf'}),
    )
    
    use_llm = forms.BooleanField(
        label='Use LLM for enhanced parsing',
        help_text='Uses AI to extract more accurate information (requires API key)',
        required=False,
        initial=False,
    )
    
    def clean_resume_file(self):
        resume_file = self.cleaned_data.get('resume_file')
        if resume_file:
            # Check file extension
            if not resume_file.name.lower().endswith('.pdf'):
                raise forms.ValidationError('Only PDF files are allowed.')
                
            # Check file size (5MB limit)
            if resume_file.size > 5 * 1024 * 1024:
                raise forms.ValidationError('File size must be under 5MB.')
        return resume_file

class ProjectForm(forms.ModelForm):
    """Form for creating and editing projects"""
    required_skills = forms.CharField(
        widget=forms.Textarea(attrs={'rows': 3}),
        help_text='Enter skills separated by commas (e.g. Python, JavaScript, AWS)',
        required=False
    )
    
    class Meta:
        model = Project
        fields = ['title', 'description', 'required_skills', 'start_date', 'end_date']
        widgets = {
            'start_date': forms.DateInput(attrs={'type': 'date'}),
            'end_date': forms.DateInput(attrs={'type': 'date'})
        }
        
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk and self.instance.required_skills:
            # Convert list to comma-separated string for editing
            self.initial['required_skills'] = ', '.join(self.instance.required_skills)
            
    def clean_required_skills(self):
        skills_text = self.cleaned_data.get('required_skills', '')
        if skills_text:
            # Convert comma-separated string to list
            skills = [s.strip() for s in skills_text.split(',') if s.strip()]
            return skills
        return []
    
    def clean(self):
        cleaned_data = super().clean()
        start_date = cleaned_data.get('start_date')
        end_date = cleaned_data.get('end_date')
        
        if start_date and end_date and start_date > end_date:
            raise forms.ValidationError("End date cannot be before start date.")
        
        return cleaned_data
        
    def save(self, commit=True):
        project = super().save(commit=False)
        project.required_skills = self.cleaned_data.get('required_skills', [])
        if commit:
            project.save()
        return project

class TaskAssignmentForm(forms.ModelForm):
    """Form for assigning a person to a task with hours allocation"""
    class Meta:
        model = TaskAssignment
        fields = ['person', 'hours_allocated']
        widgets = {
            'hours_allocated': forms.NumberInput(attrs={'min': 1}),
        }

class TaskAssignmentFormSet(forms.BaseInlineFormSet):
    """Formset for handling multiple task assignments"""
    def clean(self):
        """Validate that we don't have duplicate persons"""
        super().clean()
        persons = []
        for form in self.forms:
            if self.can_delete and self._should_delete_form(form):
                continue
            person = form.cleaned_data.get('person')
            if person:
                if person in persons:
                    raise forms.ValidationError("A person cannot be assigned to the same task multiple times.")
                persons.append(person)

TaskAssignmentInlineFormSet = forms.inlineformset_factory(
    Task, TaskAssignment, 
    form=TaskAssignmentForm, 
    formset=TaskAssignmentFormSet,
    extra=1, 
    can_delete=True
)

class TaskForm(forms.ModelForm):
    """Form for creating and editing tasks"""
    required_skills = forms.CharField(
        widget=forms.Textarea(attrs={'rows': 3}),
        help_text='Enter skills separated by commas (e.g. Python, JavaScript, AWS)',
        required=False
    )
    
    class Meta:
        model = Task
        fields = ['project', 'title', 'description', 'status', 'required_skills', 'start_date', 'end_date']
        widgets = {
            'start_date': forms.DateInput(attrs={'type': 'date'}),
            'end_date': forms.DateInput(attrs={'type': 'date'}),
            'description': forms.Textarea(attrs={'rows': 3}),
        }
    
    def __init__(self, *args, **kwargs):
        project = kwargs.pop('project', None)
        super().__init__(*args, **kwargs)
        
        # If project is provided, limit the project dropdown to that project
        if project:
            self.fields['project'].initial = project
            self.fields['project'].widget = forms.HiddenInput()
            
        if self.instance.pk and self.instance.required_skills:
            # Convert list to comma-separated string for editing
            self.initial['required_skills'] = ', '.join(self.instance.required_skills)
        
        # Note: We've removed the assigned_to field since we're now using the TaskAssignment model
    
    def clean_required_skills(self):
        skills_text = self.cleaned_data.get('required_skills', '')
        if skills_text:
            # Convert comma-separated string to list
            skills = [s.strip() for s in skills_text.split(',') if s.strip()]
            return skills
        return []

    def clean(self):
        cleaned_data = super().clean()
        start_date = cleaned_data.get('start_date')
        end_date = cleaned_data.get('end_date')
        
        if start_date and end_date and start_date > end_date:
            raise forms.ValidationError("End date cannot be before start date.")
        
        # If project has dates, ensure task dates are within project dates
        project = cleaned_data.get('project')
        if project and project.start_date and start_date and start_date < project.start_date:
            raise forms.ValidationError("Task cannot start before the project starts.")
        if project and project.end_date and end_date and end_date > project.end_date:
            raise forms.ValidationError("Task cannot end after the project ends.")
            
        return cleaned_data
        
    def save(self, commit=True):
        task = super().save(commit=False)
        task.required_skills = self.cleaned_data.get('required_skills', [])
        if commit:
            task.save()
        return task

class MilestoneForm(forms.ModelForm):
    """Form for creating and editing milestones"""
    class Meta:
        model = Milestone
        fields = ['project', 'title', 'description', 'date', 'completed']
        widgets = {
            'date': forms.DateInput(attrs={'type': 'date'}),
            'description': forms.Textarea(attrs={'rows': 3}),
        }
    
    def __init__(self, *args, **kwargs):
        project = kwargs.pop('project', None)
        super().__init__(*args, **kwargs)
        
        # If project is provided, limit the project dropdown to that project
        if project:
            self.fields['project'].initial = project
            self.fields['project'].widget = forms.HiddenInput()
    
    def clean(self):
        cleaned_data = super().clean()
        date = cleaned_data.get('date')
        
        # If project has dates, ensure milestone date is within project dates
        project = cleaned_data.get('project')
        if project and project.start_date and date and date < project.start_date:
            raise forms.ValidationError("Milestone cannot be before the project starts.")
        if project and project.end_date and date and date > project.end_date:
            raise forms.ValidationError("Milestone cannot be after the project ends.")
            
        return cleaned_data

class DeliverableForm(forms.ModelForm):
    """Form for creating and editing deliverables"""
    class Meta:
        model = Deliverable
        fields = ['project', 'title', 'description', 'due_date', 'delivered']
        widgets = {
            'due_date': forms.DateInput(attrs={'type': 'date'}),
            'description': forms.Textarea(attrs={'rows': 3}),
        }
    
    def __init__(self, *args, **kwargs):
        project = kwargs.pop('project', None)
        super().__init__(*args, **kwargs)
        
        # If project is provided, limit the project dropdown to that project
        if project:
            self.fields['project'].initial = project
            self.fields['project'].widget = forms.HiddenInput()
    
    def clean(self):
        cleaned_data = super().clean()
        due_date = cleaned_data.get('due_date')
        
        # If project has dates, ensure deliverable date is within project dates
        project = cleaned_data.get('project')
        if project and project.end_date and due_date and due_date > project.end_date:
            raise forms.ValidationError("Deliverable cannot be due after the project ends.")
            
        return cleaned_data

class PersonEditForm(forms.ModelForm):
    """Form for editing person profiles"""
    skills = forms.CharField(
        widget=forms.Textarea(attrs={'rows': 3}),
        help_text='Enter skills separated by commas (e.g. Python, JavaScript, AWS)',
        required=False
    )
    
    # Add supervisor field, excluding the current person from the choices
    supervisor = forms.ModelChoiceField(
        queryset=Person.objects.all(), 
        required=False, 
        help_text="Select the person's supervisor."
    )

    class Meta:
        model = Person
        fields = ['name', 'email', 'position', 'supervisor', 'skills', 'education', 'experience'] # Added position and supervisor
        widgets = {
            'education': forms.Textarea(attrs={'rows': 4}),
            'experience': forms.Textarea(attrs={'rows': 6}),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            # Exclude the current person from the supervisor choices
            self.fields['supervisor'].queryset = Person.objects.exclude(pk=self.instance.pk)
            if self.instance.skills:
                # Convert list to comma-separated string for editing
                self.initial['skills'] = ', '.join(self.instance.skills)
            
    def clean_skills(self):
        skills_text = self.cleaned_data.get('skills', '')
        if skills_text:
            # Convert comma-separated string to list
            skills = [s.strip() for s in skills_text.split(',') if s.strip()]
            return skills
        return []
        
    def save(self, commit=True):
        person = super().save(commit=False)
        person.skills = self.cleaned_data.get('skills', [])
        if commit:
            person.save()
        return person
