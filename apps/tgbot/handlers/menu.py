"""Main menu and logout handlers."""

from apps.tgbot.bot import bot
from apps.tgbot.handlers.common import reply_not_authorized
from apps.tgbot.keyboards import auth_keyboard, main_menu_keyboard
from apps.tgbot.services import auth_service


@bot.message_handler(
    func=lambda message: "Главное меню" in message.text or message.text == "/main_menu"
)
def main_menu(message):
    user = auth_service.get_custom_user(message.from_user.id)
    if user is None:
        # The original replied without a keyboard here — kept as-is.
        bot.reply_to(message, "Вы не зарегистрированы. Для регистрации введите /register")
        return
    if not user.is_authorized:
        reply_not_authorized(message)
        return
    bot.reply_to(message, "Главное меню", reply_markup=main_menu_keyboard(user.role_id))


@bot.message_handler(func=lambda message: "Выход" in message.text or message.text == "/logout")
def logout(message):
    uid = message.from_user.id
    if not auth_service.is_registered(uid):
        bot.reply_to(
            message,
            "Вы не зарегистрированы. Для регистрации введите /register",
            reply_markup=auth_keyboard(),
        )
        return

    user = auth_service.get_custom_user(uid)
    if user is not None and user.is_authorized:
        auth_service.logout_user(uid)
        bot.reply_to(message, "Вы успешно вышли из аккаунта.", reply_markup=auth_keyboard())
    else:
        reply_not_authorized(message)
