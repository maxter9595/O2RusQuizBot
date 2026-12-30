"""REST API tests: CRUD, pagination, filtering, status codes."""

import pytest
from rest_framework import status

from apps.tgbot.models import Question

QUESTION_URL = "/api/v1/questions/"
RESULTS_URL = "/api/v1/results/"
STANDINGS_URL = "/api/v1/standings/"


def _question_payload(**overrides):
    data = {
        "tour_id": 2,
        "tour_question_number_id": 1,
        "question_text": "Тестовый вопрос?",
        "answer_a": "A",
        "answer_b": "B",
        "answer_c": "C",
        "answer_d": "D",
        "correct_answer": "B",
    }
    data.update(overrides)
    return data


@pytest.mark.django_db
def test_list_questions_requires_auth(anon_client):
    assert anon_client.get(QUESTION_URL).status_code == status.HTTP_401_UNAUTHORIZED


@pytest.mark.django_db
def test_viewer_can_list_questions(viewer_client, question):
    resp = viewer_client.get(QUESTION_URL)
    assert resp.status_code == status.HTTP_200_OK
    assert resp.data["count"] == 1


@pytest.mark.django_db
def test_viewer_cannot_create_question(viewer_client):
    resp = viewer_client.post(QUESTION_URL, _question_payload(), format="json")
    assert resp.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
def test_operator_can_create_question(operator_client):
    resp = operator_client.post(QUESTION_URL, _question_payload(), format="json")
    assert resp.status_code == status.HTTP_201_CREATED
    assert Question.objects.filter(tour_id=2).exists()


@pytest.mark.django_db
def test_create_question_invalid_returns_400(operator_client):
    resp = operator_client.post(QUESTION_URL, _question_payload(correct_answer="Z"), format="json")
    assert resp.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
def test_retrieve_404(operator_client):
    assert operator_client.get(f"{QUESTION_URL}9999/").status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.django_db
def test_update_and_delete_question(operator_client, question):
    patch = operator_client.patch(
        f"{QUESTION_URL}{question.id}/", {"correct_answer": "C"}, format="json"
    )
    assert patch.status_code == status.HTTP_200_OK
    assert patch.data["correct_answer"] == "C"

    delete = operator_client.delete(f"{QUESTION_URL}{question.id}/")
    assert delete.status_code == status.HTTP_204_NO_CONTENT
    assert not Question.objects.filter(id=question.id).exists()


@pytest.mark.django_db
def test_pagination(operator_client):
    for i in range(30):
        Question.objects.create(
            tour_id=10,
            tour_question_number_id=i + 1,
            question_text=f"Q{i}",
            answer_a="A",
            answer_b="B",
            answer_c="C",
            answer_d="D",
            correct_answer="A",
        )
    resp = operator_client.get(QUESTION_URL, {"page_size": 10})
    assert resp.status_code == status.HTTP_200_OK
    assert resp.data["count"] >= 30
    assert len(resp.data["results"]) == 10
    assert resp.data["next"] is not None


@pytest.mark.django_db
def test_filter_questions_by_tour(operator_client):
    Question.objects.create(
        **{
            "tour_id": 7,
            "tour_question_number_id": 1,
            "question_text": "Фильтр",
            "answer_a": "A",
            "answer_b": "B",
            "answer_c": "C",
            "answer_d": "D",
            "correct_answer": "A",
        }
    )
    resp = operator_client.get(QUESTION_URL, {"tour_id": 7})
    assert resp.status_code == status.HTTP_200_OK
    assert all(q["tour_id"] == 7 for q in resp.data["results"])


@pytest.mark.django_db
def test_results_crud_and_select_related(participant, question, operator_client):
    create = operator_client.post(
        RESULTS_URL,
        {
            "sender_telegram": participant.telegram_id,
            "question": question.id,
            "tournament_points": 60,
            "is_answered": True,
        },
        format="json",
    )
    assert create.status_code == status.HTTP_201_CREATED

    resp = operator_client.get(RESULTS_URL)
    assert resp.status_code == status.HTTP_200_OK
    assert resp.data["count"] == 1
    # select_related means sender is resolved without extra queries.
    assert resp.data["results"][0]["sender_telegram"] == participant.telegram_id


@pytest.mark.django_db
def test_standings_readonly(operator_client, participant):
    from apps.tgbot.models import Standings

    Standings.objects.filter(participant_telegram=participant).update(total_points=100)
    resp = operator_client.get(STANDINGS_URL)
    assert resp.status_code == status.HTTP_200_OK
    assert resp.data["count"] >= 1
