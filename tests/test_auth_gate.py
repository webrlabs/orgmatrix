"""
Auth-gate tests:
  * anonymous GET '/' redirects to the login URL
  * bad credentials show an error on the login page
  * valid login reaches the dashboard (home)
"""

import pytest
from django.urls import reverse

pytestmark = pytest.mark.django_db


def test_anonymous_root_redirects_to_login(client):
    resp = client.get("/")
    assert resp.status_code == 302
    login_url = reverse("login")
    assert login_url in resp.url
    # Standard Django login flow preserves the originally requested path.
    assert "next=" in resp.url


def test_anonymous_root_followed_lands_on_login(client):
    resp = client.get("/", follow=True)
    assert resp.status_code == 200
    # Final page is the login template.
    assert any(reverse("login") in url for url, _ in resp.redirect_chain)


def test_bad_credentials_show_error(client):
    login_url = reverse("login")
    resp = client.post(
        login_url,
        {"username": "nobody", "password": "wrongpass"},
    )
    # Login form re-renders (200) rather than redirecting on failure.
    assert resp.status_code == 200
    content = resp.content.decode().lower()
    # The login template renders an alert-danger block with a
    # "username and password didn't match" message when form.errors is set.
    assert "alert-danger" in content
    assert "didn't match" in content


def test_valid_login_reaches_dashboard(client, user):
    login_url = reverse("login")
    ok = client.login(username="alice", password="s3cret-pass-123")
    assert ok

    resp = client.get("/")
    assert resp.status_code == 200  # no redirect to login once authenticated


def test_valid_login_via_post_redirects_home(client, user):
    login_url = reverse("login")
    resp = client.post(
        login_url,
        {"username": "alice", "password": "s3cret-pass-123"},
    )
    # Successful login redirects (to LOGIN_REDIRECT_URL = home).
    assert resp.status_code == 302
