"""Automated tests for Stage 1: registration, login, JWT lifecycle, and RBAC."""

from datetime import timedelta
from pathlib import Path
import sys

import pytest
from flask_jwt_extended import create_access_token, decode_token

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app import create_app
from extensions import db
from models import User


@pytest.fixture()
def app(tmp_path):
    """Create an isolated Flask app backed by a temporary SQLite database."""
    db_file = tmp_path / "test_lms.db"
    application = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{db_file.as_posix()}",
            "JWT_SECRET_KEY": "test-jwt-secret-key-at-least-32-bytes-long",
            "SECRET_KEY": "test-flask-secret-key-at-least-32-bytes",
            "UPLOAD_FOLDER": str(tmp_path / "uploads"),
            "PPT_FOLDER": str(tmp_path / "ppts"),
        }
    )
    yield application
    with application.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    """Return a Flask test client."""
    return app.test_client()


def register_user(client, name, email, password, role):
    return client.post(
        "/api/auth/register",
        json={"name": name, "email": email, "password": password, "role": role},
    )


def login_user(client, email, password):
    return client.post(
        "/api/auth/login",
        json={"email": email, "password": password},
    )


def test_health_check(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.get_json()["status"] == "ok"


def test_registration_validation_and_password_hashing(app, client):
    # Invalid role
    bad_role = register_user(client, "Admin User", "admin@test.com", "secret123", "admin")
    assert bad_role.status_code == 400

    # Short password
    bad_pw = register_user(client, "Short Pw", "short@test.com", "123", "student")
    assert bad_pw.status_code == 400

    # Invalid email
    bad_email = register_user(client, "Bad Email", "not-an-email", "secret123", "student")
    assert bad_email.status_code == 400

    # Valid student registration
    ok_res = register_user(client, "Alice Student", "Alice@Test.com", "secret123", "student")
    assert ok_res.status_code == 201
    user_json = ok_res.get_json()["user"]
    assert user_json["email"] == "alice@test.com"
    assert user_json["role"] == "student"
    assert "password_hash" not in user_json

    # Verify password is hashed in DB
    with app.app_context():
        user = User.query.filter_by(email="alice@test.com").first()
        assert user is not None
        assert user.password_hash != "secret123"
        assert user.check_password("secret123")
        assert not user.check_password("wrong")

    # Duplicate email rejected
    dup_res = register_user(client, "Alice Clone", "alice@test.com", "secret123", "teacher")
    assert dup_res.status_code == 409


def test_login_and_jwt_claims(app, client):
    register_user(client, "Bob Teacher", "bob@test.com", "teachpass1", "teacher")

    # Wrong password
    bad_login = login_user(client, "bob@test.com", "wrongpass")
    assert bad_login.status_code == 401

    # Unknown email
    unknown_login = login_user(client, "nobody@test.com", "teachpass1")
    assert unknown_login.status_code == 401

    # Valid login
    res = login_user(client, "bob@test.com", "teachpass1")
    assert res.status_code == 200
    payload = res.get_json()
    assert payload["token_type"] == "Bearer"
    assert payload["user"]["role"] == "teacher"
    token = payload["access_token"]

    with app.app_context():
        decoded = decode_token(token)
        assert decoded["role"] == "teacher"
        assert decoded["email"] == "bob@test.com"
        assert decoded["sub"] == str(payload["user"]["id"])

    # /api/auth/me works with Bearer token
    me_res = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_res.status_code == 200
    assert me_res.get_json()["user"]["email"] == "bob@test.com"


def test_missing_invalid_and_expired_tokens(app, client):
    register_user(client, "Stu One", "stu1@test.com", "pass1234", "student")
    with app.app_context():
        user = User.query.filter_by(email="stu1@test.com").first()
        expired_token = create_access_token(
            identity=str(user.id),
            additional_claims={"role": user.role, "email": user.email, "name": user.name},
            expires_delta=timedelta(seconds=-5),
        )

    assert client.get("/api/auth/me").status_code == 401
    assert (
        client.get("/api/auth/me", headers={"Authorization": "Bearer not.a.valid.jwt"}).status_code
        == 401
    )
    expired_res = client.get(
        "/api/auth/me", headers={"Authorization": f"Bearer {expired_token}"}
    )
    assert expired_res.status_code == 401
    assert "expired" in expired_res.get_json()["error"].lower()


def test_logout_revokes_token(client):
    register_user(client, "Stu Two", "stu2@test.com", "pass1234", "student")
    token = login_user(client, "stu2@test.com", "pass1234").get_json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    assert client.get("/api/auth/me", headers=headers).status_code == 200

    logout_res = client.post("/api/auth/logout", headers=headers)
    assert logout_res.status_code == 200

    # Re-using revoked token must return 401
    after_logout = client.get("/api/auth/me", headers=headers)
    assert after_logout.status_code == 401
    assert client.get("/api/student/dashboard", headers=headers).status_code == 401


def test_role_based_authorization_enforced_on_backend(client):
    register_user(client, "Student A", "student@test.com", "pass1234", "student")
    register_user(client, "Teacher A", "teacher@test.com", "pass1234", "teacher")

    student_token = login_user(client, "student@test.com", "pass1234").get_json()["access_token"]
    teacher_token = login_user(client, "teacher@test.com", "pass1234").get_json()["access_token"]

    stu_headers = {"Authorization": f"Bearer {student_token}"}
    tch_headers = {"Authorization": f"Bearer {teacher_token}"}

    # Unauthenticated requests rejected with 401
    assert client.get("/api/student/dashboard").status_code == 401
    assert client.get("/api/teacher/dashboard").status_code == 401

    # Student can access student route, forbidden from teacher route
    assert client.get("/api/student/dashboard", headers=stu_headers).status_code == 200
    forbidden_teacher = client.get("/api/teacher/dashboard", headers=stu_headers)
    assert forbidden_teacher.status_code == 403

    # Teacher can access teacher route, forbidden from student route
    assert client.get("/api/teacher/dashboard", headers=tch_headers).status_code == 200
    forbidden_student = client.get("/api/student/dashboard", headers=tch_headers)
    assert forbidden_student.status_code == 403
