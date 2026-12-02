"""Student AI academic doubt-solving chatbot routes with multi-turn context."""

from flask import Blueprint, jsonify, request

from decorators import get_current_user, role_required
from extensions import db
from models import DoubtConversation, DoubtMessage
from services.gemini_service import GeminiServiceError, answer_academic_doubt

doubts_bp = Blueprint("doubts", __name__, url_prefix="/api/doubts")


def _serialize_message(msg: DoubtMessage) -> dict:
    return {
        "id": msg.id,
        "role": msg.role,
        "content": msg.content,
        "created_at": msg.created_at.isoformat() if msg.created_at else None,
    }


def _serialize_conversation(conv: DoubtConversation, include_messages: bool = False) -> dict:
    payload = {
        "id": conv.id,
        "title": conv.title,
        "student_id": conv.student_id,
        "message_count": len(conv.messages),
        "created_at": conv.created_at.isoformat() if conv.created_at else None,
    }
    if include_messages:
        payload["messages"] = [_serialize_message(m) for m in conv.messages]
    return payload


@doubts_bp.route("/conversations", methods=["GET"])
@role_required("student")
def list_conversations():
    """List doubt-solving chat sessions for the authenticated student."""
    student = get_current_user()
    convs = (
        DoubtConversation.query.filter_by(student_id=student.id)
        .order_by(DoubtConversation.created_at.desc())
        .all()
    )
    return jsonify({
        "conversations": [_serialize_conversation(c) for c in convs]
    }), 200


@doubts_bp.route("/conversations/<int:conv_id>", methods=["GET"])
@role_required("student")
def get_conversation(conv_id: int):
    """Fetch full message history for a student's own doubt conversation."""
    student = get_current_user()
    conv = db.session.get(DoubtConversation, conv_id)
    if conv is None:
        return jsonify({"error": "Conversation not found."}), 404
    if conv.student_id != student.id:
        return jsonify({"error": "Forbidden: you cannot view another student's chat."}), 403

    return jsonify({
        "conversation": _serialize_conversation(conv, include_messages=True)
    }), 200


@doubts_bp.route("/ask", methods=["POST"])
@role_required("student")
def ask_doubt():
    """Ask an academic question (with optional conversation_id for follow-up context)."""
    student = get_current_user()
    data = request.get_json(silent=True) or {}

    question = (data.get("question") or "").strip()
    if not question:
        return jsonify({"error": "Please enter a non-empty academic question."}), 400
    if len(question) > 3000:
        return jsonify({"error": "Question is too long (maximum 3000 characters)."}), 400

    conv_id = data.get("conversation_id")
    conv = None
    history = []

    if conv_id not in (None, "", 0):
        try:
            conv_id_int = int(conv_id)
        except (TypeError, ValueError):
            return jsonify({"error": "Invalid conversation_id."}), 400

        conv = db.session.get(DoubtConversation, conv_id_int)
        if conv is None:
            return jsonify({"error": "Conversation not found."}), 404
        if conv.student_id != student.id:
            return jsonify({"error": "Forbidden: you cannot access another student's chat."}), 403

        history = [
            {"role": m.role, "content": m.content}
            for m in conv.messages
        ]

    try:
        answer = answer_academic_doubt(question=question, history=history)
    except GeminiServiceError as exc:
        return jsonify({"error": exc.message}), exc.status_code

    if conv is None:
        title_preview = question[:60] + ("..." if len(question) > 60 else "")
        conv = DoubtConversation(student_id=student.id, title=title_preview)
        db.session.add(conv)
        db.session.flush()

    user_msg = DoubtMessage(conversation_id=conv.id, role="user", content=question)
    assistant_msg = DoubtMessage(conversation_id=conv.id, role="assistant", content=answer)
    db.session.add(user_msg)
    db.session.add(assistant_msg)
    db.session.commit()

    return jsonify({
        "conversation": _serialize_conversation(conv, include_messages=True),
        "user_message": _serialize_message(user_msg),
        "assistant_message": _serialize_message(assistant_msg),
    }), 200


@doubts_bp.route("/conversations/<int:conv_id>/reset", methods=["POST"])
@role_required("student")
def reset_conversation(conv_id: int):
    """Clear all messages in a student's conversation so they can start fresh."""
    student = get_current_user()
    conv = db.session.get(DoubtConversation, conv_id)
    if conv is None:
        return jsonify({"error": "Conversation not found."}), 404
    if conv.student_id != student.id:
        return jsonify({"error": "Forbidden: you cannot reset another student's chat."}), 403

    DoubtMessage.query.filter_by(conversation_id=conv.id).delete()
    db.session.commit()

    return jsonify({
        "message": "Conversation cleared.",
        "conversation": _serialize_conversation(conv, include_messages=True),
    }), 200


@doubts_bp.route("/conversations/<int:conv_id>", methods=["DELETE"])
@role_required("student")
def delete_conversation(conv_id: int):
    """Delete a student's doubt conversation."""
    student = get_current_user()
    conv = db.session.get(DoubtConversation, conv_id)
    if conv is None:
        return jsonify({"error": "Conversation not found."}), 404
    if conv.student_id != student.id:
        return jsonify({"error": "Forbidden: you cannot delete another student's chat."}), 403

    db.session.delete(conv)
    db.session.commit()
    return jsonify({"message": "Conversation deleted."}), 200
