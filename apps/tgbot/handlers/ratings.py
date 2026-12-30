"""Rating handlers (quiz and tournament leaderboards + Excel export)."""

import os
import tempfile

from apps.tgbot.bot import bot
from apps.tgbot.constants import MODE_QUIZ, MODE_TOURNAMENT, ROLE_PARTICIPANT
from apps.tgbot.handlers.common import require_authorized
from apps.tgbot.handlers.menu import logout, main_menu
from apps.tgbot.keyboards import back_keyboard
from apps.tgbot.models import Authorization, Question, Tournament
from apps.tgbot.services import excel_service, points_service, rating_service


def _format_participant(participant, mode):
    """Format a single rating row (a list) as a text block."""
    lines = [
        f"Место: {participant[0]}",
        f"ФИО: {participant[1]}",
        f"Никнейм в Telegram: {participant[2]}",
        f"Telegram ID: {participant[3]}",
        f"Общее количество баллов: {participant[4]}",
        f"Баллы, начисленные по рейтингу: {participant[5]}",
        f"Баллы, начисленные по РОТ/ПОТ: {participant[6]}",
        f"Баллы, начисленные по бонусам: {participant[7]}",
        f"Прибыль от трансфера баллов: {participant[8]}",
        f"Суммарный доход от трансфера: {participant[9]}",
        f"Суммарный убыток от трансфера: {participant[10]}",
    ]
    if mode == MODE_QUIZ:
        lines += [
            f"Количество правильных ответов: {participant[11]}",
            f"Количество вопросов: {participant[12]}",
            f"Количество туров: {participant[13]}",
        ]
    else:
        lines.append(f"Количество турниров: {participant[11]}")
    return "\n".join(lines) + "\n\n"


def _send_xlsx(message, xlsx_bytes, caption):
    fd, path = tempfile.mkstemp(suffix=".xlsx")
    with os.fdopen(fd, "wb") as f:
        f.write(xlsx_bytes)
    try:
        with open(path, "rb") as doc:
            bot.send_document(message.chat.id, doc, caption=caption)
    finally:
        os.remove(path)


def _send_rating(message, mode, tour_number=None, my_telegram_id=None, sort_param="total_points"):
    data_list, headers, ranked_data, error = rating_service.compute_rating(
        mode, tour_number=tour_number, sort_param=sort_param
    )
    if error:
        bot.reply_to(message, error)
        return

    if (my_telegram_id or tour_number) and not data_list:
        bot.reply_to(message, "Нет результатов")
        return

    xlsx_bytes = excel_service.build_rating_xlsx(headers, data_list, my_telegram_id)

    if not tour_number:
        if not my_telegram_id:
            _send_xlsx(message, xlsx_bytes, "Рейтинг участников турнира")
            message_text = "Список участников в рейтинге:\n\n"
            for participant in data_list:
                message_text += _format_participant(participant, mode)
            bot.reply_to(message, message_text)
        else:
            try:
                idx = list(ranked_data.keys()).index(my_telegram_id)
                participant_data = [headers] + data_list
                participant_data = participant_data[idx + 1]
                full_name = participant_data[1]
                telegram_id = participant_data[3]
                _send_xlsx(message, xlsx_bytes, f"Рейтинг участника ({full_name}, {telegram_id})")
                bot.reply_to(
                    message,
                    "Положение участника в рейтинге:\n\n"
                    + _format_participant(participant_data, mode),
                )
            except ValueError:
                bot.reply_to(message, "Не удалось найти ваш результат в рейтинге")
    else:
        noun = "тура" if mode == MODE_QUIZ else "турнира"
        _send_xlsx(message, xlsx_bytes, f"Рейтинг участников {noun} №{tour_number}")
        message_text = f"Список участников в рейтинге по {noun} № {tour_number}:\n\n"
        for participant in data_list:
            message_text += _format_participant(participant, mode)
        bot.reply_to(message, message_text)


def tournament_rating(message, tour_number=None, my_telegram_id=None, sort_param="total_points"):
    """Quiz leaderboard (PointsTransaction / Question)."""
    _send_rating(message, MODE_QUIZ, tour_number, my_telegram_id, sort_param)


def points_tournament_rating(message, tour_number=None, my_telegram_id=None):
    """Tournament leaderboard (PointsTournament / Tournament)."""
    _send_rating(message, MODE_TOURNAMENT, tour_number, my_telegram_id)


# ---------------------------------------------------------------------------
# Handlers
# ---------------------------------------------------------------------------
@bot.message_handler(
    func=lambda message: "Общий рейтинг по баллам (викторина)" in message.text
    or message.text == "/quiz_rating"
)
def quiz_rating_realization(message):
    user = require_authorized(message)
    if user is None:
        return
    bot.send_message(message.chat.id, "Общий рейтинг по баллам", reply_markup=back_keyboard())
    tournament_rating(message=message)


@bot.message_handler(
    func=lambda message: "Общий рейтинг по баллам (турнир)" in message.text
    or message.text == "/tournament_rating"
)
def tournament_rating_realization(message):
    user = require_authorized(message)
    if user is None:
        return
    bot.send_message(message.chat.id, "Общий рейтинг по баллам", reply_markup=back_keyboard())
    points_tournament_rating(message=message)


@bot.message_handler(
    func=lambda message: "Мое место в рейтинге по баллам (викторина)" in message.text
    or message.text == "/my_quiz_rating"
)
def my_quiz_rating(message):
    _participant_question(message, MODE_QUIZ)


@bot.message_handler(
    func=lambda message: "Мое место в рейтинге по баллам (турнир)" in message.text
    or message.text == "/my_tournam_rating"
)
def my_tournament_rating(message):
    _participant_question(message, MODE_TOURNAMENT)


def _participant_question(message, mode):
    user = require_authorized(message)
    if user is None:
        return

    participants = Authorization.objects.filter(role_id=ROLE_PARTICIPANT)
    if not participants.exists():
        bot.reply_to(message, "Участников в турнире пока нет")
        return

    participants_list = points_service.build_participants_list(participants)
    bot.reply_to(
        message,
        "Список участников: \n" + "\n".join(participants_list),
        reply_markup=back_keyboard(),
    )
    response = bot.reply_to(
        message, "Укажите свой Telegram ID (его вы можете найти в представленном выше списке):"
    )
    bot.register_next_step_handler(response, _process_participant_rating, mode=mode)


def _process_participant_rating(message, mode):
    telegram_id = message.text

    if telegram_id == "Главное меню":
        main_menu(message)
    elif telegram_id == "Выход":
        logout(message)
    elif mode == MODE_QUIZ:
        tournament_rating(message=message, my_telegram_id=telegram_id)
    else:
        points_tournament_rating(message=message, my_telegram_id=telegram_id)


@bot.message_handler(
    func=lambda message: "Общий рейтинг тура по баллам (викторина)" in message.text
    or message.text == "/quiz_tour_stat"
)
def quiz_tour_stat(message):
    user = require_authorized(message)
    if user is None:
        return
    response = bot.reply_to(
        message,
        "Введите номер тура по которому хотите получить статистику",
        reply_markup=back_keyboard(),
    )
    bot.register_next_step_handler(response, process_tour_question)


def process_tour_question(message):
    tour_number = message.text
    if tour_number == "Главное меню":
        main_menu(message)
    elif tour_number == "Выход":
        logout(message)
    else:
        tournament_rating(message, tour_number)


@bot.message_handler(
    func=lambda message: "Общий рейтинг турнира по баллам (турнир)" in message.text
    or message.text == "/tournam_stat"
)
def tournament_tour_stat(message):
    user = require_authorized(message)
    if user is None:
        return
    response = bot.reply_to(
        message,
        "Введите номер турнира по которому хотите получить статистику",
        reply_markup=back_keyboard(),
    )
    bot.register_next_step_handler(response, process_tournament_question)


def process_tournament_question(message):
    tour_number = message.text
    if tour_number == "Главное меню":
        main_menu(message)
    elif tour_number == "Выход":
        logout(message)
    else:
        points_tournament_rating(message, tour_number)


@bot.message_handler(
    func=lambda message: "Общий рейтинг по всем турам (викторина)" in message.text
    or message.text == "/quiz_tours_stat"
)
def tours_output(message):
    user = require_authorized(message)
    if user is None:
        return

    tours = Question.objects.all().values_list("tour_id", flat=True).distinct()
    if tours.exists():
        bot.reply_to(message, "Вывожу результаты туров", reply_markup=back_keyboard())
        for tour in tours:
            tournament_rating(message, tour_number=tour)
    else:
        bot.reply_to(message, "Нет туров для получения статистики")


@bot.message_handler(
    func=lambda message: "Общий рейтинг по всем турнирам (турнир)" in message.text
    or message.text == "/tournams_stat"
)
def tours_output_tournament(message):
    user = require_authorized(message)
    if user is None:
        return

    tours = Tournament.objects.all().values_list("id", flat=True).distinct()
    if tours.exists():
        bot.reply_to(message, "Вывожу результаты туров", reply_markup=back_keyboard())
        for tour in tours:
            points_tournament_rating(message, tour_number=tour)
    else:
        bot.reply_to(message, "Нет туров для получения статистики")


@bot.message_handler(
    func=lambda message: "Общий рейтинг по верным ответам (викторина)" in message.text
    or message.text == "/quiz_answers_rating"
)
def answers_rating(message):
    user = require_authorized(message)
    if user is None:
        return
    bot.reply_to(
        message,
        "Вывожу рейтинг участников с сортировкой по количеству правильных ответов",
        reply_markup=back_keyboard(),
    )
    tournament_rating(message, sort_param="total_right_answers")
