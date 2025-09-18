import pytest
from django.contrib.auth.models import User, Permission
from rest_framework.test import APIClient

@pytest.fixture()
def api_client():
    return APIClient()

def grant_perms(user, app_label, *codes):
    perms = Permission.objects.filter(content_type__app_label=app_label, codename__in=codes)
    user.user_permissions.add(*perms)
    user.save()

@pytest.fixture()
def user(db):
    return User.objects.create_user(username="u1", password="x")

@pytest.fixture()
def operator_api(db, api_client, user):
    # enough to create jobs and read logs
    grant_perms(user, "jobs", "add_job", "view_job", "view_jobdevice", "view_jobdevicelog", "view_logs")
    api_client.force_authenticate(user)
    return api_client

@pytest.fixture()
def admin_api(db, api_client, user):
    # manage templates
    grant_perms(user, "templates_app", "add_template", "change_template", "view_template", "manage_templates")
    api_client.force_authenticate(user)
    return api_client

@pytest.fixture()
def viewer_api(db, api_client, user):
    # read-only, no create perms
    grant_perms(user, "jobs", "view_job", "view_jobdevice", "view_jobdevicelog")
    grant_perms(user, "templates_app", "view_template", "view_templateversion")
    api_client.force_authenticate(user)
    return api_client
