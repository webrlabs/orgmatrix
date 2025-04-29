import json
from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator
from django.utils import timezone

class Person(models.Model):
    """Model for storing personnel profiles"""
    name = models.CharField(max_length=255)
    email = models.EmailField(unique=True)
    position = models.CharField(max_length=255, blank=True, null=True)  # Added position field
    supervisor = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True, related_name='subordinates') # Added supervisor field
    _skills = models.TextField(db_column='skills', blank=True, default='[]')  # Stored as JSON
    education = models.TextField(blank=True)
    experience = models.TextField(blank=True)
    resume_file = models.FileField(upload_to='resumes/', null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name
    
    @property
    def skills(self):
        """Get the skills as a list"""
        if not self._skills:
            return []
        return json.loads(self._skills)
    
    @skills.setter
    def skills(self, value):
        """Set the skills from a list"""
        if isinstance(value, list):
            self._skills = json.dumps(value)
        else:
            self._skills = '[]'
    
    class Meta:
        verbose_name = "Person"
        verbose_name_plural = "People"

class Project(models.Model):
    """Model for storing project information"""
    title = models.CharField(max_length=255)
    description = models.TextField()
    _required_skills = models.TextField(db_column='required_skills', blank=True, default='[]')  # Stored as JSON
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.title
    
    @property
    def required_skills(self):
        """Get the required skills as a list"""
        if not self._required_skills:
            return []
        return json.loads(self._required_skills)
    
    @required_skills.setter
    def required_skills(self, value):
        """Set the required skills from a list"""
        if isinstance(value, list):
            self._required_skills = json.dumps(value)
        else:
            self._required_skills = '[]'
    
    @property
    def progress(self):
        """Calculate project progress based on completed tasks"""
        tasks = self.tasks.all()
        if not tasks:
            return 0
        completed_tasks = tasks.filter(status='completed').count()
        return int((completed_tasks / tasks.count()) * 100)

class Match(models.Model):
    """Model for storing matches between people and projects"""
    person = models.ForeignKey(Person, on_delete=models.CASCADE, related_name='matches')
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='matches')
    score = models.FloatField(validators=[MinValueValidator(0.0), MaxValueValidator(1.0)])
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('person', 'project')
        ordering = ['-score']

    def __str__(self):
        return f"{self.person.name} - {self.project.title} ({self.score:.2f})"

class Task(models.Model):
    """Model for storing project tasks"""
    STATUS_CHOICES = (
        ('not_started', 'Not Started'),
        ('in_progress', 'In Progress'),
        ('completed', 'Completed'),
        ('blocked', 'Blocked'),
    )
    
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='tasks')
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='not_started')
    # Keeping for backward compatibility, will be deprecated
    assigned_to = models.ForeignKey(Person, on_delete=models.SET_NULL, null=True, blank=True, related_name='assigned_tasks')
    # Introducing many-to-many relationship through TaskAssignment
    assignees = models.ManyToManyField(Person, through='TaskAssignment', related_name='tasks_assigned')
    _required_skills = models.TextField(db_column='required_skills', blank=True, default='[]')  # Stored as JSON
    start_date = models.DateField()
    end_date = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return f"{self.title} ({self.project.title})"
    
    @property
    def required_skills(self):
        """Get the required skills as a list"""
        if not self._required_skills:
            return []
        return json.loads(self._required_skills)
    
    @required_skills.setter
    def required_skills(self, value):
        """Set the required skills from a list"""
        if isinstance(value, list):
            self._required_skills = json.dumps(value)
        else:
            self._required_skills = '[]'
    
    @property
    def is_overdue(self):
        return self.end_date < timezone.now().date() and self.status != 'completed'
    
    @property
    def days_remaining(self):
        if self.status == 'completed':
            return 0
        today = timezone.now().date()
        if self.end_date < today:
            return 0
        return (self.end_date - today).days
    
class Milestone(models.Model):
    """Model for storing project milestones"""
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='milestones')
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    date = models.DateField()
    completed = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return f"{self.title} ({self.project.title})"
    
    @property
    def is_overdue(self):
        return self.date < timezone.now().date() and not self.completed
    
class Deliverable(models.Model):
    """Model for storing project deliverables"""
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='deliverables')
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    due_date = models.DateField()
    delivered = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return f"{self.title} ({self.project.title})"
    
    @property
    def is_overdue(self):
        return self.due_date < timezone.now().date() and not self.delivered

class TaskAssignment(models.Model):
    """Model for storing task assignments with hour allocations"""
    person = models.ForeignKey(Person, on_delete=models.CASCADE, related_name='task_assignments')
    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name='assignments')
    hours_allocated = models.PositiveIntegerField(default=0, help_text="Number of hours allocated for this person on this task")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('person', 'task')
        ordering = ['task', 'person']

    def __str__(self):
        return f"{self.person.name} - {self.task.title} ({self.hours_allocated} hrs)"

class TaskDependency(models.Model):
    """Model for storing task dependencies"""
    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name='dependencies')
    depends_on = models.ForeignKey(Task, on_delete=models.CASCADE, related_name='dependents')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('task', 'depends_on')
        verbose_name = "Task Dependency"
        verbose_name_plural = "Task Dependencies"

    def __str__(self):
        return f"{self.task.title} depends on {self.depends_on.title}"

class TaskMatch(models.Model):
    """Model for storing matches between people and tasks"""
    person = models.ForeignKey(Person, on_delete=models.CASCADE, related_name='task_matches')
    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name='matches')
    score = models.FloatField(validators=[MinValueValidator(0.0), MaxValueValidator(1.0)])
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('person', 'task')
        ordering = ['-score']

    def __str__(self):
        return f"{self.person.name} - {self.task.title} ({self.score:.2f})"

class WorkLog(models.Model):
    """Model for tracking actual hours worked on tasks"""
    task_assignment = models.ForeignKey(TaskAssignment, on_delete=models.CASCADE, related_name='work_logs')
    date = models.DateField()
    hours_worked = models.DecimalField(max_digits=5, decimal_places=2)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-date']

    def __str__(self):
        return f"{self.task_assignment.person.name} - {self.task_assignment.task.title} - {self.date} ({self.hours_worked} hrs)"
