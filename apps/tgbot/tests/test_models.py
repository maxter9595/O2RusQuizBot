"""Tests for models: constraints, indexes, validation and signals."""

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection

from apps.tgbot.models import (
    Authorization,
    CustomUser,
    PointsTransaction,
    Question,
    Role,
    Standings,
    Tournament,
)


def _table_has_index(table, index_name):
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT name FROM sqlite_master WHERE type='index' AND tbl_name=%s",
            [table],
        )
        return index_name in {row[0] for row in cursor.fetchall()}


@pytest.mark.django_db
def test_default_roles_and_groups_created():
    # The post_migrate signal creates default roles and RBAC groups.
    assert Role.objects.filter(role_name="Админ").exists()
    assert Role.objects.filter(role_name="Директор").exists()
    assert Role.objects.filter(role_name="Участник").exists()


@pytest.mark.django_db
def test_role_name_unique(participant_role):
    with pytest.raises(IntegrityError):
        Role.objects.create(role_name="Участник")


@pytest.mark.django_db
def test_question_unique_tour_and_number(question):
    with pytest.raises(IntegrityError):
        Question.objects.create(
            tour_id=1,
            tour_question_number_id=1,
            question_text="dup",
            answer_a="A",
            answer_b="B",
            answer_c="C",
            answer_d="D",
            correct_answer="A",
        )


@pytest.mark.django_db
def test_question_indexes_created():
    assert _table_has_index("tgbot_question", "idx_question_tour_id")


@pytest.mark.django_db
def test_pointstransaction_composite_indexes_created():
    assert _table_has_index("tgbot_pointstransaction", "idx_pt_sender_question")
    assert _table_has_index("tgbot_pointstransaction", "idx_pt_snd_trf_q")


@pytest.mark.django_db
def test_phone_validation(participant_role):
    with pytest.raises(ValidationError):
        Authorization(
            uid="bad",
            full_name="X",
            date_of_birth="2000-01-01",
            phone_number="12345",
            telegram_nickname="x",
            telegram_id="2",
            role=participant_role,
        ).full_clean()


@pytest.mark.django_db
def test_future_date_of_birth_invalid(participant_role):
    with pytest.raises(ValidationError):
        Authorization(
            uid="bad",
            full_name="X",
            date_of_birth="2999-01-01",
            phone_number="89053743009",
            telegram_nickname="x",
            telegram_id="2",
            role=participant_role,
        ).full_clean()


@pytest.mark.django_db
def test_phone_number_formatted_on_save(participant_role):
    auth = Authorization.objects.create(
        uid="uid-fmt",
        full_name="Петров Петр Петрович",
        date_of_birth="1990-05-05",
        phone_number="+7 905-374-3009",
        telegram_nickname="petrov",
        telegram_id="222222",
        role=participant_role,
    )
    assert auth.phone_number == "89053743009"


@pytest.mark.django_db
def test_authorization_creates_custom_user_and_standings(participant_role):
    auth = Authorization.objects.create(
        uid="uid-sig",
        full_name="Сидоров Сидор Сидорович",
        date_of_birth="1990-05-05",
        phone_number="89053743008",
        telegram_nickname="sidorov",
        telegram_id="333333",
        role=participant_role,
    )
    assert CustomUser.objects.filter(username=auth).exists()
    assert Standings.objects.filter(participant_telegram=auth).exists()


@pytest.mark.django_db
def test_delete_custom_user_deletes_authorization(participant_role):
    auth = Authorization.objects.create(
        uid="uid-del",
        full_name="Кузнецов Кузьма",
        date_of_birth="1990-05-05",
        phone_number="89053743007",
        telegram_nickname="kuznetsov",
        telegram_id="444444",
        role=participant_role,
    )
    custom = CustomUser.objects.get(username=auth)
    custom.delete()
    assert not Authorization.objects.filter(id=auth.id).exists()


@pytest.mark.django_db
def test_custom_user_role_getters(participant_role, director_role):
    auth = Authorization.objects.create(
        uid="uid-getter",
        full_name="Геттеров Геттер",
        date_of_birth="1990-05-05",
        phone_number="89053743006",
        telegram_nickname="getter",
        telegram_id="555555",
        role=participant_role,
    )
    custom = CustomUser.objects.get(username=auth)
    assert custom.get_is_active() is True
    assert custom.get_is_staff() is False
    assert custom.get_is_superuser() is False
    assert str(custom.role) == "Участник"


@pytest.mark.django_db
def test_points_transaction_creation(participant, question):
    tx = PointsTransaction.objects.create(
        sender_telegram=participant,
        question=question,
        tournament_points=100,
        is_answered=True,
        is_done=True,
    )
    assert tx.points_datetime is not None
    assert tx.sender_telegram.telegram_id == "111111"


@pytest.mark.django_db
def test_tournament_creation(tournament):
    assert Tournament.objects.filter(tournament_name="Турнир 2024").exists()
