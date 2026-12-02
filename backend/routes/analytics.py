"""Student profile and teacher student-performance analytics routes."""

from flask import Blueprint, jsonify

from decorators import get_current_user, role_required
from models import Quiz, QuizAttempt

analytics_bp = Blueprint("analytics", __name__, url_prefix="/api/analytics")


@analytics_bp.route("/student-profile", methods=["GET"])
@role_required("student")
def student_profile():
    """Return the authenticated student's quiz attempt stats and history."""
    student = get_current_user()
    attempts = (
        QuizAttempt.query.filter_by(student_id=student.id)
        .order_by(QuizAttempt.submitted_at.desc())
        .all()
    )

    total_correct = sum(a.score for a in attempts)
    total_questions = sum(a.total_questions for a in attempts)
    overall_accuracy = (
        round((total_correct / total_questions) * 100, 1)
        if total_questions > 0
        else 0.0
    )

    return jsonify({
        "student": student.to_dict(),
        "tests_attempted": len(attempts),
        "total_correct": total_correct,
        "total_wrong": total_questions - total_correct,
        "overall_accuracy": overall_accuracy,
        "quiz_history": [
            {
                "attempt_id": a.id,
                "quiz_id": a.quiz_id,
                "topic": a.quiz.topic if a.quiz else "Deleted Quiz",
                "difficulty": a.quiz.difficulty if a.quiz else None,
                "score": a.score,
                "total": a.total_questions,
                "accuracy": round((a.score / a.total_questions) * 100, 1)
                if a.total_questions > 0
                else 0.0,
                "submitted_at": a.submitted_at.isoformat() if a.submitted_at else None,
            }
            for a in attempts
        ],
    }), 200


@analytics_bp.route("/teacher-overview", methods=["GET"])
@role_required("teacher")
def teacher_student_performance():
    """Aggregate student performance across the authenticated teacher's quizzes."""
    teacher = get_current_user()
    teacher_quiz_ids = [
        q.id for q in Quiz.query.filter_by(teacher_id=teacher.id).all()
    ]
    if not teacher_quiz_ids:
        return jsonify({"students": []}), 200

    attempts = QuizAttempt.query.filter(QuizAttempt.quiz_id.in_(teacher_quiz_ids)).all()

    by_student = {}
    for attempt in attempts:
        stu = attempt.student
        if stu is None:
            continue
        bucket = by_student.setdefault(
            stu.id,
            {
                "student_id": stu.id,
                "name": stu.name,
                "email": stu.email,
                "tests_attempted": 0,
                "total_score": 0,
                "total_questions": 0,
            },
        )
        bucket["tests_attempted"] += 1
        bucket["total_score"] += attempt.score
        bucket["total_questions"] += attempt.total_questions

    students = []
    for data in by_student.values():
        avg = (
            (data["total_score"] / data["total_questions"]) * 100
            if data["total_questions"] > 0
            else 0.0
        )
        status = (
            "Excellent"
            if avg >= 80
            else "Good"
            if avg >= 60
            else "Needs Improvement"
        )
        students.append({
            "student_id": data["student_id"],
            "name": data["name"],
            "email": data["email"],
            "tests_attempted": data["tests_attempted"],
            "average_score": round(avg, 2),
            "status": status,
        })

    return jsonify({"students": students}), 200
