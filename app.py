import os
import sqlite3
from datetime import datetime
from functools import wraps
from flask import Flask, request, jsonify, session, send_file, send_from_directory
from flask_socketio import SocketIO, emit
from werkzeug.security import generate_password_hash, check_password_hash
from flask_cors import CORS
from io import BytesIO
import csv

APP_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("DB_PATH", "/var/data/syncschedule.db")
os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
SECRET_KEY = os.environ.get("SECRET_KEY", "change-this-secret-for-production")

app = Flask(__name__)
app.config.update(SECRET_KEY=SECRET_KEY, SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax")
CORS(app, supports_credentials=True, origins=["http://localhost:5173", "http://127.0.0.1:5173"])
socketio = SocketIO(app, cors_allowed_origins=["http://localhost:5173", "http://127.0.0.1:5173"], async_mode="threading")

def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with db() as con:
        con.execute("""CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('employee','manager')))""")
        con.execute("""CREATE TABLE IF NOT EXISTS schedules (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
            title TEXT NOT NULL, description TEXT DEFAULT '', event_date TEXT NOT NULL,
            start_time TEXT NOT NULL, end_time TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Busy', notes TEXT DEFAULT '',
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id))""")
        count = con.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        if count == 0:
            con.execute("INSERT INTO users(name,email,password_hash,role) VALUES(?,?,?,?)",
                        ("Hemalatha","employee@syncschedule.demo",generate_password_hash("Employee@123"),"employee"))
            con.execute("INSERT INTO users(name,email,password_hash,role) VALUES(?,?,?,?)",
                        ("Jordan Manager","manager@syncschedule.demo",generate_password_hash("Manager@123"),"manager"))
            ids = {r["role"]: r["id"] for r in con.execute("SELECT id,role FROM users")}
            now = datetime.now().isoformat(timespec="seconds")
            samples = [
                (ids["employee"],"Daily stand-up","Project team sync","2026-12-14","09:30","10:00","Meeting","Discuss sprint progress",now,now),
                (ids["employee"],"Focused development","Feature implementation","2026-12-14","10:00","12:00","Busy","Working on assigned tasks",now,now),
                (ids["manager"],"Planning review","Sprint planning with leads","2026-12-14","11:00","12:00","Meeting","Review priorities",now,now),
                (ids["manager"],"Open office hours","Available for questions","2026-12-14","14:00","15:00","Available","Drop in for a discussion",now,now),
            ]
            con.executemany("""INSERT INTO schedules(user_id,title,description,event_date,start_time,end_time,status,notes,created_at,updated_at)
                               VALUES(?,?,?,?,?,?,?,?,?,?)""", samples)
        con.commit()

def current_user():
    uid = session.get("user_id")
    if not uid: return None
    with db() as con:
        row = con.execute("SELECT id,name,email,role FROM users WHERE id=?", (uid,)).fetchone()
        return dict(row) if row else None

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = current_user()
        if not user: return jsonify({"error":"Please log in."}), 401
        return fn(user, *args, **kwargs)
    return wrapper

def get_pair():
    with db() as con:
        rows = con.execute("SELECT id,name,email,role FROM users ORDER BY id").fetchall()
        return [dict(r) for r in rows]

@app.get("/api/health")
def health():
    return jsonify({"status":"ok","app":"SyncSchedule API"})

@app.post("/api/login")
def login():
    data = request.get_json(silent=True) or {}
    email, password = data.get("email","").strip().lower(), data.get("password","")
    with db() as con:
        row = con.execute("SELECT * FROM users WHERE lower(email)=?", (email,)).fetchone()
    if not row or not check_password_hash(row["password_hash"], password):
        return jsonify({"error":"Invalid email or password."}), 401
    session.clear()
    session["user_id"] = row["id"]
    return jsonify({"user":{"id":row["id"],"name":row["name"],"email":row["email"],"role":row["role"]}})

@app.post("/api/logout")
def logout():
    session.clear()
    return jsonify({"ok":True})

@app.get("/api/me")
@login_required
def me(user):
    return jsonify({"user":user})

@app.get("/api/people")
@login_required
def people(user):
    return jsonify({"people":get_pair()})

@app.get("/api/schedules")
@login_required
def schedules(user):
    owner = request.args.get("owner", "me")
    if owner == "me":
        owner_id = user["id"]
    elif owner == "other":
        with db() as con:
            row = con.execute("SELECT id FROM users WHERE role != ?", (user["role"],)).fetchone()
        if not row: return jsonify({"error":"Other user not found."}), 404
        owner_id = row["id"]
    else:
        return jsonify({"error":"Invalid schedule owner."}), 400
    with db() as con:
        rows = con.execute("""SELECT s.*, u.name AS owner_name, u.role AS owner_role
                              FROM schedules s JOIN users u ON u.id=s.user_id
                              WHERE s.user_id=? ORDER BY s.event_date,s.start_time""", (owner_id,)).fetchall()
    return jsonify({"schedules":[dict(r) for r in rows], "owner":owner})

def validate_event(data):
    required = ["title","event_date","start_time","end_time"]
    if any(not str(data.get(k,"")).strip() for k in required):
        return "Title, date, start time and end time are required."
    try:
        start = datetime.strptime(data["start_time"], "%H:%M")
        end = datetime.strptime(data["end_time"], "%H:%M")
        datetime.strptime(data["event_date"], "%Y-%m-%d")
    except ValueError:
        return "Use a valid date and 24-hour time."
    if end <= start: return "End time must be later than start time."
    if data.get("status","Busy") not in ["Available","Busy","Meeting"]: return "Invalid status."
    return None

def conflict(user_id, data, exclude_id=None):
    sql = """SELECT title FROM schedules WHERE user_id=? AND event_date=?
             AND start_time < ? AND end_time > ?"""
    params = [user_id,data["event_date"],data["end_time"],data["start_time"]]
    if exclude_id:
        sql += " AND id != ?"; params.append(exclude_id)
    with db() as con:
        row = con.execute(sql,params).fetchone()
    return row["title"] if row else None

@app.post("/api/schedules")
@login_required
def create_schedule(user):
    data = request.get_json(silent=True) or {}
    error = validate_event(data)
    if error: return jsonify({"error":error}), 400
    overlap = conflict(user["id"],data)
    if overlap: return jsonify({"error":f'This overlaps with "{overlap}".'}), 409
    now = datetime.now().isoformat(timespec="seconds")
    with db() as con:
        cur = con.execute("""INSERT INTO schedules(user_id,title,description,event_date,start_time,end_time,status,notes,created_at,updated_at)
          VALUES(?,?,?,?,?,?,?,?,?,?)""",
          (user["id"],data["title"].strip(),data.get("description",""),data["event_date"],data["start_time"],data["end_time"],data.get("status","Busy"),data.get("notes",""),now,now))
        con.commit()
        event_id = cur.lastrowid
    socketio.emit("schedule_changed", {"owner_id":user["id"],"action":"created","schedule_id":event_id})
    return jsonify({"ok":True,"id":event_id}), 201

@app.put("/api/schedules/<int:event_id>")
@login_required
def update_schedule(user,event_id):
    data = request.get_json(silent=True) or {}
    error = validate_event(data)
    if error: return jsonify({"error":error}), 400
    with db() as con:
        existing = con.execute("SELECT id FROM schedules WHERE id=? AND user_id=?",(event_id,user["id"])).fetchone()
        if not existing: return jsonify({"error":"Schedule not found or you cannot edit it."}), 404
    overlap = conflict(user["id"],data,event_id)
    if overlap: return jsonify({"error":f'This overlaps with "{overlap}".'}), 409
    now = datetime.now().isoformat(timespec="seconds")
    with db() as con:
        con.execute("""UPDATE schedules SET title=?,description=?,event_date=?,start_time=?,end_time=?,status=?,notes=?,updated_at=?
                       WHERE id=? AND user_id=?""",
          (data["title"].strip(),data.get("description",""),data["event_date"],data["start_time"],data["end_time"],data.get("status","Busy"),data.get("notes",""),now,event_id,user["id"]))
        con.commit()
    socketio.emit("schedule_changed", {"owner_id":user["id"],"action":"updated","schedule_id":event_id})
    return jsonify({"ok":True})

@app.delete("/api/schedules/<int:event_id>")
@login_required
def delete_schedule(user,event_id):
    with db() as con:
        cur = con.execute("DELETE FROM schedules WHERE id=? AND user_id=?",(event_id,user["id"]))
        con.commit()
    if not cur.rowcount: return jsonify({"error":"Schedule not found or you cannot delete it."}), 404
    socketio.emit("schedule_changed", {"owner_id":user["id"],"action":"deleted","schedule_id":event_id})
    return jsonify({"ok":True})

@app.get("/api/export.csv")
@login_required
def export_csv(user):
    owner = request.args.get("owner","me")
    if owner == "me": owner_id=user["id"]
    else:
        with db() as con:
            row=con.execute("SELECT id FROM users WHERE role != ?",(user["role"],)).fetchone()
        if not row: return jsonify({"error":"Other user not found"}),404
        owner_id=row["id"]
    with db() as con:
        rows=con.execute("SELECT title,description,event_date,start_time,end_time,status,notes FROM schedules WHERE user_id=? ORDER BY event_date,start_time",(owner_id,)).fetchall()
    output=BytesIO()
    import io
    text_stream=io.StringIO()
    writer=csv.writer(text_stream)
    writer.writerow(["Title","Description","Date","Start","End","Status","Notes"])
    for r in rows: writer.writerow(list(r))
    return app.response_class(text_stream.getvalue(), mimetype="text/csv",
        headers={"Content-Disposition":f"attachment; filename=syncschedule-{owner}.csv"})

@socketio.on("connect")
def socket_connect():
    if not current_user():
        return False
    emit("connected", {"ok":True})

@app.get("/")
def frontend_home():
    dist = os.path.join(APP_DIR, "frontend", "dist")
    return send_from_directory(dist, "index.html")

@app.get("/<path:path>")
def frontend_assets(path):
    # API and Socket.IO routes are handled by their own registered routes.
    dist = os.path.join(APP_DIR, "frontend", "dist")
    candidate = os.path.join(dist, path)
    if os.path.isfile(candidate):
        return send_from_directory(dist, path)
    return send_from_directory(dist, "index.html")

if __name__ == "__main__":
    init_db()
    port = int(os.environ.get("PORT", "5000"))
    print(f"SyncSchedule running on port {port}")
    socketio.run(app, host="0.0.0.0", port=port, debug=False, allow_unsafe_werkzeug=True)
