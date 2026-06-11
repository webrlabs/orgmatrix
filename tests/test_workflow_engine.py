"""
Workflow engine tests using a STUBBED LLM (the ``stub_llm`` fixture patches
``app.workflow_engine.get_llm_executor``).

Covers:
  * start -> AI step -> approval task created -> approve advances -> completed
  * a forced AI failure marks the AI step FAILED and (because it is required)
    fails the execution (verifies the R1 fix)
  * rejecting a required approval fails the execution
"""

import pytest

from app.workflow_engine import WorkflowExecutionEngine
from app.models import WorkflowAssignment, ApprovalTask
from app.enhanced_workflow_models import StepExecutionLog, EnhancedWorkflowExecution

pytestmark = pytest.mark.django_db


def _step_log(execution, step_order):
    return StepExecutionLog.objects.get(
        workflow_execution=execution, step_order=step_order
    )


def test_happy_path_ai_then_approval_completes(workflow_instance, stub_llm, person):
    """start -> AI step completes -> approval task created -> approve -> completed."""
    stub = stub_llm(fail=False)

    engine = WorkflowExecutionEngine(workflow_instance.id)
    execution = engine.start_execution()

    # The stubbed LLM was actually invoked for the AI step.
    assert stub.calls, "stubbed LLM was never called"

    # AI step (order 1) completed; approval step (order 2) is running/pending.
    ai_log = _step_log(execution, 1)
    assert ai_log.status == "completed"
    assert ai_log.output_result.get("output") == "STUBBED AI OUTPUT"

    # An approval assignment + dashboard ApprovalTask were created.
    assignment = WorkflowAssignment.objects.get(
        workflow_instance=workflow_instance,
        workflow_step__step_order=2,
    )
    assert assignment.status == "pending"
    assert ApprovalTask.objects.filter(workflow_assignment=assignment).exists()

    # Execution is paused waiting on the approval (still running, not complete).
    execution.refresh_from_db()
    assert execution.status == "running"

    # Approve the assignment via a fresh engine instance (as the view would).
    approve_engine = WorkflowExecutionEngine(workflow_instance.id)
    approve_engine.execution = EnhancedWorkflowExecution.objects.get(id=execution.id)
    approve_engine.handle_approval_result(assignment.id, approved=True, comments="LGTM")

    # Approval task closed out.
    approval_task = ApprovalTask.objects.get(workflow_assignment=assignment)
    assert approval_task.status == "completed"

    # Execution advanced past the last step and completed.
    execution.refresh_from_db()
    assert execution.status == "completed"
    workflow_instance.refresh_from_db()
    assert workflow_instance.status == "completed"


def test_required_ai_failure_marks_step_and_execution_failed(
    workflow_instance, stub_llm
):
    """A forced AI failure marks the AI step FAILED and fails the run (R1 fix)."""
    stub_llm(fail=True)

    engine = WorkflowExecutionEngine(workflow_instance.id)
    execution = engine.start_execution()

    ai_log = _step_log(execution, 1)
    assert ai_log.status == "failed"
    assert ai_log.error_message  # carries the underlying reason
    # The error must NOT be recorded as a successful output.
    assert ai_log.output_result.get("error") is True
    assert "output" not in ai_log.output_result

    execution.refresh_from_db()
    assert execution.status == "failed"
    assert "failed" in execution.error_message.lower()

    # No approval assignment should have been created downstream.
    assert not WorkflowAssignment.objects.filter(
        workflow_instance=workflow_instance
    ).exists()


def test_rejecting_required_approval_fails_execution(workflow_instance, stub_llm):
    """Rejecting a required approval step fails the whole execution."""
    stub_llm(fail=False)

    engine = WorkflowExecutionEngine(workflow_instance.id)
    execution = engine.start_execution()

    assignment = WorkflowAssignment.objects.get(
        workflow_instance=workflow_instance,
        workflow_step__step_order=2,
    )

    reject_engine = WorkflowExecutionEngine(workflow_instance.id)
    reject_engine.execution = EnhancedWorkflowExecution.objects.get(id=execution.id)
    reject_engine.handle_approval_result(
        assignment.id, approved=False, comments="Needs work"
    )

    assignment.refresh_from_db()
    assert assignment.status == "rejected"

    execution.refresh_from_db()
    assert execution.status == "failed"
    assert "rejected" in execution.error_message.lower()


def test_optional_ai_failure_skips_to_next_step(make_workflow, document, person,
                                                stub_llm):
    """An OPTIONAL AI step that fails is skipped; the run proceeds to approval."""
    from app.models import DocumentWorkflowInstance

    wf = make_workflow([
        {"name": "Optional AI", "step_order": 1, "step_type": "ai_action",
         "ai_prompt": "do it", "is_required": False},
        {"name": "Approval", "step_order": 2, "step_type": "approval",
         "assignee": person, "is_required": True},
    ])
    instance = DocumentWorkflowInstance.objects.create(
        document=document, workflow=wf, initiated_by=person, status="pending",
    )

    stub_llm(fail=True)
    engine = WorkflowExecutionEngine(instance.id)
    execution = engine.start_execution()

    ai_log = _step_log(execution, 1)
    assert ai_log.status == "failed"

    # The optional failure did not fail the run; it advanced to the approval.
    execution.refresh_from_db()
    assert execution.status == "running"
    assert WorkflowAssignment.objects.filter(
        workflow_instance=instance, workflow_step__step_order=2
    ).exists()
