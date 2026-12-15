"""REGISTRATION module. The student is always the signed-in user: the caller never supplies a student id."""
from flask import Blueprint, g, jsonify, request

from errors import ApiError
from modules.users import login_required, repo, roles_required

bp = Blueprint("registrations", __name__, url_prefix="/api/registrations")


@bp.get("/mine")
@login_required
def my_registrations():
    if g.user["role"] != "STUDENT":
        return jsonify(registrations=[])
    return jsonify(registrations=repo().list_registrations(g.user["userId"]))


@bp.post("")
@roles_required("STUDENT")
def register():
    exam_id = (request.get_json(silent=True) or {}).get("examId")
    if isinstance(exam_id, bool) or not isinstance(exam_id, int):
        raise ApiError("examId must be an integer.", 400)
    return jsonify(message=repo().register(g.user["userId"], exam_id)), 201


@bp.post("/<int:exam_id>/cancel")
@roles_required("STUDENT")
def cancel(exam_id):
    return jsonify(message=repo().cancel_registration(g.user["userId"], exam_id))
