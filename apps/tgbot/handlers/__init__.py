"""Handler modules — importing them registers handlers on the shared bot."""

from apps.tgbot.handlers import auth, menu, points, quiz, ratings  # noqa: F401

__all__ = ["auth", "menu", "points", "quiz", "ratings"]
