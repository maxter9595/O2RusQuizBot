"""DRF serializers for the quiz-bot domain models."""

from rest_framework import serializers

from apps.tgbot.models import (
    Authorization,
    PointsTournament,
    PointsTransaction,
    Question,
    Role,
    Standings,
    Tournament,
)


class RoleSerializer(serializers.ModelSerializer):
    class Meta:
        model = Role
        fields = "__all__"


class QuestionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Question
        fields = "__all__"


class TournamentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tournament
        fields = "__all__"


class AuthorizationSerializer(serializers.ModelSerializer):
    """User profile. Exposes PII — restrict to admin/operator roles only."""

    role_name = serializers.CharField(source="role.role_name", read_only=True)

    class Meta:
        model = Authorization
        fields = [
            "id",
            "uid",
            "registration_datetime",
            "full_name",
            "date_of_birth",
            "phone_number",
            "telegram_nickname",
            "telegram_id",
            "role",
            "role_name",
        ]
        read_only_fields = ["registration_datetime", "role_name"]


class PointsTransactionSerializer(serializers.ModelSerializer):
    """A single quiz answer / points record (the "result")."""

    sender_telegram = serializers.SlugRelatedField(
        slug_field="telegram_id", queryset=Authorization.objects.all()
    )
    receiver_telegram = serializers.SlugRelatedField(
        slug_field="telegram_id",
        queryset=Authorization.objects.all(),
        required=False,
        allow_null=True,
    )
    transferor_telegram = serializers.SlugRelatedField(
        slug_field="telegram_id",
        queryset=Authorization.objects.all(),
        required=False,
        allow_null=True,
    )

    class Meta:
        model = PointsTransaction
        fields = "__all__"
        read_only_fields = ["points_datetime", "transfer_datetime"]


class PointsTournamentSerializer(serializers.ModelSerializer):
    sender_telegram = serializers.SlugRelatedField(
        slug_field="telegram_id", queryset=Authorization.objects.all()
    )
    receiver_telegram = serializers.SlugRelatedField(
        slug_field="telegram_id",
        queryset=Authorization.objects.all(),
        required=False,
        allow_null=True,
    )
    transferor_telegram = serializers.SlugRelatedField(
        slug_field="telegram_id",
        queryset=Authorization.objects.all(),
        required=False,
        allow_null=True,
    )

    class Meta:
        model = PointsTournament
        fields = "__all__"
        read_only_fields = ["points_datetime", "transfer_datetime"]


class StandingsSerializer(serializers.ModelSerializer):
    participant_telegram = serializers.SlugRelatedField(
        slug_field="telegram_id", queryset=Authorization.objects.all()
    )

    class Meta:
        model = Standings
        fields = "__all__"
