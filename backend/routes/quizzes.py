"""AI quiz generation, management, publishing, and student attempt routes."""

import json
from flask import Blueprint, current_app, jsonify, request

from decorators import get_current_user, role_required
from extensions import db
from models import Material, Question, Quiz, QuizAttempt
from services.gemini_service import GeminiServiceError, generate_quiz_questions
from services.material_service import extract_text_from_material

quizzes_bp = Blueprint("quizzes", __name__, url_prefix="/api/quizzes")

ALLOWED_DIFFICULTIES = {"easy", "medium", "hard"}
ALLOWED_QUESTION_TYPES = {"mcq", "true_false", "mixed"}


def _serialize_question(question: Question, include_answer: bool = True) -> dict:
    payload = {
        "id": question.id,
        "question_type": question.question_type,
        "question": question.question_text,
        "options": json.loads(question.options_json),
        "order_index": question.order_index,
    }
    if include_answer:
        payload["correct_answer"] = question.correct_answer
        payload["explanation"] = question.explanation
    return payload


def _serialize_quiz(quiz: Quiz, include_questions: bool = False, include_answers: bool = True) -> dict:
    data = {
        "id": quiz.id,
        "topic": quiz.topic,
        "difficulty": quiz.difficulty,
        "is_published": quiz.is_published,
        "teacher_id": quiz.teacher_id,
        "teacher_name": quiz.teacher.name if quiz.teacher else None,
        "question_count": len(quiz.questions),
        "created_at": quiz.created_at.isoformat() if quiz.created_at else None,
    }
    if include_questions:
        data["questions"] = [
            _serialize_question(q, include_answer=include_answers) for q in quiz.questions
        ]
    return data


def _validate_questions_payload(questions_payload) -> list[dict]:
    """Validate teacher-submitted or edited quiz questions before saving to SQLite."""
    if not isinstance(questions_payload, list) or len(questions_payload) == 0:
        raise ValueError("At least one valid question is required.")

    cleaned = []
    for idx, item in enumerate(questions_payload, start=1):
        if not isinstance(item, dict):
            raise ValueError(f"Question {idx} must be an object.")

        q_type = str(item.get("question_type") or "mcq").strip().lower()
        q_text = str(item.get("question") or "").strip()
        explanation = str(item.get("explanation") or "").strip()
        correct_answer = str(item.get("correct_answer") or "").strip()

        if not q_text:
            raise ValueError(f"Question {idx} text cannot be empty.")

        if q_type == "true_false":
            options = ["True", "False"]
            if correct_answer not in options:
                raise ValueError(
                    f"Question {idx} (True/False) correct answer must be 'True' or 'False'."
                )
        elif q_type == "mcq":
            raw_opts = item.get("options")
            if not isinstance(raw_opts, list) or len(raw_opts) != 4:
                raise ValueError(f"Question {idx} (MCQ) must have exactly 4 options.")
            options = [str(o).strip() for o in raw_opts]
            if any(not o for o in options):
                raise ValueError(f"Question {idx} options cannot be empty.")
            if len({o.lower() for o in options}) != 4:
                raise ValueError(f"Question {idx} options must be distinct.")
            if correct_answer not in options:
                raise ValueError(
                    f"Question {idx} correct answer must match one of its 4 options."
                )
        else:
            raise ValueError(f"Question {idx} has unsupported type '{q_type}'.")

        cleaned.append({
            "question_type": q_type,
            "question": q_text,
            "options": options,
            "correct_answer": correct_answer,
            "explanation": explanation or f"The correct answer is '{correct_answer}'.",
        })
    return cleaned


def _resolve_generation_context(data: dict, teacher_id: int) -> tuple[str, str, int, str, str]:
    """Validate quiz generation inputs and optionally extract study material text."""
    topic = (data.get("topic") or "").strip()
    content = (data.get("content") or "").strip()
    material_id = data.get("material_id")
    difficulty = (data.get("difficulty") or "medium").strip().lower()
    question_type = (data.get("question_type") or "mcq").strip().lower()

    try:
        num_questions = int(data.get("num_questions", 5))
    except (TypeError, ValueError) as exc:
        raise ValueError("Number of questions must be an integer.") from exc

    if num_questions < 1 or num_questions > 20:
        raise ValueError("Number of questions must be between 1 and 20.")
    if difficulty not in ALLOWED_DIFFICULTIES:
        raise ValueError("Difficulty must be 'easy', 'medium', or 'hard'.")
    if question_type not in ALLOWED_QUESTION_TYPES:
        raise ValueError("Question type must be 'mcq', 'true_false', or 'mixed'.")

    if material_id not in (None, "", 0):
        try:
            mat_id_int = int(material_id)
        except (TypeError, ValueError) as exc:
            raise ValueError("Invalid material_id.") from exc

        material = db.session.get(Material, mat_id_int)
        if material is None:
            raise LookupError("Selected learning material was not found.")
        if material.teacher_id != teacher_id:
            raise PermissionError("Forbidden: you can only use your own uploaded materials.")

        extracted = extract_text_from_material(
            material.stored_filename, current_app.config["UPLOAD_FOLDER"]
        )
        content = f"{content}\n\n{extracted}".strip() if content else extracted
        if not topic:
            topic = material.topic

    if not topic and not content:
        raise ValueError("Please enter a topic, study content, or select an uploaded material.")

    effective_topic = topic or "Study Material Assessment"
    return effective_topic, content, num_questions, difficulty, question_type


@quizzes_bp.route("/generate", methods=["POST"])
@role_required("teacher")
def generate_quiz():
    """Generate structured preview questions using Gemini (does not auto-save or auto-publish)."""
    teacher = get_current_user()
    data = request.get_json(silent=True) or {}

    try:
        topic, content, num_questions, difficulty, question_type = _resolve_generation_context(
            data, teacher.id
        )
        questions = generate_quiz_questions(
            topic=topic,
            content=content,
            num_questions=num_questions,
            difficulty=difficulty,
            question_type=question_type,
        )
    except LookupError as exc:
        return jsonify({"error": str(exc)}), 404
    except PermissionError as exc:
        return jsonify({"error": str(exc)}), 403
    except (ValueError, FileNotFoundError) as exc:
        return jsonify({"error": str(exc)}), 400
    except GeminiServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code

    return jsonify({
        "topic": topic,
        "difficulty": difficulty,
        "question_type": question_type,
        "questions": questions,
    }), 200


@quizzes_bp.route("/regenerate-question", methods=["POST"])
@role_required("teacher")
def regenerate_single_question():
    """Regenerate one non-duplicate replacement question using Gemini."""
    teacher = get_current_user()
    data = request.get_json(silent=True) or {}
    data = {**data, "num_questions": 1}
    existing_questions = data.get("existing_questions") or []
    if not isinstance(existing_questions, list):
        existing_questions = []

    try:
        topic, content, _, difficulty, question_type = _resolve_generation_context(
            data, teacher.id
        )
        generated = generate_quiz_questions(
            topic=topic,
            content=content,
            num_questions=1,
            difficulty=difficulty,
            question_type=question_type,
            exclude_questions=[str(q) for q in existing_questions],
        )
    except LookupError as exc:
        return jsonify({"error": str(exc)}), 404
    except PermissionError as exc:
        return jsonify({"error": str(exc)}), 403
    except (ValueError, FileNotFoundError) as exc:
        return jsonify({"error": str(exc)}), 400
    except GeminiServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code

    return jsonify({"question": generated[0]}), 200


@quizzes_bp.route("", methods=["POST"])
@role_required("teacher")
def save_quiz():
    """Save a reviewed quiz as an unpublished draft in SQLite (Teacher only)."""
    teacher = get_current_user()
    data = request.get_json(silent=True) or {}

    topic = (data.get("topic") or "").strip()
    difficulty = (data.get("difficulty") or "medium").strip().lower()
    if not topic:
        return jsonify({"error": "Quiz topic is required."}), 400
    if difficulty not in ALLOWED_DIFFICULTIES:
        return jsonify({"error": "Difficulty must be 'easy', 'medium', or 'hard'."}), 400

    try:
        questions = _validate_questions_payload(data.get("questions"))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    quiz = Quiz(
        topic=topic,
        difficulty=difficulty,
        is_published=False,  # Explicit teacher publish step is required
        teacher_id=teacher.id,
    )
    db.session.add(quiz)
    db.session.flush()

    for idx, q in enumerate(questions):
        db.session.add(
            Question(
                quiz_id=quiz.id,
                question_type=q["question_type"],
                question_text=q["question"],
                options_json=json.dumps(q["options"]),
                correct_answer=q["correct_answer"],
                explanation=q["explanation"],
                order_index=idx,
            )
        )

    db.session.commit()
    return jsonify({
        "message": "Quiz saved as draft. Publish it when ready for students.",
        "quiz": _serialize_quiz(quiz, include_questions=True),
    }), 201


@quizzes_bp.route("/mine", methods=["GET"])
@role_required("teacher")
def list_teacher_quizzes():
    """List all quizzes created by the authenticated teacher."""
    teacher = get_current_user()
    quizzes = (
        Quiz.query.filter_by(teacher_id=teacher.id)
        .order_by(Quiz.created_at.desc())
        .all()
    )
    return jsonify({
        "quizzes": [_serialize_quiz(q, include_questions=True) for q in quizzes]
    }), 200


@quizzes_bp.route("/<int:quiz_id>", methods=["PUT"])
@role_required("teacher")
def update_quiz(quiz_id: int):
    """Update topic, difficulty, or questions of a teacher's own quiz."""
    teacher = get_current_user()
    quiz = db.session.get(Quiz, quiz_id)
    if quiz is None:
        return jsonify({"error": "Quiz not found."}), 404
    if quiz.teacher_id != teacher.id:
        return jsonify({"error": "Forbidden: you can only edit your own quizzes."}), 403

    data = request.get_json(silent=True) or {}
    topic = (data.get("topic") or quiz.topic).strip()
    difficulty = (data.get("difficulty") or quiz.difficulty).strip().lower()

    if not topic:
        return jsonify({"error": "Quiz topic cannot be empty."}), 400
    if difficulty not in ALLOWED_DIFFICULTIES:
        return jsonify({"error": "Difficulty must be 'easy', 'medium', or 'hard'."}), 400

    try:
        questions = _validate_questions_payload(data.get("questions"))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    quiz.topic = topic
    quiz.difficulty = difficulty
    Question.query.filter_by(quiz_id=quiz.id).delete()

    for idx, q in enumerate(questions):
        db.session.add(
            Question(
                quiz_id=quiz.id,
                question_type=q["question_type"],
                question_text=q["question"],
                options_json=json.dumps(q["options"]),
                correct_answer=q["correct_answer"],
                explanation=q["explanation"],
                order_index=idx,
            )
        )

    db.session.commit()
    return jsonify({
        "message": "Quiz updated successfully.",
        "quiz": _serialize_quiz(quiz, include_questions=True),
    }), 200


@quizzes_bp.route("/<int:quiz_id>/publish", methods=["PATCH"])
@role_required("teacher")
def toggle_publish_quiz(quiz_id: int):
    """Publish or unpublish a teacher's own quiz."""
    teacher = get_current_user()
    quiz = db.session.get(Quiz, quiz_id)
    if quiz is None:
        return jsonify({"error": "Quiz not found."}), 404
    if quiz.teacher_id != teacher.id:
        return jsonify({"error": "Forbidden: you can only publish your own quizzes."}), 403

    data = request.get_json(silent=True) or {}
    desired = data.get("is_published")
    new_state = (not quiz.is_published) if desired is None else bool(desired)

    if new_state and len(quiz.questions) == 0:
        return jsonify({"error": "Cannot publish a quiz with zero questions."}), 400

    quiz.is_published = new_state
    db.session.commit()
    state_label = "published" if new_state else "unpublished"
    return jsonify({
        "message": f"Quiz {state_label} successfully.",
        "quiz": _serialize_quiz(quiz, include_questions=False),
    }), 200


@quizzes_bp.route("/<int:quiz_id>", methods=["DELETE"])
@role_required("teacher")
def delete_quiz(quiz_id: int):
    """Delete a teacher's own quiz."""
    teacher = get_current_user()
    quiz = db.session.get(Quiz, quiz_id)
    if quiz is None:
        return jsonify({"error": "Quiz not found."}), 404
    if quiz.teacher_id != teacher.id:
        return jsonify({"error": "Forbidden: you can only delete your own quizzes."}), 403

    db.session.delete(quiz)
    db.session.commit()
    return jsonify({"message": "Quiz deleted successfully."}), 200


@quizzes_bp.route("/published", methods=["GET"])
@role_required("student")
def list_published_quizzes():
    """List published quizzes available to students."""
    query = (request.args.get("query") or "").strip()
    stmt = Quiz.query.filter_by(is_published=True)
    if query:
        stmt = stmt.filter(Quiz.topic.ilike(f"%{query}%"))
    quizzes = stmt.order_by(Quiz.created_at.desc()).all()
    return jsonify({
        "quizzes": [_serialize_quiz(q, include_questions=False) for q in quizzes]
    }), 200


@quizzes_bp.route("/<int:quiz_id>/attempt", methods=["GET"])
@role_required("student")
def get_quiz_for_attempt(quiz_id: int):
    """Return a published quiz without exposing correct answers or explanations."""
    quiz = db.session.get(Quiz, quiz_id)
    if quiz is None:
        return jsonify({"error": "Quiz not found."}), 404
    if not quiz.is_published:
        return jsonify({"error": "This quiz is not published yet."}), 403

    return jsonify({
        "quiz": _serialize_quiz(quiz, include_questions=True, include_answers=False)
    }), 200


@quizzes_bp.route("/<int:quiz_id>/submit", methods=["POST"])
@role_required("student")
def submit_quiz_attempt(quiz_id: int):
    """Grade a student's quiz attempt and persist the result in SQLite."""
    student = get_current_user()
    quiz = db.session.get(Quiz, quiz_id)
    if quiz is None:
        return jsonify({"error": "Quiz not found."}), 404
    if not quiz.is_published:
        return jsonify({"error": "Cannot submit answers to an unpublished quiz."}), 403

    data = request.get_json(silent=True) or {}
    answers = data.get("answers")
    if not isinstance(answers, dict):
        return jsonify({"error": "Answers must be provided as a question-id map."}), 400

    questions = quiz.questions
    if not questions:
        return jsonify({"error": "Quiz has no questions."}), 400

    score = 0
    detailed_results = []
    normalized_answers = {}

    for q in questions:
        selected = str(answers.get(str(q.id), "")).strip()
        normalized_answers[str(q.id)] = selected
        is_correct = selected == q.correct_answer
        if is_correct:
            score += 1
        detailed_results.append({
            "question_id": q.id,
            "question": q.question_text,
            "question_type": q.question_type,
            "selected_answer": selected,
            "correct_answer": q.correct_answer,
            "is_correct": is_correct,
            "explanation": q.explanation,
        })

    total = len(questions)
    attempt = QuizAttempt(
        student_id=student.id,
        quiz_id=quiz.id,
        score=score,
        total_questions=total,
        answers_json=json.dumps(normalized_answers),
    )
    db.session.add(attempt)
    db.session.commit()

    percentage = round((score / total) * 100, 1) if total > 0 else 0.0
    return jsonify({
        "attempt_id": attempt.id,
        "quiz_id": quiz.id,
        "topic": quiz.topic,
        "score": score,
        "total_questions": total,
        "percentage": percentage,
        "results": detailed_results,
    }), 201
