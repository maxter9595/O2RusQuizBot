"""Test fixtures for the tgbot app."""

import pytest
from django.contrib.auth.models import Group, User
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken

from apps.tgbot.models import Authorization, Question, Role, Tournament


def _group(name):
    return Group.objects.get_or_create(name=name)[0]


@pytest.fixture
def admin_user(db):
    user = User.objects.create_user(username="admin", password="pw")
    user.groups.add(_group("ADMIN"))
    return user


@pytest.fixture
def operator_user(db):
    user = User.objects.create_user(username="operator", password="pw")
    user.groups.add(_group("OPERATOR"))
    return user


@pytest.fixture
def viewer_user(db):
    user = User.objects.create_user(username="viewer", password="pw")
    user.groups.add(_group("VIEWER"))
    return user


@pytest.fixture
def no_role_user(db):
    return User.objects.create_user(username="nobody", password="pw")


def _auth_client(user):
    token = str(AccessToken.for_user(user))
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
    return client


@pytest.fixture
def admin_client(admin_user):
    return _auth_client(admin_user)


@pytest.fixture
def operator_client(operator_user):
    return _auth_client(operator_user)


@pytest.fixture
def viewer_client(viewer_user):
    return _auth_client(viewer_user)


@pytest.fixture
def anon_client():
    return APIClient()


@pytest.fixture
def participant_role(db):
    role, _ = Role.objects.get_or_create(
        role_name="Участник",
        defaults={"is_active": True, "is_staff": False, "is_superuser": False},
    )
    return role


@pytest.fixture
def director_role(db):
    role, _ = Role.objects.get_or_create(
        role_name="Директор",
        defaults={"is_active": True, "is_staff": True, "is_superuser": False},
    )
    return role


@pytest.fixture
def participant(db, participant_role):
    return Authorization.objects.create(
        uid="uid-1",
        full_name="Иванов Иван Иванович",
        date_of_birth="2000-01-01",
        phone_number="89053743009",
        telegram_nickname="ivanov",
        telegram_id="111111",
        role=participant_role,
    )


@pytest.fixture
def question(db):
    return Question.objects.create(
        tour_id=1,
        tour_question_number_id=1,
        question_text="Какой знак?",
        answer_a="A",
        answer_b="B",
        answer_c="C",
        answer_d="D",
        correct_answer="A",
        explanation="Потому что A",
    )


@pytest.fixture
def tournament(db):
    return Tournament.objects.create(tournament_name="Турнир 2024", description="Тестовый турнир")
