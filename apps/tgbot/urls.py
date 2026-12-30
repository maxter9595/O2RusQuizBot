"""API router for the O2RusQuizBot REST API (versioned under ``/api/v1/``)."""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.tgbot import views

router = DefaultRouter()
router.register("roles", views.RoleViewSet, basename="role")
router.register("questions", views.QuestionViewSet, basename="question")
router.register("tournaments", views.TournamentViewSet, basename="tournament")
router.register("users", views.AuthorizationViewSet, basename="authorization")
router.register("results", views.PointsTransactionViewSet, basename="result")
router.register("tournament-results", views.PointsTournamentViewSet, basename="tournament-result")
router.register("standings", views.StandingsViewSet, basename="standing")

urlpatterns = [
    path("v1/", include(router.urls)),
]
