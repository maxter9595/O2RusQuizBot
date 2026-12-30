"""Reply-keyboard builders for the Telegram bot."""

from telebot import types

from apps.tgbot.constants import ROLE_DIRECTOR


def auth_keyboard():
    """Keyboard for non-registered / logged-out users."""
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    markup.add(
        types.KeyboardButton(text="Регистрация"),
        types.KeyboardButton(text="Авторизация"),
        types.KeyboardButton(text="Забыл пароль"),
    )
    return markup


def back_keyboard():
    """Small keyboard with 'Главное меню' and 'Выход'."""
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    markup.add(
        types.KeyboardButton(text="Главное меню"),
        types.KeyboardButton(text="Выход"),
    )
    return markup


def main_menu_keyboard(role_id):
    """Main menu keyboard — differs for the director and the participant."""
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)

    btn_logout = types.KeyboardButton(text="Выход")
    btn_start_quiz = types.KeyboardButton(text="Начать викторину")
    btn_add_points1 = types.KeyboardButton(text="Добавить очки за викторину")
    btn_add_points2 = types.KeyboardButton(text="Добавить очки за турнир")
    btn_tournament_rating1 = types.KeyboardButton(text="Общий рейтинг по баллам (викторина)")
    btn_tournament_rating2 = types.KeyboardButton(text="Общий рейтинг по баллам (турнир)")
    btn_participant_rating1 = types.KeyboardButton(
        text="Мое место в рейтинге по баллам (викторина)"
    )
    btn_participant_rating2 = types.KeyboardButton(text="Мое место в рейтинге по баллам (турнир)")
    btn_answers_rating = types.KeyboardButton(text="Общий рейтинг по верным ответам (викторина)")
    btn_tour_statistics1 = types.KeyboardButton(text="Общий рейтинг тура по баллам (викторина)")
    btn_tour_statistics2 = types.KeyboardButton(text="Общий рейтинг турнира по баллам (турнир)")
    btn_tours_statistics1 = types.KeyboardButton(text="Общий рейтинг по всем турам (викторина)")
    btn_tours_statistics2 = types.KeyboardButton(text="Общий рейтинг по всем турнирам (турнир)")

    if role_id == ROLE_DIRECTOR:
        markup.add(
            btn_logout,
            btn_add_points1,
            btn_add_points2,
            btn_tournament_rating1,
            btn_tournament_rating2,
            btn_participant_rating1,
            btn_participant_rating2,
            btn_answers_rating,
            btn_tour_statistics1,
            btn_tour_statistics2,
            btn_tours_statistics1,
            btn_tours_statistics2,
        )
    else:
        markup.add(
            btn_logout,
            btn_start_quiz,
            btn_tournament_rating1,
            btn_tournament_rating2,
            btn_participant_rating1,
            btn_participant_rating2,
            btn_answers_rating,
            btn_tour_statistics1,
            btn_tour_statistics2,
            btn_tours_statistics1,
            btn_tours_statistics2,
        )
    return markup
