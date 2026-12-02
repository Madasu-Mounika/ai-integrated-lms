"""Flask application factory and JWT/error handlers for AI-LMS-Advanced."""

from pathlib import Path
from flask import Flask, jsonify

from config import Config
from extensions import cors, db, jwt
from models import TokenBlocklist
from routes.analytics import analytics_bp
from routes.auth import auth_bp
from routes.dashboard import dashboard_bp
from routes.doubts import doubts_bp
from routes.materials import materials_bp
from routes.ppt import ppt_bp
from routes.quizzes import quizzes_bp
from routes.videos import videos_bp


def register_jwt_callbacks():
    """Configure consistent 401 JSON responses for invalid, expired, or revoked tokens."""

    @jwt.token_in_blocklist_loader
    def check_if_token_revoked(jwt_header, jwt_payload):
        jti = jwt_payload.get("jti")
        return TokenBlocklist.query.filter_by(jti=jti).first() is not None

    @jwt.revoked_token_loader
    def revoked_token_callback(jwt_header, jwt_payload):
        return jsonify({"error": "Session has been logged out. Please log in again."}), 401

    @jwt.expired_token_loader
    def expired_token_callback(jwt_header, jwt_payload):
        return jsonify({"error": "Your session has expired. Please log in again."}), 401

    @jwt.invalid_token_loader
    def invalid_token_callback(reason):
        return jsonify({"error": "Invalid authentication token."}), 401

    @jwt.unauthorized_loader
    def missing_token_callback(reason):
        return jsonify({"error": "Authentication token is required."}), 401


def create_app(config_overrides=None):
    """Create and configure the Flask application."""
    app = Flask(__name__)
    app.config.from_object(Config)

    if config_overrides:
        app.config.update(config_overrides)

    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    Path(app.config["UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)
    Path(app.config["PPT_FOLDER"]).mkdir(parents=True, exist_ok=True)

    db.init_app(app)
    jwt.init_app(app)
    cors.init_app(
        app,
        resources={r"/api/*": {"origins": app.config.get("FRONTEND_ORIGIN", "*")}},
        supports_credentials=False,
    )

    register_jwt_callbacks()

    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(materials_bp)
    app.register_blueprint(videos_bp)
    app.register_blueprint(quizzes_bp)
    app.register_blueprint(ppt_bp)
    app.register_blueprint(doubts_bp)
    app.register_blueprint(analytics_bp)

    @app.errorhandler(413)
    def file_too_large(error):
        return jsonify({"error": "Uploaded file exceeds the 20 MB limit."}), 413

    @app.route("/api/health", methods=["GET"])
    def health_check():
        return jsonify({"status": "ok", "service": "AI-LMS-Advanced"}), 200

    with app.app_context():
        db.create_all()

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
