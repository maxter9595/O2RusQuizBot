"""Celery task tests (eager mode)."""

from unittest.mock import MagicMock

import pytest
from django.test import override_settings

from apps.tgbot import tasks

pytestmark = pytest.mark.django_db


def test_send_quiz_result_success(monkeypatch):
    bot = MagicMock()
    monkeypatch.setattr(tasks, "_bot", lambda: bot)
    tasks.send_quiz_result.delay(chat_id=123, text="hello")
    bot.send_message.assert_called_once_with(chat_id=123, text="hello")


def test_send_quiz_result_dead_letter_on_final_attempt(monkeypatch):
    bot = MagicMock()
    bot.send_message.side_effect = Exception("Telegram unavailable")
    monkeypatch.setattr(tasks, "_bot", lambda: bot)
    dead_letter = MagicMock()
    monkeypatch.setattr(tasks.dead_letter, "delay", dead_letter)

    # Force the "final attempt" branch without actually retrying.
    tasks.send_quiz_result.max_retries = 0
    result = tasks.send_quiz_result.delay(chat_id=123, text="hello")

    assert result.get() == {"status": "dead-lettered", "chat_id": 123}
    assert dead_letter.called


@override_settings(ADMIN_IDS=[111, 222, 333])
def test_notify_admin_sends_to_all(monkeypatch):
    bot = MagicMock()
    monkeypatch.setattr(tasks, "_bot", lambda: bot)
    tasks.notify_admin.delay(text="alert")
    assert bot.send_message.call_count == 3


def test_broadcast_message_enqueues_all(monkeypatch):
    apply_async = MagicMock()
    monkeypatch.setattr(tasks.send_quiz_result, "apply_async", apply_async)
    result = tasks.broadcast_message.delay(
        text="news", telegram_ids=["1", "2", "3", "4", "5"], batch_size=2, delay_seconds=0
    )
    assert result.get()["messages"] == 5
    assert apply_async.call_count == 5


def test_dead_letter_records_failure():
    result = tasks.dead_letter(task_name="send_quiz_result", payload={"chat_id": 1}, error="boom")
    assert result["task"] == "send_quiz_result"
    assert result["error"] == "boom"
