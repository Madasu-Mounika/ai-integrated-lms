"""Role-protected dashboard summary endpoints (Stage 1 RBAC verification + overview)."""

from flask import Blueprint, jsonify

from decorators import get_current_user, role_required
from models import GeneratedPPT, Material, Quiz, QuizAttempt, Video

dashboard_bp = Blueprint("dashboard", __name__, url_prefix="/api")


@dashboard_bp.route("/teacher/dashboard", methods=["GET"])
@role_required("teacher")
def teacher_dashboard():
    """Return overview metrics for the authenticated teacher."""
    teacher = get_current_user()
    return jsonify({
        "message": f"Welcome to the Teacher Workspace, {teacher.name}.",
        "user": teacher.to_dict(),
        "stats": {
            "materials_count": Material.query.filter_by(teacher_id=teacher.id).count(),
            "videos_count": Video.query.filter_by(teacher_id=teacher.id).count(),
            "quizzes_count": Quiz.query.filter_by(teacher_id=teacher.id).count(),
            "published_quizzes_count": Quiz.query.filter_by(
                teacher_id=teacher.id, is_published=True
            ).count(),
            "ppts_count": GeneratedPPT.query.filter_by(teacher_id=teacher.id).count(),
        },
    }), 200


@dashboard_bp.route("/student/dashboard", methods=["GET"])
@role_required("student")
def student_dashboard():
    """Return overview metrics for the authenticated student."""
    student = get_current_user()
    return jsonify({
        "message": f"Welcome to the Student Learning Hub, {student.name}.",
        "user": student.to_dict(),
        "stats": {
            "available_materials_count": Material.query.count(),
            "available_videos_count": Video.query.count(),
            "published_quizzes_count": Quiz.query.filter_by(is_published=True).count(),
            "attempts_count": QuizAttempt.query.filter_by(student_id=student.id).count(),
        },
    }), 200
