"""
Resume upload + LLM parsing tests.

The LLM call is stubbed so these run without an API key. They verify:
- a successful parse populates the logged-in user's profile and stores the file,
- parse failures surface an error and do NOT clobber the profile,
- unsupported file types are rejected,
- the parser normalizes the LLM's JSON (incl. skills given as a string).
"""

import pytest
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from app.models import Person
import app.views.resume as resume_view
from app.llm.resume_parser import LLMResumeParser, ResumeParseError

pytestmark = pytest.mark.django_db


@pytest.fixture
def user_with_profile(db):
    user = User.objects.create_user(username="cand", password="pw12345", email="cand@example.com")
    person = Person.objects.create(user=user, name="Cand", email="cand@example.com")
    return user, person


def _pdf():
    return SimpleUploadedFile("resume.pdf", b"%PDF-1.4 fake", content_type="application/pdf")


def test_successful_parse_populates_profile(client, user_with_profile, monkeypatch):
    user, person = user_with_profile
    client.force_login(user)

    monkeypatch.setattr(resume_view, "extract_resume_data", lambda path, ext: {
        "name": "Jane Engineer", "email": "jane@other.com",
        "skills": ["Python", "Django", "SQL"],
        "education": "BS Computer Science", "experience": "5 years building web apps",
    })

    resp = client.post(reverse("upload_resume"), {"resume_file": _pdf()}, follow=True)
    assert resp.status_code == 200
    person.refresh_from_db()
    assert person.name == "Jane Engineer"
    assert person.skills == ["Python", "Django", "SQL"]
    assert person.education == "BS Computer Science"
    assert "5 years" in person.experience
    assert person.resume_file  # the uploaded file was stored
    # The account email/identity is preserved (not overwritten by the resume email).
    assert person.email == "cand@example.com"


def test_parse_failure_does_not_clobber_profile(client, user_with_profile, monkeypatch):
    user, person = user_with_profile
    person.name = "Original Name"
    person.save()
    client.force_login(user)

    def boom(path, ext):
        raise ResumeParseError("AI service unavailable")
    monkeypatch.setattr(resume_view, "extract_resume_data", boom)

    resp = client.post(reverse("upload_resume"), {"resume_file": _pdf()}, follow=True)
    assert resp.status_code == 200
    person.refresh_from_db()
    assert person.name == "Original Name"  # unchanged
    assert any("Could not parse" in str(m) for m in resp.context["messages"])


def test_unsupported_file_type_rejected(client, user_with_profile, monkeypatch):
    user, person = user_with_profile
    client.force_login(user)
    called = {"hit": False}
    monkeypatch.setattr(resume_view, "extract_resume_data",
                        lambda p, e: called.__setitem__("hit", True))

    bad = SimpleUploadedFile("resume.exe", b"nope", content_type="application/octet-stream")
    resp = client.post(reverse("upload_resume"), {"resume_file": bad}, follow=True)
    assert resp.status_code == 200
    assert called["hit"] is False  # parser never invoked
    assert any("Unsupported file type" in str(m) for m in resp.context["messages"])


def test_parser_normalizes_llm_json(monkeypatch):
    """parse_resume tolerates skills given as a comma string and missing fields."""
    class _Msg:
        content = '{"name": "A B", "skills": "Python, SQL", "experience": "x"}'
    class _Choice:
        message = _Msg()
    class _Resp:
        choices = [_Choice()]

    monkeypatch.setattr("app.llm.resume_parser.litellm.completion", lambda **kw: _Resp())
    data = LLMResumeParser().parse_resume("some resume text")
    assert data["name"] == "A B"
    assert data["skills"] == ["Python", "SQL"]   # string -> list
    assert data["education"] == ""               # missing -> empty
    assert data["email"] == ""
