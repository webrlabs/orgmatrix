from django.contrib import admin
from .models import (
    Person, Project, Match, Task, Milestone, Deliverable, 
    TaskAssignment, TaskDependency, TaskMatch, WorkLog,
    DocumentTag, Document, DocumentApproval
)

@admin.register(Person)
class PersonAdmin(admin.ModelAdmin):
    list_display = ('name', 'email', 'created_at')
    search_fields = ('name', 'email', 'skills')
    list_filter = ('created_at',)
    readonly_fields = ('created_at', 'updated_at')

@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ('title', 'start_date', 'end_date', 'created_at')
    search_fields = ('title', 'description', 'required_skills')
    list_filter = ('created_at', 'start_date', 'end_date')
    readonly_fields = ('created_at', 'updated_at')

@admin.register(Match)
class MatchAdmin(admin.ModelAdmin):
    list_display = ('person', 'project', 'score', 'created_at')
    list_filter = ('created_at', 'score')
    search_fields = ('person__name', 'project__title')
    readonly_fields = ('created_at',)

@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = ('title', 'project', 'status', 'assigned_to', 'get_total_hours', 'start_date', 'end_date', 'is_overdue')
    list_filter = ('status', 'start_date', 'end_date', 'project')
    search_fields = ('title', 'description', 'project__title', 'assigned_to__name')
    readonly_fields = ('created_at', 'updated_at')
    
    def get_total_hours(self, obj):
        """Get total hours allocated to the task"""
        return sum(assignment.hours_allocated for assignment in obj.assignments.all())
    
    get_total_hours.short_description = 'Total Hours'

@admin.register(Milestone)
class MilestoneAdmin(admin.ModelAdmin):
    list_display = ('title', 'project', 'date', 'completed', 'is_overdue')
    list_filter = ('completed', 'date', 'project')
    search_fields = ('title', 'description', 'project__title')
    readonly_fields = ('created_at', 'updated_at')

@admin.register(Deliverable)
class DeliverableAdmin(admin.ModelAdmin):
    list_display = ('title', 'project', 'due_date', 'delivered', 'is_overdue')
    list_filter = ('delivered', 'due_date', 'project')
    search_fields = ('title', 'description', 'project__title')
    readonly_fields = ('created_at', 'updated_at')

@admin.register(TaskAssignment)
class TaskAssignmentAdmin(admin.ModelAdmin):
    list_display = ('task', 'person', 'hours_allocated', 'created_at')
    list_filter = ('created_at', 'task__project')
    search_fields = ('task__title', 'person__name')
    readonly_fields = ('created_at', 'updated_at')

@admin.register(TaskDependency)
class TaskDependencyAdmin(admin.ModelAdmin):
    list_display = ('task', 'depends_on', 'created_at')
    list_filter = ('created_at', 'task__project')
    search_fields = ('task__title', 'depends_on__title')
    readonly_fields = ('created_at',)

@admin.register(TaskMatch)
class TaskMatchAdmin(admin.ModelAdmin):
    list_display = ('person', 'task', 'score', 'created_at')
    list_filter = ('created_at', 'score')
    search_fields = ('person__name', 'task__title')
    readonly_fields = ('created_at',)

@admin.register(WorkLog)
class WorkLogAdmin(admin.ModelAdmin):
    list_display = ('task_assignment', 'get_person', 'get_task', 'date', 'hours_worked', 'created_at')
    list_filter = ('date', 'task_assignment__task__status', 'task_assignment__task__project')
    search_fields = ('task_assignment__person__name', 'task_assignment__task__title', 'notes')
    readonly_fields = ('created_at', 'updated_at')
    
    def get_person(self, obj):
        return obj.task_assignment.person.name
    
    def get_task(self, obj):
        return obj.task_assignment.task.title
    
    get_person.short_description = 'Person'
    get_task.short_description = 'Task'

# Knowledge Management Admin

@admin.register(DocumentTag)
class DocumentTagAdmin(admin.ModelAdmin):
    list_display = ('name', 'description', 'created_at')
    search_fields = ('name', 'description')
    readonly_fields = ('created_at',)

@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = ('title', 'document_type', 'project', 'uploader', 'status', 'created_at')
    list_filter = ('status', 'document_type', 'project', 'created_at', 'tags')
    search_fields = ('title', 'description', 'keywords', 'uploader__name')
    readonly_fields = ('created_at', 'updated_at')
    filter_horizontal = ('tags',)
    fieldsets = (
        (None, {
            'fields': ('title', 'description', 'file', 'uploader', 'status')
        }),
        ('Classification', {
            'fields': ('document_type', 'version', 'tags', 'keywords')
        }),
        ('Related Items', {
            'fields': ('project', 'task', 'milestone')
        }),
        ('Metadata', {
            'fields': ('created_at', 'updated_at')
        }),
    )

@admin.register(DocumentApproval)
class DocumentApprovalAdmin(admin.ModelAdmin):
    list_display = ('document', 'requested_by', 'reviewed_by', 'status', 'requested_at', 'reviewed_at')
    list_filter = ('status', 'requested_at', 'reviewed_at')
    search_fields = ('document__title', 'requested_by__name', 'reviewed_by__name', 'comments')
    readonly_fields = ('requested_at',)
    fieldsets = (
        (None, {
            'fields': ('document', 'requested_by', 'reviewed_by', 'status')
        }),
        ('Review Details', {
            'fields': ('comments', 'requested_at', 'reviewed_at')
        }),
    )

# Workflow models

from .models import (
    DocumentWorkflow, WorkflowStep, DocumentWorkflowInstance,
    WorkflowAssignment, ApprovalTask,
)
from .enhanced_workflow_models import (
    EnhancedWorkflowExecution, StepExecutionLog, AIActionResult,
    AIPromptTemplate, WorkflowAnalytics,
)

class WorkflowStepInline(admin.TabularInline):
    model = WorkflowStep
    extra = 0
    fields = ('step_order', 'name', 'step_type', 'is_required', 'days_to_complete')

@admin.register(DocumentWorkflow)
class DocumentWorkflowAdmin(admin.ModelAdmin):
    list_display = ('name', 'workflow_type', 'is_active', 'is_template', 'created_by', 'created_at')
    list_filter = ('workflow_type', 'is_active', 'is_template')
    search_fields = ('name', 'description')
    inlines = [WorkflowStepInline]

@admin.register(WorkflowStep)
class WorkflowStepAdmin(admin.ModelAdmin):
    list_display = ('workflow', 'step_order', 'name', 'step_type', 'is_required', 'days_to_complete')
    list_filter = ('step_type', 'is_required')
    search_fields = ('name', 'workflow__name')

@admin.register(DocumentWorkflowInstance)
class DocumentWorkflowInstanceAdmin(admin.ModelAdmin):
    list_display = ('document', 'workflow', 'status', 'priority', 'initiated_by', 'initiated_at', 'completed_at')
    list_filter = ('status', 'priority')
    search_fields = ('document__title', 'workflow__name')
    readonly_fields = ('initiated_at',)

@admin.register(WorkflowAssignment)
class WorkflowAssignmentAdmin(admin.ModelAdmin):
    list_display = ('workflow_instance', 'workflow_step', 'assigned_to', 'status', 'due_date', 'completed_at')
    list_filter = ('status',)
    search_fields = ('assigned_to__name', 'workflow_step__name')
    readonly_fields = ('assigned_at',)

@admin.register(ApprovalTask)
class ApprovalTaskAdmin(admin.ModelAdmin):
    list_display = ('title', 'assigned_to', 'status', 'priority', 'due_date', 'created_at')
    list_filter = ('status', 'priority')
    search_fields = ('title', 'assigned_to__name')
    readonly_fields = ('created_at',)

@admin.register(EnhancedWorkflowExecution)
class EnhancedWorkflowExecutionAdmin(admin.ModelAdmin):
    list_display = ('id', 'workflow_instance', 'status', 'current_step_order', 'started_at', 'completed_at')
    list_filter = ('status',)
    readonly_fields = ('started_at',)

@admin.register(StepExecutionLog)
class StepExecutionLogAdmin(admin.ModelAdmin):
    list_display = ('workflow_execution', 'step_order', 'step', 'status', 'started_at', 'completed_at')
    list_filter = ('status',)

@admin.register(AIActionResult)
class AIActionResultAdmin(admin.ModelAdmin):
    list_display = ('id', 'step_execution', 'model_name', 'token_count', 'created_at')
    list_filter = ('model_name',)
    readonly_fields = ('created_at',)

@admin.register(AIPromptTemplate)
class AIPromptTemplateAdmin(admin.ModelAdmin):
    list_display = ('name', 'created_by', 'is_public', 'created_at', 'updated_at')
    list_filter = ('is_public',)
    search_fields = ('name', 'description', 'prompt_template')

@admin.register(WorkflowAnalytics)
class WorkflowAnalyticsAdmin(admin.ModelAdmin):
    list_display = ('workflow', 'total_executions', 'completed_executions', 'failed_executions', 'last_updated')
    readonly_fields = ('last_updated',)
