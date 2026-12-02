"""Automated tests for Stage 2: materials, videos, AI quiz generation, publishing, attempts, and analytics."""

import io
import json
from pathlib import Path
import sys
from unittest.mock import patch

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app import create_app
from extensions import db
from services.gemini_service import GeminiServiceError, validate_quiz_response


@pytest.fixture()
def app(tmp_path):
    """Create isolated Flask app with temp SQLite DB and storage folders."""
    db_file = tmp_path / "test_stage2.db"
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


def test_materials_and_videos_rbac_and_ownership(client):
    tch1 = _register_and_login(client, "Teacher One", "t1@test.com", "teacher")
    tch2 = _register_and_login(client, "Teacher Two", "t2@test.com", "teacher")
    stu = _register_and_login(client, "Student One", "s1@test.com", "student")

    # Student cannot upload material
    stu_upload = client.post(
        "/api/materials",
        headers=stu,
        data={"topic": "AI", "file": (io.BytesIO(b"hello"), "notes.txt")},
        content_type="multipart/form-data",
    )
    assert stu_upload.status_code == 403

    # Unsupported extension rejected
    bad_ext = client.post(
        "/api/materials",
        headers=tch1,
        data={"topic": "AI", "file": (io.BytesIO(b"mz"), "malware.exe")},
        content_type="multipart/form-data",
    )
    assert bad_ext.status_code == 400

    # Teacher 1 uploads valid TXT material
    ok_upload = client.post(
        "/api/materials",
        headers=tch1,
        data={
            "topic": "Machine Learning",
            "file": (io.BytesIO(b"Supervised learning uses labeled datasets."), "ml_notes.txt"),
        },
        content_type="multipart/form-data",
    )
    assert ok_upload.status_code == 201
    mat_id = ok_upload.get_json()["material"]["id"]

    # Student can list and download material
    list_res = client.get("/api/materials?query=Machine", headers=stu)
    assert list_res.status_code == 200
    assert len(list_res.get_json()["materials"]) == 1

    dl_res = client.get(f"/api/materials/{mat_id}/download", headers=stu)
    assert dl_res.status_code == 200
    assert b"Supervised learning" in dl_res.data
    dl_res.close()

    # Teacher 2 cannot delete Teacher 1's material
    assert client.delete(f"/api/materials/{mat_id}", headers=tch2).status_code == 403
    assert client.delete(f"/api/materials/{mat_id}", headers=stu).status_code == 403
    assert client.delete(f"/api/materials/{mat_id}", headers=tch1).status_code == 200

    # Video RBAC and ownership
    assert (
        client.post(
            "/api/videos",
            headers=stu,
            json={"topic": "ML", "url": "https://www.youtube.com/watch?v=abc123"},
        ).status_code
        == 403
    )
    vid_res = client.post(
        "/api/videos",
        headers=tch1,
        json={"topic": "ML Intro", "url": "https://www.youtube.com/watch?v=abc123"},
    )
    assert vid_res.status_code == 201
    vid_id = vid_res.get_json()["video"]["id"]

    assert len(client.get("/api/videos", headers=stu).get_json()["videos"]) == 1
    assert client.delete(f"/api/videos/{vid_id}", headers=tch2).status_code == 403
    assert client.delete(f"/api/videos/{vid_id}", headers=tch1).status_code == 200


def test_gemini_quiz_validation_handles_malformed_and_duplicates():
    # Malformed JSON raises GeminiServiceError(502)
    with pytest.raises(GeminiServiceError) as exc_info:
        validate_quiz_response("{not valid json", "mcq")
    assert exc_info.value.status_code == 502

    # Deduplicates repeated questions and drops invalid options
    raw_json = json.dumps(
        {
            "questions": [
                {
                    "question_type": "mcq",
                    "question": "What is supervised learning?",
                    "options": ["Labeled data", "Unlabeled data", "No data", "Random noise"],
                    "correct_answer": "Labeled data",
                    "explanation": "Supervised learning trains on labeled input-output pairs.",
                },
                {
                    "question_type": "mcq",
                    "question": "What is supervised learning?",
                    "options": ["Labeled data", "Unlabeled data", "No data", "Random noise"],
                    "correct_answer": "Labeled data",
                    "explanation": "Duplicate should be filtered out.",
                },
                {
                    "question_type": "true_false",
                    "question": "Gradient descent minimizes a loss function.",
                    "options": ["True", "False"],
                    "correct_answer": "true",
                    "explanation": "It iteratively moves opposite the gradient.",
                },
            ]
        }
    )
    validated = validate_quiz_response(f"```json\n{raw_json}\n```", "mixed")
    assert len(validated) == 2
    assert validated[0]["question_type"] == "mcq"
    assert validated[1]["correct_answer"] == "True"


def test_quiz_generation_edit_publish_attempt_and_analytics(client):
    tch1 = _register_and_login(client, "Prof Ada", "ada@test.com", "teacher")
    tch2 = _register_and_login(client, "Prof Bob", "bob@test.com", "teacher")
    stu = _register_and_login(client, "Sam Student", "sam@test.com", "student")

    # Upload a study material for quiz generation
    up = client.post(
        "/api/materials",
        headers=tch1,
        data={
            "topic": "Neural Networks",
            "file": (
                io.BytesIO(b"A perceptron computes a weighted sum and applies activation."),
                "nn.txt",
            ),
        },
        content_type="multipart/form-data",
    )
    mat_id = up.get_json()["material"]["id"]

    # Teacher 2 cannot generate from Teacher 1's material
    assert (
        client.post(
            "/api/quizzes/generate",
            headers=tch2,
            json={"material_id": mat_id, "num_questions": 2},
        ).status_code
        == 403
    )

    mocked_questions = [
        {
            "question_type": "mcq",
            "question": "What does a perceptron compute before activation?",
            "options": ["Weighted sum", "Fourier transform", "Hash digest", "SQL join"],
            "correct_answer": "Weighted sum",
            "explanation": "A perceptron computes a weighted sum of inputs plus bias.",
        },
        {
            "question_type": "true_false",
            "question": "Perceptrons apply an activation function.",
            "options": ["True", "False"],
            "correct_answer": "True",
            "explanation": "Activation maps the weighted sum to the output.",
        },
    ]

    with patch("routes.quizzes.generate_quiz_questions", return_value=mocked_questions) as gen_mock:
        gen_res = client.post(
            "/api/quizzes/generate",
            headers=tch1,
            json={
                "material_id": mat_id,
                "num_questions": 2,
                "difficulty": "easy",
                "question_type": "mixed",
            },
        )
        assert gen_res.status_code == 200
        assert len(gen_res.get_json()["questions"]) == 2
        assert "weighted sum" in gen_mock.call_args.kwargs["content"]

    # Regenerate a single question
    replacement = {
        "question_type": "mcq",
        "question": "Which component adds non-linearity to a neuron?",
        "options": ["Activation function", "Compiler", "Router", "Cache"],
        "correct_answer": "Activation function",
        "explanation": "Non-linear activation functions enable learning complex patterns.",
    }
    with patch("routes.quizzes.generate_quiz_questions", return_value=[replacement]):
        regen_res = client.post(
            "/api/quizzes/regenerate-question",
            headers=tch1,
            json={
                "topic": "Neural Networks",
                "difficulty": "easy",
                "question_type": "mcq",
                "existing_questions": [mocked_questions[0]["question"]],
            },
        )
        assert regen_res.status_code == 200
        assert regen_res.get_json()["question"]["question"] == replacement["question"]

    # Student cannot generate or save quizzes
    assert (
        client.post(
            "/api/quizzes/generate",
            headers=stu,
            json={"topic": "Neural Networks"},
        ).status_code
        == 403
    )

    # Teacher saves quiz -> saved as draft (is_published == False)
    save_res = client.post(
        "/api/quizzes",
        headers=tch1,
        json={
            "topic": "Neural Networks",
            "difficulty": "easy",
            "questions": [replacement, mocked_questions[1]],
        },
    )
    assert save_res.status_code == 201
    quiz_id = save_res.get_json()["quiz"]["id"]
    assert save_res.get_json()["quiz"]["is_published"] is False

    # Student cannot see or attempt unpublished quiz
    assert client.get("/api/quizzes/published", headers=stu).get_json()["quizzes"] == []
    assert client.get(f"/api/quizzes/{quiz_id}/attempt", headers=stu).status_code == 403
    assert (
        client.post(
            f"/api/quizzes/{quiz_id}/submit",
            headers=stu,
            json={"answers": {}},
        ).status_code
        == 403
    )

    # Teacher 2 cannot publish or edit Teacher 1's quiz
    assert (
        client.patch(
            f"/api/quizzes/{quiz_id}/publish",
            headers=tch2,
            json={"is_published": True},
        ).status_code
        == 403
    )

    # Teacher 1 publishes quiz
    pub_res = client.patch(
        f"/api/quizzes/{quiz_id}/publish",
        headers=tch1,
        json={"is_published": True},
    )
    assert pub_res.status_code == 200
    assert pub_res.get_json()["quiz"]["is_published"] is True

    # Student sees published quiz and fetches attempt WITHOUT answers leaked
    pub_list = client.get("/api/quizzes/published", headers=stu).get_json()["quizzes"]
    assert len(pub_list) == 1

    attempt_fetch = client.get(f"/api/quizzes/{quiz_id}/attempt", headers=stu)
    assert attempt_fetch.status_code == 200
    questions_payload = attempt_fetch.get_json()["quiz"]["questions"]
    assert "correct_answer" not in questions_payload[0]
    assert "explanation" not in questions_payload[0]

    # Student submits quiz (1 right, 1 wrong)
    q1_id = str(questions_payload[0]["id"])
    q2_id = str(questions_payload[1]["id"])
    submit_res = client.post(
        f"/api/quizzes/{quiz_id}/submit",
        headers=stu,
        json={"answers": {q1_id: "Activation function", q2_id: "False"}},
    )
    assert submit_res.status_code == 201
    submit_data = submit_res.get_json()
    assert submit_data["score"] == 1
    assert submit_data["total_questions"] == 2
    assert submit_data["percentage"] == 50.0
    assert submit_data["results"][0]["explanation"]

    # Student profile and teacher overview reflect attempt
    stu_profile = client.get("/api/analytics/student-profile", headers=stu).get_json()
    assert stu_profile["tests_attempted"] == 1
    assert stu_profile["total_correct"] == 1

    tch_overview = client.get("/api/analytics/teacher-overview", headers=tch1).get_json()
    assert len(tch_overview["students"]) == 1
    assert tch_overview["students"][0]["average_score"] == 50.0
    assert tch_overview["students"][0]["status"] == "Needs Improvement"
