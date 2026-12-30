"""Points business logic: standings recalculation and transaction recording.

Pure functions — no Telegram I/O.
"""

from itertools import groupby

from django.utils import timezone

from apps.tgbot.constants import (
    MAX_PLACE,
    MODE_QUIZ,
    PLACE_BASE_POINTS,
    PLACE_STEP,
)
from apps.tgbot.models import (
    Authorization,
    PointsTournament,
    PointsTransaction,
    Question,
    Standings,
    Tournament,
)


def get_target(mode, tour=None, question_number=None, tournament_number=None):
    """Resolve the target question/tournament for a points record.

    Returns the instance or ``None`` when the pair does not exist.
    """
    if mode == MODE_QUIZ:
        return Question.objects.filter(
            tour_id=int(tour), tour_question_number_id=int(question_number)
        ).first()
    return Tournament.objects.filter(id=int(tournament_number)).first()


def get_participant(participant_id):
    """Return a participant by primary key, or ``None``."""
    return Authorization.objects.filter(id=participant_id).first()


def build_participants_list(participants):
    """Format a list of participants for display."""
    return [
        f"{p.id}: {p.full_name} (Telegram: {p.telegram_nickname}, {p.telegram_id})"
        for p in participants
    ]


def update_standings_places():
    """Recompute tournament/quiz/total places in the standings table."""
    standings_list = Standings.objects.order_by("-tournament_points")
    quiz_standings_list = Standings.objects.order_by("-quiz_points")
    total_standings_list = Standings.objects.order_by("-total_points", "full_name")

    for index, standings_group in enumerate(
        groupby(standings_list, key=lambda x: x.tournament_points), start=1
    ):
        for standings in standings_group[1]:
            standings.tournament_place = index
            standings.save()

    for index, quiz_standings_group in enumerate(
        groupby(quiz_standings_list, key=lambda x: x.quiz_points), start=1
    ):
        for quiz_standings in quiz_standings_group[1]:
            quiz_standings.quiz_place = index
            quiz_standings.save()

    for index, total_standings_group in enumerate(
        groupby(total_standings_list, key=lambda x: (x.total_points, x.full_name)), start=1
    ):
        for total_standings in total_standings_group[1]:
            total_standings.final_place = index
            total_standings.save()


def record_answer(telegram_id, question_id, is_correct):
    """Record a participant's quiz answer (create or update ``is_answered``)."""
    participant = PointsTransaction.objects.filter(
        sender_telegram_id=telegram_id, question_id=question_id
    )
    if not participant.exists():
        PointsTransaction.objects.create(
            sender_telegram_id=telegram_id,
            question_id=question_id,
            is_answered=is_correct,
            is_done=True,
        )
    elif is_correct:
        if participant.first().is_done == 0:
            participant.update(is_answered=True, is_done=True)
    else:
        participant.update(is_answered=False, is_done=True)


def recalculate_points(telegram_id, mode):
    """Recompute a participant's points for the quiz or tournament standings."""
    transaction_model = PointsTransaction if mode == MODE_QUIZ else PointsTournament
    standing_field = "quiz_points" if mode == MODE_QUIZ else "tournament_points"

    auth_data = Authorization.objects.filter(telegram_id=telegram_id)
    participant = auth_data.first()

    sender_data = transaction_model.objects.filter(sender_telegram_id=participant)

    if sender_data:
        total_tournament_points = 0
        total_rot_pot = 0
        total_bonuses = 0
        total_transfer_loss = 0
        total_transfer_income = 0

        for item in sender_data:
            total_tournament_points += item.tournament_points if item.tournament_points else 0
            total_rot_pot += (
                item.points_received_or_transferred if item.points_received_or_transferred else 0
            )
            total_bonuses += item.bonuses if item.bonuses else 0
            total_transfer_loss += item.points_transferred if item.points_transferred else 0

        receiver_data = transaction_model.objects.filter(receiver_telegram_id=participant)
        if receiver_data:
            for item in receiver_data:
                total_transfer_income += item.points_transferred if item.points_transferred else 0

        standing_participant = Standings.objects.filter(participant_telegram=participant)

        if not standing_participant.exists() and auth_data.exists():
            Standings(
                participant_telegram=participant, full_name=auth_data.first().full_name
            ).save()
            standing_participant = Standings.objects.filter(participant_telegram=participant)

        if standing_participant:
            new_points = (total_tournament_points + total_rot_pot + total_bonuses) + (
                total_transfer_income - total_transfer_loss
            )
            standing_participant.update(**{standing_field: new_points})
            standing_participant.update(
                total_points=standing_participant.first().quiz_points
                + standing_participant.first().tournament_points
            )
            update_standings_places()


def create_points_dict(points=PLACE_BASE_POINTS, step=PLACE_STEP, max_place=MAX_PLACE):
    """Map a place (1..max_place) to the points awarded for it."""
    points_dict = {}
    for place in range(1, max_place + 1):
        points_dict[place] = points
        points -= step
        if points < step:
            points = step
    return points_dict


def calculate_points(points_dict, place):
    """Return the points for a place (0 when out of range)."""
    return points_dict.get(place, 0)


def _transaction_model(mode):
    return PointsTransaction if mode == MODE_QUIZ else PointsTournament


def _target_filter(mode, target):
    """Return the FK filter for a Question/Tournament target."""
    if mode == MODE_QUIZ:
        return {"question_id": target.id}
    return {"tournament_id": target.id}


def record_points(mode, participant_telegram_id, transferor_telegram_id, target, field_name, value):
    """Create or update a points record for types 1/2/3 (place, POT, bonus)."""
    model = _transaction_model(mode)
    filter_kwargs = {
        "sender_telegram_id": participant_telegram_id,
        "transferor_telegram_id": transferor_telegram_id,
        **_target_filter(mode, target),
    }

    row = model.objects.filter(**filter_kwargs)
    if not row.exists():
        model.objects.create(**filter_kwargs, **{field_name: value})
    else:
        row.update(**{field_name: value}, points_datetime=timezone.now())

    recalculate_points(participant_telegram_id, mode)


def record_transfer(mode, sender, receiver, transferor, target, amount):
    """Record a points transfer (type 4) between two participants."""
    model = _transaction_model(mode)
    target_filter = _target_filter(mode, target)

    row_sender = model.objects.filter(
        sender_telegram_id=sender.telegram_id,
        transferor_telegram_id=transferor.telegram_id,
        **target_filter,
    )
    row_receiver = model.objects.filter(
        sender_telegram_id=sender.telegram_id,
        receiver_telegram_id=receiver.telegram_id,
        transferor_telegram_id=transferor.telegram_id,
        **target_filter,
    )

    if not row_sender.exists():
        model.objects.create(
            transfer_datetime=timezone.now(),
            sender_telegram_id=sender.telegram_id,
            receiver_telegram_id=receiver.telegram_id,
            points_transferred=amount,
            transferor_telegram_id=transferor.telegram_id,
            **target_filter,
        )
        recalculate_points(sender.telegram_id, mode)
        recalculate_points(receiver.telegram_id, mode)
    else:
        if not row_receiver.exists():
            row_sender.update(receiver_telegram_id=receiver.telegram_id)
        row_receiver.update(
            points_transferred=amount,
            transfer_datetime=timezone.now(),
            points_datetime=timezone.now(),
        )
        recalculate_points(sender.telegram_id, mode)
        recalculate_points(receiver.telegram_id, mode)
