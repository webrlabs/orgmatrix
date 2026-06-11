"""
Matching tests: compute functions create Match / TaskMatch rows, scores stay
within [0, 1], and synonym normalization lets e.g. 'JS' match 'JavaScript'.
"""

import datetime

import pytest

from app.models import Person, Project, Task, Match, TaskMatch
from app.views.matching import (
    compute_match_score,
    normalize_skill,
    normalize_skills,
    compute_matches_for_project,
    compute_matches_for_task,
)

pytestmark = pytest.mark.django_db


# ---- pure score function -------------------------------------------------

def test_score_full_overlap_is_one():
    assert compute_match_score(["python", "sql"], ["python", "sql"]) == 1.0


def test_score_no_required_skills_is_zero():
    assert compute_match_score(["python"], []) == 0.0


def test_score_partial_overlap_is_fraction():
    score = compute_match_score(["python"], ["python", "sql"])
    assert score == pytest.approx(0.5)


def test_score_always_within_unit_interval():
    cases = [
        (["python"], ["python", "sql", "go"]),
        ([], ["python"]),
        (["a", "b", "c"], ["a"]),
        (["x"], ["y"]),
    ]
    for person_skills, required in cases:
        score = compute_match_score(person_skills, required)
        assert 0.0 <= score <= 1.0


# ---- synonym normalization ----------------------------------------------

def test_normalize_skill_maps_abbreviations():
    assert normalize_skill("JS") == "javascript"
    assert normalize_skill("  Py  ") == "python"
    assert normalize_skill("K8S") == "kubernetes"


def test_js_matches_javascript_via_synonyms():
    """A person whose skill is 'JS' matches a project requiring 'JavaScript'."""
    score = compute_match_score(["JS"], ["JavaScript"])
    assert score == 1.0


def test_normalize_skills_dedupes_and_drops_empty():
    result = normalize_skills(["JS", "javascript", "", "  "])
    assert result == {"javascript"}


# ---- compute_matches_for_project creates Match rows ----------------------

def test_compute_matches_for_project_creates_rows():
    project = Project.objects.create(
        title="P", description="d",
        start_date=datetime.date(2026, 1, 1),
        end_date=datetime.date(2026, 12, 31),
    )
    project.required_skills = ["JavaScript"]
    project.save()

    p1 = Person.objects.create(name="JsDev", email="js@example.com")
    p1.skills = ["JS"]  # synonym should match
    p1.save()

    p2 = Person.objects.create(name="NoMatch", email="no@example.com")
    p2.skills = ["Cooking"]
    p2.save()

    assert compute_matches_for_project(project) is True

    m1 = Match.objects.get(person=p1, project=project)
    m2 = Match.objects.get(person=p2, project=project)
    assert m1.score == 1.0  # JS -> javascript
    assert m2.score == 0.0
    assert 0.0 <= m1.score <= 1.0
    assert Match.objects.filter(project=project).count() == 2


def test_compute_matches_for_task_creates_taskmatch_rows():
    project = Project.objects.create(
        title="P", description="d",
        start_date=datetime.date(2026, 1, 1),
        end_date=datetime.date(2026, 12, 31),
    )
    task = Task.objects.create(
        project=project, title="T", description="",
        start_date=datetime.date(2026, 2, 1),
        end_date=datetime.date(2026, 3, 1),
    )
    task.required_skills = ["Python"]
    task.save()

    person = Person.objects.create(name="PyDev", email="py@example.com")
    person.skills = ["py"]  # synonym -> python
    person.save()

    assert compute_matches_for_task(task) is True

    tm = TaskMatch.objects.get(person=person, task=task)
    assert tm.score == 1.0
    assert 0.0 <= tm.score <= 1.0


def test_recompute_updates_existing_match_without_duplicating():
    """update_or_create must not create duplicate rows on recompute."""
    project = Project.objects.create(
        title="P", description="d",
        start_date=datetime.date(2026, 1, 1),
        end_date=datetime.date(2026, 12, 31),
    )
    project.required_skills = ["python"]
    project.save()
    person = Person.objects.create(name="X", email="x@example.com")
    person.skills = ["python"]
    person.save()

    compute_matches_for_project(project)
    compute_matches_for_project(project)

    assert Match.objects.filter(person=person, project=project).count() == 1
