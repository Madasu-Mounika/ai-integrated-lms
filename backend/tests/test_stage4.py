"""Automated tests for Stage 4: LLM academic doubt-solving chatbot and multi-turn context."""

from pathlib import Path
import sys
from unittest.mock import patch

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app import create_app
from extensions import db
from services.gemini_service import GeminiServiceError


@pytest.fixture()
def app(tmp_path):
    """Create isolated Flask app with temp SQLite DB."""
    db_file = tmp_path / "test_stage4.db"
    application = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{db_file.as_posix()}",
            "JWT_SECRET_KEY": "test-jwt-secret-key-at-least-32-bytes-long",
            "SECRET_KEY": "test-flask-secret-key-at-least-32-bytes",
            "UPLOAD_FOLDER": str(tmp_path / "uploads"),
            "PPT_FOLDER": str(tmp_path / "ppts"),
            "GEMINI_API_KEY": "fake-test-key",
        }
    )
    yield application
    with application.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


def _register_and_login(client, name, email, role):
    client.post(
        "/api/auth/register",
        json={"name": name, "email": email, "password": "password123", "role": role},
    )
    res = client.post(
        "/api/auth/login",
        json={"email": email, "password": "password123"},
    )
    token = res.get_json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_doubt_solver_rbac_empty_input_and_error_handling(client):
    tch = _register_and_login(client, "Prof Ada", "ada@test.com", "teacher")
    stu = _register_and_login(client, "Sam Student", "sam@test.com", "student")

    # Teacher cannot access student doubt-solving routes
    assert (
        client.post("/api/doubts/ask", headers=tch, json={"question": "What is BFS?"}).status_code
        == 403
    )
    assert client.get("/api/doubts/conversations", headers=tch).status_code == 403

    # Empty or whitespace question rejected
    assert client.post("/api/doubts/ask", headers=stu, json={"question": "   "}).status_code == 400

    # Gemini rate-limit error returns clean 429 and does not create broken conversation
    with patch(
        "routes.doubts.answer_academic_doubt",
        side_effect=GeminiServiceError("Rate limit reached.", status_code=429),
    ):
        err_res = client.post(
            "/api/doubts/ask",
            headers=stu,
            json={"question": "Explain Bayes theorem"},
        )
        assert err_res.status_code == 429
        assert "rate limit" in err_res.get_json()["error"].lower()

    assert client.get("/api/doubts/conversations", headers=stu).get_json()["conversations"] == []


def test_doubt_solver_multiturn_context_isolation_and_reset(client):
    stu1 = _register_and_login(client, "Sam One", "sam1@test.com", "student")
    stu2 = _register_and_login(client, "Rita Two", "rita2@test.com", "student")

    # First question starts a new conversation
    with patch(
        "routes.doubts.answer_academic_doubt",
        return_value="Recursion is when a function calls itself with a smaller subproblem.",
    ) as ask_mock:
        first_res = client.post(
            "/api/doubts/ask",
            headers=stu1,
            json={"question": "What is recursion?"},
        )
        assert first_res.status_code == 200
        assert ask_mock.call_args.kwargs["history"] == []

    conv_id = first_res.get_json()["conversation"]["id"]
    assert len(first_res.get_json()["conversation"]["messages"]) == 2

    # Follow-up question receives prior turns as context
    with patch(
        "routes.doubts.answer_academic_doubt",
        return_value="Example: factorial(n) = n * factorial(n - 1) with base case n <= 1.",
    ) as followup_mock:
        second_res = client.post(
            "/api/doubts/ask",
            headers=stu1,
            json={"question": "Can you give a factorial example?", "conversation_id": conv_id},
        )
        assert second_res.status_code == 200
        passed_history = followup_mock.call_args.kwargs["history"]
        assert len(passed_history) == 2
        assert passed_history[0]["role"] == "user"
        assert passed_history[0]["content"] == "What is recursion?"
        assert passed_history[1]["role"] == "assistant"

    assert len(second_res.get_json()["conversation"]["messages"]) == 4

    # Student 2 cannot read, post to, reset, or delete Student 1's conversation
    assert client.get(f"/api/doubts/conversations/{conv_id}", headers=stu2).status_code == 403
    assert (
        client.post(
            "/api/doubts/ask",
            headers=stu2,
            json={"question": "Hijack?", "conversation_id": conv_id},
        ).status_code
        == 403
    )
    assert client.post(f"/api/doubts/conversations/{conv_id}/reset", headers=stu2).status_code == 403
    assert client.delete(f"/api/doubts/conversations/{conv_id}", headers=stu2).status_code == 403

    # Student 1 resets and then deletes conversation
    reset_res = client.post(f"/api/doubts/conversations/{conv_id}/reset", headers=stu1)
    assert reset_res.status_code == 200
    assert reset_res.get_json()["conversation"]["messages"] == []

    del_res = client.delete(f"/api/doubts/conversations/{conv_id}", headers=stu1)
    assert del_res.status_code == 200
    assert client.get(f"/api/doubts/conversations/{conv_id}", headers=stu1).status_code == 404
