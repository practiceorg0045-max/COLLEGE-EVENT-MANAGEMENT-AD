
from flask import (
    Flask, render_template, request, redirect,
    url_for, session, flash, send_from_directory, abort
)
import sqlite3
import os
from datetime import date
from functools import wraps
from werkzeug.security import generate_password_hash, check_password_hash

# PROJECT CONFIGURATION
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE = os.path.join(BASE_DIR, "college_events.db")

app = Flask(
    __name__,
    template_folder=BASE_DIR,
    static_folder=None
)

app.secret_key = os.environ.get("SECRET_KEY", "change-this-secret-key")
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax"
)


# SERVE CSS AND JAVASCRIPT FROM MAIN FOLDER
@app.route("/assets/<path:filename>")
def assets(filename):
    if filename not in ("style.css", "script.js"):
        abort(404)

    return send_from_directory(BASE_DIR, filename)


# DATABASE CONNECTION
def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


# INITIALIZE DATABASE
def init_db():
    conn = get_db()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'student'
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            description TEXT,
            date TEXT NOT NULL,
            venue TEXT NOT NULL,
            category TEXT NOT NULL
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS registrations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            event_id INTEGER NOT NULL,
            UNIQUE(user_id, event_id),
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY(event_id) REFERENCES events(id) ON DELETE CASCADE
        )
    """)

    # CREATE DEFAULT ADMIN
    admin = conn.execute(
        "SELECT id FROM users WHERE email = ?",
        ("admin@college.com",)
    ).fetchone()

    if not admin:
        # Create the default admin account if it does not exist.
        conn.execute("""
            INSERT INTO users (name, email, password, role)
            VALUES (?, ?, ?, ?)
        """, (
            "Administrator",
            "admin@college.com",
            generate_password_hash("Admin@123"),
            "admin"
        ))
    else:
        # If this email was previously registered as a student,
        # promote that existing account to admin and set the demo password.
        conn.execute("""
            UPDATE users
            SET role = 'admin',
                password = ?
            WHERE email = ? AND role != 'admin'
        """, (
            generate_password_hash("Admin@123"),
            "admin@college.com"
        ))

    conn.commit()
    conn.close()


# LOGIN REQUIRED
def login_required(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            flash("Please login first.", "error")
            return redirect(url_for("login"))

        return func(*args, **kwargs)

    return wrapper


# ADMIN REQUIRED
def admin_required(func):
    @wraps(func)
    @login_required
    def wrapper(*args, **kwargs):
        if session.get("role") != "admin":
            flash("Admin access required.", "error")
            return redirect(url_for("dashboard"))

        return func(*args, **kwargs)

    return wrapper


# HOME PAGE
@app.route("/")
def home():
    conn = get_db()

    events = conn.execute("""
        SELECT * FROM events
        WHERE date >= ?
        ORDER BY date
    """, (date.today().isoformat(),)).fetchall()

    conn.close()

    return render_template(
        "index.html",
        page="home",
        events=events
    )


# STUDENT REGISTRATION
@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not name or len(name) > 100 or not email or len(email) > 150:
            flash("Please enter valid details.", "error")
            return redirect(url_for("register"))

        if len(password) < 8:
            flash("Password must contain at least 8 characters.", "error")
            return redirect(url_for("register"))

        conn = get_db()

        try:
            conn.execute("""
                INSERT INTO users (name, email, password, role)
                VALUES (?, ?, ?, 'student')
            """, (
                name,
                email,
                generate_password_hash(password)
            ))

            conn.commit()

            flash("Account created successfully! Please login.", "success")
            return redirect(url_for("login"))

        except sqlite3.IntegrityError:
            flash("This email is already registered.", "error")

        finally:
            conn.close()

    return render_template("index.html", page="register")


# LOGIN
@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        conn = get_db()

        user = conn.execute("""
            SELECT * FROM users WHERE email = ?
        """, (email,)).fetchone()

        conn.close()

        if user and check_password_hash(user["password"], password):

            session.clear()
            session["user_id"] = user["id"]
            session["name"] = user["name"]
            session["role"] = user["role"]

            flash("Login successful!", "success")
            return redirect(url_for("dashboard"))

        flash("Invalid email or password.", "error")

    return render_template("index.html", page="login")


# DASHBOARD
@app.route("/dashboard")
@login_required
def dashboard():

    conn = get_db()

    if session.get("role") == "admin":

        events = conn.execute("""
            SELECT e.*,
            (SELECT COUNT(*) FROM registrations r
             WHERE r.event_id = e.id) AS participants
            FROM events e
            ORDER BY e.date
        """).fetchall()

        total_users = conn.execute("""
            SELECT COUNT(*) FROM users WHERE role = 'student'
        """).fetchone()[0]

        total_events = conn.execute("""
            SELECT COUNT(*) FROM events
        """).fetchone()[0]

        total_registrations = conn.execute("""
            SELECT COUNT(*) FROM registrations
        """).fetchone()[0]

        conn.close()

        return render_template(
            "index.html",
            page="dashboard",
            events=events,
            total_users=total_users,
            total_events=total_events,
            total_registrations=total_registrations,
            today=date.today().isoformat()
        )

    events = conn.execute("""
        SELECT e.*,
        EXISTS(
            SELECT 1 FROM registrations r
            WHERE r.event_id = e.id
            AND r.user_id = ?
        ) AS registered
        FROM events e
        WHERE e.date >= ?
        ORDER BY e.date
    """, (
        session["user_id"],
        date.today().isoformat()
    )).fetchall()

    registrations = conn.execute("""
        SELECT e.*
        FROM events e
        JOIN registrations r ON e.id = r.event_id
        WHERE r.user_id = ?
        ORDER BY e.date
    """, (session["user_id"],)).fetchall()

    conn.close()

    return render_template(
        "index.html",
        page="dashboard",
        events=events,
        registrations=registrations,
        today=date.today().isoformat()
    )


# ADMIN: ADD EVENT
@app.route("/add_event", methods=["POST"])
@admin_required
def add_event():

    title = request.form.get("title", "").strip()
    description = request.form.get("description", "").strip()
    event_date = request.form.get("date", "")
    venue = request.form.get("venue", "").strip()
    category = request.form.get("category", "").strip()

    allowed_categories = [
        "Technical", "Cultural", "Sports",
        "Workshop", "Academic"
    ]

    try:
        parsed_date = date.fromisoformat(event_date)
    except ValueError:
        flash("Please select a valid event date.", "error")
        return redirect(url_for("dashboard"))

    if (
        not title or len(title) > 150
        or not description or len(description) > 1000
        or not venue or len(venue) > 150
        or category not in allowed_categories
        or parsed_date < date.today()
    ):
        flash("Please enter valid event information.", "error")
        return redirect(url_for("dashboard"))

    conn = get_db()

    conn.execute("""
        INSERT INTO events (title, description, date, venue, category)
        VALUES (?, ?, ?, ?, ?)
    """, (title, description, event_date, venue, category))

    conn.commit()
    conn.close()

    flash("New event created successfully!", "success")
    return redirect(url_for("dashboard"))


# ADMIN: DELETE EVENT
@app.route("/delete_event/<int:event_id>", methods=["POST"])
@admin_required
def delete_event(event_id):

    conn = get_db()

    conn.execute("""
        DELETE FROM events WHERE id = ?
    """, (event_id,))

    conn.commit()
    conn.close()

    flash("Event deleted successfully.", "success")
    return redirect(url_for("dashboard"))


# STUDENT: REGISTER FOR EVENT
@app.route("/register_event/<int:event_id>", methods=["POST"])
@login_required
def register_event(event_id):

    if session.get("role") != "student":
        flash("Only students can register for events.", "error")
        return redirect(url_for("dashboard"))

    conn = get_db()

    event = conn.execute("""
        SELECT id FROM events
        WHERE id = ? AND date >= ?
    """, (
        event_id,
        date.today().isoformat()
    )).fetchone()

    if not event:
        conn.close()
        flash("Event not found or registration is closed.", "error")
        return redirect(url_for("dashboard"))

    try:
        conn.execute("""
            INSERT INTO registrations (user_id, event_id)
            VALUES (?, ?)
        """, (session["user_id"], event_id))

        conn.commit()
        flash("Successfully registered for the event!", "success")

    except sqlite3.IntegrityError:
        flash("You have already registered for this event.", "error")

    finally:
        conn.close()

    return redirect(url_for("dashboard"))


# STUDENT: CANCEL REGISTRATION
@app.route("/cancel_registration/<int:event_id>", methods=["POST"])
@login_required
def cancel_registration(event_id):

    if session.get("role") != "student":
        flash("Only students can cancel registrations.", "error")
        return redirect(url_for("dashboard"))

    conn = get_db()

    conn.execute("""
        DELETE FROM registrations
        WHERE user_id = ? AND event_id = ?
    """, (session["user_id"], event_id))

    conn.commit()
    conn.close()

    flash("Event registration cancelled.", "success")
    return redirect(url_for("dashboard"))


# LOGOUT
@app.route("/logout")
def logout():

    session.clear()
    flash("You have been logged out.", "success")

    return redirect(url_for("home"))


# START APPLICATION
if __name__ == "__main__":
    init_db()
    app.run(debug=True)
