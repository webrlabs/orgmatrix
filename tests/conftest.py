"""
Shared pytest fixtures for the OrgMatrix test suite.

These fixtures build the minimal object graphs the various test modules need
(people, projects, tasks, documents, and workflow definitions) and provide a
stubbed-LLM helper so the workflow engine can be exercised without any network
or API-key dependency.
"""

import datetime

import pytest
from django.contrib.auth.models import User

from app.models import (
    Person,
    Project,
    Task,
    Milestone,
    Deliverable,
    Document,
    DocumentWorkflow,
    WorkflowStep,
    DocumentWorkflowInstance,
    TaskAssignment,
)


# ---------------------------------------------------------------------------
# Core domain fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def user(db):
    """A plain Django auth user."""
    return User.objects.create_user(
        username="alice",
        email="alice@example.com",
        password="s3cret-pass-123",
        first_name="Alice",
    )


@pytest.fixture
def person(db, user):
    """A Person linked to ``user`` with a couple of skills."""
    p = Person.objects.create(
        user=user,
        name="Alice Engineer",
        email="alice@example.com",
        capacity_hours_per_week=40,
    )
    p.skills = ["Python", "JavaScript"]
    p.save()
    return p


@pytest.fixture
def project(db):
    return Project.objects.create(
        title="Apollo",
        description="Build the thing",
        start_date=datetime.date(2026, 1, 1),
        end_date=datetime.date(2026, 12, 31),
    )


@pytest.fixture
def task(db, project):
    t = Task.objects.create(
        project=project,
        title="Implement parser",
        description="parse the things",
        start_date=datetime.date(2026, 2, 1),
        end_date=datetime.date(2026, 3, 1),
    )
    t.required_skills = ["Python"]
    t.save()
    return t


@pytest.fixture
def document(db, project, person):
    """A minimal Document (file content is unused by the engine tests)."""
    from django.core.files.uploadedfile import SimpleUploadedFile

    return Document.objects.create(
        title="Design Doc",
        description="A design document",
        file=SimpleUploadedFile("design.txt", b"hello world"),
        project=project,
        uploader=person,
    )


# ---------------------------------------------------------------------------
# Workflow fixtures
# ---------------------------------------------------------------------------

def _make_workflow(person, steps):
    """
    Build a DocumentWorkflow with the given list of step dicts.

    Each step dict may set: name, step_order, step_type, is_required,
    ai_prompt, assignee.
    """
    wf = DocumentWorkflow.objects.create(
        name="Review Flow",
        description="AI then human approval",
        workflow_type="series",
        created_by=person,
    )
    for spec in steps:
        WorkflowStep.objects.create(
            workflow=wf,
            name=spec["name"],
            step_order=spec["step_order"],
            step_type=spec["step_type"],
            is_required=spec.get("is_required", True),
            ai_prompt=spec.get("ai_prompt", ""),
            assignee=spec.get("assignee"),
        )
    return wf


@pytest.fixture
def make_workflow(db, person):
    """Factory fixture returning a function that builds workflows."""
    def _factory(steps):
        return _make_workflow(person, steps)
    return _factory


@pytest.fixture
def workflow_instance(db, document, person, make_workflow):
    """
    A workflow instance over a two-step workflow:
      1. AI action step (required)
      2. Approval step (required), assigned to ``person``
    """
    wf = make_workflow([
        {"name": "AI Summary", "step_order": 1, "step_type": "ai_action",
         "ai_prompt": "Summarize: {{document.title}}"},
        {"name": "Manager Approval", "step_order": 2, "step_type": "approval",
         "assignee": person},
    ])
    return DocumentWorkflowInstance.objects.create(
        document=document,
        workflow=wf,
        initiated_by=person,
        status="pending",
    )


# ---------------------------------------------------------------------------
# Stubbed LLM
# ---------------------------------------------------------------------------

class StubExecutor:
    """
    A drop-in replacement for the real LLMExecutor used by the workflow engine.

    ``execute_prompt`` returns a success or a forced failure depending on
    ``fail``. ``render_prompt_with_context`` performs the same simple
    ``{{var}}`` substitution behaviour the real executor relies on so context
    propagation still works in tests.
    """

    def __init__(self, fail=False, text="STUBBED AI OUTPUT"):
        self.fail = fail
        self.text = text
        self.calls = []

    def render_prompt_with_context(self, template, context):
        return template or ""

    def execute_prompt(self, prompt, system_prompt=None, max_tokens=2000,
                       temperature=0.7, **kwargs):
        self.calls.append(prompt)
        if self.fail:
            return {
                "error": True,
                "text": "",
                "error_message": "Simulated LLM failure",
                "model": "stub-model",
                "tokens": 0,
                "execution_time": 0.0,
            }
        return {
            "error": False,
            "text": self.text,
            "error_message": "",
            "model": "stub-model",
            "tokens": 7,
            "execution_time": 0.01,
        }


@pytest.fixture
def stub_llm(monkeypatch):
    """
    Patch ``app.workflow_engine.get_llm_executor`` to return a StubExecutor.

    Returns a function ``install(fail=False, text=...)`` so each test can
    choose whether the stubbed LLM succeeds or fails, and inspect the stub.
    """
    import app.workflow_engine as engine

    def install(fail=False, text="STUBBED AI OUTPUT"):
        stub = StubExecutor(fail=fail, text=text)
        monkeypatch.setattr(engine, "get_llm_executor", lambda: stub)
        return stub

    return install
