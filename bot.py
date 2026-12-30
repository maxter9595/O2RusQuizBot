"""Telegram bot entry point.

Runs the bot with long polling. The bot instance and handler registration live
in ``apps/tgbot/bot.py``; handlers are split across ``apps/tgbot/handlers`` and
business logic lives in ``apps/tgbot/services``.
"""

import os

import django

os.environ.setdefault(key="DJANGO_SETTINGS_MODULE", value="config.settings.dev")
django.setup()

from apps.tgbot.bot import bot  # noqa: E402

if __name__ == "__main__":
    bot.polling()
