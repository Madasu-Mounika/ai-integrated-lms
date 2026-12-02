"""Authentication routes: register, login, logout, and current-user lookup."""

import re
from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import create_access_token, get_jwt, jwt_required

from decorators import get_current_user
from extensions import db
from models import TokenBlocklist, User

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
ALLOWED_ROLES = {"student", "teacher"}


@auth_bp.route("/register", methods=["POST"])
def register():
    """Register a new student or teacher account with a hashed password."""
    data = request.get_json(silent=True) or {}

    name = (data.get("name") or "").strip()
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    role = (data.get("role") or "").strip().lower()

    if not name or len(name) < 2:
        return jsonify({"error": "Name must be at least 2 characters long."}), 400

    if not email or not EMAIL_REGEX.match(email):
        return jsonify({"error": "Please provide a valid email address."}), 400

    if len(password) < 6:
        return jsonify({"error": "Password must be at least 6 characters long."}), 400

    if role not in ALLOWED_ROLES:
        return jsonify({"error": "Role must be either 'student' or 'teacher'."}), 400

    if User.query.filter_by(email=email).first():
        return jsonify({"error": "An account with this email already exists."}), 409

    user = User(name=name, email=email, role=role)
    user.set_password(password)

    db.session.add(user)
    db.session.commit()

    return jsonify({
        "message": "Registration successful. You can now sign in.",
        "user": user.to_dict(),
    }), 201


@auth_bp.route("/login", methods=["POST"])
def login():
    """Authenticate credentials and issue a signed JWT access token."""
    data = request.get_json(silent=True) or {}

    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""

    if not email or not password:
        return jsonify({"error": "Email and password are required."}), 400

    user = User.query.filter_by(email=email).first()
    if not user or not user.check_password(password):
        return jsonify({"error": "Invalid email or password."}), 401

    additional_claims = {
        "role": user.role,
        "email": user.email,
        "name": user.name,
    }
    access_token = create_access_token(
        identity=str(user.id),
        additional_claims=additional_claims,
    )

    expires_delta = current_app.config["JWT_ACCESS_TOKEN_EXPIRES"]
    expires_in = int(expires_delta.total_seconds())

    return jsonify({
        "message": "Login successful.",
        "access_token": access_token,
        "token_type": "Bearer",
        "expires_in": expires_in,
        "user": user.to_dict(),
    }), 200


@auth_bp.route("/logout", methods=["POST"])
@jwt_required()
def logout():
    """Revoke the caller's current JWT token by storing its jti in the blocklist."""
    jwt_payload = get_jwt()
    jti = jwt_payload["jti"]
    token_type = jwt_payload.get("type", "access")
    user_id = int(jwt_payload["sub"])

    if not TokenBlocklist.query.filter_by(jti=jti).first():
        db.session.add(TokenBlocklist(jti=jti, token_type=token_type, user_id=user_id))
        db.session.commit()

    return jsonify({"message": "Logged out successfully."}), 200


@auth_bp.route("/me", methods=["GET"])
@jwt_required()
def get_me():
    """Return the authenticated user's profile."""
    user = get_current_user()
    if user is None:
        return jsonify({"error": "Authenticated user not found."}), 401

    return jsonify({"user": user.to_dict()}), 200
