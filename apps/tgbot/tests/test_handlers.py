"""Tests for Telegram handlers (mocking the bot's I/O)."""

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from apps.tgbot.bot import bot
from apps.tgbot.handlers import auth, menu, points, quiz, ratings
from apps.tgbot.models import Authorization
from apps.tgbot.services import auth_service

_phone_counter = 0


def make_message(text, uid=12345, username="tester"):
    return SimpleNamespace(
        text=text,
        chat=SimpleNamespace(id=999),
        from_user=SimpleNamespace(id=uid, username=username),
    )


def _text(call):
    """Extract the text argument from a ``reply_to``/``send_message`` call."""
    if call is None:
        return ""
    args, kwargs = call[0], call[1]
    if "text" in kwargs:
        return kwargs["text"]
    if len(args) >= 2:
        return args[1]
    return ""


@pytest.fixture
def mock_bot(monkeypatch):
    reply_to = MagicMock(return_value=SimpleNamespace())
    send_message = MagicMock()
    register_next = MagicMock()
    monkeypatch.setattr(bot, "reply_to", reply_to)
    monkeypatch.setattr(bot, "send_message", send_message)
    monkeypatch.setattr(bot, "register_next_step_handler", register_next)
    return SimpleNamespace(
        reply_to=reply_to, send_message=send_message, register_next=register_next
    )


def _make_auth(telegram_id, role):
    """Create an Authorization directly (the signal creates its CustomUser)."""
    global _phone_counter
    _phone_counter += 1
    return Authorization.objects.create(
        uid=str(telegram_id),
        full_name="Тест Тестович",
        date_of_birth="2000-01-01",
        phone_number=f"8911{_phone_counter:07d}",
        telegram_nickname=f"nick{telegram_id}",
        telegram_id=telegram_id,
        role=role,
    )


def _login(telegram_id):
    auth_service.login_user(telegram_id)


@pytest.mark.django_db
class TestAuthHandlers:
    def test_start_not_registered(self, mock_bot):
        auth.start(make_message("/start", uid=1))
        assert mock_bot.reply_to.called

    def test_start_authorized(self, mock_bot, participant):
        _login(participant.telegram_id)
        auth.start(make_message("/start", uid=111111))
        mock_bot.send_message.assert_called_once()
        assert "уже авторизованы" in _text(mock_bot.send_message.call_args)

    def test_register_new(self, mock_bot):
        auth.register(make_message("/register", uid=2))
        mock_bot.register_next.assert_called_once()
        assert "ФИО" in _text(mock_bot.reply_to.call_args)

    def test_register_existing(self, mock_bot, participant):
        auth.register(make_message("/register", uid=111111))
        assert "уже зарегистрированы" in _text(mock_bot.reply_to.call_args)

    def test_login_not_registered(self, mock_bot):
        auth.login(make_message("/login", uid=3))
        assert "не зарегистрированы" in _text(mock_bot.reply_to.call_args)


@pytest.mark.django_db
class TestMenuHandlers:
    def test_main_menu_not_registered(self, mock_bot):
        menu.main_menu(make_message("/main_menu", uid=4))
        assert "не зарегистрированы" in _text(mock_bot.reply_to.call_args)

    def test_main_menu_authorized(self, mock_bot, participant):
        _login(participant.telegram_id)
        menu.main_menu(make_message("/main_menu", uid=111111))
        assert _text(mock_bot.reply_to.call_args) == "Главное меню"

    def test_logout_not_registered(self, mock_bot):
        menu.logout(make_message("/logout", uid=5))
        assert "не зарегистрированы" in _text(mock_bot.reply_to.call_args)

    def test_logout_authorized(self, mock_bot, participant):
        _login(participant.telegram_id)
        menu.logout(make_message("/logout", uid=111111))
        assert "вышли" in _text(mock_bot.reply_to.call_args)


@pytest.mark.django_db
class TestPointsHandlers:
    def test_add_points_not_authorized(self, mock_bot, participant):
        points.add_quiz_points(make_message("/add_quiz_points", uid=111111))
        assert "не авторизованы" in _text(mock_bot.reply_to.call_args)

    def test_add_points_not_director(self, mock_bot, participant):
        _login(participant.telegram_id)
        points.add_quiz_points(make_message("/add_quiz_points", uid=111111))
        assert "не являетесь директором" in _text(mock_bot.reply_to.call_args)

    def test_add_points_director(self, mock_bot, director_role):
        director = _make_auth(555555, director_role)
        _login(director.telegram_id)
        points.add_quiz_points(make_message("/add_quiz_points", uid=555555))
        assert mock_bot.register_next.called
        assert "тип начисления баллов" in _text(mock_bot.reply_to.call_args)


@pytest.mark.django_db
class TestQuizHandlers:
    def test_start_quiz_no_questions(self, mock_bot):
        quiz.start_quiz_menu(make_message("/start_quiz", uid=7))
        assert "Нет доступных туров" in _text(mock_bot.reply_to.call_args)

    def test_start_quiz_with_questions(self, mock_bot, question):
        quiz.start_quiz_menu(make_message("/start_quiz", uid=8))
        assert "Выберите тур" in _text(mock_bot.reply_to.call_args)


@pytest.mark.django_db
class TestRatingHandlers:
    def test_rating_not_authorized(self, mock_bot, participant):
        ratings.quiz_rating_realization(make_message("/quiz_rating", uid=111111))
        assert "не авторизованы" in _text(mock_bot.reply_to.call_args)
