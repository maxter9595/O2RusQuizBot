"""Director's points-adding flow (quiz and tournament), unified by ``mode``."""

import random

from apps.tgbot.bot import bot
from apps.tgbot.constants import (
    MAX_PLACE,
    MODE_QUIZ,
    MODE_TOURNAMENT,
    POINTS_TYPE_BONUS,
    POINTS_TYPE_PLACE,
    POINTS_TYPE_POT,
    POINTS_TYPE_TRANSFER,
    POT_DIVISOR,
    ROLE_DIRECTOR,
    ROLE_PARTICIPANT,
)
from apps.tgbot.handlers.common import require_authorized
from apps.tgbot.handlers.menu import logout, main_menu
from apps.tgbot.keyboards import back_keyboard
from apps.tgbot.models import Authorization
from apps.tgbot.services import points_service

POINTS_TYPE_MENU_TEXT = "\n".join(
    [
        "Введдите тип начисления баллов в виде числа:",
        "1 - порядковый номер занятого места с шагом 5 баллов",
        "2 - РОТ (ПОТ) [указываем общую цифру, делим на /50 и зачисляем полученные баллы]",
        "3 - произвольная цифра (бонусы)",
        "4 - перевод баллов между участниками",
    ]
)

POINTS_TYPES = (POINTS_TYPE_PLACE, POINTS_TYPE_POT, POINTS_TYPE_BONUS, POINTS_TYPE_TRANSFER)


@bot.message_handler(
    func=lambda message: "Добавить очки за викторину" in message.text
    or message.text == "/add_quiz_points"
)
def add_quiz_points(message):
    _add_points_check(message, MODE_QUIZ)


@bot.message_handler(
    func=lambda message: "Добавить очки за турнир" in message.text
    or message.text == "/add_tournam_points"
)
def add_tournament_points(message):
    _add_points_check(message, MODE_TOURNAMENT)


def _add_points_check(message, mode):
    user = require_authorized(message)
    if user is None:
        return
    if user.role_id != ROLE_DIRECTOR:
        bot.reply_to(message, "Вы не являетесь директором. Вы не можете начислять баллы")
        return

    response = bot.reply_to(message, POINTS_TYPE_MENU_TEXT, reply_markup=back_keyboard())
    bot.register_next_step_handler(response, _process_add_tour, mode=mode, uid=message.from_user.id)


def _process_add_tour(message, mode, uid):
    points_type = message.text

    if points_type == "Главное меню":
        main_menu(message)
    elif points_type == "Выход":
        logout(message)
    else:
        if mode == MODE_QUIZ:
            prompt = "Введите номер тура:"
            next_handler = _process_add_question_number
        else:
            prompt = "Введите номер турнира:"
            next_handler = _process_add_points_type

        reply = bot.reply_to(message, prompt)
        if mode == MODE_QUIZ:
            bot.register_next_step_handler(
                reply, next_handler, mode=mode, uid=uid, points_type=points_type
            )
        else:
            bot.register_next_step_handler(
                reply, next_handler, mode=mode, uid=uid, points_type=points_type
            )


def _process_add_question_number(message, mode, uid, points_type):
    """Quiz only: ask for the question number within the selected tour."""
    tour = message.text

    if tour == "Главное меню":
        main_menu(message)
    elif tour == "Выход":
        logout(message)
    elif not tour.isdigit() or int(tour) <= 0:
        bot.reply_to(message, "Некорректный ввод номера тура (число должно быть больше нуля)")
    else:
        reply = bot.reply_to(message, "Введите номер вопроса:")
        bot.register_next_step_handler(
            reply,
            _process_add_points_type,
            mode=mode,
            uid=uid,
            points_type=points_type,
            tour=tour,
        )


def _process_add_points_type(message, mode, uid, points_type, tour=None, tournament_number=None):
    number = message.text

    if number == "Главное меню":
        main_menu(message)
        return
    if number == "Выход":
        logout(message)
        return

    if not number.isdigit() or int(number) <= 0:
        bot.reply_to(
            message,
            "Некорректный ввод номера "
            + ("вопроса" if mode == MODE_QUIZ else "турнира")
            + " (число должно быть больше нуля)",
        )
        return

    if mode == MODE_QUIZ:
        question_number = number
    else:
        tournament_number = number

    if points_type not in POINTS_TYPES:
        bot.reply_to(
            message,
            "Некорректный тип начисления баллов. Пожалуйста, выберите один из предложенных вариантов",
        )
        return

    participants = Authorization.objects.filter(role_id=ROLE_PARTICIPANT)
    participants_list = points_service.build_participants_list(participants)

    if not participants_list:
        bot.reply_to(message, "У вас отсутствуют участники")
        return

    total_participants = len(participants_list)
    bot.reply_to(message, "Список участников: \n" + "\n".join(participants_list))

    if points_type == POINTS_TYPE_PLACE:
        response = bot.reply_to(
            message, "Выберите по ID участника, которому будем ставить место в рейтинге:"
        )
        bot.register_next_step_handler(
            response,
            _process_points_type_1_place,
            mode=mode,
            uid=uid,
            total_participants=total_participants,
            tour=tour,
            question_number=question_number if mode == MODE_QUIZ else None,
            tournament_number=tournament_number if mode == MODE_TOURNAMENT else None,
        )

    elif points_type == POINTS_TYPE_POT:
        response = bot.reply_to(message, "Выберите по ID участника, которому назначаем баллы")
        bot.register_next_step_handler(
            response,
            _process_points_type_2_digit,
            mode=mode,
            uid=uid,
            tour=tour,
            question_number=question_number if mode == MODE_QUIZ else None,
            tournament_number=tournament_number if mode == MODE_TOURNAMENT else None,
        )

    elif points_type == POINTS_TYPE_BONUS:
        response = bot.reply_to(message, "Выберите по ID участника, которому назначаем баллы:")
        bot.register_next_step_handler(
            response,
            _process_points_type_3_bonuses,
            mode=mode,
            uid=uid,
            tour=tour,
            question_number=question_number if mode == MODE_QUIZ else None,
            tournament_number=tournament_number if mode == MODE_TOURNAMENT else None,
        )

    else:  # POINTS_TYPE_TRANSFER
        if total_participants < 2:
            bot.reply_to(message, "Недостаточное количество участников для начисления баллов")
        else:
            response = bot.reply_to(
                message, "Выберите участника, у которого забираем баллы по его ID в БД:"
            )
            bot.register_next_step_handler(
                response,
                _process_points_type_4_receiver,
                mode=mode,
                uid=uid,
                tour=tour,
                question_number=question_number if mode == MODE_QUIZ else None,
                tournament_number=tournament_number if mode == MODE_TOURNAMENT else None,
            )


# ---------------------------------------------------------------------------
# Type 1 — place in rating
# ---------------------------------------------------------------------------
def _process_points_type_1_place(
    message, mode, uid, total_participants, tour, question_number, tournament_number
):
    participant_id = message.text

    if participant_id == "Главное меню":
        main_menu(message)
        return
    if participant_id == "Выход":
        logout(message)
        return

    if not participant_id.isdigit() or int(participant_id) <= 0:
        bot.reply_to(message, "ID должно быть числом и больше нуля")
        return

    participant = points_service.get_participant(int(participant_id))
    if participant is None:
        bot.reply_to(message, "Участника не существует в БД")
        return

    text = (
        f"Введите номер места в рейтинге для следующего участника: "
        f"{participant.full_name} (Telegram: {participant.telegram_nickname}, "
        f"{participant.telegram_id}). На текущий момент можно ввести место в диапазоне от 1 до "
        f"{total_participants}"
    )
    response = bot.reply_to(message, text)
    bot.register_next_step_handler(
        response,
        _process_points_type_1_place_points,
        mode=mode,
        uid=uid,
        total_participants=total_participants,
        participant=participant,
        tour=tour,
        question_number=question_number,
        tournament_number=tournament_number,
    )


def _process_points_type_1_place_points(
    message, mode, uid, total_participants, participant, tour, question_number, tournament_number
):
    place = message.text

    if place == "Главное меню":
        main_menu(message)
        return
    if place == "Выход":
        logout(message)
        return

    if not place.isdigit() or int(place) <= 0:
        bot.reply_to(message, "Некорректный ввод места в рейтинге (число должно быть больше нуля)")
        return
    if int(place) > total_participants:
        bot.reply_to(
            message, f"Место в рейтинге должно быть в диапазоне от 1 до {total_participants}"
        )
        return

    points_dict = points_service.create_points_dict(
        max_place=total_participants if total_participants > MAX_PLACE else MAX_PLACE
    )
    points = points_service.calculate_points(points_dict, int(place))

    transferor = Authorization.objects.filter(telegram_id=str(uid)).first()
    target = points_service.get_target(
        mode, tour=tour, question_number=question_number, tournament_number=tournament_number
    )

    if target is None:
        bot.reply_to(message, "Пара 'тур-вопрос' не существует в БД")
        return

    points_service.record_points(
        mode, participant.telegram_id, transferor.telegram_id, target, "tournament_points", points
    )
    bot.reply_to(
        message,
        f"Участник {participant.full_name} получил {points} баллов за {place} место в рейтине",
    )


# ---------------------------------------------------------------------------
# Type 2 — POT/РОТ
# ---------------------------------------------------------------------------
def _process_points_type_2_digit(message, mode, uid, tour, question_number, tournament_number):
    participant_id = message.text

    if participant_id == "Главное меню":
        main_menu(message)
        return
    if participant_id == "Выход":
        logout(message)
        return

    if not participant_id.isdigit() or int(participant_id) <= 0:
        bot.reply_to(message, "ID должно быть числом и больше нуля")
        return

    participant = points_service.get_participant(int(participant_id))
    if participant is None:
        bot.reply_to(message, "Участника не существует в БД")
        return

    response = bot.reply_to(message, "Введите общую цифру для начисления баллов:")
    bot.register_next_step_handler(
        response,
        _process_points_type_2_pot,
        mode=mode,
        uid=uid,
        tour=tour,
        question_number=question_number,
        tournament_number=tournament_number,
        participant=participant,
    )


def _process_points_type_2_pot(
    message, mode, uid, tour, question_number, tournament_number, participant
):
    digit = message.text

    if digit == "Главное меню":
        main_menu(message)
        return
    if digit == "Выход":
        logout(message)
        return

    if not digit.isdigit() or int(digit) <= 0:
        bot.reply_to(message, "Некорректный ввод общей цифры (число должно быть больше нуля)")
        return

    points = int(digit) / POT_DIVISOR
    transferor = Authorization.objects.filter(telegram_id=str(uid)).first()
    target = points_service.get_target(
        mode, tour=tour, question_number=question_number, tournament_number=tournament_number
    )

    if target is None:
        bot.reply_to(message, "Пара 'тур-вопрос' не существует в БД")
        return

    points_service.record_points(
        mode,
        participant.telegram_id,
        transferor.telegram_id,
        target,
        "points_received_or_transferred",
        points,
    )
    bot.reply_to(message, f"Участник {participant.full_name} получил {int(points)} баллов")


# ---------------------------------------------------------------------------
# Type 3 — bonuses
# ---------------------------------------------------------------------------
def _process_points_type_3_bonuses(message, mode, uid, tour, question_number, tournament_number):
    participant_id = message.text

    if participant_id == "Главное меню":
        main_menu(message)
        return
    if participant_id == "Выход":
        logout(message)
        return

    if not participant_id.isdigit() or int(participant_id) <= 0:
        bot.reply_to(message, "ID должно быть числом и больше нуля")
        return

    participant = points_service.get_participant(int(participant_id))
    if participant is None:
        bot.reply_to(message, "Участника не существует в БД")
        return

    response = bot.reply_to(
        message,
        "Введите размер бонуса (если хотите автоматом задать рандомное число введите 'random'):",
    )
    bot.register_next_step_handler(
        response,
        _process_points_type_3_random,
        mode=mode,
        uid=uid,
        tour=tour,
        question_number=question_number,
        tournament_number=tournament_number,
        participant=participant,
    )


def _process_points_type_3_random(
    message, mode, uid, tour, question_number, tournament_number, participant
):
    bonuses = message.text

    if bonuses == "Главное меню":
        main_menu(message)
        return
    if bonuses == "Выход":
        logout(message)
        return

    if bonuses.isdigit():
        if int(bonuses) <= 0:
            bot.reply_to(message, "Размер бонуса должен быть больше нуля")
            return
        _record_bonus(
            message, mode, uid, tour, question_number, tournament_number, participant, int(bonuses)
        )
    elif bonuses == "random":
        response = bot.reply_to(
            message,
            "Введите минимальный и максимальный возможный размер бонуса через запятую (пример - 1, 100):",
        )
        bot.register_next_step_handler(
            response,
            _process_points_type_3_result,
            mode=mode,
            uid=uid,
            tour=tour,
            question_number=question_number,
            tournament_number=tournament_number,
            participant=participant,
            bonuses=None,
        )
    else:
        bot.reply_to(message, "Некорректный ввод размера бонуса")


def _process_points_type_3_result(
    message, mode, uid, tour, question_number, tournament_number, participant, bonuses
):
    if bonuses is None:
        random_bonuses = message.text

        if random_bonuses == "Главное меню":
            main_menu(message)
            return
        if random_bonuses == "Выход":
            logout(message)
            return

        parts = random_bonuses.replace(" ", "").split(",")
        if len(parts) != 2 or not (parts[0].isdigit() and parts[1].isdigit()):
            bot.reply_to(message, "Некорректный ввод диапазона бонуса")
            return
        a, b = int(parts[0]), int(parts[1])
        if a <= 0 or b <= 0:
            bot.reply_to(message, "Принимаются только положительные числа")
            return
        if b <= a:
            bot.reply_to(
                message,
                "Диапазон бонуса должен быть указан от меньшего к большему в формате 'a, b'",
            )
            return
        bonuses = random.randint(a, b)  # nosec B311

    if bonuses:
        _record_bonus(
            message, mode, uid, tour, question_number, tournament_number, participant, bonuses
        )


def _record_bonus(
    message, mode, uid, tour, question_number, tournament_number, participant, bonuses
):
    transferor = Authorization.objects.filter(telegram_id=str(uid)).first()
    target = points_service.get_target(
        mode, tour=tour, question_number=question_number, tournament_number=tournament_number
    )

    if target is None:
        bot.reply_to(message, "Пара 'тур-вопрос' не существует в БД")
        return

    points_service.record_points(
        mode, participant.telegram_id, transferor.telegram_id, target, "bonuses", bonuses
    )
    bot.reply_to(
        message,
        f"Баллы начислены участнику {participant.full_name} в размере {bonuses} баллов/балла",
    )


# ---------------------------------------------------------------------------
# Type 4 — transfer
# ---------------------------------------------------------------------------
def _process_points_type_4_receiver(message, mode, uid, tour, question_number, tournament_number):
    sender_id = message.text

    if sender_id == "Главное меню":
        main_menu(message)
        return
    if sender_id == "Выход":
        logout(message)
        return

    if not sender_id.isdigit() or int(sender_id) <= 0:
        bot.reply_to(message, "ID должно быть числом и больше нуля")
        return

    sender = points_service.get_participant(int(sender_id))
    if sender is None:
        bot.reply_to(message, "Участника не существует в БД")
        return

    response = bot.reply_to(message, "Выберите участника, которому начисляем баллы по его ID в БД:")
    bot.register_next_step_handler(
        response,
        _process_points_type_4_amount,
        mode=mode,
        uid=uid,
        tour=tour,
        question_number=question_number,
        tournament_number=tournament_number,
        sender=sender,
    )


def _process_points_type_4_amount(
    message, mode, uid, tour, question_number, tournament_number, sender
):
    receiver_id = message.text

    if receiver_id == "Главное меню":
        main_menu(message)
        return
    if receiver_id == "Выход":
        logout(message)
        return

    if not receiver_id.isdigit() or int(receiver_id) <= 0:
        bot.reply_to(message, "Некорректный ID участника")
        return

    receiver = points_service.get_participant(int(receiver_id))
    if receiver is None:
        bot.reply_to(message, "Некорректный ID участника")
        return

    if int(receiver.telegram_id) == int(sender.telegram_id):
        bot.reply_to(message, "Нельзя переводить баллы самому себе")
        return
    if receiver.role_id != ROLE_PARTICIPANT:
        bot.reply_to(message, "Я принимаю только участников")
        return

    response = bot.reply_to(message, "Введите количество начисляемых баллов:")
    bot.register_next_step_handler(
        response,
        _process_points_type_4_result,
        mode=mode,
        uid=uid,
        tour=tour,
        question_number=question_number,
        tournament_number=tournament_number,
        sender=sender,
        receiver=receiver,
    )


def _process_points_type_4_result(
    message, mode, uid, tour, question_number, tournament_number, sender, receiver
):
    amount = message.text

    if amount == "Главное меню":
        main_menu(message)
        return
    if amount == "Выход":
        logout(message)
        return

    if not amount.isdigit() or int(amount) <= 0:
        bot.reply_to(message, "Количество начисляемых баллов должно быть числом больше 0")
        return

    transferor = Authorization.objects.filter(telegram_id=str(uid)).first()
    target = points_service.get_target(
        mode, tour=tour, question_number=question_number, tournament_number=tournament_number
    )

    if target is None:
        bot.reply_to(message, "Пара 'тур-вопрос' не существует в БД")
        return

    points_service.record_transfer(mode, sender, receiver, transferor, target, int(amount))
    bot.reply_to(
        message, f"Баллы начислены участнику {receiver.full_name} в размере {amount} баллов/балла"
    )
