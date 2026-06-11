"""
Capacity tests: weekly-prorated allocation, is_over_allocated detection,
and the compute_availability helper.

Allocation is prorated over each task's duration: a task allocating H hours over
N weeks contributes H/N hours/week. is_over_allocated compares that weekly
workload to capacity_hours_per_week.
"""

import datetime

import pytest

from app.models import Person, Project, Task, TaskAssignment
from app.views.matching import compute_availability

pytestmark = pytest.mark.django_db


def _make_task(project, title="T", weeks=1, status="not_started"):
    start = datetime.date(2026, 2, 1)
    end = start + datetime.timedelta(days=7 * weeks)
    return Task.objects.create(
        project=project, title=title, description="",
        status=status, start_date=start, end_date=end,
    )


@pytest.fixture
def project(db):
    return Project.objects.create(
        title="Cap", description="d",
        start_date=datetime.date(2026, 1, 1),
        end_date=datetime.date(2026, 12, 31),
    )


def test_not_over_allocated_by_default(db):
    person = Person.objects.create(name="Under", email="under@example.com", capacity_hours_per_week=40)
    assert person.allocated_hours == 0
    assert person.allocated_hours_per_week == 0
    assert person.is_over_allocated is False


def test_within_weekly_capacity(project):
    person = Person.objects.create(name="Fit", email="fit@example.com", capacity_hours_per_week=40)
    # 30 hrs over a 1-week task -> 30 hrs/week, under 40.
    TaskAssignment.objects.create(person=person, task=_make_task(project, weeks=1), hours_allocated=30)
    assert person.allocated_hours == 30
    assert person.allocated_hours_per_week == 30
    assert person.is_over_allocated is False


def test_over_weekly_capacity(project):
    person = Person.objects.create(name="Busy", email="busy@example.com", capacity_hours_per_week=40)
    # 50 hrs over a 1-week task -> 50 hrs/week, over 40.
    TaskAssignment.objects.create(person=person, task=_make_task(project, "A", weeks=1), hours_allocated=50)
    assert person.allocated_hours_per_week == 50
    assert person.is_over_allocated is True


def test_allocation_is_prorated_over_task_duration(project):
    person = Person.objects.create(name="Spread", email="spread@example.com", capacity_hours_per_week=40)
    # 40 hrs over a 4-week task -> 10 hrs/week. Total is still 40.
    TaskAssignment.objects.create(person=person, task=_make_task(project, weeks=4), hours_allocated=40)
    assert person.allocated_hours == 40
    assert person.allocated_hours_per_week == 10
    assert person.is_over_allocated is False


def test_completed_tasks_excluded(project):
    person = Person.objects.create(name="Done", email="done@example.com", capacity_hours_per_week=40)
    TaskAssignment.objects.create(
        person=person, task=_make_task(project, weeks=1, status="completed"), hours_allocated=80
    )
    assert person.allocated_hours == 0
    assert person.allocated_hours_per_week == 0
    assert person.is_over_allocated is False


def test_compute_availability_reports_weekly_over_allocation(project):
    person = Person.objects.create(name="OverA", email="overa@example.com", capacity_hours_per_week=10)
    # 25 hrs over a 1-week task -> 25 hrs/week vs 10 capacity.
    TaskAssignment.objects.create(person=person, task=_make_task(project, weeks=1), hours_allocated=25)
    avail = compute_availability(person)
    assert avail["capacity"] == 10
    assert avail["allocated"] == 25
    assert avail["remaining"] == 0  # clamped at >= 0
    assert avail["is_over_allocated"] is True
    assert avail["utilization"] == pytest.approx(2.5)
