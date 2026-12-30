from django.apps import AppConfig


class BotConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.tgbot"
    # Keep the historical label so migrations / content types stay stable.
    label = "tgbot"
    verbose_name = "Telegram quiz bot"
