
import json
import re
import secrets
import sqlite3
from pathlib import Path
from functools import wraps
from datetime import timedelta

from flask import (
    Flask, request, jsonify, session,
    render_template, redirect
)

from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)


# =====================================
# PROJECT CONFIGURATION
# =====================================

BASE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = BASE_DIR.parent

DB_PATH = BASE_DIR / "database.db"
SECRET_PATH = BASE_DIR / ".secret_key"

app = Flask(
    __name__,
    template_folder=str(PROJECT_DIR / "templates"),
    static_folder=str(PROJECT_DIR / "static"),
    static_url_path="/static"
)

# Secret key
if not SECRET_PATH.exists():
    SECRET_PATH.write_text(secrets.token_hex(32), encoding="utf-8")

app.secret_key = SECRET_PATH.read_text(encoding="utf-8").strip()

app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=False,
    PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
    MAX_CONTENT_LENGTH=2 * 1024 * 1024
)


# =====================================
# DATABASE CONNECTION
# =====================================

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


# =====================================
# DATABASE INITIALIZATION
# =====================================

def init_db():

    conn = get_db()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL,
            package TEXT NOT NULL,
            message TEXT NOT NULL,
            status TEXT DEFAULT 'Pending',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS admins (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS website_settings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            settings TEXT NOT NULL,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Create admin only if one does not already exist
    admin = conn.execute(
        "SELECT id FROM admins WHERE username = ?",
        ("admin",)
    ).fetchone()

    if not admin:
        temporary_password = secrets.token_urlsafe(16)

        conn.execute(
            "INSERT INTO admins (username, password) VALUES (?, ?)",
            ("admin", generate_password_hash(temporary_password))
        )

        print("\n" + "=" * 45)
        print("NEXORA ADMIN ACCOUNT CREATED")
        print("Username: admin")
        print("Temporary password:", temporary_password)
        print("Save it privately and change it after login.")
        print("=" * 45 + "\n")

    # Default website settings
    default_settings = {
        "site_name": "NEXORA",
        "hero_tag": "✦ DIGITAL EXCELLENCE",
        "hero_title": "Build Your Digital Future With NEXORA.",
        "hero_description": "We create modern, beautiful and powerful websites that help your business grow worldwide.",
        "primary_color": "#9255ed",
        "background_color": "#090910",
        "email": "rohitxvm@gmail.com",
        "whatsapp": "+8801329048181"
    }

    existing = conn.execute(
        "SELECT id FROM website_settings LIMIT 1"
    ).fetchone()

    if not existing:
        conn.execute(
            "INSERT INTO website_settings (settings) VALUES (?)",
            (json.dumps(default_settings),)
        )

    conn.commit()
    conn.close()


# =====================================
# ADMIN AUTHENTICATION
# =====================================

def admin_required(func):

    @wraps(func)
    def wrapper(*args, **kwargs):

        admin_id = session.get("admin_id")

        if not admin_id:
            return jsonify({
                "success": False,
                "message": "Admin login required"
            }), 401

        conn = get_db()

        admin = conn.execute(
            "SELECT id FROM admins WHERE id = ? AND username = ?",
            (admin_id, "admin")
        ).fetchone()

        conn.close()

        if not admin:
            session.clear()

            return jsonify({
                "success": False,
                "message": "Unauthorized access"
            }), 401

        return func(*args, **kwargs)

    return wrapper


# =====================================
# SECURITY HEADERS
# =====================================

@app.after_request
def security_headers(response):

    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"

    if request.path.startswith("/admin"):
        response.headers["Cache-Control"] = "no-store"

    return response


# =====================================
# WEBSITE HOME PAGE
# =====================================

@app.route("/")
def home():
    return render_template("index.html")


# =====================================
# ADMIN LOGIN PAGE
# =====================================

@app.route("/admin/login")
def admin_login_page():

    if session.get("admin_id"):
        return redirect("/admin")

    return render_template("login.html")


# =====================================
# ADMIN DASHBOARD PAGE
# =====================================

@app.route("/admin")
def admin_dashboard():

    if not session.get("admin_id"):
        return redirect("/admin/login")

    conn = get_db()

    admin = conn.execute(
        "SELECT id FROM admins WHERE id = ? AND username = ?",
        (session["admin_id"], "admin")
    ).fetchone()

    conn.close()

    if not admin:
        session.clear()
        return redirect("/admin/login")

    return render_template("admin.html")


# =====================================
# ADMIN LOGIN API
# =====================================

@app.route("/api/admin/login", methods=["POST"])
def admin_login():

    data = request.get_json(silent=True) or {}

    username = str(data.get("username", "")).strip()
    password = data.get("password", "")

    if not isinstance(password, str):
        return jsonify({
            "success": False,
            "message": "Invalid password"
        }), 400

    conn = get_db()

    admin = conn.execute(
        "SELECT * FROM admins WHERE username = ?",
        ("admin",)
    ).fetchone()

    conn.close()

    if (
        username != "admin"
        or not admin
        or not check_password_hash(admin["password"], password)
    ):
        return jsonify({
            "success": False,
            "message": "Invalid username or password"
        }), 401

    session.clear()
    session["admin_id"] = admin["id"]
    session.permanent = True

    return jsonify({
        "success": True,
        "message": "Login successful"
    })


# =====================================
# ADMIN LOGOUT API
# =====================================

@app.route("/api/admin/logout", methods=["POST"])
@admin_required
def admin_logout():

    session.clear()

    return jsonify({
        "success": True,
        "message": "Logged out successfully"
    })


# =====================================
# CHANGE ADMIN PASSWORD
# =====================================

@app.route("/api/admin/change-password", methods=["POST"])
@admin_required
def change_password():

    data = request.get_json(silent=True) or {}

    current_password = data.get("current_password", "")
    new_password = data.get("new_password", "")

    if not isinstance(current_password, str) or not isinstance(new_password, str):
        return jsonify({
            "success": False,
            "message": "Invalid password data"
        }), 400

    if len(new_password) < 12 or len(new_password) > 200:
        return jsonify({
            "success": False,
            "message": "New password must be 12 to 200 characters"
        }), 400

    conn = get_db()

    admin = conn.execute(
        "SELECT * FROM admins WHERE id = ?",
        (session["admin_id"],)
    ).fetchone()

    if not admin or not check_password_hash(
        admin["password"], current_password
    ):
        conn.close()

        return jsonify({
            "success": False,
            "message": "Current password is incorrect"
        }), 400

    new_hash = generate_password_hash(new_password)

    conn.execute(
        "UPDATE admins SET password = ? WHERE id = ?",
        (new_hash, session["admin_id"])
    )

    conn.commit()
    conn.close()

    return jsonify({
        "success": True,
        "message": "Password changed successfully"
    })


# =====================================
# PUBLIC WEBSITE SETTINGS
# =====================================

@app.route("/api/site-settings", methods=["GET"])
def get_site_settings():

    conn = get_db()

    result = conn.execute(
        "SELECT settings FROM website_settings LIMIT 1"
    ).fetchone()

    conn.close()

    if not result:
        return jsonify({})

    try:
        return jsonify(json.loads(result["settings"]))
    except (ValueError, TypeError):
        return jsonify({}), 500


# =====================================
# ADMIN UPDATE WEBSITE SETTINGS
# =====================================

@app.route("/api/admin/site-settings", methods=["GET"])
@admin_required
def admin_get_site_settings():

    conn = get_db()

    result = conn.execute(
        "SELECT settings FROM website_settings LIMIT 1"
    ).fetchone()

    conn.close()

    if not result:
        return jsonify({})

    return jsonify(json.loads(result["settings"]))


@app.route("/api/admin/site-settings", methods=["POST"])
@admin_required
def update_site_settings():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "success": False,
            "message": "Invalid settings data"
        }), 400

    allowed_fields = {
        "site_name",
        "hero_tag",
        "hero_title",
        "hero_description",
        "primary_color",
        "background_color",
        "email",
        "whatsapp"
    }

    settings = {}

    for key in allowed_fields:

        value = data.get(key)

        if not isinstance(value, str):
            return jsonify({
                "success": False,
                "message": "Invalid value: " + key
            }), 400

        value = value.strip()

        if len(value) > 2000:
            return jsonify({
                "success": False,
                "message": "Value is too long"
            }), 400

        settings[key] = value

    for color_key in ("primary_color", "background_color"):

        if not re.fullmatch(
            r"#[0-9a-fA-F]{6}",
            settings[color_key]
        ):
            return jsonify({
                "success": False,
                "message": "Invalid color format"
            }), 400

    conn = get_db()

    existing = conn.execute(
        "SELECT id FROM website_settings LIMIT 1"
    ).fetchone()

    if existing:

        conn.execute(
            """
            UPDATE website_settings
            SET settings = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (json.dumps(settings), existing["id"])
        )

    else:

        conn.execute(
            "INSERT INTO website_settings (settings) VALUES (?)",
            (json.dumps(settings),)
        )

    conn.commit()
    conn.close()

    return jsonify({
        "success": True,
        "message": "Website settings saved successfully"
    })


# =====================================
# CREATE CUSTOMER ORDER
# =====================================

@app.route("/api/orders", methods=["POST"])
def create_order():

    data = request.get_json(silent=True) or {}

    name = str(data.get("name", "")).strip()
    email = str(data.get("email", "")).strip()
    package = str(data.get("package", "")).strip()
    message = str(data.get("message", "")).strip()

    if not all([name, email, package, message]):
        return jsonify({
            "success": False,
            "message": "All fields are required"
        }), 400

    if len(name) > 100 or len(email) > 254:
        return jsonify({
            "success": False,
            "message": "Invalid name or email length"
        }), 400

    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        return jsonify({
            "success": False,
            "message": "Invalid email address"
        }), 400

    if len(package) > 150 or len(message) > 5000:
        return jsonify({
            "success": False,
            "message": "Order information is too long"
        }), 400

    conn = get_db()

    cursor = conn.execute(
        """
        INSERT INTO orders (name, email, package, message)
        VALUES (?, ?, ?, ?)
        """,
        (name, email, package, message)
    )

    order_id = cursor.lastrowid

    conn.commit()
    conn.close()

    return jsonify({
        "success": True,
        "message": "Order received successfully",
        "order_id": order_id
    }), 201


# =====================================
# ADMIN ORDER LIST
# =====================================

@app.route("/api/admin/orders", methods=["GET"])
@admin_required
def get_orders():

    conn = get_db()

    orders = conn.execute(
        "SELECT * FROM orders ORDER BY id DESC"
    ).fetchall()

    conn.close()

    return jsonify([dict(order) for order in orders])


# =====================================
# ADMIN DASHBOARD STATISTICS
# =====================================

@app.route("/api/admin/stats", methods=["GET"])
@admin_required
def get_stats():

    conn = get_db()

    total = conn.execute(
        "SELECT COUNT(*) FROM orders"
    ).fetchone()[0]

    pending = conn.execute(
        "SELECT COUNT(*) FROM orders WHERE status = 'Pending'"
    ).fetchone()[0]

    progress = conn.execute(
        "SELECT COUNT(*) FROM orders WHERE status = 'In Progress'"
    ).fetchone()[0]

    completed = conn.execute(
        "SELECT COUNT(*) FROM orders WHERE status = 'Completed'"
    ).fetchone()[0]

    conn.close()

    return jsonify({
        "total": total,
        "pending": pending,
        "progress": progress,
        "completed": completed
    })


# =====================================
# UPDATE ORDER STATUS
# =====================================

@app.route("/api/admin/orders/<int:order_id>", methods=["PATCH"])
@admin_required
def update_order(order_id):

    data = request.get_json(silent=True) or {}

    status = data.get("status")

    allowed_statuses = [
        "Pending",
        "In Progress",
        "Completed"
    ]

    if status not in allowed_statuses:
        return jsonify({
            "success": False,
            "message": "Invalid order status"
        }), 400

    conn = get_db()

    cursor = conn.execute(
        "UPDATE orders SET status = ? WHERE id = ?",
        (status, order_id)
    )

    conn.commit()
    conn.close()

    if cursor.rowcount == 0:
        return jsonify({
            "success": False,
            "message": "Order not found"
        }), 404

    return jsonify({
        "success": True,
        "message": "Order updated"
    })


# =====================================
# DELETE ORDER
# =====================================

@app.route("/api/admin/orders/<int:order_id>", methods=["DELETE"])
@admin_required
def delete_order(order_id):

    conn = get_db()

    cursor = conn.execute(
        "DELETE FROM orders WHERE id = ?",
        (order_id,)
    )

    conn.commit()
    conn.close()

    if cursor.rowcount == 0:
        return jsonify({
            "success": False,
            "message": "Order not found"
        }), 404

    return jsonify({
        "success": True,
        "message": "Order deleted successfully"
    })


# =====================================
# RUN NEXORA
# =====================================

if __name__ == "__main__":

    init_db()

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=False
    )
if __name__ == "__main__":

    init_db()

    app.run(

        host="127.0.0.1",

        port=5000,

        debug=False

    )
