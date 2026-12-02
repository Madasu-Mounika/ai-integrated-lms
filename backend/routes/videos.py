"""Educational video management routes."""

from urllib.parse import urlparse
from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required

from decorators import get_current_user, role_required
from extensions import db
from models import Video

videos_bp = Blueprint("videos", __name__, url_prefix="/api/videos")


def _serialize_video(video: Video) -> dict:
    return {
        "id": video.id,
        "topic": video.topic,
        "url": video.url,
        "teacher_id": video.teacher_id,
        "teacher_name": video.teacher.name if video.teacher else None,
        "created_at": video.created_at.isoformat() if video.created_at else None,
    }


def _is_valid_http_url(url: str) -> bool:
    parsed = urlparse(url)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


@videos_bp.route("", methods=["GET"])
@jwt_required()
def list_videos():
    """List or search educational videos (authenticated students and teachers)."""
    query = (request.args.get("query") or "").strip()
    stmt = Video.query
    if query:
        stmt = stmt.filter(Video.topic.ilike(f"%{query}%"))
    videos = stmt.order_by(Video.created_at.desc()).all()
    return jsonify({"videos": [_serialize_video(v) for v in videos]}), 200


@videos_bp.route("", methods=["POST"])
@role_required("teacher")
def add_video():
    """Add a new educational video URL (Teacher only)."""
    teacher = get_current_user()
    data = request.get_json(silent=True) or {}
    topic = (data.get("topic") or "").strip()
    url = (data.get("url") or "").strip()

    if not topic:
        return jsonify({"error": "Video topic is required."}), 400
    if not url or not _is_valid_http_url(url):
        return jsonify({"error": "Please provide a valid http(s) video URL."}), 400

    video = Video(topic=topic, url=url, teacher_id=teacher.id)
    db.session.add(video)
    db.session.commit()

    return jsonify({
        "message": "Video added successfully.",
        "video": _serialize_video(video),
    }), 201


@videos_bp.route("/<int:video_id>", methods=["DELETE"])
@role_required("teacher")
def delete_video(video_id: int):
    """Delete a video owned by the authenticated teacher."""
    teacher = get_current_user()
    video = db.session.get(Video, video_id)
    if video is None:
        return jsonify({"error": "Video not found."}), 404

    if video.teacher_id != teacher.id:
        return jsonify({"error": "Forbidden: you can only delete your own videos."}), 403

    db.session.delete(video)
    db.session.commit()
    return jsonify({"message": "Video deleted successfully."}), 200
