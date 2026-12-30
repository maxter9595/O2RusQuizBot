"""DRF ViewSets for the O2RusQuizBot REST API.

Permission model (see ``permissions.py``):
- ``ADMIN``    — full CRUD;
- ``OPERATOR`` — manage content + read results;
- ``VIEWER``   — read only.
"""

from rest_framework import viewsets

from apps.tgbot.models import (
    Authorization,
    PointsTournament,
    PointsTransaction,
    Question,
    Role,
    Standings,
    Tournament,
)
from apps.tgbot.permissions import (
    IsAdmin,
    IsOperatorOrAdmin,
    IsViewerOrAbove,
)
from apps.tgbot.serializers import (
    AuthorizationSerializer,
    PointsTournamentSerializer,
    PointsTransactionSerializer,
    QuestionSerializer,
    RoleSerializer,
    StandingsSerializer,
    TournamentSerializer,
)


class RoleViewSet(viewsets.ModelViewSet):
    queryset = Role.objects.all()
    serializer_class = RoleSerializer
    filterset_fields = ["role_name", "is_active", "is_staff", "is_superuser"]
    search_fields = ["role_name"]
    ordering_fields = ["id", "role_name"]

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [IsViewerOrAbove()]
        return [IsAdmin()]


class QuestionViewSet(viewsets.ModelViewSet):
    """Quiz questions (the "quiz" resource)."""

    queryset = Question.objects.all()
    serializer_class = QuestionSerializer
    filterset_fields = ["tour_id", "correct_answer"]
    search_fields = ["question_text", "explanation"]
    ordering_fields = ["id", "tour_id", "tour_question_number_id"]

    def get_permissions(self):
        if self.request.method in ("GET", "HEAD", "OPTIONS"):
            return [IsViewerOrAbove()]
        return [IsOperatorOrAdmin()]


class TournamentViewSet(viewsets.ModelViewSet):
    queryset = Tournament.objects.all()
    serializer_class = TournamentSerializer
    search_fields = ["tournament_name", "description"]
    ordering_fields = ["id", "tournament_name"]

    def get_permissions(self):
        if self.request.method in ("GET", "HEAD", "OPTIONS"):
            return [IsViewerOrAbove()]
        return [IsOperatorOrAdmin()]


class AuthorizationViewSet(viewsets.ReadOnlyModelViewSet):
    """User profiles (contains PII). Read-only for operator/admin."""

    queryset = Authorization.objects.select_related("role").all()
    serializer_class = AuthorizationSerializer
    permission_classes = [IsOperatorOrAdmin]
    filterset_fields = ["role", "telegram_id", "phone_number"]
    search_fields = ["full_name", "telegram_nickname", "telegram_id"]
    ordering_fields = ["id", "registration_datetime", "full_name"]


class PointsTransactionViewSet(viewsets.ModelViewSet):
    """Quiz results / points records (the "result" resource).

    Uses ``select_related`` to avoid N+1 queries on the related participants,
    question and director.
    """

    queryset = PointsTransaction.objects.select_related(
        "sender_telegram", "receiver_telegram", "transferor_telegram", "question"
    ).all()
    serializer_class = PointsTransactionSerializer
    filterset_fields = [
        "sender_telegram__telegram_id",
        "question",
        "question__tour_id",
        "is_answered",
        "is_done",
    ]
    search_fields = ["sender_telegram__full_name", "sender_telegram__telegram_id"]
    ordering_fields = ["id", "points_datetime", "tournament_points", "bonuses"]

    def get_permissions(self):
        if self.request.method in ("GET", "HEAD", "OPTIONS"):
            return [IsViewerOrAbove()]
        return [IsOperatorOrAdmin()]


class PointsTournamentViewSet(viewsets.ModelViewSet):
    queryset = PointsTournament.objects.select_related(
        "sender_telegram", "receiver_telegram", "transferor_telegram", "tournament"
    ).all()
    serializer_class = PointsTournamentSerializer
    filterset_fields = [
        "sender_telegram__telegram_id",
        "tournament",
        "is_done",
    ]
    ordering_fields = ["id", "points_datetime", "tournament_points", "bonuses"]

    def get_permissions(self):
        if self.request.method in ("GET", "HEAD", "OPTIONS"):
            return [IsViewerOrAbove()]
        return [IsOperatorOrAdmin()]


class StandingsViewSet(viewsets.ReadOnlyModelViewSet):
    """Leaderboard / standings."""

    queryset = Standings.objects.select_related("participant_telegram").all()
    serializer_class = StandingsSerializer
    permission_classes = [IsViewerOrAbove]
    filterset_fields = ["participant_telegram__telegram_id"]
    search_fields = ["full_name", "participant_telegram__telegram_id"]
    ordering_fields = [
        "total_points",
        "quiz_points",
        "tournament_points",
        "final_place",
    ]
