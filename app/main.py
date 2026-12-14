import os
from datetime import datetime, timedelta, timezone

from flask import Flask, jsonify, request, send_from_directory

from . import db
from .config import Config
from .traccar import TraccarClient, TraccarError


def create_app() -> Flask:
    app = Flask(__name__, static_folder="static", template_folder="templates")
    app.config.from_object(Config)
    db.init_db(app.config["DATABASE_PATH"])

    traccar = TraccarClient(
        app.config["TRACCAR_URL"],
        app.config["TRACCAR_EMAIL"],
        app.config["TRACCAR_PASSWORD"],
        app.config["TRACCAR_PUBLIC_URL"],
    )

    def auth_failure():
        password = app.config["SHARE_MANAGER_PASSWORD"]
        if not password:
            return None
        auth = request.authorization
        if not auth or auth.password != password:
            return (
                jsonify(error="authentication required"),
                401,
                {"WWW-Authenticate": 'Basic realm="Traccar Share Manager"'},
            )
        return None

    @app.before_request
    def require_auth():
        if request.path == "/health" or request.path.startswith("/static/"):
            return None
        return auth_failure()

    def serialize(share):
        return {
            "id": share["id"],
            "device_id": share["device_id"],
            "device_name": share["device_name"],
            "unique_id": share["unique_id"],
            "link": traccar.public_link(share["token"]),
            "created_at": share["created_at"],
            "expires_at": share["expires_at"],
            "revoked_at": share["revoked_at"],
        }

    @app.get("/")
    def index():
        return send_from_directory(app.template_folder, "index.html")

    @app.get("/health")
    def health():
        return jsonify(ok=True)

    @app.get("/api/devices")
    def devices():
        try:
            return jsonify(traccar.devices())
        except TraccarError as exc:
            return jsonify(error=str(exc)), exc.status or 502

    @app.get("/api/shares")
    def shares():
        return jsonify(
            [serialize(share) for share in db.list_active(app.config["DATABASE_PATH"])]
        )

    @app.get("/api/positions")
    def positions():
        device_id = request.args.get("device_id", type=int)
        if not device_id:
            return jsonify(error="device_id is required"), 400
        try:
            return jsonify(traccar.positions(device_id))
        except TraccarError as exc:
            return jsonify(error=str(exc)), exc.status or 502

    @app.post("/api/shares")
    def create_share():
        data = request.get_json(silent=True) or {}
        try:
            device_id = int(data.get("device_id") or 0)
        except (TypeError, ValueError):
            return jsonify(error="device_id invalid"), 400
        if device_id <= 0:
            return jsonify(error="device_id is required"), 400
        now = datetime.now(timezone.utc)
        expiration_raw = data.get("expiration")
        if expiration_raw:
            try:
                expires = datetime.fromisoformat(
                    str(expiration_raw).replace("Z", "+00:00")
                )
            except ValueError:
                return jsonify(error="expiration invalid"), 400
            if expires.tzinfo is None:
                expires = expires.replace(tzinfo=timezone.utc)
            expires = expires.astimezone(timezone.utc)
        else:
            try:
                hours = float(data.get("hours") or app.config["DEFAULT_HOURS"])
            except (TypeError, ValueError):
                return jsonify(error="expiration/hours invalid"), 400
            if hours <= 0 or hours > app.config["MAX_HOURS"]:
                return (
                    jsonify(error=f"hours must be between 0 and {app.config['MAX_HOURS']}"),
                    400,
                )
            expires = now + timedelta(hours=hours)
        if expires <= now:
            return jsonify(error="expiration must be in the future"), 400
        if expires > now + timedelta(hours=app.config["MAX_HOURS"]):
            return (
                jsonify(error=f"expiration must be within {app.config['MAX_HOURS']} hours"),
                400,
            )
        path = app.config["DATABASE_PATH"]
        existing = db.active_for_device(path, device_id)
        if existing:
            return (
                jsonify(
                    error="There is already an active share for this device",
                    share=serialize(existing),
                ),
                409,
            )
        try:
            devices = traccar.devices()
            device = next(
                (item for item in devices if int(item["id"]) == device_id), None
            )
        except TraccarError as exc:
            return jsonify(error=str(exc)), exc.status or 502
        if not device:
            return jsonify(error="Device not found"), 404
        adopted = False
        try:
            token = traccar.share_device(device_id, expires.isoformat())
        except TraccarError as exc:
            if exc.status != 409:
                return jsonify(error=str(exc)), exc.status or 502
            existing_share = traccar.get_share(device_id)
            if not existing_share:
                return jsonify(error=str(exc)), 409
            token = existing_share["token"]
            raw_expiration = existing_share.get("expiration")
            if raw_expiration:
                try:
                    expires = datetime.fromisoformat(
                        str(raw_expiration).replace("Z", "+00:00")
                    )
                except ValueError:
                    return jsonify(error="Traccar share expiration invalid"), 502
                if expires.tzinfo is None:
                    expires = expires.replace(tzinfo=timezone.utc)
                expires = expires.astimezone(timezone.utc)
            if expires <= now:
                return jsonify(error="Traccar share has already expired"), 409
            adopted = True
        temp_user_id = traccar.token_user_id(token)
        share_id = db.create_share(
            path, device, token, temp_user_id, expires.isoformat()
        )
        share = db.get_share(path, share_id)
        return jsonify(share=serialize(share), adopted=adopted), 201

    @app.delete("/api/shares/<int:share_id>")
    def revoke_share(share_id: int):
        path = app.config["DATABASE_PATH"]
        share = db.get_share(path, share_id)
        if not share:
            return jsonify(error="Share not found"), 404
        if share["revoked_at"]:
            return jsonify(ok=True, already_revoked=True)
        temp_user_id = share["temp_user_id"] or traccar.token_user_id(share["token"])
        if temp_user_id:
            try:
                traccar.delete_user(int(temp_user_id))
            except TraccarError as exc:
                return jsonify(error=str(exc)), exc.status or 502
        db.revoke(path, share_id)
        return jsonify(ok=True)

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "8090")))
