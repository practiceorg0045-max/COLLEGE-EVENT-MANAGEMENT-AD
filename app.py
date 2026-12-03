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
