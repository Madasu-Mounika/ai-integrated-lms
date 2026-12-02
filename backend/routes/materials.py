"""Learning material upload, search, download, and deletion routes."""

from pathlib import Path
from flask import Blueprint, current_app, jsonify, request, send_from_directory
from flask_jwt_extended import jwt_required

from decorators import get_current_user, role_required
from extensions import db
from models import Material
from services.material_service import save_material_file

materials_bp = Blueprint("materials", __name__, url_prefix="/api/materials")


def _serialize_material(material: Material) -> dict:
    return {
        "id": material.id,
        "topic": material.topic,
        "filename": material.original_filename,
        "teacher_id": material.teacher_id,
        "teacher_name": material.teacher.name if material.teacher else None,
        "created_at": material.created_at.isoformat() if material.created_at else None,
    }


@materials_bp.route("", methods=["GET"])
@jwt_required()
def list_materials():
    """List or search uploaded learning materials (authenticated students and teachers)."""
    query = (request.args.get("query") or "").strip()
    stmt = Material.query
    if query:
        like_pattern = f"%{query}%"
        stmt = stmt.filter(
            db.or_(
                Material.topic.ilike(like_pattern),
                Material.original_filename.ilike(like_pattern),
            )
        )
    materials = stmt.order_by(Material.created_at.desc()).all()
    return jsonify({"materials": [_serialize_material(m) for m in materials]}), 200


@materials_bp.route("", methods=["POST"])
@role_required("teacher")
def upload_material():
    """Upload a PDF, TXT, or MD learning material (Teacher only)."""
    teacher = get_current_user()
    topic = (request.form.get("topic") or "").strip()
    file = request.files.get("file")

    if not topic:
        return jsonify({"error": "Topic is required."}), 400
    if file is None or not file.filename:
        return jsonify({"error": "Please select a file to upload."}), 400

    try:
        original_name, stored_name = save_material_file(
            file, current_app.config["UPLOAD_FOLDER"]
        )
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    material = Material(
        topic=topic,
        original_filename=original_name,
        stored_filename=stored_name,
        teacher_id=teacher.id,
    )
    db.session.add(material)
    db.session.commit()

    return jsonify({
        "message": "Material uploaded successfully.",
        "material": _serialize_material(material),
    }), 201


@materials_bp.route("/<int:material_id>/download", methods=["GET"])
@jwt_required()
def download_material(material_id: int):
    """Download or view an uploaded learning material."""
    material = db.session.get(Material, material_id)
    if material is None:
        return jsonify({"error": "Material not found."}), 404

    upload_dir = Path(current_app.config["UPLOAD_FOLDER"])
    if not (upload_dir / material.stored_filename).exists():
        return jsonify({"error": "Stored file is missing on server."}), 404

    return send_from_directory(
        str(upload_dir),
        material.stored_filename,
        as_attachment=False,
        download_name=material.original_filename,
    )


@materials_bp.route("/<int:material_id>", methods=["DELETE"])
@role_required("teacher")
def delete_material(material_id: int):
    """Delete a learning material owned by the authenticated teacher."""
    teacher = get_current_user()
    material = db.session.get(Material, material_id)
    if material is None:
        return jsonify({"error": "Material not found."}), 404

    if material.teacher_id != teacher.id:
        return jsonify({"error": "Forbidden: you can only delete your own materials."}), 403

    file_path = Path(current_app.config["UPLOAD_FOLDER"]) / material.stored_filename
    if file_path.exists():
        file_path.unlink()

    db.session.delete(material)
    db.session.commit()
    return jsonify({"message": "Material deleted successfully."}), 200
