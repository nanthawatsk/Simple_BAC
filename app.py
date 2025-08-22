from flask import Flask, request, session, jsonify, redirect, url_for, make_response
from functools import wraps

app = Flask(__name__)
app.config["SECRET_KEY"] = "not-so-secret"

USERS = {
    1: {"id": 1, "username": "alice", "role": "user", "email": "alice@example.com", "balance": 125.50},
    2: {"id": 2, "username": "bob", "role": "user", "email": "bob@example.com", "balance": 88.00},
    3: {"id": 3, "username": "charlie", "role": "admin", "email": "charlie@example.com", "balance": 9999.99},
}
ORDERS = {
    1: {"id": 1, "owner_id": 1, "items": ["book", "usb-c cable"], "total": 42.00},
    2: {"id": 2, "owner_id": 2, "items": ["ssd 1TB"], "total": 120.00},
    3: {"id": 3, "owner_id": 1, "items": ["headphones"], "total": 60.00},
}
NEXT_USER_ID = 4

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            return jsonify({"error": "login required"}), 401
        return fn(*args, **kwargs)
    return wrapper

@app.get("/")
def index():
    return jsonify({
        "app": "Broken Access Control Demo (Flask)",
        "warning": "Intentionally vulnerable. Use locally only.",
        "help": {
            "login": "POST /login {\"username\":\"alice\"} (no password)",
            "whoami": "GET /me",
            "list_users": "GET /api/users  # PUBLIC (should be admin only)",
            "user_by_id": "GET /api/users/<id>  # IDOR",
            "patch_user": "PATCH /api/users/<id>  # Mass-assignment (set role)",
            "delete_user": "POST /api/users/<id>/delete  # Missing authz",
            "order_by_id": "GET /orders/<id>  # BOLA/IDOR on orders",
            "admin_panel": "GET /admin?role=admin  # Client-controlled role",
            "export": "GET /export  # Referer-based control",
            "debug": "GET /debug  # Forced browsing"
        }
    })

@app.post("/login")
def login():
    global NEXT_USER_ID
    data = request.get_json(silent=True) or {}
    username = (data.get("username") or "").strip()
    if not username:
        return jsonify({"error": "username required"}), 400

    user = next((u for u in USERS.values() if u["username"] == username), None)
    if not user:
        user = {"id": NEXT_USER_ID, "username": username, "role": "user",
                "email": f"{username}@example.com", "balance": 0.0}
        USERS[NEXT_USER_ID] = user
        NEXT_USER_ID += 1

    session["user_id"] = user["id"]
    session["username"] = user["username"]
    session["role"] = user["role"]
    return jsonify({"message": "logged in", "user": user})

@app.post("/logout")
def logout():
    session.clear()
    return jsonify({"message": "logged out"})

@app.get("/me")
@login_required
def me():
    uid = session["user_id"]
    return jsonify(USERS.get(uid))

@app.get("/api/users")
def list_users():
    return jsonify(list(USERS.values()))

@app.get("/api/users/<int:user_id>")
@login_required
def get_user(user_id):
    user = USERS.get(user_id)
    if not user:
        return jsonify({"error": "not found"}), 404
    return jsonify(user)

@app.patch("/api/users/<int:user_id>")
@login_required
def patch_user(user_id):
    user = USERS.get(user_id)
    if not user:
        return jsonify({"error": "not found"}), 404
    patch = request.get_json(silent=True) or {}
    user.update(patch)
    return jsonify({"message": "updated", "user": user})

@app.post("/api/users/<int:user_id>/delete")
@login_required
def delete_user(user_id):
    if user_id in USERS:
        USERS.pop(user_id)
        for oid in list(ORDERS.keys()):
            if ORDERS[oid]["owner_id"] == user_id:
                ORDERS.pop(oid)
        if session.get("user_id") == user_id:
            session.clear()
        return jsonify({"message": f"user {user_id} deleted"})
    return jsonify({"error": "not found"}), 404

@app.get("/orders/<int:order_id>")
@login_required
def get_order(order_id):
    order = ORDERS.get(order_id)
    if not order:
        return jsonify({"error": "not found"}), 404
    return jsonify(order)

@app.get("/admin")
@login_required
def admin_panel():
    role = request.args.get("role") or request.headers.get("X-Role")
    if role == "admin":
        return jsonify({
            "panel": "ADMIN PANEL",
            "secrets": ["rotate_keys()", "delete_all()", "promote(user)"]
        })
    return jsonify({"error": "admin only (hint: try ?role=admin)"}), 403

@app.get("/export")
@login_required
def export():
    ref = request.headers.get("Referer", "")
    if ref.endswith("/dashboard"):
        resp = make_response(jsonify({"users": list(USERS.values()), "orders": list(ORDERS.values())}))
        resp.headers["Content-Disposition"] = "attachment; filename=export.json"
        return resp
    return jsonify({"error": "must come from /dashboard"}), 403

@app.get("/debug")
def debug_info():
    return jsonify({
        "env": "development",
        "session_keys_present": list(session.keys()),
        "routes": [str(r) for r in app.url_map.iter_rules()]
    })

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
