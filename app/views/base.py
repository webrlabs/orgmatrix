"""
Base views for the OrgMatrix application.
Contains common views used throughout the application.
"""


from django.http import Http404

from ..models import Person


def get_person_for_user(user):
    """Resolve the Person profile for a logged-in user.

    Prefers the explicit user link, falling back to an email match for
    accounts created before profiles were linked. Raises Http404 when the
    user has no Person profile.
    """
    if not user or not user.is_authenticated:
        raise Http404("No person profile for anonymous user")

    person = Person.objects.filter(user=user).first()
    if person is None and user.email:
        person = Person.objects.filter(email=user.email).first()
    if person is None:
        raise Http404("No person profile is associated with this account")
    return person
