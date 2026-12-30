"""Shared helpers for handlers (auth guard + reply helpers)."""

from apps.tgbot.bot import bot
from apps.tgbot.keyboards import auth_keyboard
from apps.tgbot.services import auth_service


def reply_not_registered(message):
    bot.reply_to(
        message,
        "Вы не зарегистрированы. Для регистрации введите /register",
        reply_markup=auth_keyboard(),
    )


def reply_not_authorized(message):
    bot.reply_to(
        message,
        "Вы не авторизованы. Для авторизации введите /login",
        reply_markup=auth_keyboard(),
    )


def require_authorized(message):
    """Return the authorized :class:`CustomUser`, or reply an error and return ``None``."""
    user = auth_service.get_custom_user(message.from_user.id)
    if user is None:
        reply_not_registered(message)
        return None
    if not user.is_authorized:
        reply_not_authorized(message)
        return None
    return user
