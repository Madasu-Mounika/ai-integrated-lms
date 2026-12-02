"""Backend JWT and role-based authorization decorators."""

from functools import wraps
from flask import jsonify
from flask_jwt_extended import get_jwt, get_jwt_identity, verify_jwt_in_request

from extensions import db
from models import User


def get_current_user():
    """Fetch the authenticated User record for the current JWT identity."""
    identity = get_jwt_identity()
    if identity is None:
        return None
    try:
        user_id = int(identity)
    except (TypeError, ValueError):
        return None
    return db.session.get(User, user_id)


def role_required(*allowed_roles):
    """Require a valid JWT and verify that the authenticated user holds one of allowed_roles."""

    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            verify_jwt_in_request()
            claims = get_jwt()
            user = get_current_user()

            if user is None:
                return jsonify({"error": "Authenticated user no longer exists."}), 401

            token_role = claims.get("role")
            if user.role not in allowed_roles or token_role != user.role:
                return jsonify({
                    "error": f"Forbidden: requires role {', '.join(allowed_roles)}."
                }), 403

            return fn(*args, **kwargs)

        return wrapper

    return decorator
