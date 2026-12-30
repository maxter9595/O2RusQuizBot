"""Security tests: JWT auth, RBAC, 401/403."""

import pytest
from django.conf import settings
from rest_framework import status

ROLE_URL = "/api/v1/roles/"


@pytest.mark.django_db
def test_token_obtain_and_refresh(admin_user):
    from rest_framework.test import APIClient

    client = APIClient()
    resp = client.post("/api/token/", {"username": "admin", "password": "pw"}, format="json")
    assert resp.status_code == status.HTTP_200_OK
    assert "access" in resp.data and "refresh" in resp.data

    refresh = client.post("/api/token/refresh/", {"refresh": resp.data["refresh"]}, format="json")
    assert refresh.status_code == status.HTTP_200_OK
    assert "access" in refresh.data


@pytest.mark.django_db
def test_token_obtain_wrong_password_401(admin_user):
    from rest_framework.test import APIClient

    client = APIClient()
    resp = client.post("/api/token/", {"username": "admin", "password": "wrong"}, format="json")
    assert resp.status_code == status.HTTP_401_UNAUTHORIZED


@pytest.mark.django_db
def test_access_token_lifetime():
    assert settings.SIMPLE_JWT["ACCESS_TOKEN_LIFETIME"].total_seconds() == 2 * 3600
    assert settings.SIMPLE_JWT["REFRESH_TOKEN_LIFETIME"].days == 7


@pytest.mark.django_db
def test_viewer_cannot_create_role(admin_user, viewer_client):
    resp = viewer_client.post(ROLE_URL, {"role_name": "Хакер", "is_active": True}, format="json")
    assert resp.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
def test_operator_cannot_create_role(operator_client):
    resp = operator_client.post(ROLE_URL, {"role_name": "Хакер", "is_active": True}, format="json")
    assert resp.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
def test_admin_can_create_role(admin_client):
    resp = admin_client.post(ROLE_URL, {"role_name": "Модератор", "is_active": True}, format="json")
    assert resp.status_code == status.HTTP_201_CREATED


@pytest.mark.django_db
def test_no_group_user_gets_403(no_role_user):
    from apps.tgbot.tests.conftest import _auth_client

    client = _auth_client(no_role_user)
    assert client.get("/api/v1/questions/").status_code == status.HTTP_403_FORBIDDEN
