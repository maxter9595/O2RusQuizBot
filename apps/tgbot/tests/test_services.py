"""Unit tests for the services (auth, points, rating, excel)."""

import pytest

from apps.tgbot.constants import (
    MAX_PLACE,
    MODE_QUIZ,
    MODE_TOURNAMENT,
    PLACE_BASE_POINTS,
    PLACE_STEP,
    ROLE_PARTICIPANT,
)
from apps.tgbot.models import (
    Authorization,
    CustomUser,
    PointsTournament,
    PointsTransaction,
    Standings,
)
from apps.tgbot.services import auth_service, excel_service, points_service, rating_service

pytestmark = pytest.mark.django_db


def _make_director(director_role):
    return Authorization.objects.create(
        uid="dir-1",
        full_name="Директор Директорович",
        date_of_birth="1980-01-01",
        phone_number="89053743008",
        telegram_nickname="director",
        telegram_id="888888",
        role=director_role,
    )


# ---------------------------------------------------------------------------
# auth_service
# ---------------------------------------------------------------------------
class TestAuthService:
    def test_register_user_creates_records(self, participant_role):
        auth = auth_service.register_user(
            uid=123,
            full_name="Тест Тестович",
            date_of_birth="2000-01-01",
            phone_number="89053743009",
            telegram_nickname="tester",
            telegram_id="999999",
            password="secret",
        )
        assert auth is not None
        assert auth.role_id == ROLE_PARTICIPANT
        assert CustomUser.objects.filter(username=auth).exists()
        assert Standings.objects.filter(participant_telegram=auth).exists()

    def test_register_user_duplicate_returns_none(self, participant):
        result = auth_service.register_user(
            uid=123,
            full_name="X",
            date_of_birth="2000-01-01",
            phone_number="89053743009",
            telegram_nickname="x",
            telegram_id=participant.telegram_id,
            password="secret",
        )
        assert result is None

    def test_get_custom_user_missing(self):
        assert auth_service.get_custom_user("nonexistent") is None
        assert not auth_service.is_registered("nonexistent")
        assert not auth_service.is_authorized("nonexistent")

    def test_password_flow(self, participant):
        assert auth_service.set_password(participant.telegram_id, "secret")
        assert auth_service.verify_password(participant.telegram_id, "secret")
        assert not auth_service.verify_password(participant.telegram_id, "wrong")

    def test_login_logout(self, participant):
        user = auth_service.login_user(participant.telegram_id)
        assert user.is_authorized is True
        auth_service.logout_user(participant.telegram_id)
        user.refresh_from_db()
        assert user.is_authorized is False


# ---------------------------------------------------------------------------
# points_service
# ---------------------------------------------------------------------------
class TestPointsService:
    def test_create_points_dict(self):
        d = points_service.create_points_dict()
        assert d[1] == PLACE_BASE_POINTS
        assert d[2] == PLACE_BASE_POINTS - PLACE_STEP
        assert len(d) == MAX_PLACE

    def test_calculate_points(self):
        d = points_service.create_points_dict()
        assert points_service.calculate_points(d, 1) == PLACE_BASE_POINTS
        assert points_service.calculate_points(d, 999) == 0

    def test_get_target_quiz(self, question):
        target = points_service.get_target(MODE_QUIZ, tour=question.tour_id, question_number=1)
        assert target == question
        assert points_service.get_target(MODE_QUIZ, tour=999, question_number=999) is None

    def test_get_target_tournament(self, tournament):
        assert (
            points_service.get_target(MODE_TOURNAMENT, tournament_number=tournament.id)
            == tournament
        )
        assert points_service.get_target(MODE_TOURNAMENT, tournament_number=9999) is None

    def test_record_points_quiz(self, participant, question, director_role):
        director = _make_director(director_role)
        points_service.record_points(
            MODE_QUIZ,
            participant.telegram_id,
            director.telegram_id,
            question,
            "tournament_points",
            50,
        )
        tx = PointsTransaction.objects.get(
            sender_telegram_id=participant.telegram_id, question_id=question.id
        )
        assert tx.tournament_points == 50

    def test_record_points_tournament(self, participant, tournament, director_role):
        director = _make_director(director_role)
        points_service.record_points(
            MODE_TOURNAMENT,
            participant.telegram_id,
            director.telegram_id,
            tournament,
            "bonuses",
            30,
        )
        tx = PointsTournament.objects.get(
            sender_telegram_id=participant.telegram_id, tournament_id=tournament.id
        )
        assert tx.bonuses == 30

    def test_record_points_updates_existing(self, participant, question, director_role):
        director = _make_director(director_role)
        points_service.record_points(
            MODE_QUIZ,
            participant.telegram_id,
            director.telegram_id,
            question,
            "tournament_points",
            50,
        )
        points_service.record_points(
            MODE_QUIZ,
            participant.telegram_id,
            director.telegram_id,
            question,
            "tournament_points",
            70,
        )
        assert (
            PointsTransaction.objects.filter(
                sender_telegram_id=participant.telegram_id, question_id=question.id
            ).count()
            == 1
        )

    def test_record_transfer(self, participant, question, director_role):
        director = _make_director(director_role)
        receiver = Authorization.objects.create(
            uid="recv-1",
            full_name="Получатель",
            date_of_birth="1990-01-01",
            phone_number="89053743007",
            telegram_nickname="receiver",
            telegram_id="777777",
            role_id=ROLE_PARTICIPANT,
        )
        points_service.record_transfer(MODE_QUIZ, participant, receiver, director, question, 25)
        tx = PointsTransaction.objects.get(
            sender_telegram_id=participant.telegram_id,
            receiver_telegram_id=receiver.telegram_id,
            question_id=question.id,
        )
        assert tx.points_transferred == 25

    def test_record_answer(self, participant, question):
        points_service.record_answer(participant.telegram_id, question.id, True)
        tx = PointsTransaction.objects.get(
            sender_telegram_id=participant.telegram_id, question_id=question.id
        )
        assert tx.is_answered is True and tx.is_done is True


# ---------------------------------------------------------------------------
# rating_service
# ---------------------------------------------------------------------------
class TestRatingService:
    def test_compute_rating_empty(self):
        data, headers, ranked, error = rating_service.compute_rating(MODE_QUIZ)
        assert error == "Нет участников в турнире"
        assert data is None

    def test_compute_rating_quiz(self, participant, question):
        PointsTransaction.objects.create(
            sender_telegram_id=participant.telegram_id,
            question_id=question.id,
            tournament_points=100,
            is_answered=True,
            is_done=True,
        )
        data, headers, ranked, error = rating_service.compute_rating(MODE_QUIZ)
        assert error is None
        assert len(data) == 1
        assert data[0][1] == participant.full_name
        assert data[0][4] == 100  # total points

    def test_compute_rating_tournament(self, participant, tournament):
        PointsTournament.objects.create(
            sender_telegram_id=participant.telegram_id,
            tournament_id=tournament.id,
            bonuses=42,
        )
        data, headers, ranked, error = rating_service.compute_rating(MODE_TOURNAMENT)
        assert error is None
        assert len(data) == 1
        assert data[0][7] == 42  # bonuses column

    def test_compute_rating_invalid_tour(self, participant):
        data, headers, ranked, error = rating_service.compute_rating(MODE_QUIZ, tour_number="abc")
        assert error == "Нужен именно номер турнира"


# ---------------------------------------------------------------------------
# excel_service
# ---------------------------------------------------------------------------
class TestExcelService:
    def test_build_rating_xlsx(self):
        headers = ["Место", "ФИО"]
        data = [[1, "Иванов"]]
        content = excel_service.build_rating_xlsx(headers, data)
        assert content[:2] == b"PK"  # xlsx is a zip archive

    def test_build_rating_xlsx_filtered(self):
        headers = ["Место", "ФИО", "Ник", "Telegram ID"]
        data = [[1, "Иванов", "ivan", "111"], [2, "Петров", "petr", "222"]]
        content = excel_service.build_rating_xlsx(headers, data, my_telegram_id="111")
        assert content[:2] == b"PK"
