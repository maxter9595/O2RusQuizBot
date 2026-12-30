"""Telegram bot instance and handler registration.

Creates the shared :data:`bot` and imports the handler package so that all
``@bot.message_handler`` decorators are applied.
"""

import telebot
from django.conf import settings

bot = telebot.TeleBot(settings.BOT_TOKEN)

# Importing the handler package registers all handlers on ``bot``.
from apps.tgbot import handlers  # noqa: E402, F401
