from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from .models import (
    Person, Project, Task, Milestone, Deliverable, TaskAssignment, WorkLog,
    DocumentTag, Document, DocumentApproval
)

class ResumeUploadForm(forms.Form):
    """Form for uploading resume files"""
    resume_file = forms.FileField(
        label='Upload Resume (PDF)',
        help_text='Maximum file size: 5MB',
        widget=forms.FileInput(attrs={'accept': 'application/pdf'}),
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

class UserRegistrationForm(UserCreationForm):
    """Form for user registration with additional fields"""
    email = forms.EmailField(required=True)
    name = forms.CharField(max_length=255, required=True, label="Full Name")
    
    class Meta:
        model = User
        fields = ['username', 'name', 'email'] # Removed password fields, handled by UserCreationForm

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field_name, field in self.fields.items():
            # Add the 'form-control' class to all widgets
            # For password fields, UserCreationForm handles them, but we can try to style them too
            if hasattr(field.widget, 'attrs'):
                field.widget.attrs.update({'class': 'form-control'})
            else:
                # In case a widget doesn't have 'attrs' (less common for standard fields)
                field.widget.attrs = {'class': 'form-control'}
        
        # Specifically target password fields from UserCreationForm if they exist
        # UserCreationForm adds password1 and password2 fields
        if 'password1' in self.fields:
            self.fields['password1'].widget.attrs.update({'class': 'form-control'})
        if 'password2' in self.fields:
            self.fields['password2'].widget.attrs.update({'class': 'form-control'})


    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data['email']
        # Note: UserCreationForm handles password saving
        if commit:
            user.save()
        return user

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
            'person': forms.Select(attrs={'class': 'form-select select2-fuzzy'}),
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
        fields = [
            'project', 'title', 'description', 'status', 'required_skills', 
            'start_date', 'end_date', 
            'estimated_annual_cost', 'obligated_cost', 'available_funds' # Added budget fields
        ]
        widgets = {
            'start_date': forms.DateInput(attrs={'type': 'date'}),
            'end_date': forms.DateInput(attrs={'type': 'date'}),
            'description': forms.Textarea(attrs={'rows': 3}),
            'estimated_annual_cost': forms.NumberInput(attrs={'step': '0.01'}),
            'obligated_cost': forms.NumberInput(attrs={'step': '0.01'}),
            'available_funds': forms.NumberInput(attrs={'step': '0.01'}),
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
        help_text="Select the person's supervisor.",
        widget=forms.Select(attrs={'class': 'form-select select2-fuzzy'})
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
        if self.instance and self.instance.pk:
            # Populate skills from list to comma-separated string
            if self.instance.skills:
                self.initial['skills'] = ', '.join(self.instance.skills)
            else:
                self.initial['skills'] = ''
            
            # Exclude the current person from supervisor choices
            self.fields['supervisor'].queryset = Person.objects.exclude(pk=self.instance.pk)
    
    def clean_skills(self):
        skills_text = self.cleaned_data.get('skills', '')
        if skills_text:
            # Convert comma-separated string to list
            skills_list = [s.strip() for s in skills_text.split(',') if s.strip()]
            return skills_list
        return []
        
    def save(self, commit=True):
        person = super().save(commit=False)
        person.skills = self.cleaned_data.get('skills', [])
        if commit:
            person.save()
        return person

class WorkLogForm(forms.ModelForm):
    """Form for logging hours worked on a task"""
    class Meta:
        model = WorkLog
        fields = ['task_assignment', 'date', 'hours_worked', 'notes']
        widgets = {
            'date': forms.DateInput(attrs={'type': 'date'}),
            'notes': forms.Textarea(attrs={'rows': 3}),
            'task_assignment': forms.Select(attrs={'class': 'form-select select2-fuzzy'}),
        }
    
    def __init__(self, *args, **kwargs):
        person = kwargs.pop('person', None)
        super().__init__(*args, **kwargs)
        
        # If person is provided, limit task assignments to that person
        if person:
            self.fields['task_assignment'].queryset = TaskAssignment.objects.filter(
                person=person
            ).select_related('task', 'task__project')
            self.fields['task_assignment'].label_from_instance = lambda obj: f"{obj.task.project.title} - {obj.task.title}"

# Knowledge Management Forms

class DocumentTagForm(forms.ModelForm):
    """Form for creating and editing document tags"""
    class Meta:
        model = DocumentTag
        fields = ['name', 'description']
        widgets = {
            'description': forms.Textarea(attrs={'rows': 2}),
        }

class DocumentUploadForm(forms.ModelForm):
    """Form for uploading documents"""
    keywords = forms.CharField(
        widget=forms.Textarea(attrs={'rows': 2}),
        help_text='Enter keywords separated by commas (e.g. AI, Machine Learning, Python)',
        required=False
    )
    
    authors = forms.CharField(
        widget=forms.Textarea(attrs={'rows': 2}),
        help_text='Enter authors separated by commas',
        required=False
    )
    
    key_points = forms.CharField(
        widget=forms.Textarea(attrs={'rows': 3}),
        help_text='Enter key points separated by new lines',
        required=False
    )
    
    takeaways = forms.CharField(
        widget=forms.Textarea(attrs={'rows': 3}),
        help_text='Enter takeaways separated by new lines',
        required=False
    )
    
    use_llm = forms.BooleanField(
        label='Use AI to extract document information',
        help_text='Uses AI to automatically extract metadata and generate summaries',
        required=False,
        initial=True
    )
    
    class Meta:
        model = Document
        fields = [
            'title', 'description', 'file', 'document_type', 'version',
            'project', 'task', 'milestone', 'keywords', 'tags',
            'authors', 'abstract', 'publication_date', 'publication_venue',
            'doi', 'url', 'summary', 'key_points', 'takeaways'
        ]
        widgets = {
            'description': forms.Textarea(attrs={'rows': 3}),
            'file': forms.FileInput(attrs={'accept': '.pdf,.doc,.docx,.ppt,.pptx,.txt'}),
            'abstract': forms.Textarea(attrs={'rows': 4}),
            'summary': forms.Textarea(attrs={'rows': 5}),
            'publication_date': forms.TextInput(attrs={'placeholder': 'YYYY-MM-DD or YYYY'}),
            'doi': forms.TextInput(attrs={'placeholder': 'e.g., 10.1000/xyz123'}),
            'url': forms.URLInput(attrs={'placeholder': 'https://example.com/document'}),
        }
    
    def __init__(self, *args, **kwargs):
        project = kwargs.pop('project', None)
        task = kwargs.pop('task', None)
        milestone = kwargs.pop('milestone', None)
        uploader = kwargs.pop('uploader', None)
        super().__init__(*args, **kwargs)
        
        # Set up the tags field to use checkboxes
        self.fields['tags'].widget = forms.CheckboxSelectMultiple()
        self.fields['tags'].queryset = DocumentTag.objects.all().order_by('name')
        
        # If project is provided, set the project field
        if project:
            self.fields['project'].initial = project
            self.fields['project'].widget = forms.HiddenInput()
            # Filter tasks to be from this project
            self.fields['task'].queryset = Task.objects.filter(project=project)
            self.fields['milestone'].queryset = Milestone.objects.filter(project=project)
        
        # If task is provided, set the task field
        if task:
            self.fields['task'].initial = task
            self.fields['task'].widget = forms.HiddenInput()
            # Set the project to the task's project
            self.fields['project'].initial = task.project
            self.fields['project'].widget = forms.HiddenInput()
            
        # If milestone is provided, set the milestone field
        if milestone:
            self.fields['milestone'].initial = milestone
            self.fields['milestone'].widget = forms.HiddenInput()
            # Set the project to the milestone's project
            self.fields['project'].initial = milestone.project
            self.fields['project'].widget = forms.HiddenInput()
            
        # Store the uploader to use in the save method
        self.uploader = uploader
        
        # Convert list fields to appropriate string format for editing
        if self.instance.pk:
            if self.instance.keywords:
                self.initial['keywords'] = ', '.join(self.instance.keywords)
            if self.instance.authors:
                self.initial['authors'] = ', '.join(self.instance.authors)
            if self.instance.key_points:
                self.initial['key_points'] = '\n'.join(self.instance.key_points)
            if self.instance.takeaways:
                self.initial['takeaways'] = '\n'.join(self.instance.takeaways)
    
    def clean_file(self):
        file = self.cleaned_data.get('file')
        if file:
            # Check file size (10MB limit)
            if file.size > 10 * 1024 * 1024:
                raise forms.ValidationError('File size must be under 10MB.')
                
            # Check file extension
            allowed_extensions = ['.pdf', '.doc', '.docx', '.ppt', '.pptx', '.txt']
            ext = file.name[file.name.rfind('.'):].lower()
            if ext not in allowed_extensions:
                raise forms.ValidationError(f'Only {", ".join(allowed_extensions)} files are allowed.')
        return file
    
    def clean_keywords(self):
        keywords_text = self.cleaned_data.get('keywords', '')
        if keywords_text:
            # Convert comma-separated string to list
            keywords = [k.strip() for k in keywords_text.split(',') if k.strip()]
            return keywords
        return []
    
    def clean_authors(self):
        authors_text = self.cleaned_data.get('authors', '')
        if authors_text:
            # Convert comma-separated string to list
            authors = [a.strip() for a in authors_text.split(',') if a.strip()]
            return authors
        return []
    
    def clean_key_points(self):
        key_points_text = self.cleaned_data.get('key_points', '')
        if key_points_text:
            # Convert newline-separated string to list
            key_points = [kp.strip() for kp in key_points_text.split('\n') if kp.strip()]
            return key_points
        return []
    
    def clean_takeaways(self):
        takeaways_text = self.cleaned_data.get('takeaways', '')
        if takeaways_text:
            # Convert newline-separated string to list
            takeaways = [t.strip() for t in takeaways_text.split('\n') if t.strip()]
            return takeaways
        return []
    
    def save(self, commit=True):
        document = super().save(commit=False)
        
        # Set the list fields
        document.keywords = self.cleaned_data.get('keywords', [])
        document.authors = self.cleaned_data.get('authors', [])
        document.key_points = self.cleaned_data.get('key_points', [])
        document.takeaways = self.cleaned_data.get('takeaways', [])
        
        # Set the uploader if provided
        if self.uploader and not document.pk:  # Only set on creation
            document.uploader = self.uploader
            
        if commit:
            document.save()
            self.save_m2m()  # Save tags
        return document

class DocumentSearchForm(forms.Form):
    """Form for searching documents"""
    query = forms.CharField(
        label='Search',
        max_length=100,
        required=False,
        widget=forms.TextInput(attrs={'placeholder': 'Search by title, keywords, or content'})
    )
    project = forms.ModelChoiceField(
        queryset=Project.objects.all().order_by('title'),
        empty_label='All Projects',
        required=False
    )
    document_type = forms.ChoiceField(
        choices=[('', 'All Types')] + list(Document.TYPE_CHOICES),
        required=False
    )
    status = forms.ChoiceField(
        choices=[('', 'All Statuses')] + list(Document.STATUS_CHOICES),
        required=False
    )
    tags = forms.ModelMultipleChoiceField(
        queryset=DocumentTag.objects.all().order_by('name'),
        required=False,
        widget=forms.CheckboxSelectMultiple
    )
    date_from = forms.DateField(
        label='From',
        required=False,
        widget=forms.DateInput(attrs={'type': 'date'})
    )
    date_to = forms.DateField(
        label='To',
        required=False,
        widget=forms.DateInput(attrs={'type': 'date'})
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['query'].widget.attrs.update({'class': 'form-control'})
        self.fields['project'].widget.attrs.update({'class': 'form-select'})
        self.fields['document_type'].widget.attrs.update({'class': 'form-select'})
        self.fields['status'].widget.attrs.update({'class': 'form-select'})
        self.fields['date_from'].widget.attrs.update({'class': 'form-control', 'placeholder': 'MM/DD/YYYY'})
        self.fields['date_to'].widget.attrs.update({'class': 'form-control', 'placeholder': 'MM/DD/YYYY'})
        # For CheckboxSelectMultiple, Bootstrap styles .form-check-input on the input itself
        # The template handles rendering each checkbox within a .form-check div
        # So, we ensure the individual inputs get the class if not already applied by Django's widget rendering
        if isinstance(self.fields['tags'].widget, forms.CheckboxSelectMultiple):
            # Django's CheckboxSelectMultiple renders multiple <input type="checkbox">
            # We need to ensure each of those inputs gets the 'form-check-input' class.
            # This is typically handled by how the template renders the field using {{ field.tag }}
            # or by a custom widget template. If direct styling is needed here, it's more complex.
            # For now, we assume the template or Django's default rendering handles individual checkbox classes.
            # If not, a custom widget or template tag filter would be needed.
            # Let's add a base class to the widget itself if it helps, though it might not be standard.
            self.fields['tags'].widget.attrs.update({'class': 'form-check-container'}) # Placeholder for potential container styling

class DocumentApprovalForm(forms.ModelForm):
    """Form for document approval requests"""
    class Meta:
        model = DocumentApproval
        fields = ['comments']
        widgets = {
            'comments': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Reason for approval request or review comments'}),
        }
    
    def __init__(self, *args, **kwargs):
        self.document = kwargs.pop('document', None)
        self.requested_by = kwargs.pop('requested_by', None)
        self.action = kwargs.pop('action', 'request')  # 'request', 'approve', or 'reject'
        super().__init__(*args, **kwargs)
        
        if self.action in ['approve', 'reject']:
            self.fields['comments'].label = 'Review Comments'
    
    def save(self, commit=True):
        approval = super().save(commit=False)
        
        if not approval.pk:  # New approval request
            approval.document = self.document
            approval.requested_by = self.requested_by
            approval.status = 'pending'
        else:  # Existing approval being updated
            # Set the status based on the action
            if self.action == 'approve':
                approval.status = 'approved'
            elif self.action == 'reject':
                approval.status = 'rejected'
                
            # Update the document status
            if self.action == 'approve':
                approval.document.status = 'approved'
            elif self.action == 'reject':
                approval.document.status = 'rejected'
            
            # Save the document
            approval.document.save()
            
            # Set reviewed_at timestamp
            approval.reviewed_at = timezone.now()
        
        if commit:
            approval.save()
        return approval
