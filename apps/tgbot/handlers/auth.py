"""Registration, login and password-change handlers."""

import re

from django.contrib.auth.hashers import check_password
from django.utils import timezone

from apps.tgbot.bot import bot
from apps.tgbot.handlers.menu import main_menu
from apps.tgbot.keyboards import auth_keyboard
from apps.tgbot.services import auth_service

WELCOME_TEXT = "\n".join(
    [
        "Добро пожаловать!",
        "📝 Для регистрации введите /register",
        "🔒 Для авторизации введите /login",
        "🔒 Для изменения пароля введите /password",
    ]
)


@bot.message_handler(commands=["start"])
def start(message):
    user = auth_service.get_custom_user(message.from_user.id)
    if user is not None and user.is_authorized:
        bot.send_message(chat_id=message.chat.id, text="Вы уже авторизованы")
        return

    bot.reply_to(message, text=WELCOME_TEXT, reply_markup=auth_keyboard())


@bot.message_handler(
    func=lambda message: "Регистрация" in message.text or message.text == "/register"
)
def register(message):
    uid = message.from_user.id
    if auth_service.is_registered(uid):
        bot.reply_to(message, text="Вы уже зарегистрированы!")
        return

    response = bot.reply_to(message, text="Введите ваше ФИО (пример - Иванов Иван Иванович):")
    bot.register_next_step_handler(response, process_full_name)


def process_full_name(message):
    full_name = message.text

    response = bot.reply_to(
        message,
        text="Введите вашу дату рождения в формате ДД.ММ.ГГГГ (пример - 07.07.2007):",
    )
    bot.register_next_step_handler(response, process_date_of_birth, full_name=full_name)


def process_date_of_birth(message, full_name):
    date_of_birth = message.text
    date_pattern = re.compile(r"\d{2}.\d{2}.\d{4}")

    if date_pattern.fullmatch(date_of_birth):
        date_of_birth = "-".join(date_of_birth.split(".")[::-1])

        response = bot.reply_to(
            message,
            text="Введите ваш номер телефона в формате 8xxxxxxxxxx (пример - 89053743009):",
        )
        bot.register_next_step_handler(
            response,
            process_phone_number,
            full_name=full_name,
            date_of_birth=date_of_birth,
        )
    else:
        bot.reply_to(message, text="Введенная дата рождения некорректна")


def process_phone_number(message, full_name, date_of_birth):
    phone_number = message.text
    phone_pattern = re.compile(r"^[8-9]\d{10}$")

    if phone_pattern.match(phone_number):
        response = bot.reply_to(message, text="Введите ваш пароль для авторизации:")
        bot.register_next_step_handler(
            response,
            process_password_registration,
            full_name=full_name,
            date_of_birth=date_of_birth,
            phone_number=phone_number,
        )
    else:
        bot.reply_to(message, text="Введенный номер телефона некорректен")


def process_password_registration(message, full_name, date_of_birth, phone_number):
    password = message.text

    auth_user = auth_service.register_user(
        uid=message.from_user.id,
        full_name=full_name,
        date_of_birth=date_of_birth,
        phone_number=phone_number,
        telegram_nickname=message.from_user.username,
        telegram_id=message.from_user.id,
        password=password,
    )

    if auth_user is None:
        bot.reply_to(message, "Пользователь уже существует")
    else:
        bot.reply_to(message, "Регистрация прошла успешно. Авторизируйтесь через команду /login")


@bot.message_handler(func=lambda message: "Авторизация" in message.text or message.text == "/login")
def login(message):
    uid = message.from_user.id
    if not auth_service.is_registered(uid):
        bot.reply_to(message, "Вы не зарегистрированы. Для регистрации введите /register")
        return

    custom_user = auth_service.get_custom_user(uid)
    if custom_user.is_authorized:
        bot.reply_to(message, "Вы уже авторизованы.")
    else:
        process_login_data(message, custom_user)


def process_login_data(message, custom_user):
    response = bot.reply_to(message, "Введите ваш пароль:")
    bot.register_next_step_handler(response, process_password, custom_user=custom_user)


def process_password(message, custom_user):
    input_password = message.text

    if check_password(input_password, custom_user.password):
        custom_user.last_login = timezone.now()
        custom_user.is_authorized = True
        custom_user.save()
        main_menu(message)
    else:
        bot.reply_to(message, "Неправильный пароль")


@bot.message_handler(
    func=lambda message: "Забыл пароль" in message.text or message.text == "/password"
)
def change_password(message):
    uid = message.from_user.id
    if not auth_service.is_registered(uid):
        bot.reply_to(message, "Вы не зарегистрированы. Для регистрации введите /register")
        return

    custom_user = auth_service.get_custom_user(uid)
    if custom_user.is_authorized:
        bot.reply_to(
            message,
            "Вы авторизованы. Разавторизируйтесь для получения нового пароля: /logout",
        )
    else:
        response = bot.reply_to(message, "Введите ваш новый пароль:")
        bot.register_next_step_handler(response, get_new_password)


def get_new_password(message):
    new_password = message.text

    if auth_service.set_password(message.from_user.id, new_password):
        bot.reply_to(
            message,
            "Изменение пароля прошло успешно. Авторизируйтесь через команду /login",
        )
