from django.contrib import admin
from .models import Person, Project, Match, Task, Milestone, Deliverable, TaskAssignment, TaskDependency, TaskMatch, WorkLog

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
