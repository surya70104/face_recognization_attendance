import os
import cv2
import base64
import sqlite3
import numpy as np
import face_recognition
from datetime import date
from flask import Flask, render_template, request, redirect, session, jsonify

app = Flask(__name__)
app.secret_key = "secret123"

DB = "database.db"
DATASET = "dataset"
os.makedirs(DATASET, exist_ok=True)

# ---------------- DATABASE ----------------
def db():
    return sqlite3.connect(DB)

def init_db():
    con = db()
    cur = con.cursor()

    cur.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE,
        password TEXT
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS attendance (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        roll TEXT,
        date TEXT
    )
    """)

    con.commit()
    con.close()

init_db()

# ---------------- AUTH ----------------
@app.route("/", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        u = request.form["username"]
        p = request.form["password"]

        con = db()
        cur = con.cursor()
        cur.execute(
            "SELECT * FROM users WHERE username=? AND password=?",
            (u, p)
        )
        user = cur.fetchone()
        con.close()

        if user:
            session["user"] = u
            return redirect("/dashboard")

    return render_template("login.html")

@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        con = db()
        cur = con.cursor()
        cur.execute(
            "INSERT INTO users (username,password) VALUES (?,?)",
            (request.form["username"], request.form["password"])
        )
        con.commit()
        con.close()
        return redirect("/")
    return render_template("signup.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")

# ---------------- DASHBOARD ----------------
@app.route("/dashboard")
def dashboard():
    # Total students
    total_students = len([
        f for f in os.listdir(DATASET) if f.endswith(".jpg")
    ])

    # Attendance today
    today = date.today().isoformat()
    con = db()
    cur = con.cursor()
    cur.execute(
        "SELECT COUNT(DISTINCT roll) FROM attendance WHERE date=?",
        (today,)
    )
    today_count = cur.fetchone()[0]
    con.close()

    return render_template(
        "dashboard.html",
        total_students=total_students,
        today_count=today_count,
        today=today
    )

# ---------------- ATTENDANCE ----------------
@app.route("/attendance")
def attendance():
    return render_template("attendance.html")

@app.route("/verify_face", methods=["POST"])
def verify_face():
    data = request.json["image"].split(",")[1]
    frame_bytes = base64.b64decode(data)

    np_img = np.frombuffer(frame_bytes, np.uint8)
    frame = cv2.imdecode(np_img, cv2.IMREAD_COLOR)
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

    live_encodings = face_recognition.face_encodings(rgb)
    if not live_encodings:
        return jsonify({"status": "no_face"})

    live_enc = live_encodings[0]
    today = date.today().isoformat()

    for file in os.listdir(DATASET):
        if not file.endswith(".jpg"):
            continue

        known_img = face_recognition.load_image_file(
            os.path.join(DATASET, file)
        )
        known_encs = face_recognition.face_encodings(known_img)

        for known_enc in known_encs:
            match = face_recognition.compare_faces(
                [known_enc],
                live_enc,
                tolerance=0.6
            )

            if match[0]:
                name, roll = file.replace(".jpg", "").split("_")

                con = db()
                cur = con.cursor()
                cur.execute("""
                    SELECT 1 FROM attendance
                    WHERE name=? AND roll=? AND date=?
                """, (name, roll, today))

                already = cur.fetchone()

                if not already:
                    cur.execute("""
                        INSERT INTO attendance (name, roll, date)
                        VALUES (?, ?, ?)
                    """, (name, roll, today))
                    con.commit()
                    status = "marked"
                else:
                    status = "already"

                con.close()

                return jsonify({
                    "status": status,
                    "name": name,
                    "roll": roll
                })

    return jsonify({"status": "unknown"})

# ---------------- STORAGE ----------------
@app.route("/storage")
def storage():
    return render_template("storage.html")

@app.route("/create_id")
def create_id():
    return render_template("create_id.html")

@app.route("/save_face", methods=["POST"])
def save_face():
    name = request.form["name"]
    roll = request.form["roll"]
    img_data = request.form["image"].split(",")[1]

    with open(f"{DATASET}/{name}_{roll}.jpg", "wb") as f:
        f.write(base64.b64decode(img_data))

    return "saved"

@app.route("/students")
def students():
    return render_template(
        "students.html",
        files=os.listdir(DATASET)
    )

@app.route("/delete/<filename>")
def delete(filename):
    file_path = os.path.join(DATASET, filename)
    if os.path.exists(file_path):
        os.remove(file_path)

    name, roll = filename.replace(".jpg", "").split("_")

    con = db()
    cur = con.cursor()
    cur.execute("""
        DELETE FROM attendance
        WHERE name=? AND roll=?
    """, (name, roll))
    con.commit()
    con.close()

    return redirect("/students")

# ---------------- REPORT ----------------
@app.route("/report")
def report():
    students = []

    for file in os.listdir(DATASET):
        if file.endswith(".jpg"):
            name, roll = file.replace(".jpg", "").split("_")
            students.append((name, roll))

    students.sort(key=lambda x: int(x[1]))
    return render_template("report.html", students=students)

@app.route("/report/<name>/<roll>")
def report_data(name, roll):
    con = db()
    cur = con.cursor()
    cur.execute("""
        SELECT DISTINCT date
        FROM attendance
        WHERE name=? AND roll=?
        ORDER BY date DESC
    """, (name, roll))
    dates = [d[0] for d in cur.fetchall()]
    con.close()
    return jsonify(dates)

# ---------------- RUN ----------------
if __name__ == "__main__":
    app.run(debug=True)
