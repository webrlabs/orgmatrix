"""
Capacity tests: is_over_allocated detection and the compute_availability helper.
"""

import datetime

import pytest

from app.models import Person, Project, Task, TaskAssignment
from app.views.matching import compute_availability

pytestmark = pytest.mark.django_db


def _make_task(project, title="T"):
    return Task.objects.create(
        project=project,
        title=title,
        description="",
        start_date=datetime.date(2026, 2, 1),
        end_date=datetime.date(2026, 3, 1),
    )


@pytest.fixture
def project(db):
    return Project.objects.create(
        title="Cap", description="d",
        start_date=datetime.date(2026, 1, 1),
        end_date=datetime.date(2026, 12, 31),
    )


def test_not_over_allocated_by_default(db):
    person = Person.objects.create(
        name="Under", email="under@example.com", capacity_hours_per_week=40
    )
    assert person.allocated_hours == 0
    assert person.is_over_allocated is False


def test_within_capacity_is_not_over_allocated(project):
    person = Person.objects.create(
        name="Fit", email="fit@example.com", capacity_hours_per_week=40
    )
    TaskAssignment.objects.create(
        person=person, task=_make_task(project), hours_allocated=30
    )
    assert person.allocated_hours == 30
    assert person.is_over_allocated is False


def test_over_capacity_is_over_allocated(project):
    person = Person.objects.create(
        name="Busy", email="busy@example.com", capacity_hours_per_week=40
    )
    TaskAssignment.objects.create(
        person=person, task=_make_task(project, "A"), hours_allocated=30
    )
    TaskAssignment.objects.create(
        person=person, task=_make_task(project, "B"), hours_allocated=20
    )
    # 50 allocated > 40 capacity
    assert person.allocated_hours == 50
    assert person.is_over_allocated is True


def test_compute_availability_reports_over_allocation(project):
    person = Person.objects.create(
        name="OverA", email="overa@example.com", capacity_hours_per_week=10
    )
    TaskAssignment.objects.create(
        person=person, task=_make_task(project), hours_allocated=25
    )
    avail = compute_availability(person)
    assert avail["capacity"] == 10
    assert avail["allocated"] == 25
    assert avail["remaining"] == 0  # clamped at >= 0
    assert avail["is_over_allocated"] is True
    assert avail["utilization"] == pytest.approx(2.5)
