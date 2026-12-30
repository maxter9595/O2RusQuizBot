"""Celery tasks for the Telegram bot.

All outbound Telegram I/O is moved here so message handlers stay fast and
delivery is retried asynchronously (exponential backoff + dead-letter queue).

Run a worker with::

    celery -A config worker -l info -Q default,broadcast,dlq
"""

import logging
import time

from celery import shared_task
from django.conf import settings

logger = logging.getLogger(__name__)


def _bot():
    """Lazily build a ``telebot.TeleBot`` instance (test-friendly seam)."""
    import telebot

    return telebot.TeleBot(settings.BOT_TOKEN)


@shared_task
def dead_letter(task_name, payload, error):
    """Dead-letter handler.

    Receives messages that failed all retries. In production this should be
    persisted (DB table / file) or pushed to a dedicated ``dlq`` queue so an
    operator can replay or inspect them.
    """
    logger.error("Dead-letter: task=%s payload=%s error=%s", task_name, payload, error)
    return {"task": task_name, "payload": payload, "error": error}


@shared_task(bind=True, max_retries=3, acks_late=True, reject_on_worker_lost=True)
def send_quiz_result(self, chat_id, text):
    """Send a quiz result message with exponential-backoff retry + DLQ.

    Retries with delays 60s, 120s, 240s; the final failure is routed to
    ``dead_letter`` and the task returns without raising (already handled).
    """
    try:
        _bot().send_message(chat_id=chat_id, text=text)
    except Exception as exc:  # noqa: BLE001 - retry any transient Telegram error
        if self.request.retries >= self.max_retries:
            dead_letter.delay(
                task_name="send_quiz_result",
                payload={"chat_id": chat_id, "text": text},
                error=str(exc),
            )
            return {"status": "dead-lettered", "chat_id": chat_id}
        countdown = 60 * (2**self.request.retries)
        raise self.retry(exc=exc, countdown=countdown)  # noqa: B904


@shared_task(bind=True, max_retries=3, acks_late=True, reject_on_worker_lost=True)
def notify_admin(self, text):
    """Notify all admins (``ADMIN_IDS``) about an important event."""
    for admin_id in settings.ADMIN_IDS:
        try:
            _bot().send_message(chat_id=admin_id, text=text)
        except Exception as exc:  # noqa: BLE001
            countdown = 60 * (2**self.request.retries)
            raise self.retry(exc=exc, countdown=countdown)  # noqa: B904
    return {"status": "notified", "admins": len(settings.ADMIN_IDS)}


@shared_task(acks_late=True)
def broadcast_message(text, telegram_ids, batch_size=25, delay_seconds=1.0):
    """Broadcast a message in batches with simple rate limiting.

    Each message is enqueued as a ``send_quiz_result`` task with an increasing
    ``countdown`` so the worker does not flood the Telegram API.
    """
    total = 0
    for i in range(0, len(telegram_ids), batch_size):
        batch = telegram_ids[i : i + batch_size]
        for offset, tg_id in enumerate(batch):
            send_quiz_result.apply_async(args=(tg_id, text), countdown=offset * delay_seconds)
            total += 1
        time.sleep(0.05)  # small pause between batches to smooth the burst
    return {"status": "enqueued", "messages": total}
