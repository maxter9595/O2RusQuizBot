"""Quiz flow handlers: tour selection, questions, answers."""

from telebot import types

from apps.tgbot.bot import bot
from apps.tgbot.constants import ROLE_PARTICIPANT
from apps.tgbot.handlers.common import reply_not_authorized, reply_not_registered
from apps.tgbot.handlers.menu import logout, main_menu
from apps.tgbot.keyboards import back_keyboard
from apps.tgbot.models import PointsTransaction, Question
from apps.tgbot.services import auth_service, points_service


@bot.message_handler(
    func=lambda message: "Начать викторину" in message.text or message.text == "/start_quiz"
)
def start_quiz_menu(message):
    questions = Question.objects.all()

    if not questions.exists():
        bot.reply_to(message, "Нет доступных туров для викторины")
        return

    tours = questions.values_list("tour_id", flat=True).distinct()

    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    for tour in tours:
        markup.add(types.KeyboardButton(text=str(tour)))

    reply = bot.reply_to(message, "Выберите тур для начала викторины:", reply_markup=markup)
    bot.register_next_step_handler(reply, start_quiz, tours=[str(tour) for tour in tours])


def start_quiz(message, tours, question_number=None, tour_id=None, question_id=None):
    is_tour_number = False
    is_over = False
    is_repeat = False
    uid = message.from_user.id

    tour_input = None
    if not tour_id:
        tour_input = message.text
        if tour_input in tours:
            is_tour_number = True
    elif tour_id in tours:
        is_tour_number = True

    if not is_tour_number:
        bot.reply_to(message, "Тур завершен", reply_markup=back_keyboard())
        return

    user = auth_service.get_custom_user(uid)
    if user is None:
        reply_not_registered(message)
        return
    if not user.is_authorized:
        reply_not_authorized(message)
        return

    if user.role_id != ROLE_PARTICIPANT:
        bot.reply_to(message, "Вы не являетесь участником турнира")
        return

    effective_tour = tour_input if not tour_id else tour_id
    questions = Question.objects.filter(tour_id=effective_tour)

    if not questions.exists():
        bot.reply_to(message, "Нет вопросов для викторины")
        return

    if not question_id:
        question_ids = [question.id for question in questions]
        question_id = min(question_ids)

    if not question_number:
        question_number = 1
        participant = PointsTransaction.objects.filter(
            sender_telegram_id=message.from_user.id, question_id__in=question_ids
        )
        if participant.exists():
            sum_is_done = len(participant.values_list("is_done", flat=True))
            if sum_is_done == questions.count():
                is_over = True
                is_repeat = True
                question = None
                bot.reply_to(message, "Викторина уже завершена", reply_markup=back_keyboard())
        else:
            bot.reply_to(message, "Начинаем викторину")

        if not is_over:
            question = Question.objects.filter(
                tour_question_number_id=question_number, tour_id=effective_tour
            )
    else:
        question = Question.objects.filter(
            tour_question_number_id=question_number, tour_id=effective_tour
        )

    if question:
        tour = question.first().tour_id
        tour_question_number_id = question.first().tour_question_number_id
        question_text = question.first().question_text
        answer_explanation = question.first().explanation[1:][:-1]

        answer_dict = {
            "A": question.first().answer_a,
            "B": question.first().answer_b,
            "C": question.first().answer_c,
            "D": question.first().answer_d,
        }
        correct_answer = answer_dict.get(question.first().correct_answer)

        participant = PointsTransaction.objects.filter(
            sender_telegram_id=message.from_user.id, question_id=question_id
        )

        if not participant.exists() or participant.first().is_done == 0:
            bot.reply_to(
                message,
                text=f"### Тур № {tour} ### Вопрос № {tour_question_number_id} ###",
            )

        markup = types.ReplyKeyboardMarkup(row_width=2)
        for option in list(answer_dict.values()):
            markup.add(types.KeyboardButton(option))

        bot.send_message(message.chat.id, text=question_text, reply_markup=markup)

        image_path = question.first().image
        if image_path:
            try:
                with open(image_path.path, "rb") as photo:
                    bot.send_photo(chat_id=message.chat.id, photo=photo)
            except Exception as exc:  # noqa: BLE001 - image is best-effort
                print(f"Ошибка при отправке фото: {exc}")

        try:
            bot.register_next_step_handler(
                message,
                handle_answer,
                correct_answer=correct_answer,
                question_number=question_number,
                answer_explanation=answer_explanation,
                tours=tours,
                tour_id=effective_tour,
                question_id=question_id,
            )
        except TypeError:
            pass
    elif not is_repeat:
        bot.reply_to(message, "На этом викторина тура окончена", reply_markup=back_keyboard())


@bot.message_handler(func=lambda message: True)
def handle_answer(
    message,
    correct_answer=None,
    answer_explanation=None,
    question_number=None,
    tours=None,
    tour_id=None,
    question_id=None,
):
    uid = message.from_user.id

    if message.text == "Главное меню":
        main_menu(message)
    elif message.text == "Выход":
        logout(message)
    elif message.text == correct_answer:
        bot.send_message(
            message.chat.id,
            f"Верно! \n{answer_explanation}",
            reply_markup=types.ReplyKeyboardRemove(),
        )
        points_service.record_answer(uid, question_id, is_correct=True)
        start_quiz(
            message,
            tours=tours,
            tour_id=tour_id,
            question_number=question_number + 1,
            question_id=question_id + 1,
        )
    else:
        bot.send_message(
            message.chat.id,
            f"Неверно! \n{answer_explanation}",
            reply_markup=types.ReplyKeyboardRemove(),
        )
        points_service.record_answer(uid, question_id, is_correct=False)
        start_quiz(
            message,
            tours=tours,
            tour_id=tour_id,
            question_number=question_number + 1,
            question_id=question_id + 1,
        )
