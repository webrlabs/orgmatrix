"""
Creation-flow tests: projects, tasks, milestones, deliverables, documents, and
person edits. These assert objects persist with correct fields and exercise the
comma-separated-skill <-> list round-trip implemented by the model properties
and the ModelForms.
"""

import datetime

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from app.models import (
    Person,
    Project,
    Task,
    Milestone,
    Deliverable,
    Document,
)
from app.forms import TaskForm, PersonForm

pytestmark = pytest.mark.django_db


def test_create_project_persists_fields():
    project = Project.objects.create(
        title="Gemini",
        description="A space project",
        start_date=datetime.date(2026, 1, 1),
        end_date=datetime.date(2026, 6, 30),
    )
    reloaded = Project.objects.get(pk=project.pk)
    assert reloaded.title == "Gemini"
    assert reloaded.description == "A space project"
    assert reloaded.start_date == datetime.date(2026, 1, 1)
    assert reloaded.required_skills == []  # default empty JSON -> []


def test_create_task_required_skills_comma_to_list_round_trip(project):
    """A task created via TaskForm must round-trip comma text into a list."""
    form = TaskForm(
        data={
            "project": project.pk,
            "title": "Build API",
            "description": "REST endpoints",
            "status": "not_started",
            "required_skills": "Python, JavaScript , AWS",
            "start_date": "2026-02-01",
            "end_date": "2026-03-01",
            "estimated_annual_cost": "0",
            "obligated_cost": "0",
            "available_funds": "0",
        }
    )
    assert form.is_valid(), form.errors
    task = form.save()

    reloaded = Task.objects.get(pk=task.pk)
    # Stored property must yield a clean, stripped list
    assert reloaded.required_skills == ["Python", "JavaScript", "AWS"]
    # The backing JSON column must actually hold a JSON list, not raw text
    assert reloaded._required_skills.startswith("[")


def test_task_required_skills_setter_round_trip(project):
    """Direct model-level set/get of required_skills round-trips as a list."""
    task = Task.objects.create(
        project=project,
        title="T",
        description="",
        start_date=datetime.date(2026, 2, 1),
        end_date=datetime.date(2026, 3, 1),
    )
    task.required_skills = ["Go", "Rust"]
    task.save()
    assert Task.objects.get(pk=task.pk).required_skills == ["Go", "Rust"]


def test_create_milestone_persists(project):
    milestone = Milestone.objects.create(
        project=project,
        title="Alpha release",
        description="first cut",
        date=datetime.date(2026, 4, 1),
    )
    reloaded = Milestone.objects.get(pk=milestone.pk)
    assert reloaded.title == "Alpha release"
    assert reloaded.completed is False
    assert reloaded.project_id == project.pk


def test_create_deliverable_persists(project):
    deliverable = Deliverable.objects.create(
        project=project,
        title="Final report",
        due_date=datetime.date(2026, 5, 1),
    )
    reloaded = Deliverable.objects.get(pk=deliverable.pk)
    assert reloaded.title == "Final report"
    assert reloaded.delivered is False
    assert reloaded.due_date == datetime.date(2026, 5, 1)


def test_document_upload_persists(project, person):
    """A document with an uploaded file persists with its relationships."""
    doc = Document.objects.create(
        title="Spec",
        description="the spec",
        file=SimpleUploadedFile("spec.txt", b"file contents"),
        document_type="specification",
        project=project,
        uploader=person,
    )
    reloaded = Document.objects.get(pk=doc.pk)
    assert reloaded.title == "Spec"
    assert reloaded.uploader_id == person.pk
    assert reloaded.project_id == project.pk
    assert reloaded.file.read() == b"file contents"
    # JSON-backed list properties default to empty lists
    assert reloaded.authors == []
    assert reloaded.keywords == []


def test_person_skills_comma_to_list_round_trip(db):
    """PersonForm splits comma text into a list and the property round-trips."""
    form = PersonForm(
        data={
            "name": "Bob Builder",
            "email": "bob@example.com",
            "capacity_hours_per_week": "40",
            "education": "",
            "experience": "",
            "skills": "Python, Project Management , SQL",
        }
    )
    assert form.is_valid(), form.errors
    person = form.save()

    reloaded = Person.objects.get(pk=person.pk)
    assert reloaded.skills == ["Python", "Project Management", "SQL"]


def test_person_edit_updates_fields(person):
    """Editing a person via PersonForm updates name, skills, and capacity."""
    form = PersonForm(
        data={
            "name": "Alice Renamed",
            "email": person.email,
            "capacity_hours_per_week": "30",
            "education": "PhD",
            "experience": "10 years",
            "skills": "Python, Leadership",
        },
        instance=person,
    )
    assert form.is_valid(), form.errors
    form.save()

    reloaded = Person.objects.get(pk=person.pk)
    assert reloaded.name == "Alice Renamed"
    assert reloaded.capacity_hours_per_week == 30
    assert reloaded.education == "PhD"
    assert reloaded.skills == ["Python", "Leadership"]


def test_person_edit_form_initial_shows_comma_skills(person):
    """When editing, the skills field initial is the comma-joined list."""
    form = PersonForm(instance=person)
    assert form.fields["skills"].initial == "Python, JavaScript"
