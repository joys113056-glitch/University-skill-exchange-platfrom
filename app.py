from datetime import datetime
from flask import Flask, render_template, request, redirect, session
from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)

from database.database import (
    create_tables,
    insert_student,
    get_student_by_email,
    login_student,
    add_skill,
    get_student_skills,
    reset_password,
    add_notification,
    get_notifications,
    get_unread_notification_count,
    mark_notification_as_read,
    mark_all_notifications_as_read,
    get_skill,
    get_connection,
    create_session,
    get_received_requests,
    send_message,
    get_messages
)


# ==================================================
# FLASK APP
# ==================================================

app = Flask(__name__)

app.secret_key = "usep_secret_key_2026"

create_tables()


# ==================================================
# NOTIFICATION COUNT
# ==================================================

@app.context_processor
def inject_notification_count():

    count = 0

    if "student_id" in session:
        count = get_unread_notification_count(
            session["student_id"]
        )

    return {
        "notification_count": count
    }


# ==================================================
# HOME PAGE
# ==================================================

@app.route("/")
def home():

    return render_template("index.html")


# ==================================================
# LOGIN
# ==================================================

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form["email"]
        password = request.form["password"]

        student = login_student(email)

        if student and check_password_hash(
            student["password"],
            password
        ):

            session["student_id"] = student["id"]
            session["student_name"] = student["full_name"]

            return redirect("/dashboard")

        return "Invalid Email or Password!"

    return render_template("login.html")


# ==================================================
# REGISTER
# ==================================================

@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        full_name = request.form["full_name"]
        email = request.form["email"]
        password = request.form["password"]
        department = request.form["department"]
        semester = request.form["semester"]

        # Check existing email

        student = get_student_by_email(email)

        if student:
            return "Email already exists!"

        # Hash password

        password = generate_password_hash(password)

        # Save student

        insert_student(
            full_name,
            email,
            password,
            department,
            semester
        )

        return redirect("/login")

    return render_template("register.html")


# ==================================================
# DASHBOARD
# ==================================================

@app.route("/dashboard")
def dashboard():

    if "student_id" not in session:
        return redirect("/login")

    return render_template(
        "dashboard.html",
        student_name=session["student_name"]
    )


# ==================================================
# ADD SKILL
# ==================================================

@app.route("/add_skill", methods=["GET", "POST"])
def add_skill_page():

    if "student_id" not in session:
        return redirect("/login")

    if request.method == "POST":

        skill_name = request.form["skill_name"]
        skill_level = request.form["skill_level"]
        description = request.form.get(
            "description",
            ""
        ).strip()

        add_skill(
            session["student_id"],
            skill_name,
            skill_level,
            description
        )

        return redirect("/my_skills")

    return render_template("add_skill.html")


# ==================================================
# MY SKILLS
# ==================================================

@app.route("/my_skills")
def my_skills():

    if "student_id" not in session:
        return redirect("/login")

    skills = get_student_skills(
        session["student_id"]
    )

    return render_template(
        "my_skills.html",
        skills=skills
    )


# ==================================================
# EDIT SKILL
# ==================================================

@app.route("/edit_skill/<int:skill_id>", methods=["GET", "POST"])
def edit_skill(skill_id):

    if "student_id" not in session:
        return redirect("/login")

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT *
        FROM skills
        WHERE id = ?
          AND student_id = ?
    """, (skill_id, session["student_id"]))

    skill = cursor.fetchone()

    if not skill:
        conn.close()
        return "Skill not found or you are not allowed to edit it.", 404

    if request.method == "POST":
        skill_name = request.form.get("skill_name", "").strip()
        skill_level = request.form.get("skill_level", "").strip()
        description = request.form.get("description", "").strip()

        if not skill_name or not skill_level:
            conn.close()
            return "Skill name and skill level are required."

        cursor.execute("""
            UPDATE skills
            SET skill_name = ?,
                skill_level = ?,
                description = ?
            WHERE id = ?
              AND student_id = ?
        """, (skill_name, skill_level, description, skill_id, session["student_id"]))

        conn.commit()
        conn.close()
        return redirect("/my_skills")

    conn.close()
    return render_template("edit_skill.html", skill=skill)


# ==================================================
# DELETE SKILL
# ==================================================

@app.route("/delete_skill/<int:skill_id>", methods=["GET", "POST"])
def delete_skill(skill_id):

    if "student_id" not in session:
        return redirect("/login")

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT id
        FROM skills
        WHERE id = ?
          AND student_id = ?
    """, (skill_id, session["student_id"]))

    skill = cursor.fetchone()

    if not skill:
        conn.close()
        return "Skill not found or you are not allowed to delete it.", 404

    cursor.execute("""
        DELETE FROM skills
        WHERE id = ?
          AND student_id = ?
    """, (skill_id, session["student_id"]))

    conn.commit()
    conn.close()
    return redirect("/my_skills")


# ==================================================
# AVAILABLE SKILLS
# ==================================================

@app.route("/available_skills")
def available_skills():

    if "student_id" not in session:
        return redirect("/login")

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            skills.id,
            skills.skill_name,
            skills.skill_level,
            skills.description,
            students.full_name,
            students.department
        FROM skills
        JOIN students
        ON skills.student_id = students.id
        WHERE skills.student_id != ?
        ORDER BY skills.id DESC
    """, (
        session["student_id"],
    ))

    skills = cursor.fetchall()

    conn.close()

    return render_template(
        "available_skills.html",
        skills=skills
    )


# ==================================================
# OLD REQUEST URL
# ==================================================

@app.route("/add_request")
def add_request():

    if "student_id" not in session:
        return redirect("/login")

    return redirect("/available_skills")


# ==================================================
# REQUEST A SKILL
# ==================================================

@app.route(
    "/request_skill/<int:skill_id>",
    methods=["GET", "POST"]
)
def request_skill(skill_id):

    if "student_id" not in session:
        return redirect("/login")

    skill = get_skill(skill_id)

    if not skill:
        return "Skill not found!", 404

    if skill["student_id"] == session["student_id"]:
        return "You cannot request your own skill."

    if request.method == "POST":

        description = request.form.get("description") or request.form.get("message") or ""
        description = description.strip()

        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT id
            FROM requests
            WHERE student_id = ?
              AND skill_id = ?
              AND status = 'Pending'
        """, (
            session["student_id"],
            skill_id
        ))

        existing = cursor.fetchone()

        if existing:
            conn.close()
            return redirect("/my_requests")

        cursor.execute("""
            INSERT INTO requests
            (
                student_id,
                skill_id,
                teacher_id,
                skill_name,
                description,
                status
            )
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            session["student_id"],
            skill_id,
            skill["student_id"],
            skill["skill_name"],
            description,
            "Pending"
        ))

        conn.commit()
        conn.close()

        add_notification(
            skill["student_id"],
            f"{session['student_name']} requested to learn {skill['skill_name']}."
        )

        return redirect("/my_requests")

    return render_template(
        "request_skill.html",
        skill=skill
    )


# ==================================================
# MY REQUESTS
# ==================================================

@app.route("/my_requests")
def my_requests():

    if "student_id" not in session:
        return redirect("/login")

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT *
        FROM requests
        WHERE student_id = ?
        ORDER BY id DESC
    """, (
        session["student_id"],
    ))

    requests_data = cursor.fetchall()

    conn.close()

    return render_template(
        "my_requests.html",
        requests=requests_data
    )


# =========================================================
# RECEIVED REQUESTS PAGE
# =========================================================

@app.route("/received_requests")
def received_requests():

    if "student_id" not in session:
        return redirect("/login")

    requests_data = get_received_requests(session["student_id"])

    return render_template(
        "received_requests.html",
        requests=requests_data
    )


# =========================================================
# ACCEPT REQUEST
# =========================================================

@app.route("/accept_request/<int:request_id>")
def accept_request(request_id):

    if "student_id" not in session:
        return redirect("/login")

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT student_id, skill_name
        FROM requests
        WHERE id = ? AND teacher_id = ?
    """, (request_id, session["student_id"]))

    req = cursor.fetchone()

    if not req:
        conn.close()
        return "Request Not Found or Unauthorized Access", 404

    cursor.execute("""
        UPDATE requests
        SET status = 'Accepted'
        WHERE id = ?
    """, (request_id,))

    conn.commit()
    conn.close()

    add_notification(
        req["student_id"],
        f"Your request for {req['skill_name']} has been accepted."
    )

    return redirect("/received_requests")


# =========================================================
# REJECT REQUEST
# =========================================================

@app.route("/reject_request/<int:request_id>")
def reject_request(request_id):

    if "student_id" not in session:
        return redirect("/login")

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT student_id, skill_name
        FROM requests
        WHERE id = ? AND teacher_id = ?
    """, (request_id, session["student_id"]))

    req = cursor.fetchone()

    if not req:
        conn.close()
        return "Request Not Found or Unauthorized Access", 404

    cursor.execute("""
        UPDATE requests
        SET status = 'Rejected'
        WHERE id = ?
    """, (request_id,))

    conn.commit()
    conn.close()

    add_notification(
        req["student_id"],
        f"Your request for {req['skill_name']} has been rejected."
    )

    return redirect("/received_requests")


# =========================================================
# CHAT ROUTE (FIXED SECURE ACCESS & PRIORITY ORDER)
# =========================================================

@app.route("/chat/<int:item_id>", methods=["GET", "POST"])
def chat(item_id):

    if "student_id" not in session:
        return redirect("/login")

    current_user = session["student_id"]
    conn = get_connection()
    cursor = conn.cursor()

    chat_target_id = item_id
    learner_id = None
    teacher_id = None
    skill_name = "Learning Session"

    # ১. প্রথমে সরাসরি sessions টেবিল থেকে চেক করি (যেহেতু চ্যাটগুলো সাধারণত সেশন পেজ থেকে ওপেন হয়)
    cursor.execute("""
        SELECT *
        FROM sessions
        WHERE id = ?
    """, (item_id,))
    sess_item = cursor.fetchone()

    if sess_item:
        learner_id = sess_item["learner_id"]
        teacher_id = sess_item["teacher_id"]
        skill_name = sess_item["skill_name"]
        chat_target_id = sess_item["id"]
    else:
        # ২. sessions টেবিলে না পেলে, requests টেবিল থেকে খুঁজি
        cursor.execute("""
            SELECT *
            FROM requests
            WHERE id = ?
        """, (item_id,))
        req_item = cursor.fetchone()

        if req_item:
            learner_id = req_item["student_id"]
            teacher_id = req_item["teacher_id"]
            skill_name = req_item["skill_name"]
            chat_target_id = req_item["id"]
        else:
            conn.close()
            return "Chat or Session details not found!", 404

    conn.close()

    # ৩. সিকিউরিটি চেক: বর্তমান ইউজার কি লার্নার বা টিচার যেকোনো একজন?
    if current_user != learner_id and current_user != teacher_id:
        return "Unauthorized access!", 403

    receiver_id = teacher_id if current_user == learner_id else learner_id

    # ৪. মেসেজ পাঠানো (POST request) হ্যান্ডেল করা
    if request.method == "POST":
        message = request.form.get("message", "").strip()
        if message:
            send_message(chat_target_id, current_user, receiver_id, message)
            add_notification(
                receiver_id,
                f"New message from {session['student_name']} regarding {skill_name}."
            )
            return redirect(f"/chat/{item_id}")

    # ৫. মেসেজ ফেচ করা
    messages = get_messages(chat_target_id)
    
    req_data = {
        "id": chat_target_id,
        "student_id": learner_id,
        "teacher_id": teacher_id,
        "skill_name": skill_name
    }

    return render_template("chat.html", request_data=req_data, messages=messages)


# ==================================================
# CREATE SESSION (TEACHER SCHEDULING)
# ==================================================

@app.route("/create_session", methods=["GET", "POST"])
def create_session_page():

    if "student_id" not in session:
        return redirect("/login")

    if request.method == "POST":

        learner_id = request.form.get("learner_id", type=int)
        skill_name = request.form.get("skill_name", "").strip()
        session_date = request.form.get("session_date", "").strip()
        session_time = request.form.get("session_time", "").strip()

        if not learner_id or not skill_name:
            return "Learner and skill are required."

        if session_date:
            try:
                selected_date = datetime.strptime(session_date, "%Y-%m-%d").date()
                today_date = datetime.now().date()
                if selected_date < today_date:
                    return "You cannot schedule a session for a past date."
            except ValueError:
                return "Invalid date format."

        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT id FROM requests
            WHERE student_id = ? AND teacher_id = ? AND skill_name = ? AND status = 'Accepted'
            ORDER BY id DESC
        """, (learner_id, session["student_id"], skill_name))
        req_match = cursor.fetchone()
        matched_request_id = req_match["id"] if req_match else None

        create_session(
            learner_id,
            session["student_id"],
            skill_name,
            session_date,
            session_time,
            matched_request_id
        )

        if matched_request_id:
            cursor.execute("""
                UPDATE requests
                SET status = 'Scheduled'
                WHERE id = ?
            """, (matched_request_id,))
            conn.commit()

        conn.close()

        add_notification(
            learner_id,
            f"A learning session for {skill_name} has been scheduled."
        )

        return redirect("/my_sessions")

    selected_learner_id = request.args.get("learner_id", type=int)
    selected_skill_name = request.args.get("skill_name", "")

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT id, full_name, department
        FROM students
        WHERE id != ?
        ORDER BY full_name
    """, (session["student_id"],))

    learners = cursor.fetchall()
    conn.close()

    return render_template(
        "create_session.html",
        learners=learners,
        selected_learner_id=selected_learner_id,
        selected_skill_name=selected_skill_name
    )


# ==================================================
# MY SESSIONS
# ==================================================

@app.route("/my_sessions")
def my_sessions():

    if "student_id" not in session:
        return redirect("/login")

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            sessions.*,
            learner.full_name AS learner_name,
            teacher.full_name AS teacher_name

        FROM sessions

        JOIN students AS learner
        ON sessions.learner_id = learner.id

        JOIN students AS teacher
        ON sessions.teacher_id = teacher.id

        WHERE
            sessions.learner_id = ?
            OR sessions.teacher_id = ?

        ORDER BY sessions.id DESC
    """, (
        session["student_id"],
        session["student_id"]
    ))

    sessions_data = cursor.fetchall()

    conn.close()

    return render_template(
        "my_sessions.html",
        sessions=sessions_data
    )


# =========================================================
# VIEW SESSION DETAILS (NEWLY ADDED)
# =========================================================

@app.route("/session/<int:session_id>")
def view_session(session_id):

    if "student_id" not in session:
        return redirect("/login")

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            sessions.*,
            learner.full_name AS learner_name,
            teacher.full_name AS teacher_name
        FROM sessions
        JOIN students AS learner ON sessions.learner_id = learner.id
        JOIN students AS teacher ON sessions.teacher_id = teacher.id
        WHERE sessions.id = ?
    """, (session_id,))

    session_item = cursor.fetchone()
    conn.close()

    if not session_item:
        return "Session not found!", 404

    current_user = session["student_id"]
    if current_user != session_item["learner_id"] and current_user != session_item["teacher_id"]:
        return "Unauthorized access!", 403

    return render_template("view_session.html", session=session_item)


# =========================================================
# UPDATE SESSION STATUS
# =========================================================

@app.route("/update_session/<int:session_id>/<string:status>")
def update_session(session_id, status):

    if "student_id" not in session:
        return redirect("/login")

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT * FROM sessions WHERE id = ?
    """, (session_id,))
    session_item = cursor.fetchone()

    if not session_item:
        conn.close()
        return "Session not found!", 404

    current_user = session["student_id"]
    if current_user != session_item["learner_id"] and current_user != session_item["teacher_id"]:
        conn.close()
        return "Unauthorized action!", 403

    cursor.execute("""
        UPDATE sessions
        SET status = ?
        WHERE id = ?
    """, (status, session_id))

    if session_item["request_id"]:
        cursor.execute("""
            UPDATE requests
            SET status = ?
            WHERE id = ?
        """, (status, session_item["request_id"]))

    conn.commit()
    conn.close()

    other_user_id = session_item["teacher_id"] if current_user == session_item["learner_id"] else session_item["learner_id"]
    add_notification(
        other_user_id,
        f"The session for {session_item['skill_name']} has been marked as {status}."
    )

    return redirect("/my_sessions")


# ==================================================
# PROFILE
# ==================================================

@app.route("/profile")
def profile():

    if "student_id" not in session:
        return redirect("/login")

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            id,
            full_name,
            email,
            department,
            semester
        FROM students
        WHERE id = ?
    """, (
        session["student_id"],
    ))

    student = cursor.fetchone()

    conn.close()

    return render_template(
        "profile.html",
        student=student
    )


# ==================================================
# EDIT PROFILE
# ==================================================

@app.route(
    "/edit_profile",
    methods=["GET", "POST"]
)
def edit_profile():

    if "student_id" not in session:
        return redirect("/login")

    if request.method == "POST":

        full_name = request.form["full_name"]
        department = request.form["department"]
        semester = request.form["semester"]

        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            UPDATE students
            SET
                full_name = ?,
                department = ?,
                semester = ?
            WHERE id = ?
        """, (
            full_name,
            department,
            semester,
            session["student_id"]
        ))

        conn.commit()
        conn.close()

        session["student_name"] = full_name

        return redirect("/profile")

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT *
        FROM students
        WHERE id = ?
    """, (
        session["student_id"],
    ))

    student = cursor.fetchone()

    conn.close()

    return render_template(
        "edit_profile.html",
        student=student
    )


# ==================================================
# NOTIFICATIONS
# ==================================================

@app.route("/notifications")
def notifications():

    if "student_id" not in session:
        return redirect("/login")

    notifications_data = get_notifications(
        session["student_id"]
    )

    return render_template(
        "notifications.html",
        notifications=notifications_data
    )


# ==================================================
# MARK NOTIFICATION AS READ
# ==================================================

@app.route("/notification/read/<int:notification_id>")
def notification_read(notification_id):

    if "student_id" not in session:
        return redirect("/login")

    mark_notification_as_read(
        notification_id,
        session["student_id"]
    )

    return redirect("/notifications")


# ==================================================
# MARK ALL NOTIFICATIONS AS READ
# ==================================================

@app.route("/notifications/read_all")
def notifications_read_all():

    if "student_id" not in session:
        return redirect("/login")

    mark_all_notifications_as_read(
        session["student_id"]
    )

    return redirect("/notifications")


# ==================================================
# RESET PASSWORD
# ==================================================

@app.route(
    "/reset_password",
    methods=["GET", "POST"]
)
def reset_password_page():

    if request.method == "POST":

        email = request.form["email"]
        new_password = request.form["new_password"]

        student = get_student_by_email(email)

        if not student:
            return "Email not found!"

        hashed_password = generate_password_hash(
            new_password
        )

        reset_password(
            email,
            hashed_password
        )

        return redirect("/login")

    return render_template(
        "reset_password.html"
    )


# ==================================================
# LOGOUT
# ==================================================

@app.route("/logout")
def logout():

    session.clear()

    return redirect("/login")


# ==================================================
# ADMIN PANEL
# ==================================================

@app.route("/admin")
def admin():

    if "student_id" not in session:
        return redirect("/login")

    return render_template(
        "admin.html"
    )


# ==================================================
# OLD / GENERAL ROUTES
# ==================================================

@app.route("/skills")
def skills():

    return redirect("/available_skills")


@app.route("/requests")
def requests():

    if "student_id" not in session:
        return redirect("/login")

    return redirect("/my_requests")


# ==================================================
# RUN APPLICATION
# ==================================================

if __name__ == "__main__":
    app.run(
        debug=True
    )