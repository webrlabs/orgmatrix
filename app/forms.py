from django import forms
from django.core.validators import MinValueValidator, MaxValueValidator
from django.utils import timezone
from django.contrib.auth.models import User
from django.contrib.auth.forms import UserCreationForm
from django.forms import inlineformset_factory
from .models import (
    Person, Project, Task, Milestone, Deliverable, TaskAssignment, WorkLog,
    Document, DocumentTag
)

class ResumeUploadForm(forms.Form):
    resume_file = forms.FileField(
        label='Resume File',
        help_text='Upload your resume (PDF, DOCX, or TXT format)',
        widget=forms.FileInput(attrs={'class': 'form-control-file'})
    )

class PersonForm(forms.ModelForm):
    skills = forms.CharField(
        required=False,
        label='Skills',
        help_text='Comma-separated list of skills (e.g. Python, project management)',
        widget=forms.TextInput()
    )

    class Meta:
        model = Person
        fields = ['name', 'email', 'position', 'supervisor', 'education', 'experience', 'resume_file']
        widgets = {
            'experience': forms.Textarea(attrs={'rows': 5}),
            'education': forms.Textarea(attrs={'rows': 5}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.fields['skills'].initial = ', '.join(self.instance.skills)
        # A person cannot be their own supervisor
        if self.instance.pk:
            self.fields['supervisor'].queryset = Person.objects.exclude(pk=self.instance.pk)

    def save(self, commit=True):
        person = super().save(commit=False)
        skills_raw = self.cleaned_data.get('skills', '')
        person.skills = [s.strip() for s in skills_raw.split(',') if s.strip()]
        if commit:
            person.save()
        return person

class ProjectForm(forms.ModelForm):
    class Meta:
        model = Project
        fields = ['title', 'description', 'start_date', 'end_date']
        widgets = {
            'description': forms.Textarea(attrs={'rows': 5}),
            'start_date': forms.DateInput(attrs={'type': 'date'}),
            'end_date': forms.DateInput(attrs={'type': 'date'}),
        }

class TaskForm(forms.ModelForm):
    class Meta:
        model = Task
        fields = ['title', 'description', 'status', 'assigned_to', 'start_date', 'end_date',
                 'estimated_annual_cost', 'obligated_cost', 'available_funds']
        widgets = {
            'description': forms.Textarea(attrs={'rows': 5}),
            'start_date': forms.DateInput(attrs={'type': 'date'}),
            'end_date': forms.DateInput(attrs={'type': 'date'}),
        }

class MilestoneForm(forms.ModelForm):
    class Meta:
        model = Milestone
        fields = ['title', 'description', 'date', 'completed']
        widgets = {
            'description': forms.Textarea(attrs={'rows': 5}),
            'date': forms.DateInput(attrs={'type': 'date'}),
        }

class DeliverableForm(forms.ModelForm):
    class Meta:
        model = Deliverable
        fields = ['title', 'description', 'due_date', 'delivered']
        widgets = {
            'description': forms.Textarea(attrs={'rows': 5}),
            'due_date': forms.DateInput(attrs={'type': 'date'}),
        }

class TaskAssignmentForm(forms.ModelForm):
    class Meta:
        model = TaskAssignment
        fields = ['person', 'task', 'hours_allocated']
        
class DocumentUploadForm(forms.ModelForm):
    use_llm = forms.BooleanField(required=False, initial=False, widget=forms.HiddenInput())
    keywords = forms.CharField(required=False, widget=forms.TextInput(attrs={'class': 'form-control'}))
    authors = forms.CharField(required=False, widget=forms.TextInput(attrs={'class': 'form-control'}))
    abstract = forms.CharField(required=False, widget=forms.Textarea(attrs={'rows': 3}))
    publication_date = forms.DateField(required=False, widget=forms.DateInput(attrs={'type': 'date'}))
    summary = forms.CharField(required=False, widget=forms.Textarea(attrs={'rows': 3}))
    key_points = forms.CharField(required=False, widget=forms.Textarea(attrs={'rows': 3}))
    takeaways = forms.CharField(required=False, widget=forms.Textarea(attrs={'rows': 3}))
    doi = forms.CharField(required=False, widget=forms.TextInput(attrs={'class': 'form-control'}))
    url = forms.CharField(required=False, widget=forms.URLInput(attrs={'class': 'form-control'}))
    
    class Meta:
        model = Document
        fields = ['title', 'description', 'file', 'document_type', 'project', 'task', 'milestone', 'tags', 'version']
        widgets = {
            'description': forms.Textarea(attrs={'rows': 3}),
            'tags': forms.CheckboxSelectMultiple(),
        }
    
    def __init__(self, *args, **kwargs):
        self.uploader = kwargs.pop('uploader', None)
        self.project = kwargs.pop('project', None)
        self.task = kwargs.pop('task', None)
        self.milestone = kwargs.pop('milestone', None)
        
        super().__init__(*args, **kwargs)
        
        # Set initial values if provided
        if self.project:
            self.fields['project'].initial = self.project
        if self.task:
            self.fields['task'].initial = self.task
        if self.milestone:
            self.fields['milestone'].initial = self.milestone
    
    def save(self, commit=True):
        instance = super().save(commit=False)
        
        # Set uploader if provided
        if self.uploader:
            instance.uploader = self.uploader
        
        # Set project, task, or milestone if provided
        if self.project and not instance.project:
            instance.project = self.project
        if self.task and not instance.task:
            instance.task = self.task
        if self.milestone and not instance.milestone:
            instance.milestone = self.milestone
        
        # Process keywords, authors, etc. if provided
        if self.cleaned_data.get('keywords'):
            instance._keywords = self.cleaned_data['keywords']
        if self.cleaned_data.get('authors'):
            instance._authors = self.cleaned_data['authors']
        if self.cleaned_data.get('abstract'):
            instance._abstract = self.cleaned_data['abstract']
        if self.cleaned_data.get('key_points'):
            instance._key_points = self.cleaned_data['key_points']
        if self.cleaned_data.get('takeaways'):
            instance._takeaways = self.cleaned_data['takeaways']
        
        if commit:
            instance.save()
            self.save_m2m()
        
        return instance

class DocumentSearchForm(forms.Form):
    query = forms.CharField(required=False, widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Search...'}))
    project = forms.ModelChoiceField(queryset=Project.objects.all(), required=False, empty_label="All Projects")
    document_type = forms.ChoiceField(choices=[('', 'All Types')] + list(Document.TYPE_CHOICES), required=False)
    status = forms.ChoiceField(choices=[('', 'All Statuses')] + list(Document.STATUS_CHOICES), required=False)
    tags = forms.ModelMultipleChoiceField(queryset=DocumentTag.objects.all(), required=False, widget=forms.CheckboxSelectMultiple())
    date_from = forms.DateField(required=False, widget=forms.DateInput(attrs={'type': 'date'}))
    date_to = forms.DateField(required=False, widget=forms.DateInput(attrs={'type': 'date'}))

class DocumentTagForm(forms.ModelForm):
    class Meta:
        model = DocumentTag
        fields = ['name', 'description']
        widgets = {
            'description': forms.Textarea(attrs={'rows': 2}),
        }

class DocumentApprovalForm(forms.Form):
    status = forms.ChoiceField(choices=[('approved', 'Approve'), ('rejected', 'Reject')])
    comments = forms.CharField(widget=forms.Textarea(attrs={'rows': 3}), required=False)

class WorkLogForm(forms.ModelForm):
    class Meta:
        model = WorkLog
        fields = ['task_assignment', 'date', 'hours_worked', 'notes']
        widgets = {
            'date': forms.DateInput(attrs={'type': 'date'}),
            'notes': forms.Textarea(attrs={'rows': 3}),
        }

    def __init__(self, *args, person=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['date'].initial = timezone.now().date
        if person:
            self.fields['task_assignment'].queryset = TaskAssignment.objects.filter(
                person=person
            ).select_related('task__project').order_by('task__project__title', 'task__title')

# User Registration Form
class UserRegistrationForm(UserCreationForm):
    name = forms.CharField(max_length=100, help_text="Your full name")
    email = forms.EmailField(max_length=100, help_text="Your email address")
    
    class Meta:
        model = User
        fields = ['username', 'name', 'email', 'password1', 'password2']

# Task Assignment Formset
TaskAssignmentInlineFormSet = inlineformset_factory(
    Task,
    TaskAssignment,
    fields=('person', 'hours_allocated'),
    extra=1,
    can_delete=True
)
