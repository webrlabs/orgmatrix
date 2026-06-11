from django import forms
from django.utils import timezone
from datetime import timedelta

from .models import (
    Person, DocumentWorkflow, WorkflowStep, DocumentWorkflowInstance, 
    WorkflowAssignment, ApprovalTask, Document
)

class DocumentWorkflowForm(forms.ModelForm):
    """Form for creating and editing document workflows"""
    class Meta:
        model = DocumentWorkflow
        fields = ['name', 'description', 'workflow_type', 'is_active', 'is_template']
        widgets = {
            'description': forms.Textarea(attrs={'rows': 3}),
        }
    
    def __init__(self, *args, **kwargs):
        self.created_by = kwargs.pop('created_by', None)
        super().__init__(*args, **kwargs)
        # Builder workflows run on the execution engine, which executes steps
        # strictly in step_order. Only offer 'series' so we don't advertise
        # concurrent execution the engine doesn't perform.
        self.fields['workflow_type'].choices = [('series', 'Series (Sequential)')]
        self.fields['workflow_type'].initial = 'series'
        self.fields['workflow_type'].help_text = (
            "Steps run sequentially in order. (Concurrent multi-approver routing "
            "is available via 'Route document for approval'.)"
        )

    def save(self, commit=True):
        workflow = super().save(commit=False)
        if self.created_by and not workflow.pk:  # Only set on creation
            workflow.created_by = self.created_by
        if commit:
            workflow.save()
        return workflow

class WorkflowStepForm(forms.ModelForm):
    """Form for creating and editing workflow steps"""
    class Meta:
        model = WorkflowStep
        fields = [
            'name', 'description', 'step_order', 'step_type', 'is_required',
            'days_to_complete', 'auto_escalate', 'escalation_days', 'parallel_group'
        ]
        widgets = {
            'description': forms.Textarea(attrs={'rows': 2}),
            'step_order': forms.NumberInput(attrs={'min': 1}),
            'days_to_complete': forms.NumberInput(attrs={'min': 1, 'max': 30}),
            'escalation_days': forms.NumberInput(attrs={'min': 1, 'max': 7}),
        }
    
    def __init__(self, *args, **kwargs):
        workflow = kwargs.pop('workflow', None)
        super().__init__(*args, **kwargs)
        
        if workflow:
            self.fields['workflow'] = forms.ModelChoiceField(
                queryset=DocumentWorkflow.objects.filter(pk=workflow.pk),
                initial=workflow,
                widget=forms.HiddenInput()
            )

class ApprovalTaskForm(forms.ModelForm):
    """Form for handling approval tasks"""
    justification = forms.CharField(
        widget=forms.Textarea(attrs={'rows': 3}),
        help_text='Please provide a reason for your decision',
        required=False
    )
    
    class Meta:
        model = ApprovalTask
        fields = ['justification']
    
    def __init__(self, *args, **kwargs):
        self.action = kwargs.pop('action', 'approve')  # 'approve' or 'reject'
        super().__init__(*args, **kwargs)
        
        if self.action == 'reject':
            self.fields['justification'].required = True
            self.fields['justification'].help_text = 'Please provide a reason for rejection'
    
    def save(self, commit=True):
        task = self.instance
        justification = self.cleaned_data.get('justification', '')
        assignment = task.workflow_assignment
        approved = self.action == 'approve'

        if commit:
            # If this instance is driven by the execution engine, let the
            # engine record the decision and advance the workflow.
            from .enhanced_workflow_models import EnhancedWorkflowExecution
            execution = EnhancedWorkflowExecution.objects.filter(
                workflow_instance=assignment.workflow_instance,
                status='running'
            ).first()

            if execution:
                from .workflow_engine import WorkflowExecutionEngine
                engine = WorkflowExecutionEngine(
                    workflow_instance_id=assignment.workflow_instance.id
                )
                engine.execution = execution
                engine.handle_approval_result(
                    assignment_id=assignment.id,
                    approved=approved,
                    comments=justification
                )
                task.mark_completed(justification)
            else:
                assignment.status = 'approved' if approved else 'rejected'
                assignment.justification = justification
                assignment.completed_at = timezone.now()
                assignment.save()
                task.mark_completed(justification)
                self._advance_workflow_if_needed(assignment)

        return task
    
    def _advance_workflow_if_needed(self, assignment):
        """Check if workflow should advance to the next step"""
        instance = assignment.workflow_instance
        workflow = instance.workflow
        current_step = assignment.workflow_step
        
        if workflow.workflow_type == 'series' and assignment.status == 'approved':
            # For series workflows, advance to next step if current step is approved
            next_step = workflow.steps.filter(step_order=current_step.step_order + 1).first()
            if next_step:
                # Prefer the step's configured assignee, falling back to the
                # document uploader so the workflow never stalls unassigned.
                next_approver = next_step.assignee or instance.document.uploader

                if next_approver:
                    due_date = timezone.now() + timedelta(days=next_step.days_to_complete)
                    next_assignment = WorkflowAssignment.objects.create(
                        workflow_instance=instance,
                        workflow_step=next_step,
                        assigned_to=next_approver,
                        due_date=due_date
                    )
                    ApprovalTask.objects.create(
                        workflow_assignment=next_assignment,
                        title=f"Review: {instance.document.title}",
                        description=f"Please review and approve/reject the document: {instance.document.title}",
                        assigned_to=next_approver,
                        priority=instance.priority,
                        due_date=due_date
                    )
        
        # Check if workflow is complete
        pending_assignments = instance.assignments.filter(status='pending')
        if not pending_assignments.exists():
            # All assignments complete
            all_approved = instance.assignments.filter(status='approved').count() == instance.assignments.count()
            if all_approved:
                instance.status = 'completed'
                instance.document.status = 'approved'
            else:
                instance.status = 'rejected'
                instance.document.status = 'rejected'
            
            instance.completed_at = timezone.now()
            instance.save()
            instance.document.save()

class QuickWorkflowForm(forms.Form):
    """Quick form for simple document routing"""
    ROUTING_CHOICES = [
        ('series', 'Series (Sequential) - Approvers review one after another'),
        ('parallel', 'Parallel (Concurrent) - All approvers review simultaneously'),
    ]
    
    approvers = forms.ModelMultipleChoiceField(
        queryset=Person.objects.all().order_by('name'),
        widget=forms.CheckboxSelectMultiple,
        help_text='Select people to route this document to for approval'
    )
    
    routing_type = forms.ChoiceField(
        choices=ROUTING_CHOICES,
        initial='parallel',
        widget=forms.RadioSelect
    )
    
    priority = forms.ChoiceField(
        choices=[
            ('low', 'Low'),
            ('normal', 'Normal'),
            ('high', 'High'),
            ('urgent', 'Urgent'),
        ],
        initial='normal'
    )
    
    days_to_complete = forms.IntegerField(
        initial=3,
        min_value=1,
        max_value=30,
        help_text='Number of days each approver has to complete their review'
    )
    
    comments = forms.CharField(
        widget=forms.Textarea(attrs={'rows': 3}),
        required=False,
        help_text='Optional message to include with the approval request'
    )
    
    def __init__(self, *args, **kwargs):
        self.document = kwargs.pop('document', None)
        self.initiated_by = kwargs.pop('initiated_by', None)
        super().__init__(*args, **kwargs)
    
    def save(self):
        """Create a simple workflow and initiate it"""
        if not self.document or not self.initiated_by:
            return None
        
        # Create a temporary workflow
        workflow_name = f"Quick Approval - {self.document.title[:50]}"
        workflow = DocumentWorkflow.objects.create(
            name=workflow_name,
            description=f"Quick approval workflow for {self.document.title}",
            workflow_type=self.cleaned_data['routing_type'],
            is_active=False,  # This is a one-time workflow
            is_template=False,
            created_by=self.initiated_by
        )
        
        # Create a single step
        step = WorkflowStep.objects.create(
            workflow=workflow,
            name="Review and Approve",
            description="Review the document and provide approval or rejection",
            step_order=1,
            step_type='approval',
            is_required=True,
            days_to_complete=self.cleaned_data['days_to_complete']
        )
        
        # Create workflow instance
        due_date = timezone.now() + timedelta(days=self.cleaned_data['days_to_complete'])
        instance = DocumentWorkflowInstance.objects.create(
            document=self.document,
            workflow=workflow,
            initiated_by=self.initiated_by,
            priority=self.cleaned_data['priority'],
            due_date=due_date
        )
        
        # Create assignments and tasks
        approvers = self.cleaned_data['approvers']
        comments = self.cleaned_data.get('comments', '')
        
        for approver in approvers:
            assignment = WorkflowAssignment.objects.create(
                workflow_instance=instance,
                workflow_step=step,
                assigned_to=approver,
                due_date=due_date
            )
            
            task_description = f"Please review and approve/reject the document: {self.document.title}"
            if comments:
                task_description += f"\n\nMessage from {self.initiated_by.name}: {comments}"
            
            ApprovalTask.objects.create(
                workflow_assignment=assignment,
                title=f"Review: {self.document.title}",
                description=task_description,
                assigned_to=approver,
                priority=self.cleaned_data['priority'],
                due_date=due_date
            )
        
        # Update document status
        self.document.status = 'pending_approval'
        self.document.save()
        
        return instance
