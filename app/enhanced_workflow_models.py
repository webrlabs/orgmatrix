import uuid
import json
from django.db import models
from django.utils import timezone
from django.contrib.auth.models import User

from .models import (
    Document, Person, DocumentWorkflow, WorkflowStep, DocumentWorkflowInstance
)


class EnhancedWorkflowExecution(models.Model):
    """
    Represents an execution of a workflow instance, tracking overall progress
    and storing execution context.
    """
    STATUS_CHOICES = (
        ('pending', 'Pending'),
        ('running', 'Running'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
        ('cancelled', 'Cancelled'),
    )

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workflow_instance = models.ForeignKey(
        DocumentWorkflowInstance, 
        on_delete=models.CASCADE,
        related_name='executions'
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    current_step_order = models.PositiveIntegerField(default=1)
    execution_context = models.JSONField(default=dict, blank=True)
    error_message = models.TextField(blank=True)
    started_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        ordering = ['-started_at']
        verbose_name = "Workflow Execution"
        verbose_name_plural = "Workflow Executions"
    
    def __str__(self):
        return f"Execution of {self.workflow_instance} - {self.status}"
    
    @property
    def duration(self):
        """Calculate duration of execution in seconds"""
        if self.completed_at:
            return (self.completed_at - self.started_at).total_seconds()
        elif self.status == 'running':
            return (timezone.now() - self.started_at).total_seconds()
        return 0
    
    @property
    def duration_formatted(self):
        """Format duration as HH:MM:SS"""
        seconds = int(self.duration)
        hours, remainder = divmod(seconds, 3600)
        minutes, seconds = divmod(remainder, 60)
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}"
    
    @property
    def progress_percentage(self):
        """Calculate progress percentage based on completed steps"""
        total_steps = self.workflow_instance.workflow.steps.count()
        if total_steps == 0:
            return 0
        
        completed_steps = self.step_execution_logs.filter(status='completed').count()
        return int((completed_steps / total_steps) * 100)


class StepExecutionLog(models.Model):
    """
    Logs the execution of a single step in a workflow execution.
    """
    STATUS_CHOICES = (
        ('not_started', 'Not Started'),
        ('running', 'Running'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
        ('skipped', 'Skipped'),
    )

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workflow_execution = models.ForeignKey(
        'EnhancedWorkflowExecution', 
        on_delete=models.CASCADE,
        related_name='step_execution_logs'
    )
    step = models.ForeignKey(
        WorkflowStep, 
        on_delete=models.CASCADE,
        related_name='execution_logs'
    )
    step_order = models.PositiveIntegerField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='not_started')
    input_context = models.JSONField(default=dict, blank=True)
    output_result = models.JSONField(default=dict, blank=True)
    error_message = models.TextField(blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        ordering = ['step_order']
        verbose_name = "Step Execution Log"
        verbose_name_plural = "Step Execution Logs"
        unique_together = [('workflow_execution', 'step')]
    
    def __str__(self):
        return f"Step {self.step_order}: {self.step.name} - {self.status}"
    
    @property
    def duration(self):
        """Calculate duration of step execution in seconds"""
        if not self.started_at:
            return 0
        
        if self.completed_at:
            return (self.completed_at - self.started_at).total_seconds()
        elif self.status == 'running':
            return (timezone.now() - self.started_at).total_seconds()
        return 0
    
    @property
    def duration_formatted(self):
        """Format duration as HH:MM:SS"""
        seconds = int(self.duration)
        hours, remainder = divmod(seconds, 3600)
        minutes, seconds = divmod(remainder, 60)
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


class AIActionResult(models.Model):
    """
    Stores the result of an AI action step execution, including the prompt,
    rendered prompt with context, and the result text.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    step_execution = models.OneToOneField(
        StepExecutionLog,
        on_delete=models.CASCADE,
        related_name='ai_action_result',
        null=True,
        blank=True,
        help_text="Null for ad-hoc prompt test results outside a workflow"
    )
    prompt_template = models.TextField()
    rendered_prompt = models.TextField()
    system_prompt = models.TextField(blank=True)
    result_text = models.TextField()
    model_name = models.CharField(max_length=100)
    token_count = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-created_at']
        verbose_name = "AI Action Result"
        verbose_name_plural = "AI Action Results"
    
    def __str__(self):
        return f"AI Result for {self.step_execution}"
    
    @property
    def summary(self):
        """Return a summary of the result text (first 100 chars)"""
        if len(self.result_text) > 100:
            return f"{self.result_text[:100]}..."
        return self.result_text


class AIPromptTemplate(models.Model):
    """
    Stores reusable AI prompt templates that can be used in workflow steps.
    """
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    prompt_template = models.TextField()
    system_prompt = models.TextField(blank=True)
    context_variables = models.JSONField(default=list, blank=True)
    created_by = models.ForeignKey(
        User, 
        on_delete=models.SET_NULL,
        null=True, 
        related_name='created_prompt_templates'
    )
    is_public = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['name']
        verbose_name = "AI Prompt Template"
        verbose_name_plural = "AI Prompt Templates"
    
    def __str__(self):
        return self.name
    
    def save(self, *args, **kwargs):
        """Extract and save context variables from the template"""
        import re
        
        # Find all variables in the template using regex
        variables = re.findall(r'{{(.*?)}}', self.prompt_template)
        self.context_variables = [var.strip() for var in variables]
        
        super().save(*args, **kwargs)


class WorkflowAnalytics(models.Model):
    """
    Stores analytics data for workflow executions.
    """
    workflow = models.OneToOneField(
        DocumentWorkflow, 
        on_delete=models.CASCADE,
        related_name='analytics'
    )
    
    # Execution statistics
    total_executions = models.PositiveIntegerField(default=0)
    completed_executions = models.PositiveIntegerField(default=0)
    failed_executions = models.PositiveIntegerField(default=0)
    cancelled_executions = models.PositiveIntegerField(default=0)
    
    # Time statistics
    avg_execution_time = models.FloatField(default=0)  # in seconds
    min_execution_time = models.FloatField(default=0)  # in seconds
    max_execution_time = models.FloatField(default=0)  # in seconds
    
    # Step statistics
    step_failure_rates = models.JSONField(default=dict, blank=True)
    step_avg_times = models.JSONField(default=dict, blank=True)
    
    # AI usage statistics
    total_ai_tokens = models.PositiveIntegerField(default=0)
    total_ai_requests = models.PositiveIntegerField(default=0)
    
    # Approval statistics
    approval_rate = models.FloatField(default=0)  # percentage
    avg_approval_time = models.FloatField(default=0)  # in seconds
    
    # Last updated
    last_updated = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = "Workflow Analytics"
        verbose_name_plural = "Workflow Analytics"
    
    def __str__(self):
        return f"Analytics for {self.workflow.name}"
    
    def update_statistics(self):
        """
        Update statistics based on executions of this workflow.
        This should be called periodically or after each execution.
        """
        from django.db.models import Avg, Min, Max, Count, F, ExpressionWrapper, fields
        from django.db.models.functions import Cast
        
        # Get all executions for this workflow
        executions = EnhancedWorkflowExecution.objects.filter(
            workflow_instance__workflow=self.workflow
        )
        
        # Count executions by status
        self.total_executions = executions.count()
        self.completed_executions = executions.filter(status='completed').count()
        self.failed_executions = executions.filter(status='failed').count()
        self.cancelled_executions = executions.filter(status='cancelled').count()
        
        # Calculate execution times for completed executions
        completed_execs = executions.filter(
            status='completed',
            completed_at__isnull=False
        ).annotate(
            execution_time=ExpressionWrapper(
                F('completed_at') - F('started_at'),
                output_field=fields.DurationField()
            )
        )
        
        if completed_execs.exists():
            # Convert duration to seconds
            completed_execs = completed_execs.annotate(
                execution_seconds=Cast(
                    ExpressionWrapper(
                        F('execution_time'),
                        output_field=fields.DurationField()
                    ),
                    output_field=fields.FloatField()
                ) / 1000000
            )
            
            # Calculate time statistics
            time_stats = completed_execs.aggregate(
                avg=Avg('execution_seconds'),
                min=Min('execution_seconds'),
                max=Max('execution_seconds')
            )
            
            self.avg_execution_time = time_stats['avg'] or 0
            self.min_execution_time = time_stats['min'] or 0
            self.max_execution_time = time_stats['max'] or 0
        
        # Calculate step failure rates and average times
        step_logs = StepExecutionLog.objects.filter(
            workflow_execution__in=executions
        )
        
        step_stats = {}
        steps = self.workflow.steps.all()
        
        for step in steps:
            step_key = str(step.id)
            step_logs_for_step = step_logs.filter(step=step)
            
            total = step_logs_for_step.count()
            if total == 0:
                continue
                
            failed = step_logs_for_step.filter(status='failed').count()
            failure_rate = (failed / total) * 100 if total > 0 else 0
            
            # Calculate average time for completed steps
            completed_steps = step_logs_for_step.filter(
                status='completed',
                started_at__isnull=False,
                completed_at__isnull=False
            ).annotate(
                duration=ExpressionWrapper(
                    F('completed_at') - F('started_at'),
                    output_field=fields.DurationField()
                )
            )
            
            avg_time = 0
            if completed_steps.exists():
                # Convert duration to seconds
                completed_steps = completed_steps.annotate(
                    duration_seconds=Cast(
                        ExpressionWrapper(
                            F('duration'),
                            output_field=fields.DurationField()
                        ),
                        output_field=fields.FloatField()
                    ) / 1000000
                )
                
                avg_time = completed_steps.aggregate(avg=Avg('duration_seconds'))['avg'] or 0
            
            step_stats[step_key] = {
                'name': step.name,
                'failure_rate': failure_rate,
                'avg_time': avg_time
            }
        
        self.step_failure_rates = step_stats
        
        # Calculate AI usage statistics
        ai_results = AIActionResult.objects.filter(
            step_execution__workflow_execution__in=executions
        )
        
        self.total_ai_requests = ai_results.count()
        self.total_ai_tokens = ai_results.aggregate(
            total=models.Sum('token_count')
        )['total'] or 0
        
        # Calculate approval statistics
        from .models import WorkflowAssignment
        
        assignments = WorkflowAssignment.objects.filter(
            workflow_instance__workflow=self.workflow
        )
        
        total_completed = assignments.filter(
            status__in=['approved', 'rejected']
        ).count()
        
        approved = assignments.filter(status='approved').count()
        
        if total_completed > 0:
            self.approval_rate = (approved / total_completed) * 100
        
        # Calculate average approval time
        completed_assignments = assignments.filter(
            status__in=['approved', 'rejected'],
            assigned_at__isnull=False,
            completed_at__isnull=False
        ).annotate(
            duration=ExpressionWrapper(
                F('completed_at') - F('assigned_at'),
                output_field=fields.DurationField()
            )
        )
        
        if completed_assignments.exists():
            # Convert duration to seconds
            completed_assignments = completed_assignments.annotate(
                duration_seconds=Cast(
                    ExpressionWrapper(
                        F('duration'),
                        output_field=fields.DurationField()
                    ),
                    output_field=fields.FloatField()
                ) / 1000000
            )
            
            self.avg_approval_time = completed_assignments.aggregate(
                avg=Avg('duration_seconds')
            )['avg'] or 0

        self.save()
