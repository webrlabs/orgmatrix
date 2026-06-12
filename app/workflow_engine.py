import json
import logging
import traceback
from typing import Dict, Any, Optional, List, Union
from datetime import datetime, timedelta

from django.db import transaction
from django.utils import timezone
from django.core.exceptions import ObjectDoesNotExist
from django.core.mail import send_mail
from django.conf import settings
from django.urls import reverse
from django.contrib.auth.models import User

from .models import (
    DocumentWorkflowInstance, WorkflowStep, Document, Person, WorkflowAssignment,
    ApprovalTask
)
from .enhanced_workflow_models import (
    StepExecutionLog, AIActionResult, WorkflowAnalytics
)
from .llm.executor import get_llm_executor

# Set up logging
logger = logging.getLogger(__name__)

class WorkflowExecutionEngine:
    """
    Engine for executing workflows and tracking their progress.
    This class handles the execution of workflow steps, context propagation,
    and tracking of execution logs.
    """
    
    def __init__(self, workflow_instance_id: int):
        """
        Initialize the workflow execution engine.
        
        Args:
            workflow_instance_id: ID of the DocumentWorkflowInstance to execute
        """
        self.workflow_instance_id = workflow_instance_id
        self.workflow_instance = DocumentWorkflowInstance.objects.get(id=workflow_instance_id)
        self.workflow = self.workflow_instance.workflow
        self.document = self.workflow_instance.document
        # The workflow instance IS the run after the EnhancedWorkflowExecution
        # merge. Keep ``self.execution`` as an alias to the same object so the
        # rest of the engine (and methods invoked on a freshly-constructed
        # engine, e.g. approvals/uploads) operate on a populated run.
        self.execution = self.workflow_instance
        self.current_step = None
        self.execution_context = self.workflow_instance.execution_context or {}

    def start_execution(self) -> DocumentWorkflowInstance:
        """
        Start a new execution of the workflow run.

        Returns:
            The DocumentWorkflowInstance (the run) being executed
        """
        # The engine executes steps strictly in step_order. The data model
        # advertises 'parallel' and 'mixed' workflow_types, but no concurrent
        # fan-out is implemented here. Rather than silently pretend a workflow
        # ran in parallel, we execute it sequentially (a valid, complete
        # ordering of any step set) and record a clear notice so operators are
        # not misled. Removing the unimplemented choices from the create form
        # lives in app/workflow_forms.py / app/models.py, which are outside
        # this engine's ownership; this guard keeps runtime behaviour honest.
        if getattr(self.workflow, 'workflow_type', 'series') != 'series':
            logger.warning(
                f"Workflow {self.workflow.id} ({self.workflow.name}) declares "
                f"workflow_type='{self.workflow.workflow_type}', but the "
                f"execution engine runs steps sequentially. Executing in "
                f"step_order; no true parallel fan-out is performed."
            )

        with transaction.atomic():
            # Initialize the run's execution-tracking fields on the instance.
            self.execution = self.workflow_instance
            self.execution.status = 'pending'
            self.execution.current_step_order = 1
            self.execution.execution_context = {}
            self.execution.error_message = ''
            self.execution.started_at = timezone.now()
            self.execution.completed_at = None
            self.execution.save()

            # Initialize execution context with document and workflow info
            self.execution_context = {
                'document': {
                    'id': self.document.id,
                    'title': self.document.title,
                    'description': self.document.description,
                    'content': self.document.content if hasattr(self.document, 'content') else "",
                    'file_url': self.document.file.url if hasattr(self.document, 'file') and self.document.file else "",
                    'created_at': self.document.created_at.isoformat(),
                    'status': self.document.status,
                },
                'workflow': {
                    'id': self.workflow.id,
                    'name': self.workflow.name,
                    'description': self.workflow.description,
                },
                'execution': {
                    'id': str(self.execution.id),
                    'started_at': self.execution.started_at.isoformat(),
                }
            }
            
            # Add any document metadata if it exists
            if hasattr(self.document, 'metadata') and self.document.metadata:
                self.execution_context['document']['metadata'] = self.document.metadata
                
            # Save the initial context
            self.execution.execution_context = self.execution_context
            self.execution.save()
            
            # Create step execution logs for all steps
            steps = self.workflow.steps.all().order_by('step_order')
            for step in steps:
                StepExecutionLog.objects.create(
                    workflow_instance=self.execution,
                    step=step,
                    step_order=step.step_order,
                    status='not_started'
                )
            
            # Update workflow instance status
            self.workflow_instance.status = 'in_progress'
            self.workflow_instance.save()
            
            # Start execution
            self.execution.status = 'running'
            self.execution.save()
            
            # Run the first step
            self._execute_next_step()
            
        return self.execution
    
    def _execute_next_step(self) -> Optional[StepExecutionLog]:
        """
        Execute the next step in the workflow based on the current_step_order.
        
        Returns:
            The StepExecutionLog for the executed step, or None if no more steps
        """
        # Reload the run to get the latest persisted context. refresh_from_db
        # keeps self.execution and self.workflow_instance as the same object.
        self.execution.refresh_from_db()
        self.execution_context = self.execution.execution_context
        
        # Get the next step to execute
        try:
            step_log = StepExecutionLog.objects.get(
                workflow_instance=self.execution,
                step_order=self.execution.current_step_order,
                status__in=['not_started', 'failed']  # Allow retrying failed steps
            )
        except ObjectDoesNotExist:
            # No more steps to execute or step not found
            logger.info(f"No more steps to execute for workflow {self.workflow.id}")
            self._complete_execution()
            return None
        
        # Mark the step as running
        step_log.status = 'running'
        step_log.started_at = timezone.now()
        step_log.save()
        
        # Store reference to current step
        self.current_step = step_log.step
        
        # Execute the step based on its type
        try:
            if self.current_step.step_type == 'ai_action':
                self._execute_ai_step(step_log)
            elif self.current_step.step_type == 'approval':
                self._execute_approval_step(step_log)
            elif self.current_step.step_type == 'document_upload':
                self._execute_document_upload_step(step_log)
            elif self.current_step.step_type == 'notification':
                self._execute_notification_step(step_log)
            elif self.current_step.step_type == 'conditional':
                self._execute_conditional_step(step_log)
            else:
                logger.error(f"Unknown step type: {self.current_step.step_type}")
                step_log.status = 'failed'
                step_log.error_message = f"Unknown step type: {self.current_step.step_type}"
                step_log.completed_at = timezone.now()
                step_log.save()
                
                # Continue to the next step if this one fails
                self.execution.current_step_order += 1
                self.execution.save()
                return self._execute_next_step()
                
        except Exception as e:
            # Log the error and mark the step as failed
            logger.error(f"Error executing step {self.current_step.id}: {str(e)}")
            logger.error(traceback.format_exc())
            step_log.status = 'failed'
            step_log.error_message = f"Error: {str(e)}"
            step_log.completed_at = timezone.now()
            step_log.save()
            
            # If the step is required, mark the execution as failed
            if self.current_step.is_required:
                self.execution.status = 'failed'
                self.execution.error_message = f"Required step {self.current_step.name} failed: {str(e)}"
                self.execution.completed_at = timezone.now()
                self.execution.save()
            else:
                # Continue to the next step if this one fails
                self.execution.current_step_order += 1
                self.execution.save()
                return self._execute_next_step()
        
        return step_log
    
    def _execute_ai_step(self, step_log: StepExecutionLog) -> None:
        """
        Execute an AI action step.
        
        Args:
            step_log: The StepExecutionLog for the current step
        """
        # Get the prompt and context mapping from the step
        prompt_template = self.current_step.ai_prompt
        system_prompt = getattr(self.current_step, 'ai_system_prompt', None)
        max_tokens = getattr(self.current_step, 'ai_max_tokens', 2000)
        temperature = getattr(self.current_step, 'ai_temperature', 0.7)
        
        # Prepare input context for the step
        step_input_context = self.execution_context.copy()
        
        # Add context from any context mapping defined in the step
        context_mapping = getattr(self.current_step, 'ai_context_mapping', {})
        if context_mapping:
            for key, value in context_mapping.items():
                # Handle references to previous step outputs
                if isinstance(value, str) and value.startswith('step_'):
                    step_id = value.split('_')[1]
                    try:
                        prev_step_log = StepExecutionLog.objects.get(
                            workflow_instance=self.execution,
                            step__id=step_id,
                            status='completed'
                        )
                        if 'output' in prev_step_log.output_result:
                            step_input_context[key] = prev_step_log.output_result['output']
                    except ObjectDoesNotExist:
                        logger.warning(f"Referenced step {step_id} not found or not completed")
                else:
                    step_input_context[key] = value
        
        # Save the input context
        step_log.input_context = step_input_context
        step_log.save()
        
        # Get the LLM executor
        executor = get_llm_executor()
        
        # Render the prompt with the context
        rendered_prompt = executor.render_prompt_with_context(prompt_template, step_input_context)
        
        # Execute the prompt
        result = executor.execute_prompt(
            prompt=rendered_prompt,
            system_prompt=system_prompt,
            max_tokens=max_tokens,
            temperature=temperature
        )

        # Handle a failed LLM call. We must NOT store the error string as a
        # successful output or advance the workflow as if the step completed.
        if result.get("error"):
            error_message = result.get("error_message") or "AI action failed"
            logger.error(
                f"AI step {self.current_step.id} ({self.current_step.name}) failed: "
                f"{error_message}"
            )

            # Mark the step itself as failed with the underlying reason.
            step_log.status = 'failed'
            step_log.error_message = error_message
            step_log.output_result = {
                'error': True,
                'error_message': error_message,
                'model_name': result.get("model", "unknown"),
                'execution_time': result.get("execution_time", 0),
            }
            step_log.completed_at = timezone.now()
            step_log.save()

            # Apply the same required-vs-optional failure handling the engine
            # uses elsewhere (see _execute_next_step).
            if self.current_step.is_required:
                logger.error(
                    f"Required AI step {self.current_step.name} failed; "
                    f"marking execution {self.execution.id} as failed."
                )
                self.execution.status = 'failed'
                self.execution.error_message = (
                    f"Required step {self.current_step.name} failed: {error_message}"
                )
                self.execution.completed_at = timezone.now()
                self.execution.save()
            else:
                logger.warning(
                    f"Optional AI step {self.current_step.name} failed; "
                    f"skipping to the next step."
                )
                self.execution.current_step_order += 1
                self.execution.save()
                self._execute_next_step()

            # Do not fall through to the success path.
            return

        # Create AI action result
        ai_result = AIActionResult.objects.create(
            step_execution=step_log,
            prompt_template=prompt_template,
            rendered_prompt=rendered_prompt,
            system_prompt=system_prompt or "",
            result_text=result.get("text", ""),
            model_name=result.get("model", "unknown"),
            token_count=result.get("tokens", 0)
        )
        
        # Update step execution log
        step_log.output_result = {
            'output': result.get("text", ""),
            'execution_time': result.get("execution_time", 0),
            'token_count': result.get("tokens", 0),
            'model_name': result.get("model", "unknown")
        }
        step_log.status = 'completed'
        step_log.completed_at = timezone.now()
        step_log.save()

        logger.info(
            f"AI step {self.current_step.id} ({self.current_step.name}) completed "
            f"successfully using model {result.get('model', 'unknown')} "
            f"({result.get('tokens', 0)} tokens)."
        )

        # Update execution context with the step result
        self.execution_context[f'step_{self.current_step.id}'] = {
            'output': result.get("text", ""),
            'name': self.current_step.name,
            'completed_at': step_log.completed_at.isoformat() if step_log.completed_at else None
        }
        self.execution.execution_context = self.execution_context
        
        # Move to the next step
        self.execution.current_step_order += 1
        self.execution.save()
        
        # Execute the next step
        self._execute_next_step()
    
    def _execute_approval_step(self, step_log: StepExecutionLog) -> None:
        """
        Execute an approval step by creating an approval assignment.
        
        Args:
            step_log: The StepExecutionLog for the current step
        """
        # Use the step's configured assignee, defaulting to the document
        # owner or workflow initiator so the step is never unassigned.
        assignee = (
            self.current_step.assignee
            or self.document.uploader
            or self.workflow_instance.initiated_by
        )

        # Create a workflow assignment
        due_date = timezone.now() + timedelta(days=self.current_step.days_to_complete or 3)
        assignment = WorkflowAssignment.objects.create(
            workflow_instance=self.workflow_instance,
            workflow_step=self.current_step,
            assigned_to=assignee,
            status='pending',
            due_date=due_date
        )

        # Create the dashboard-facing approval task so the assignment shows
        # up in approval task lists and on the employee dashboard.
        ApprovalTask.objects.create(
            workflow_assignment=assignment,
            title=f"Review: {self.document.title}",
            description=(
                f"Please review and approve/reject the document "
                f"\"{self.document.title}\" (workflow: {self.workflow.name}, "
                f"step: {self.current_step.name})."
            ),
            assigned_to=assignee,
            priority=self.workflow_instance.priority,
            due_date=due_date
        )

        # Update step execution log
        step_log.output_result = {
            'assignment_id': assignment.id,
            'assigned_to': assignee.name if assignee else 'Unknown',
            'due_date': assignment.due_date.isoformat()
        }
        step_log.save()
        
        # Update execution context
        self.execution_context[f'step_{self.current_step.id}'] = {
            'name': self.current_step.name,
            'assignment_id': assignment.id,
            'assigned_to': assignee.name if assignee else 'Unknown',
            'status': 'pending',
            'started_at': step_log.started_at.isoformat() if step_log.started_at else None
        }
        self.execution.execution_context = self.execution_context
        self.execution.save()
        
        # Send notification email if possible
        if assignee and hasattr(assignee, 'user') and assignee.user and assignee.user.email:
            self._send_approval_notification(assignment, assignee.user)
    
    def _execute_document_upload_step(self, step_log: StepExecutionLog) -> None:
        """
        Execute a document upload step by creating a placeholder for a document to be uploaded.
        
        Args:
            step_log: The StepExecutionLog for the current step
        """
        # Update step execution log to show it's waiting for upload
        step_log.output_result = {
            'status': 'waiting_for_upload',
            'allowed_file_types': getattr(self.current_step, 'upload_file_types', ['.pdf', '.docx', '.txt']),
            'is_required': getattr(self.current_step, 'upload_required', True)
        }
        step_log.save()
        
        # Update execution context
        self.execution_context[f'step_{self.current_step.id}'] = {
            'name': self.current_step.name,
            'status': 'waiting_for_upload',
            'started_at': step_log.started_at.isoformat() if step_log.started_at else None
        }
        self.execution.execution_context = self.execution_context
        self.execution.save()
        
        # For document upload steps, we don't proceed automatically
        # The user needs to upload a document through the UI
        # The workflow will be resumed by a view after the upload
    
    def _execute_notification_step(self, step_log: StepExecutionLog) -> None:
        """
        Execute a notification step by sending emails or other notifications.
        
        Args:
            step_log: The StepExecutionLog for the current step
        """
        # Get notification details
        recipients = getattr(self.current_step, 'notification_recipients', [])
        message_template = getattr(self.current_step, 'notification_message', '')
        subject_template = getattr(self.current_step, 'notification_subject', 'Workflow Notification')
        
        # Render templates with context
        executor = get_llm_executor()
        message = executor.render_prompt_with_context(message_template, self.execution_context)
        subject = executor.render_prompt_with_context(subject_template, self.execution_context)
        
        # Send notifications
        recipients_sent = []
        for recipient_id in recipients:
            try:
                person = Person.objects.get(id=recipient_id)
                if hasattr(person, 'user') and person.user and person.user.email:
                    self._send_notification_email(person.user, subject, message)
                    recipients_sent.append(person.name)
            except ObjectDoesNotExist:
                logger.warning(f"Recipient {recipient_id} not found")
        
        # Update step execution log
        step_log.output_result = {
            'recipients': recipients_sent,
            'subject': subject,
            'message': message
        }
        step_log.status = 'completed'
        step_log.completed_at = timezone.now()
        step_log.save()
        
        # Update execution context
        self.execution_context[f'step_{self.current_step.id}'] = {
            'name': self.current_step.name,
            'recipients': recipients_sent,
            'completed_at': step_log.completed_at.isoformat() if step_log.completed_at else None
        }
        self.execution.execution_context = self.execution_context
        
        # Move to the next step
        self.execution.current_step_order += 1
        self.execution.save()
        
        # Execute the next step
        self._execute_next_step()
    
    def _execute_conditional_step(self, step_log: StepExecutionLog) -> None:
        """
        Execute a conditional step that determines the next step based on conditions.
        
        Args:
            step_log: The StepExecutionLog for the current step
        """
        # Get condition logic
        condition_logic = getattr(self.current_step, 'condition_logic', {})
        
        # Evaluate conditions
        next_step_order = None
        condition_result = False
        condition_description = "No conditions matched"
        
        if 'conditions' in condition_logic:
            for condition in condition_logic['conditions']:
                if 'variable' in condition and 'operator' in condition and 'value' in condition:
                    var_path = condition['variable'].split('.')
                    var_value = self.execution_context
                    
                    # Extract value from context
                    for part in var_path:
                        if isinstance(var_value, dict) and part in var_value:
                            var_value = var_value[part]
                        else:
                            var_value = None
                            break
                    
                    # Evaluate condition
                    operator = condition['operator']
                    test_value = condition['value']
                    
                    if operator == 'equals' and var_value == test_value:
                        condition_result = True
                        next_step_order = condition.get('next_step_order')
                        condition_description = f"{condition['variable']} equals {test_value}"
                        break
                    elif operator == 'not_equals' and var_value != test_value:
                        condition_result = True
                        next_step_order = condition.get('next_step_order')
                        condition_description = f"{condition['variable']} not equals {test_value}"
                        break
                    elif operator == 'contains' and isinstance(var_value, str) and test_value in var_value:
                        condition_result = True
                        next_step_order = condition.get('next_step_order')
                        condition_description = f"{condition['variable']} contains {test_value}"
                        break
                    elif operator == 'greater_than' and var_value > test_value:
                        condition_result = True
                        next_step_order = condition.get('next_step_order')
                        condition_description = f"{condition['variable']} > {test_value}"
                        break
                    elif operator == 'less_than' and var_value < test_value:
                        condition_result = True
                        next_step_order = condition.get('next_step_order')
                        condition_description = f"{condition['variable']} < {test_value}"
                        break
        
        # Update step execution log
        step_log.output_result = {
            'condition_result': condition_result,
            'condition_description': condition_description,
            'next_step_order': next_step_order
        }
        step_log.status = 'completed'
        step_log.completed_at = timezone.now()
        step_log.save()
        
        # Update execution context
        self.execution_context[f'step_{self.current_step.id}'] = {
            'name': self.current_step.name,
            'condition_result': condition_result,
            'condition_description': condition_description,
            'completed_at': step_log.completed_at.isoformat() if step_log.completed_at else None
        }
        self.execution.execution_context = self.execution_context
        
        # Set the next step based on condition result
        if next_step_order:
            self.execution.current_step_order = next_step_order
        else:
            self.execution.current_step_order += 1
        self.execution.save()
        
        # Execute the next step
        self._execute_next_step()
    
    def handle_approval_result(self, assignment_id: int, approved: bool, comments: str = "") -> None:
        """
        Handle the result of an approval step.
        
        Args:
            assignment_id: ID of the WorkflowAssignment
            approved: Whether the step was approved
            comments: Optional comments from the approver
        """
        with transaction.atomic():
            # Reload the saved context — this method is usually called from a
            # fresh engine instance handling an approval form submission.
            self.execution_context = self.execution.execution_context or {}

            # Get the assignment
            assignment = WorkflowAssignment.objects.get(id=assignment_id)

            # Update the assignment
            assignment.status = 'approved' if approved else 'rejected'
            assignment.justification = comments
            assignment.completed_at = timezone.now()
            assignment.save()

            # Close out the dashboard approval task if one exists
            approval_task = getattr(assignment, 'approval_task', None)
            if approval_task and approval_task.status != 'completed':
                approval_task.status = 'completed'
                approval_task.completed_at = assignment.completed_at
                approval_task.save()

            # Get the step execution log
            step_log = StepExecutionLog.objects.get(
                workflow_instance=self.execution,
                step=assignment.workflow_step
            )

            # Update the step execution log
            step_log.output_result.update({
                'approved': approved,
                'comments': comments,
                'completed_at': assignment.completed_at.isoformat()
            })
            step_log.status = 'completed'
            step_log.completed_at = assignment.completed_at
            step_log.save()

            # Update execution context
            self.execution_context.setdefault(
                f'step_{assignment.workflow_step.id}', {}
            ).update({
                'status': 'approved' if approved else 'rejected',
                'comments': comments,
                'completed_at': assignment.completed_at.isoformat()
            })
            self.execution.execution_context = self.execution_context
            
            # If approved, move to the next step
            if approved:
                self.execution.current_step_order += 1
                self.execution.save()
                self._execute_next_step()
            else:
                # If rejected and the step is required, mark the execution as failed
                if assignment.workflow_step.is_required:
                    self.execution.status = 'failed'
                    self.execution.error_message = f"Required approval step was rejected: {comments}"
                    self.execution.completed_at = timezone.now()
                    self.execution.save()
                else:
                    # If the step is not required, continue to the next step
                    self.execution.current_step_order += 1
                    self.execution.save()
                    self._execute_next_step()
    
    def handle_document_upload(self, document_id: int) -> None:
        """
        Handle a document upload for a document upload step and resume the run.

        This is normally invoked from a *fresh* engine instance created by the
        upload view (the original engine that paused the run is long gone), so
        we must reload the saved context and rediscover the current step rather
        than relying on in-memory state set during ``start_execution``.

        Args:
            document_id: ID of the uploaded Document
        """
        with transaction.atomic():
            # Reload the persisted context — a fresh engine instance handling an
            # upload form submission has an empty in-memory context otherwise.
            self.execution_context = self.execution.execution_context or {}

            # Get the document
            document = Document.objects.get(id=document_id)

            # Get the step execution log for the step that is waiting on an
            # upload. It was left in the 'running' state by
            # _execute_document_upload_step.
            step_log = StepExecutionLog.objects.get(
                workflow_instance=self.execution,
                step_order=self.execution.current_step_order,
                status='running'
            )

            # Rediscover the current step so context keys resolve correctly even
            # when this method is called from a freshly constructed engine.
            self.current_step = step_log.step

            # Update the step execution log
            step_log.output_result.update({
                'status': 'completed',
                'document_id': document_id,
                'document_title': document.title,
                'document_url': document.file.url if hasattr(document, 'file') and document.file else ""
            })
            step_log.status = 'completed'
            step_log.completed_at = timezone.now()
            step_log.save()

            # Update execution context (setdefault guards against a missing key
            # when the engine was reconstructed after the pause).
            self.execution_context.setdefault(f'step_{self.current_step.id}', {}).update({
                'status': 'completed',
                'document_id': document_id,
                'document_title': document.title,
                'completed_at': step_log.completed_at.isoformat() if step_log.completed_at else None
            })
            self.execution.execution_context = self.execution_context

            # Move to the next step
            self.execution.current_step_order += 1
            self.execution.save()

            logger.info(
                f"Document {document_id} uploaded for step "
                f"{self.current_step.id} ({self.current_step.name}); "
                f"resuming execution {self.execution.id}."
            )

            # Execute the next step
            self._execute_next_step()

    def get_waiting_upload_step_log(self) -> Optional[StepExecutionLog]:
        """
        Return the StepExecutionLog this run is currently paused on waiting for a
        document upload, or ``None`` if the run is not waiting for an upload.

        Used by the upload-resume view to validate that an upload is actually
        expected before accepting one.
        """
        if self.execution is None:
            return None
        try:
            step_log = StepExecutionLog.objects.get(
                workflow_instance=self.execution,
                step_order=self.execution.current_step_order,
                status='running'
            )
        except ObjectDoesNotExist:
            return None
        if (step_log.step.step_type == 'document_upload'
                and (step_log.output_result or {}).get('status') == 'waiting_for_upload'):
            return step_log
        return None
    
    def _complete_execution(self) -> None:
        """
        Mark the workflow execution as completed.
        """
        # Check if all required steps are completed
        steps = self.workflow.steps.filter(is_required=True)
        incomplete_steps = StepExecutionLog.objects.filter(
            workflow_instance=self.execution,
            step__in=steps,
            status__in=['not_started', 'running', 'failed']
        )
        
        if incomplete_steps.exists():
            self.execution.status = 'failed'
            self.execution.error_message = "Not all required steps were completed"
        else:
            self.execution.status = 'completed'
        
        self.execution.completed_at = timezone.now()
        self.execution.save()
        
        # Update workflow instance status
        self.workflow_instance.status = 'completed'
        self.workflow_instance.save()
        
        # Update workflow analytics
        self._update_analytics()
    
    def _update_analytics(self) -> None:
        """
        Update workflow analytics after execution completes.
        """
        try:
            analytics, created = WorkflowAnalytics.objects.get_or_create(
                workflow=self.workflow
            )
            analytics.update_statistics()
        except Exception as e:
            logger.error(f"Error updating workflow analytics: {str(e)}")
            logger.error(traceback.format_exc())
    
    def _send_approval_notification(self, assignment: WorkflowAssignment, user: User) -> None:
        """
        Send an email notification for an approval assignment.
        
        Args:
            assignment: The WorkflowAssignment
            user: The User to notify
        """
        try:
            site_url = getattr(settings, 'SITE_URL', 'http://localhost:8000')
            approval_task = getattr(assignment, 'approval_task', None)
            task_path = (
                reverse('approval_task_detail', args=[approval_task.id])
                if approval_task else
                reverse('approval_task_list')
            )
            subject = f"Action Required: Document Approval - {self.document.title}"
            message = f"""
            Hello {user.first_name or user.username},

            You have been assigned to review and approve the document "{self.document.title}" as part of the workflow "{self.workflow.name}".

            Please review the document and provide your approval or rejection by clicking the link below:

            {site_url}{task_path}

            Due date: {assignment.due_date.strftime('%Y-%m-%d')}

            Thank you,
            OrgMatrix Workflow System
            """
            
            send_mail(
                subject,
                message,
                settings.DEFAULT_FROM_EMAIL,
                [user.email],
                fail_silently=True
            )
        except Exception as e:
            logger.error(f"Error sending approval notification: {str(e)}")
    
    def _send_notification_email(self, user: User, subject: str, message: str) -> None:
        """
        Send a notification email.
        
        Args:
            user: The User to notify
            subject: Email subject
            message: Email message
        """
        try:
            send_mail(
                subject,
                message,
                settings.DEFAULT_FROM_EMAIL,
                [user.email],
                fail_silently=True
            )
        except Exception as e:
            logger.error(f"Error sending notification email: {str(e)}")
