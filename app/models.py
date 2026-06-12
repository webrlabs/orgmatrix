import json
from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator
from django.utils import timezone
from django.contrib.auth.models import User

class Person(models.Model):
    """Model for storing personnel profiles"""
    user = models.OneToOneField(User, on_delete=models.CASCADE, null=True, blank=True, related_name='profile')
    name = models.CharField(max_length=255)
    email = models.EmailField(unique=True)
    position = models.CharField(max_length=255, blank=True, null=True)  # Added position field
    supervisor = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True, related_name='subordinates') # Added supervisor field
    _skills = models.TextField(db_column='skills', blank=True, default='[]')  # Stored as JSON
    education = models.TextField(blank=True)
    experience = models.TextField(blank=True)
    capacity_hours_per_week = models.PositiveIntegerField(default=40, help_text="Maximum hours this person can work per week")
    resume_file = models.FileField(upload_to='resumes/', null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name

    @property
    def allocated_hours(self):
        """Total hours allocated across this person's active (non-completed)
        task assignments. This is a lifetime total for the open tasks, NOT a
        weekly figure (see allocated_hours_per_week for the weekly workload)."""
        total = 0
        for assignment in self.task_assignments.select_related('task'):
            if assignment.task.status != 'completed':
                total += assignment.hours_allocated or 0
        return total

    @property
    def allocated_hours_per_week(self):
        """Weekly workload: each active assignment's allocated hours spread over
        the task's duration in weeks, then summed. A task allocating 80 hours
        over 8 weeks counts as 10 hrs/week. Tasks with no/zero-length dates count
        as a single week (conservative)."""
        weekly = 0.0
        for assignment in self.task_assignments.select_related('task'):
            task = assignment.task
            if task.status == 'completed':
                continue
            weeks = 1.0
            if task.start_date and task.end_date:
                days = (task.end_date - task.start_date).days
                if days > 0:
                    weeks = max(days / 7.0, 1.0)
            weekly += (assignment.hours_allocated or 0) / weeks
        return round(weekly, 1)

    @property
    def is_over_allocated(self):
        """Whether the prorated weekly workload exceeds the weekly capacity."""
        return self.allocated_hours_per_week > self.capacity_hours_per_week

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
    
    # Budget fields
    estimated_annual_cost = models.DecimalField(max_digits=12, decimal_places=2, default=0.00, null=True, blank=True, help_text="Estimated cost per year")
    obligated_cost = models.DecimalField(max_digits=12, decimal_places=2, default=0.00, null=True, blank=True, help_text="Currently obligated costs")
    available_funds = models.DecimalField(max_digits=12, decimal_places=2, default=0.00, null=True, blank=True, help_text="Funds available for this task")
    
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

# Knowledge Management Models

class DocumentTag(models.Model):
    """Model for document tags/categories"""
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return self.name
    
    class Meta:
        ordering = ['name']
        verbose_name = "Document Tag"
        verbose_name_plural = "Document Tags"

class Document(models.Model):
    """Model for storing documents related to projects"""
    STATUS_CHOICES = (
        ('draft', 'Draft'),
        ('pending_approval', 'Pending Approval'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
        ('archived', 'Archived'),
    )
    
    TYPE_CHOICES = (
        ('report', 'Report'),
        ('presentation', 'Presentation'),
        ('specification', 'Specification'),
        ('contract', 'Contract'),
        ('manual', 'Manual'),
        ('publication', 'Publication'),
        ('other', 'Other'),
    )
    
    VENUE_CHOICES = (
        ('conference', 'Conference'),
        ('journal', 'Journal'),
        ('news_article', 'News Article'),
        ('report', 'Report'),
        ('book', 'Book'),
        ('other', 'Other'),
    )
    
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    file = models.FileField(upload_to='documents/')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='draft')
    document_type = models.CharField(max_length=20, choices=TYPE_CHOICES, default='other')
    
    # Relationships
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='documents', null=True, blank=True)
    task = models.ForeignKey(Task, on_delete=models.SET_NULL, related_name='documents', null=True, blank=True)
    milestone = models.ForeignKey(Milestone, on_delete=models.SET_NULL, related_name='documents', null=True, blank=True)
    uploader = models.ForeignKey(Person, on_delete=models.CASCADE, related_name='uploaded_documents')
    tags = models.ManyToManyField(DocumentTag, related_name='documents', blank=True)
    
    # Metadata
    version = models.CharField(max_length=50, blank=True, help_text="Document version number")
    _keywords = models.TextField(db_column='keywords', blank=True, default='[]')  # Stored as JSON
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    # LLM-extracted fields
    _authors = models.TextField(db_column='authors', blank=True, default='[]')  # Stored as JSON
    abstract = models.TextField(blank=True, help_text="Document abstract or summary")
    publication_date = models.CharField(max_length=100, blank=True, help_text="Publication date (YYYY-MM-DD or year)")
    publication_venue = models.CharField(max_length=20, choices=VENUE_CHOICES, blank=True, default='')
    doi = models.CharField(max_length=255, blank=True, help_text="Digital Object Identifier")
    url = models.URLField(blank=True, help_text="URL related to the document")
    
    # LLM-generated content
    summary = models.TextField(blank=True, help_text="LLM-generated comprehensive summary")
    _key_points = models.TextField(db_column='key_points', blank=True, default='[]')  # Stored as JSON
    _takeaways = models.TextField(db_column='takeaways', blank=True, default='[]')  # Stored as JSON
    
    # Flags
    is_llm_processed = models.BooleanField(default=False, help_text="Whether the document has been processed by LLM")
    
    def __str__(self):
        return self.title
    
    @property
    def keywords(self):
        """Get the keywords as a list"""
        if not self._keywords:
            return []
        return json.loads(self._keywords)
    
    @keywords.setter
    def keywords(self, value):
        """Set the keywords from a list"""
        if isinstance(value, list):
            self._keywords = json.dumps(value)
        else:
            self._keywords = '[]'
    
    @property
    def authors(self):
        """Get the authors as a list"""
        if not self._authors:
            return []
        return json.loads(self._authors)
    
    @authors.setter
    def authors(self, value):
        """Set the authors from a list"""
        if isinstance(value, list):
            self._authors = json.dumps(value)
        else:
            self._authors = '[]'
    
    @property
    def key_points(self):
        """Get the key points as a list"""
        if not self._key_points:
            return []
        return json.loads(self._key_points)
    
    @key_points.setter
    def key_points(self, value):
        """Set the key points from a list"""
        if isinstance(value, list):
            self._key_points = json.dumps(value)
        else:
            self._key_points = '[]'
    
    @property
    def takeaways(self):
        """Get the takeaways as a list"""
        if not self._takeaways:
            return []
        return json.loads(self._takeaways)
    
    @takeaways.setter
    def takeaways(self, value):
        """Set the takeaways from a list"""
        if isinstance(value, list):
            self._takeaways = json.dumps(value)
        else:
            self._takeaways = '[]'
    
    @property
    def has_pending_approval(self):
        """Check if the document has a pending approval request"""
        return self.approvals.filter(status='pending').exists()
    
    class Meta:
        ordering = ['-created_at']

class DocumentApproval(models.Model):
    """Model for document approval workflow"""
    STATUS_CHOICES = (
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
    )
    
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name='approvals')
    requested_by = models.ForeignKey(Person, on_delete=models.CASCADE, related_name='document_approval_requests')
    reviewed_by = models.ForeignKey(Person, on_delete=models.SET_NULL, null=True, blank=True, related_name='document_reviews')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    comments = models.TextField(blank=True)
    requested_at = models.DateTimeField(auto_now_add=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    
    def __str__(self):
        return f"Approval for {self.document.title} - {self.get_status_display()}"
    
    class Meta:
        ordering = ['-requested_at']
        verbose_name = "Document Approval"
        verbose_name_plural = "Document Approvals"

# Document Routing and Workflow Models

class DocumentWorkflow(models.Model):
    """Model for defining document approval workflows"""
    WORKFLOW_TYPE_CHOICES = (
        ('series', 'Series (Sequential)'),
        ('parallel', 'Parallel (Concurrent)'),
    )
    
    name = models.CharField(max_length=255, help_text="Name of the workflow")
    description = models.TextField(blank=True, help_text="Description of when to use this workflow")
    workflow_type = models.CharField(max_length=20, choices=WORKFLOW_TYPE_CHOICES, default='series')
    is_active = models.BooleanField(default=True, help_text="Whether this workflow is available for use")
    is_template = models.BooleanField(default=False, help_text="Whether this is a reusable template")
    created_by = models.ForeignKey(Person, on_delete=models.CASCADE, related_name='created_workflows')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return self.name
    
    @property
    def total_steps(self):
        """Get total number of steps in workflow"""
        return self.steps.count()
    
    @property
    def estimated_days(self):
        """Calculate estimated completion time based on step durations"""
        if self.workflow_type == 'series':
            return self.steps.aggregate(total=models.Sum('days_to_complete'))['total'] or 0
        else:
            return self.steps.aggregate(max_days=models.Max('days_to_complete'))['max_days'] or 0
    
    class Meta:
        ordering = ['name']
        verbose_name = "Document Workflow"
        verbose_name_plural = "Document Workflows"

class WorkflowStep(models.Model):
    """Model for individual steps in a workflow with AI action block support"""
    STEP_TYPE_CHOICES = (
        ('review', 'Review'),
        ('approval', 'Approval'),
        ('notification', 'Notification'),
        ('conditional', 'Conditional'),
        ('ai_action', 'AI Action Block'),
        ('document_upload', 'Document Upload'),
    )
    
    workflow = models.ForeignKey(DocumentWorkflow, on_delete=models.CASCADE, related_name='steps')
    name = models.CharField(max_length=255, help_text="Name of this step")
    description = models.TextField(blank=True, help_text="Description of what this step entails")
    step_order = models.PositiveIntegerField(help_text="Order of this step in the workflow")
    step_type = models.CharField(max_length=20, choices=STEP_TYPE_CHOICES, default='approval')
    is_required = models.BooleanField(default=True, help_text="Whether this step is required")
    days_to_complete = models.PositiveIntegerField(default=3, help_text="Expected days to complete this step")
    auto_escalate = models.BooleanField(default=False, help_text="Auto-escalate if deadline is missed")
    escalation_days = models.PositiveIntegerField(default=1, help_text="Days after deadline to escalate")
    
    # Parallel step grouping
    parallel_group = models.CharField(max_length=50, blank=True, help_text="Group ID for parallel steps")
    
    # Approval specific fields
    assignee = models.ForeignKey(
        Person,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='approval_steps',
        help_text="Default assignee for approval steps"
    )

    # Notification specific fields
    notification_recipients = models.JSONField(
        default=list,
        blank=True,
        help_text="List of Person IDs to notify for notification steps"
    )
    notification_subject = models.CharField(max_length=200, blank=True)
    notification_message = models.TextField(blank=True)

    # AI Action Block specific fields
    ai_prompt = models.TextField(blank=True, help_text="AI prompt template for AI action blocks")
    ai_system_prompt = models.TextField(blank=True, help_text="Optional system prompt for AI action blocks")
    ai_context_mapping = models.JSONField(
        default=dict,
        blank=True,
        help_text="JSON mapping of context variables for AI prompts"
    )
    ai_max_tokens = models.PositiveIntegerField(
        default=2000, 
        help_text="Maximum tokens for AI response",
        null=True,
        blank=True
    )
    ai_temperature = models.FloatField(
        default=0.7, 
        help_text="AI sampling temperature (0.0-1.0)",
        null=True,
        blank=True
    )
    
    # Document Upload specific fields
    upload_file_types = models.JSONField(
        default=list,
        blank=True,
        help_text="Allowed file types for document upload steps"
    )
    upload_required = models.BooleanField(
        default=True,
        help_text="Whether file upload is required for this step"
    )
    
    # Conditional logic fields
    condition_logic = models.JSONField(
        default=dict,
        blank=True,
        help_text="JSON configuration for conditional step logic"
    )
    
    def __str__(self):
        return f"{self.workflow.name} - Step {self.step_order}: {self.name}"
    
    @property
    def is_ai_action(self):
        """Check if this is an AI action block"""
        return self.step_type == 'ai_action'
    
    @property
    def is_document_upload(self):
        """Check if this is a document upload step"""
        return self.step_type == 'document_upload'
    
    @property
    def has_conditional_logic(self):
        """Check if this step has conditional logic"""
        return self.step_type == 'conditional' and bool(self.condition_logic)
    
    def validate_ai_prompt(self, context=None):
        """Validate the AI prompt template"""
        if not self.is_ai_action or not self.ai_prompt:
            return {"valid": False, "error": "No AI prompt defined"}
        
        from .llm.executor import get_llm_executor
        executor = get_llm_executor()
        return executor.validate_prompt(self.ai_prompt, context)
    
    class Meta:
        ordering = ['workflow', 'step_order']
        unique_together = ('workflow', 'step_order')
        verbose_name = "Workflow Step"
        verbose_name_plural = "Workflow Steps"

class DocumentWorkflowInstance(models.Model):
    """A single run of a workflow applied to a document.

    This model is the canonical "workflow run": it tracks both the
    human-approval routing lifecycle (via WorkflowAssignment / ApprovalTask)
    AND the automated execution lifecycle (via StepExecutionLog). The former
    ``EnhancedWorkflowExecution`` model was merged into this one so there is a
    single source of truth for a run's status, current step, and context.
    The ``WorkflowRun`` alias (defined below) is the preferred name in new code.
    """
    STATUS_CHOICES = (
        ('pending', 'Pending'),
        ('in_progress', 'In Progress'),
        ('running', 'Running'),
        ('completed', 'Completed'),
        ('rejected', 'Rejected'),
        ('failed', 'Failed'),
        ('cancelled', 'Cancelled'),
    )

    # Statuses that mean the run is no longer active.
    TERMINAL_STATUSES = ('completed', 'rejected', 'failed', 'cancelled')

    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name='workflow_instances')
    workflow = models.ForeignKey(DocumentWorkflow, on_delete=models.CASCADE, related_name='instances')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    current_step = models.ForeignKey(WorkflowStep, on_delete=models.SET_NULL, null=True, blank=True, related_name='current_instances')
    initiated_by = models.ForeignKey(Person, on_delete=models.CASCADE, related_name='initiated_workflows')
    priority = models.CharField(max_length=20, choices=[
        ('low', 'Low'),
        ('normal', 'Normal'),
        ('high', 'High'),
        ('urgent', 'Urgent'),
    ], default='normal')
    due_date = models.DateTimeField(null=True, blank=True, help_text="Overall due date for workflow completion")
    initiated_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    # --- Execution-tracking fields (merged in from EnhancedWorkflowExecution) ---
    current_step_order = models.PositiveIntegerField(
        default=1, help_text="Order of the step the engine is currently on")
    execution_context = models.JSONField(
        default=dict, blank=True, help_text="Accumulated context passed between steps during a run")
    error_message = models.TextField(blank=True)
    started_at = models.DateTimeField(
        null=True, blank=True, help_text="When the execution engine began running this instance")

    def __str__(self):
        return f"{self.document.title} - {self.workflow.name}"

    @property
    def is_overdue(self):
        """Check if workflow is overdue"""
        if self.due_date and self.status not in self.TERMINAL_STATUSES:
            return timezone.now() > self.due_date
        return False

    @property
    def progress_percentage(self):
        """Completion percentage of the run.

        Prefers engine step logs (the execution view of progress) and falls
        back to approval assignments (the human-routing view) when the run
        has not been driven through the execution engine.
        """
        total_steps = self.workflow.steps.count()
        if total_steps and self.step_execution_logs.exists():
            completed_steps = self.step_execution_logs.filter(status='completed').count()
            return int((completed_steps / total_steps) * 100)
        total_assignments = self.assignments.count()
        if total_assignments == 0:
            return 0
        completed_assignments = self.assignments.filter(status__in=['approved', 'rejected']).count()
        return int((completed_assignments / total_assignments) * 100)

    @property
    def duration(self):
        """Duration of the run in seconds (engine started_at -> completed_at)."""
        start = self.started_at
        if not start:
            return 0
        if self.completed_at:
            return (self.completed_at - start).total_seconds()
        if self.status == 'running':
            return (timezone.now() - start).total_seconds()
        return 0

    @property
    def duration_formatted(self):
        """Format duration as HH:MM:SS."""
        seconds = int(self.duration)
        hours, remainder = divmod(seconds, 3600)
        minutes, seconds = divmod(remainder, 60)
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}"

    class Meta:
        ordering = ['-initiated_at']
        verbose_name = "Workflow Run"
        verbose_name_plural = "Workflow Runs"

class WorkflowAssignment(models.Model):
    """Model for tracking individual assignments within a workflow"""
    STATUS_CHOICES = (
        ('pending', 'Pending'),
        ('in_progress', 'In Progress'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
        ('skipped', 'Skipped'),
        ('escalated', 'Escalated'),
    )
    
    workflow_instance = models.ForeignKey(DocumentWorkflowInstance, on_delete=models.CASCADE, related_name='assignments')
    workflow_step = models.ForeignKey(WorkflowStep, on_delete=models.CASCADE, related_name='assignments')
    assigned_to = models.ForeignKey(Person, on_delete=models.CASCADE, related_name='workflow_assignments')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    justification = models.TextField(blank=True, help_text="Reason for approval/rejection")
    
    # Timing
    assigned_at = models.DateTimeField(auto_now_add=True)
    due_date = models.DateTimeField(help_text="Due date for this assignment")
    completed_at = models.DateTimeField(null=True, blank=True)
    
    # Escalation
    escalated_to = models.ForeignKey(Person, on_delete=models.SET_NULL, null=True, blank=True, related_name='escalated_assignments')
    escalation_reason = models.TextField(blank=True)
    
    def __str__(self):
        return f"{self.assigned_to.name} - {self.workflow_step.name} ({self.get_status_display()})"
    
    @property
    def is_overdue(self):
        """Check if assignment is overdue"""
        if self.status in ['approved', 'rejected', 'skipped']:
            return False
        return timezone.now() > self.due_date
    
    @property
    def days_overdue(self):
        """Calculate number of days overdue"""
        if not self.is_overdue:
            return 0
        return (timezone.now() - self.due_date).days
    
    class Meta:
        ordering = ['due_date']
        unique_together = ('workflow_instance', 'workflow_step', 'assigned_to')
        verbose_name = "Workflow Assignment"
        verbose_name_plural = "Workflow Assignments"

class ApprovalTask(models.Model):
    """Model for approval tasks that appear on employee dashboards"""
    STATUS_CHOICES = (
        ('pending', 'Pending'),
        ('in_progress', 'In Progress'),
        ('completed', 'Completed'),
        ('overdue', 'Overdue'),
    )
    
    PRIORITY_CHOICES = (
        ('low', 'Low'),
        ('normal', 'Normal'),
        ('high', 'High'),
        ('urgent', 'Urgent'),
    )
    
    # Link to workflow assignment
    workflow_assignment = models.OneToOneField(WorkflowAssignment, on_delete=models.CASCADE, related_name='approval_task')
    
    # Task details
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    assigned_to = models.ForeignKey(Person, on_delete=models.CASCADE, related_name='approval_tasks')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    priority = models.CharField(max_length=20, choices=PRIORITY_CHOICES, default='normal')

    # Timing
    created_at = models.DateTimeField(auto_now_add=True)
    due_date = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.title} - {self.get_status_display()}"

    @property
    def document(self):
        """The document this approval task relates to"""
        return self.workflow_assignment.workflow_instance.document

    @property
    def is_overdue(self):
        """Check if the task is past its due date and still open"""
        if self.status in ['completed'] or not self.due_date:
            return False
        return timezone.now() > self.due_date

    def mark_completed(self, justification=''):
        """Mark this approval task as completed"""
        self.status = 'completed'
        self.completed_at = timezone.now()
        if justification:
            self.description = f"{self.description}\n\nDecision justification: {justification}".strip()
        self.save()


# Preferred name for a workflow run. DocumentWorkflowInstance was historically
# named for document approvals, but after merging EnhancedWorkflowExecution into
# it the model represents a single run of any workflow. New code should use
# WorkflowRun; the original name is retained for the DB table and back-compat.
WorkflowRun = DocumentWorkflowInstance


# Execution-tracking models (StepExecutionLog, AIActionResult,
# AIPromptTemplate, WorkflowAnalytics) live in
# AIActionResult, AIPromptTemplate, WorkflowAnalytics) live in
# enhanced_workflow_models.py. Importing the module here guarantees Django
# registers those models whenever app.models is loaded.
from . import enhanced_workflow_models  # noqa: E402,F401
