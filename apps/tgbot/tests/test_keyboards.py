"""Tests for keyboard builders."""

from apps.tgbot.constants import ROLE_DIRECTOR, ROLE_PARTICIPANT
from apps.tgbot.keyboards import auth_keyboard, back_keyboard, main_menu_keyboard


def _button_texts(markup):
    texts = []
    for row in markup.keyboard:
        for button in row:
            texts.append(button["text"] if isinstance(button, dict) else button.text)
    return texts


def test_auth_keyboard():
    assert _button_texts(auth_keyboard()) == ["Регистрация", "Авторизация", "Забыл пароль"]


def test_back_keyboard():
    assert _button_texts(back_keyboard()) == ["Главное меню", "Выход"]


def test_main_menu_keyboard_director():
    texts = _button_texts(main_menu_keyboard(ROLE_DIRECTOR))
    assert len(texts) == 12
    assert "Добавить очки за викторину" in texts
    assert "Добавить очки за турнир" in texts
    assert "Начать викторину" not in texts


def test_main_menu_keyboard_participant():
    texts = _button_texts(main_menu_keyboard(ROLE_PARTICIPANT))
    assert len(texts) == 11
    assert "Начать викторину" in texts
    assert "Добавить очки за викторину" not in texts
