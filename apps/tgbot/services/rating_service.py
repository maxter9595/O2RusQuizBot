"""Rating computation (quiz and tournament) — pure functions.

Returns structured data; the handlers are responsible for rendering messages
and building the Excel document.
"""

from apps.tgbot.constants import MODE_QUIZ, ROLE_PARTICIPANT
from apps.tgbot.models import (
    Authorization,
    PointsTournament,
    PointsTransaction,
    Question,
    Tournament,
)

QUIZ_HEADERS = [
    "Место",
    "ФИО",
    "Никнейм в Telegram",
    "Telegram ID",
    "Общее количество баллов",
    "Баллы, начисленные по типу 1 (рейтинг)",
    "Баллы, начисленные по типу 2 (РОТ/ПОТ)",
    "Баллы, начисленные по типу 3 (бонусы)",
    "Баллы, начисленные по типу 4 (прибыль от трансфера)",
    "Суммарный доход от трансфера",
    "Суммарный убыток от трансфера",
    "Количество правильных ответов",
    "Количество вопросов",
    "Количество туров",
]

TOURNAMENT_HEADERS = [
    "Место",
    "ФИО",
    "Никнейм в Telegram",
    "Telegram ID",
    "Общее количество баллов",
    "Баллы, начисленные по типу 1 (рейтинг)",
    "Баллы, начисленные по типу 2 (РОТ/ПОТ)",
    "Баллы, начисленные по типу 3 (бонусы)",
    "Баллы, начисленные по типу 4 (прибыль от трансфера)",
    "Суммарный доход от трансфера",
    "Суммарный убыток от трансфера",
    "Количество турниров",
]


def _transaction_model(mode):
    return PointsTransaction if mode == MODE_QUIZ else PointsTournament


def _validate_target(mode, tour_number):
    """Validate ``tour_number`` and return the target ids, or an error string."""
    if not str(tour_number).isdigit():
        return "Нужен именно номер турнира", None
    if int(tour_number) <= 0:
        return "Нужно именно положительное число", None

    if mode == MODE_QUIZ:
        questions = Question.objects.filter(tour_id=int(tour_number))
        if not questions.exists():
            return "Номера тура не существует", None
        return None, [question.id for question in questions]

    tournaments = Tournament.objects.filter(id=int(tour_number))
    if not tournaments.exists():
        return "Номера турнира не существует", None
    return None, [tournament.id for tournament in tournaments]


def _compute_participants_dict(mode, model, telegram_ids, target_ids):
    is_quiz = mode == MODE_QUIZ
    target_filter_name = "question_id__in" if is_quiz else "tournament_id__in"
    participants_dict = {}

    # Senders (points the participant earned).
    senders_filter = {"sender_telegram_id__in": telegram_ids}
    if target_ids:
        senders_filter[target_filter_name] = target_ids
    senders = model.objects.filter(**senders_filter)

    if senders.count() >= 1:
        for telegram_id in telegram_ids:
            sender_filter = {"sender_telegram_id": telegram_id}
            if target_ids:
                sender_filter[target_filter_name] = target_ids
            sender_data = model.objects.filter(**sender_filter)

            total_tournament_points = 0
            total_bonuses = 0
            total_rot_pot = 0
            total_transfer_loss = 0
            total_right_answers = 0
            question_count = 0
            tours_list = []

            if sender_data.exists():
                for item in sender_data:
                    total_tournament_points += item.tournament_points or 0
                    total_bonuses += item.bonuses or 0
                    total_rot_pot += item.points_received_or_transferred or 0
                    total_transfer_loss += item.points_transferred or 0
                    if is_quiz:
                        total_right_answers += item.is_answered or 0
                        question_count += item.is_done or 0
                        question_data = Question.objects.filter(id=item.question_id)
                        if question_data.exists():
                            tours_list.append(question_data.first().tour_id)
                    else:
                        tournament_data = Tournament.objects.filter(id=item.tournament_id)
                        if tournament_data.exists():
                            tours_list.append(tournament_data.first().id)

                entry = {
                    "total_tournament_points": total_tournament_points,
                    "total_bonuses": total_bonuses,
                    "total_rot_pot": total_rot_pot,
                    "total_transfer_loss": total_transfer_loss,
                    "tour_count": len(set(tours_list)) if tours_list else 0,
                }
                if is_quiz:
                    entry["total_right_answers"] = total_right_answers
                    entry["question_count"] = question_count
                participants_dict[telegram_id] = entry

    # Receivers (points transferred to the participant).
    receivers_filter = {"receiver_telegram_id__in": telegram_ids}
    if target_ids:
        receivers_filter[target_filter_name] = target_ids
    receivers = model.objects.filter(**receivers_filter)

    if receivers.count() >= 1:
        for telegram_id in telegram_ids:
            receiver_filter = {"receiver_telegram_id": telegram_id}
            if target_ids:
                receiver_filter[target_filter_name] = target_ids
            total_transfer_income = sum(
                item.points_transferred or 0 for item in model.objects.filter(**receiver_filter)
            )
            if telegram_id in participants_dict:
                participants_dict[telegram_id]["total_transfer_income"] = total_transfer_income
            else:
                participants_dict[telegram_id] = {"total_transfer_income": total_transfer_income}

    return participants_dict


def _build_row(mode, telegram_id, rank_data, participants_by_id):
    participant = participants_by_id[telegram_id]
    if mode == MODE_QUIZ:
        return [
            rank_data.get("rank", 0),
            participant.full_name,
            participant.telegram_nickname,
            participant.telegram_id,
            rank_data.get("total_points", 0),
            rank_data.get("total_tournament_points", 0),
            rank_data.get("total_rot_pot", 0),
            rank_data.get("total_bonuses", 0),
            rank_data.get("total_transfer_profit", 0),
            rank_data.get("total_transfer_income", 0),
            rank_data.get("total_transfer_loss", 0),
            rank_data.get("total_right_answers", 0),
            rank_data.get("question_count", 0),
            rank_data.get("tour_count", 0),
        ]
    return [
        rank_data.get("rank", 0),
        participant.full_name,
        participant.telegram_nickname,
        participant.telegram_id,
        rank_data.get("total_points", 0),
        rank_data.get("total_tournament_points", 0),
        rank_data.get("total_rot_pot", 0),
        rank_data.get("total_bonuses", 0),
        rank_data.get("total_transfer_profit", 0),
        rank_data.get("total_transfer_income", 0),
        rank_data.get("total_transfer_loss", 0),
        rank_data.get("tour_count", 0),
    ]


def compute_rating(mode, tour_number=None, sort_param="total_points"):
    """Compute the leaderboard.

    Returns ``(data_list, headers, ranked_data, error)`` — ``error`` is ``None``
    on success, otherwise a user-facing message (and the rest are ``None``).
    """
    participants = list(Authorization.objects.filter(role_id=ROLE_PARTICIPANT))
    telegram_ids = [participant.telegram_id for participant in participants]

    if not telegram_ids:
        return None, None, None, "Нет участников в турнире"

    target_ids = []
    if tour_number:
        error, target_ids = _validate_target(mode, tour_number)
        if error:
            return None, None, None, error

    model = _transaction_model(mode)
    participants_dict = _compute_participants_dict(mode, model, telegram_ids, target_ids)

    for telegram_id_dict in participants_dict.values():
        telegram_id_dict["total_transfer_profit"] = telegram_id_dict.get(
            "total_transfer_income", 0
        ) - telegram_id_dict.get("total_transfer_loss", 0)
        telegram_id_dict["total_points"] = (
            telegram_id_dict.get("total_tournament_points", 0)
            + telegram_id_dict.get("total_bonuses", 0)
            + telegram_id_dict.get("total_rot_pot", 0)
            + telegram_id_dict.get("total_transfer_profit", 0)
        )

    sort_key = sort_param if mode == MODE_QUIZ else "total_points"
    sorted_data = dict(
        sorted(participants_dict.items(), key=lambda x: x[1][sort_key], reverse=True)
    )
    ranked_data = {
        key: {**value, "rank": i + 1} for i, (key, value) in enumerate(sorted_data.items())
    }

    participants_by_id = {participant.telegram_id: participant for participant in participants}
    data_list = [
        _build_row(mode, telegram_id, rank_data, participants_by_id)
        for telegram_id, rank_data in ranked_data.items()
    ]
    headers = QUIZ_HEADERS if mode == MODE_QUIZ else TOURNAMENT_HEADERS

    return data_list, headers, ranked_data, None
