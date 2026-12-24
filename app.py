
from flask import Flask, request, redirect, session, render_template_string
import sqlite3
import os
import random
import hmac
import json
import html
import time
import urllib.request
import urllib.error

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "local-secret-key-change-before-publishing")
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = os.environ.get("RENDER") is not None

DB_NAME = "database.db"
ADMIN_CODE = os.environ.get("ADMIN_CODE", "12345")
TEST_AMOUNT = 30

TOPICS = [
    "Matematika", "Natural sonlar", "Sonlarni taqqoslash",
    "Qo‘shish va ayirish", "Ko‘paytirish va bo‘lish",
    "Qoldiqli bo‘lish", "Bo‘linish belgilari",
    "Tub va murakkab sonlar", "EKUB", "EKUK",
    "Oddiy kasrlar", "O‘nli kasrlar", "Foizlar",
    "Nisbat va proporsiya", "Tenglamalar", "Sonli ifodalar",
    "Darajalar", "Kvadrat va kub", "Perimetr va yuza",
    "Geometrik shakllar", "Burchaklar",
    "Uzunlik, massa va vaqt birliklari",
    "Tezlik, vaqt va masofa", "Matnli masalalar",
    "Mantiqiy masalalar", "Sonlar ketma-ketligi",
    "Kombinatorika va ehtimollik", "Informatika",
    "Ingliz tili", "Tabiiy fanlar"
]

LEVELS = ["Oson", "O‘rta", "Qiyin"]


def connect():
    con = sqlite3.connect(DB_NAME)
    con.row_factory = sqlite3.Row
    return con


def ensure_column(con, table, column, definition):
    columns = [
        row["name"]
        for row in con.execute(f"PRAGMA table_info({table})").fetchall()
    ]
    if column not in columns:
        con.execute(
            f"ALTER TABLE {table} ADD COLUMN {column} {definition}"
        )


def init_db():
    con = connect()

    con.execute("""
        CREATE TABLE IF NOT EXISTS questions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            topic TEXT NOT NULL,
            level TEXT NOT NULL,
            question TEXT NOT NULL,
            a TEXT NOT NULL,
            b TEXT NOT NULL,
            c TEXT NOT NULL,
            d TEXT NOT NULL,
            answer TEXT NOT NULL
        )
    """)

    con.execute("""
        CREATE TABLE IF NOT EXISTS results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT,
            topic TEXT,
            score INTEGER,
            total INTEGER,
            created_at TEXT
        )
    """)

    con.execute("""
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT
        )
    """)

    con.execute("""
        CREATE TABLE IF NOT EXISTS tests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT,
            topics TEXT,
            level TEXT,
            amount INTEGER DEFAULT 30,
            duration_minutes INTEGER DEFAULT 30,
            status TEXT DEFAULT 'draft',
            created_at TEXT,
            started_at REAL,
            ends_at REAL
        )
    """)

    con.execute("""
        CREATE TABLE IF NOT EXISTS attempts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            test_id INTEGER,
            username TEXT,
            question_ids TEXT,
            started_at REAL,
            submitted_at REAL,
            score INTEGER,
            status TEXT DEFAULT 'started'
        )
    """)

    con.execute("""
        CREATE TABLE IF NOT EXISTS pending_questions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            topic TEXT,
            level TEXT,
            question TEXT,
            a TEXT,
            b TEXT,
            c TEXT,
            d TEXT,
            answer TEXT,
            explanation TEXT,
            created_at TEXT
        )
    """)

    ensure_column(con, "questions", "explanation", "TEXT DEFAULT ''")
    ensure_column(con, "tests", "started_at", "REAL")
    ensure_column(con, "tests", "ends_at", "REAL")
    ensure_column(con, "attempts", "submitted_at", "REAL")
    ensure_column(con, "attempts", "score", "INTEGER")
    ensure_column(con, "attempts", "status", "TEXT DEFAULT 'started'")

    con.commit()
    con.close()


def esc(value):
    return html.escape(str(value or ""))


def page(title, body):
    return render_template_string("""
    <!doctype html>
    <html lang="uz">
    <head>
      <meta charset="utf-8">
      <meta name="viewport" content="width=device-width, initial-scale=1">
      <title>{{ title }}</title>
      <style>
        * { box-sizing: border-box; }
        body {
          margin: 0;
          padding: 20px;
          background: #101827;
          color: #eef3ff;
          font-family: Arial, sans-serif;
        }
        .container {
          max-width: 950px;
          margin: 20px auto;
          background: #192438;
          padding: 25px;
          border-radius: 16px;
          box-shadow: 0 8px 30px #0005;
        }
        h1, h2, h3 { color: #55d6ff; }
        input, select, textarea {
          width: 100%;
          padding: 12px;
          margin: 7px 0 14px;
          border: 1px solid #34445e;
          border-radius: 8px;
          background: #101827;
          color: white;
        }
        textarea { min-height: 100px; }
        button, .btn {
          display: inline-block;
          border: 0;
          border-radius: 8px;
          padding: 11px 16px;
          margin: 4px;
          background: #08a9d5;
          color: white;
          font-weight: bold;
          cursor: pointer;
          text-decoration: none;
        }
        button:hover, .btn:hover { background: #0785aa; }
        .secondary { background: #40516b; }
        .danger { background: #c43c4b; }
        .success { background: #168b64; }
        .card {
          background: #223149;
          border: 1px solid #34445e;
          border-radius: 12px;
          padding: 16px;
          margin: 12px 0;
        }
        .muted { color: #aab8ce; }
        .topic-grid {
          display: grid;
          grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
          gap: 8px;
        }
        .topic {
          background: #223149;
          padding: 9px;
          border-radius: 8px;
        }
        .topic input { width: auto; margin: 0 7px 0 0; }
        .inline { display: inline-block; }
        .question { margin: 20px 0; }
        label { line-height: 1.7; }
        a { color: #55d6ff; }
        .timer {
          position: sticky;
          top: 8px;
          background: #c43c4b;
          padding: 12px;
          border-radius: 8px;
          text-align: center;
          font-weight: bold;
          z-index: 10;
        }
        @media(max-width:600px) {
          body { padding: 8px; }
          .container { padding: 15px; margin: 5px auto; }
        }
      </style>
    </head>
    <body>
      <div class="container">
        {{ body|safe }}
      </div>
    </body>
    </html>
    """, title=title, body=body)


def admin_required():
    return session.get("admin") is True


def topics_from_json(value):
    try:
        data = json.loads(value or "[]")
        return data if isinstance(data, list) else []
    except Exception:
        return []


def update_expired_tests():
    con = connect()
    now = time.time()

    active = con.execute("""
        SELECT id FROM tests
        WHERE status='active' AND ends_at IS NOT NULL AND ends_at<=?
    """, (now,)).fetchall()

    for test in active:
        con.execute(
            "UPDATE tests SET status='finished' WHERE id=?",
            (test["id"],)
        )
        con.execute("""
            UPDATE attempts
            SET status='expired', submitted_at=?
            WHERE test_id=? AND status='started'
        """, (now, test["id"]))

    con.commit()
    con.close()


def get_active_test():
    update_expired_tests()
    con = connect()
    test = con.execute("""
        SELECT * FROM tests WHERE status='active'
        ORDER BY id DESC LIMIT 1
    """).fetchone()
    con.close()
    return test


def question_count_for(topics, level):
    if not topics:
        return 0

    con = connect()
    placeholders = ",".join("?" for _ in topics)
    count = con.execute(
        f"SELECT COUNT(*) FROM questions WHERE topic IN ({placeholders}) AND level=?",
        (*topics, level)
    ).fetchone()[0]
    con.close()
    return count


def status_label(status):
    return {
        "draft": "Tayyorlanmoqda",
        "active": "Faol",
        "finished": "Yakunlangan"
    }.get(status, status)


@app.route("/robots.txt")
def robots():
    return "User-agent: *\nAllow: /\n"


@app.route("/sitemap.xml")
def sitemap():
    return """<?xml version="1.0" encoding="UTF-8"?>
    <urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
      <url><loc>https://superai-test.onrender.com/</loc></url>
    </urlset>"""


@app.route("/")
def home():
    update_expired_tests()
    body = """
    <h1>🧠 SuperAI TEST</h1>
    <p class="muted">Bilimingizni sinab ko‘ring!</p>
    <form method="POST" action="/start">
      <label>Ismingiz:</label>
      <input name="username" maxlength="40" required placeholder="Ismingizni yozing">
      <button type="submit">Testni boshlash</button>
    </form>
    <hr>
    <a class="btn secondary" href="/admin">🔐 Admin paneliga kirish</a>
    """
    return page("SuperAI TEST", body)


@app.route("/start", methods=["POST"])
def start():
    username = request.form.get("username", "").strip()
    if not username:
        return redirect("/")

    session["username"] = username[:40]
    return redirect("/test")


@app.route("/test")
def test():
    username = session.get("username")
    if not username:
        return redirect("/")

    active = get_active_test()
    if not active:
        return page("Test", "<h2>Hozircha faol test yo‘q.</h2><a href='/'>Bosh sahifa</a>")

    con = connect()
    attempt = con.execute("""
        SELECT * FROM attempts
        WHERE test_id=? AND username=? AND status='started'
        ORDER BY id DESC LIMIT 1
    """, (active["id"], username)).fetchone()

    if not attempt:
        already = con.execute("""
            SELECT id FROM attempts
            WHERE test_id=? AND username=?
        """, (active["id"], username)).fetchone()

        if already:
            con.close()
            return page("Test", "<h2>Siz bu testda qatnashgansiz.</h2><a href='/'>Bosh sahifa</a>")

        topics = topics_from_json(active["topics"])
        if not topics:
            con.close()
            return page("Xatolik", "Test mavzulari topilmadi.")

        placeholders = ",".join("?" for _ in topics)
        questions = con.execute(
            f"""SELECT id FROM questions
                WHERE topic IN ({placeholders}) AND level=?""",
            (*topics, active["level"])
        ).fetchall()

        if len(questions) < active["amount"]:
            con.close()
            return page("Xatolik", "Test uchun savollar yetarli emas.")

        selected = random.sample(questions, active["amount"])
        ids = [q["id"] for q in selected]
        now = time.time()

        con.execute("""
            INSERT INTO attempts
            (test_id, username, question_ids, started_at, status)
            VALUES (?, ?, ?, ?, 'started')
        """, (active["id"], username, json.dumps(ids), now))
        con.commit()

        attempt = con.execute("""
            SELECT * FROM attempts
            WHERE test_id=? AND username=? AND status='started'
            ORDER BY id DESC LIMIT 1
        """, (active["id"], username)).fetchone()

    try:
        ids = json.loads(attempt["question_ids"])
    except Exception:
        ids = []

    if not ids:
        con.close()
        return page("Xatolik", "Savollar ro‘yxati topilmadi.")

    placeholders = ",".join("?" for _ in ids)
    questions = con.execute(
        f"SELECT * FROM questions WHERE id IN ({placeholders})",
        ids
    ).fetchall()
    qmap = {q["id"]: q for q in questions}
    questions = [qmap[i] for i in ids if i in qmap]
    con.close()

    if not questions:
        return page("Xatolik", "Savollar topilmadi.")

    remaining = max(
        0,
        int(active["ends_at"] - time.time())
    ) if active["ends_at"] else active["duration_minutes"] * 60

    body = f"""
    <h1>{esc(active['title'])}</h1>
    <p>O‘quvchi: <b>{esc(username)}</b></p>
    <div class="timer">⏳ Qolgan vaqt: <span id="timer"></span></div>
    <form method="POST" action="/submit" id="testform">
    """

    for index, q in enumerate(questions, 1):
        body += f"""
        <div class="card question">
          <h3>{index}. {esc(q['question'])}</h3>
          <label><input type="radio" name="q{q['id']}" value="A" required> A) {esc(q['a'])}</label><br>
          <label><input type="radio" name="q{q['id']}" value="B"> B) {esc(q['b'])}</label><br>
          <label><input type="radio" name="q{q['id']}" value="C"> C) {esc(q['c'])}</label><br>
          <label><input type="radio" name="q{q['id']}" value="D"> D) {esc(q['d'])}</label>
        </div>
        """

    body += """
      <button type="submit">Testni yakunlash</button>
    </form>
    <script>
      let seconds = """ + str(remaining) + """;
      const timer = document.getElementById("timer");
      const form = document.getElementById("testform");

      function tick() {
        let m = Math.floor(seconds / 60);
        let s = seconds % 60;
        timer.textContent = m + ":" + String(s).padStart(2, "0");
        if (seconds <= 0) {
          form.submit();
          return;
        }
        seconds--;
      }
      tick();
      setInterval(tick, 1000);
    </script>
    """
    return page("Test topshirish", body)


@app.route("/submit", methods=["POST"])
def submit():
    username = session.get("username")
    if not username:
        return redirect("/")

    active = get_active_test()
    if not active:
        return page("Test", "Faol test topilmadi.")

    con = connect()
    attempt = con.execute("""
        SELECT * FROM attempts
        WHERE test_id=? AND username=? AND status='started'
        ORDER BY id DESC LIMIT 1
    """, (active["id"], username)).fetchone()

    if not attempt:
        con.close()
        return page("Test", "Topshirilmagan test topilmadi.")

    try:
        ids = json.loads(attempt["question_ids"])
    except Exception:
        ids = []

    score = 0
    topics = set()

    for qid in ids:
        q = con.execute(
            "SELECT * FROM questions WHERE id=?",
            (qid,)
        ).fetchone()

        if not q:
            continue

        topics.add(q["topic"])
        answer = request.form.get(f"q{qid}", "").upper().strip()

        if answer == str(q["answer"]).upper().strip():
            score += 1

    now = time.time()

    con.execute("""
        UPDATE attempts
        SET status='submitted', submitted_at=?, score=?
        WHERE id=?
    """, (now, score, attempt["id"]))

    con.execute("""
        INSERT INTO results (username, topic, score, total, created_at)
        VALUES (?, ?, ?, ?, datetime('now'))
    """, (
        username,
        ", ".join(sorted(topics)),
        score,
        len(ids)
    ))

    con.commit()
    con.close()

    session.pop("username", None)

    body = f"""
    <h1>🎉 Test yakunlandi!</h1>
    <h2>{esc(username)}</h2>
    <div class="card">
      <h2>Natija: {score} / {len(ids)}</h2>
      <p>To‘g‘ri javoblar: {score}</p>
      <p>Noto‘g‘ri yoki belgilanmagan javoblar: {len(ids)-score}</p>
    </div>
    <a class="btn" href="/">Bosh sahifa</a>
    """
    return page("Natija", body)


@app.route("/admin", methods=["GET", "POST"])
def admin():
    if request.method == "POST":
        code = request.form.get("code", "")
        if hmac.compare_digest(code, ADMIN_CODE):
            session["admin"] = True
            return redirect("/admin/panel")

        return page("Admin", """
        <h2>❌ Kod noto‘g‘ri!</h2>
        <a href="/admin">Qayta urinish</a>
        """)

    if admin_required():
        return redirect("/admin/panel")

    return page("Admin kirish", """
    <h1>🔐 Admin paneli</h1>
    <form method="POST">
      <label>Admin kodi:</label>
      <input type="password" name="code" required>
      <button type="submit">Kirish</button>
    </form>
    <a href="/">Bosh sahifa</a>
    """)


@app.route("/admin/logout")
def admin_logout():
    session.pop("admin", None)
    return redirect("/")


@app.route("/admin/panel")
def admin_panel():
    if not admin_required():
        return redirect("/admin")

    update_expired_tests()
    con = connect()

    question_count = con.execute(
        "SELECT COUNT(*) FROM questions"
    ).fetchone()[0]

    result_count = con.execute(
        "SELECT COUNT(*) FROM results"
    ).fetchone()[0]

    pending_count = con.execute(
        "SELECT COUNT(*) FROM pending_questions"
    ).fetchone()[0]

    tests = con.execute(
        "SELECT * FROM tests ORDER BY id DESC"
    ).fetchall()

    results = con.execute(
        "SELECT * FROM results ORDER BY id DESC LIMIT 50"
    ).fetchall()

    con.close()

    body = f"""
    <h1>🛠️ Admin paneli</h1>
    <div class="card">
      <p>Jami savollar: <b>{question_count}</b></p>
      <p>Jami natijalar: <b>{result_count}</b></p>
      <p>Tekshiriladigan AI savollari: <b>{pending_count}</b></p>
    </div>

    <a class="btn" href="/admin/create-test">+ Test yaratish</a>
    <a class="btn" href="/admin/add-question">Savol qo‘shish</a>
    <a class="btn" href="/admin/import-questions">Savollarni import qilish</a>
    <a class="btn" href="/admin/ai-generate">AI bilan savol yaratish</a>
    <a class="btn" href="/admin/ai-review">AI savollarini tekshirish</a>
    <a class="btn secondary" href="/admin/logout">Chiqish</a>

    <hr>
    <h2>🗑️ Testlarni o‘chirish</h2>
    """

    if not tests:
        body += "<p class='muted'>Hali test yaratilmagan.</p>"

    for t in tests:
        topics = topics_from_json(t["topics"])
        body += f"""
        <div class="card">
          <h3>{esc(t['title'])}</h3>
          <p>Mavzular: {esc(', '.join(topics))}</p>
          <p>Daraja: {esc(t['level'])}</p>
          <p>Savollar: {t['amount']} | Vaqt: {t['duration_minutes']} daqiqa</p>
          <p>Holat: <b>{esc(status_label(t['status']))}</b></p>
        """

        if t["status"] == "draft":
            body += f"""
            <form class="inline" method="POST" action="/admin/start-test/{t['id']}">
              <button class="success">Testni boshlash</button>
            </form>
            """
        elif t["status"] == "active":
            body += f"""
            <form class="inline" method="POST" action="/admin/finish-test/{t['id']}">
              <button class="secondary">Testni yakunlash</button>
            </form>
            """

        body += f"""
          <form class="inline" method="POST"
                action="/admin/delete-test/{t['id']}"
                onsubmit="return confirm('Bu testni o‘chirishni tasdiqlaysizmi?')">
            <button class="danger">🗑️ O‘chirish</button>
          </form>
        </div>
        """

    body += "<hr><h2>📊 Natijalar</h2>"

    if not results:
        body += "<p>Hozircha natijalar yo‘q.</p>"
    else:
        body += """
        <form method="POST" action="/admin/delete-results"
              onsubmit="return confirm('Barcha natijalar o‘chirilsinmi?')">
          <button class="danger">Barcha natijalarni o‘chirish</button>
        </form>
        """

        for r in results:
            body += f"""
            <div class="card">
              <b>{esc(r['username'])}</b>
              <p>{esc(r['topic'])}</p>
              <p>Natija: {r['score']} / {r['total']}</p>
              <p class="muted">{esc(r['created_at'])}</p>
              <form method="POST" action="/admin/delete-result/{r['id']}"
                    onsubmit="return confirm('Natija o‘chirilsinmi?')">
                <button class="danger">Natijani o‘chirish</button>
              </form>
            </div>
            """

    return page("Admin paneli", body)


@app.route("/admin/create-test", methods=["GET", "POST"])
def create_test():
    if not admin_required():
        return redirect("/admin")

    if request.method == "POST":
        title = request.form.get("title", "").strip() or "Yangi test"
        topics = request.form.getlist("topics")
        level = request.form.get("level", "")
        duration = request.form.get("duration", "30")

        if not topics or level not in LEVELS:
            return page("Xatolik", """
            <h2>Mavzu va qiyinlik darajasini tanlang.</h2>
            <a href="/admin/create-test">Orqaga</a>
            """)

        topics = [t for t in topics if t in TOPICS]

        if not topics:
            return redirect("/admin/create-test")

        try:
            duration = max(1, min(180, int(duration)))
        except ValueError:
            duration = 30

        count = question_count_for(topics, level)

        if count < TEST_AMOUNT:
            return page("Savollar yetarli emas", f"""
            <h2>❌ Savollar yetarli emas!</h2>
            <p>Kerak: {TEST_AMOUNT}</p>
            <p>Mavjud: {count}</p>
            <a href="/admin/add-question">Savol qo‘shish</a><br>
            <a href="/admin/create-test">Orqaga</a>
            """)

        con = connect()
        con.execute("""
            INSERT INTO tests
            (title, topics, level, amount, duration_minutes,
             status, created_at)
            VALUES (?, ?, ?, ?, ?, 'draft', datetime('now'))
        """, (
            title,
            json.dumps(topics, ensure_ascii=False),
            level,
            TEST_AMOUNT,
            duration
        ))
        con.commit()
        con.close()

        return redirect("/admin/panel")

    body = """
    <h1>+ Test yaratish</h1>
    <form method="POST">
      <label>Test nomi:</label>
      <input name="title" placeholder="Masalan: Matematika testi" required>

      <h3>Mavzularni tanlang:</h3>
      <div class="topic-grid">
    """

    for topic in TOPICS:
        body += f"""
        <label class="topic">
          <input type="checkbox" name="topics" value="{esc(topic)}">
          {esc(topic)}
        </label>
        """

    body += """
      </div>
      <label>Qiyinlik darajasi:</label>
      <select name="level" required>
        <option value="">Tanlang</option>
        <option>Oson</option>
        <option>O‘rta</option>
        <option>Qiyin</option>
      </select>

      <label>Test vaqti (daqiqada):</label>
      <input type="number" name="duration" value="30" min="1" max="180">

      <p>Testda 30 ta savol bo‘ladi.</p>
      <button type="submit">Test yaratish</button>
    </form>
    <a href="/admin/panel">Orqaga</a>
    """
    return page("Test yaratish", body)


@app.route("/admin/start-test/<int:test_id>", methods=["POST"])
def start_test(test_id):
    if not admin_required():
        return redirect("/admin")

    con = connect()
    test = con.execute(
        "SELECT * FROM tests WHERE id=?",
        (test_id,)
    ).fetchone()

    if test:
        topics = topics_from_json(test["topics"])
        count = question_count_for(topics, test["level"])

        other = con.execute(
            "SELECT id FROM tests WHERE status='active'"
        ).fetchone()

        if count >= test["amount"] and not other:
            now = time.time()
            end = now + int(test["duration_minutes"]) * 60

            con.execute("""
                UPDATE tests SET status='active',
                started_at=?, ends_at=? WHERE id=?
            """, (now, end, test_id))
            con.commit()

    con.close()
    return redirect("/admin/panel")


@app.route("/admin/finish-test/<int:test_id>", methods=["POST"])
def finish_test(test_id):
    if not admin_required():
        return redirect("/admin")

    con = connect()
    con.execute(
        "UPDATE tests SET status='finished' WHERE id=?",
        (test_id,)
    )
    con.execute("""
        UPDATE attempts SET status='finished', submitted_at=?
        WHERE test_id=? AND status='started'
    """, (time.time(), test_id))
    con.commit()
    con.close()

    return redirect("/admin/panel")


@app.route("/admin/delete-test/<int:test_id>", methods=["POST"])
def delete_test(test_id):
    if not admin_required():
        return redirect("/admin")

    con = connect()
    test = con.execute(
        "SELECT id FROM tests WHERE id=?",
        (test_id,)
    ).fetchone()

    if test:
        # Faqat shu testga tegishli urinishlar o‘chiriladi.
        # Savollar banki va umumiy natijalar saqlanadi.
        con.execute(
            "DELETE FROM attempts WHERE test_id=?",
            (test_id,)
        )
        con.execute(
            "DELETE FROM tests WHERE id=?",
            (test_id,)
        )
        con.commit()

    con.close()
    return redirect("/admin/panel")


@app.route("/admin/add-question", methods=["GET", "POST"])
def add_question():
    if not admin_required():
        return redirect("/admin")

    if request.method == "POST":
        topic = request.form.get("topic", "")
        level = request.form.get("level", "")
        question = request.form.get("question", "").strip()
        a = request.form.get("a", "").strip()
        b = request.form.get("b", "").strip()
        c = request.form.get("c", "").strip()
        d = request.form.get("d", "").strip()
        answer = request.form.get("answer", "").upper().strip()
        explanation = request.form.get("explanation", "").strip()

        if (
            topic not in TOPICS or level not in LEVELS
            or not question or not a or not b or not c or not d
            or answer not in ["A", "B", "C", "D"]
        ):
            return page("Xatolik", """
            <h2>Ma’lumotlarni to‘g‘ri to‘ldiring.</h2>
            <a href="/admin/add-question">Orqaga</a>
            """)

        con = connect()
        con.execute("""
            INSERT INTO questions
            (topic, level, question, a, b, c, d, answer, explanation)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            topic, level, question, a, b, c, d, answer, explanation
        ))
        con.commit()
        con.close()

        return page("Saqlandi", """
        <h2>✅ Savol saqlandi!</h2>
        <a href="/admin/add-question">Yana savol qo‘shish</a><br>
        <a href="/admin/panel">Admin paneli</a>
        """)

    body = """
    <h1>➕ Savol qo‘shish</h1>
    <form method="POST">
      <label>Mavzu:</label>
      <select name="topic">
    """
    for topic in TOPICS:
        body += f"<option>{esc(topic)}</option>"

    body += """
      </select>
      <label>Qiyinlik:</label>
      <select name="level">
        <option>Oson</option>
        <option>O‘rta</option>
        <option>Qiyin</option>
      </select>
      <label>Savol:</label>
      <textarea name="question" required></textarea>
      <label>A javob:</label><input name="a" required>
      <label>B javob:</label><input name="b" required>
      <label>C javob:</label><input name="c" required>
      <label>D javob:</label><input name="d" required>
      <label>To‘g‘ri javob:</label>
      <select name="answer">
        <option>A</option><option>B</option>
        <option>C</option><option>D</option>
      </select>
      <label>Izoh (ixtiyoriy):</label>
      <textarea name="explanation"></textarea>
      <button type="submit">Saqlash</button>
    </form>
    <a href="/admin/panel">Orqaga</a>
    """
    return page("Savol qo‘shish", body)


@app.route("/admin/import-questions", methods=["GET", "POST"])
def import_questions():
    if not admin_required():
        return redirect("/admin")

    if request.method == "POST":
        raw = request.form.get("json_data", "")

        try:
            data = json.loads(raw)
            if not isinstance(data, list):
                raise ValueError("JSON ro‘yxat bo‘lishi kerak")

            con = connect()
            added = 0

            for item in data:
                topic = item.get("topic", "")
                level = item.get("level", "")
                question = str(item.get("question", "")).strip()
                a = str(item.get("a", "")).strip()
                b = str(item.get("b", "")).strip()
                c = str(item.get("c", "")).strip()
                d = str(item.get("d", "")).strip()
                answer = str(item.get("answer", "")).upper().strip()
                explanation = str(item.get("explanation", "")).strip()

                if (
                    topic not in TOPICS or level not in LEVELS
                    or not question or not a or not b or not c or not d
                    or answer not in ["A", "B", "C", "D"]
                ):
                    continue

                con.execute("""
                    INSERT INTO questions
                    (topic, level, question, a, b, c, d, answer, explanation)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    topic, level, question, a, b, c, d,
                    answer, explanation
                ))
                added += 1

            con.commit()
            con.close()

            return page("Import", f"""
            <h2>✅ {added} ta savol import qilindi!</h2>
            <a href="/admin/panel">Admin paneli</a>
            """)

        except Exception as e:
            return page("Xatolik", f"""
            <h2>JSON xatosi</h2>
            <p>{esc(e)}</p>
            <a href="/admin/import-questions">Orqaga</a>
            """)

    body = """
    <h1>📥 Savollarni import qilish</h1>
    <p>JSON ro‘yxatini joylashtiring:</p>
    <form method="POST">
      <textarea name="json_data" style="min-height:300px"
        placeholder='[{"topic":"EKUB","level":"Oson","question":"...","a":"...","b":"...","c":"...","d":"...","answer":"B","explanation":"..."}]'
        required></textarea>
      <button type="submit">Import qilish</button>
    </form>
    <a href="/admin/panel">Orqaga</a>
    """
    return page("Savollar importi", body)


def ask_openai(topic, level, amount):
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise ValueError("OPENAI_API_KEY sozlanmagan.")

    model = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")

    prompt = f"""
O‘zbek tilida {topic} mavzusidan {level} darajadagi
{amount} ta test savoli yarat.

Faqat JSON array qaytar. Har bir element quyidagi shaklda bo‘lsin:
{{
"topic":"{topic}",
"level":"{level}",
"question":"Savol",
"a":"A javobi",
"b":"B javobi",
"c":"C javobi",
"d":"D javobi",
"answer":"A",
"explanation":"Qisqa tushuntirish"
}}

Javob faqat JSON bo‘lsin. To‘g‘ri javob A, B, C yoki D bo‘lsin.
Savollar bir-biridan farq qilsin va matematik jihatdan tekshirilgan bo‘lsin.
"""

    payload = {
        "model": model,
        "messages": [
            {
                "role": "system",
                "content": "Sen tajribali o‘zbek tili test tuzuvchisisan."
            },
            {"role": "user", "content": prompt}
        ],
        "temperature": 0.7
    }

    req = urllib.request.Request(
        "https://api.openai.com/v1/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": "Bearer " + api_key
        },
        method="POST"
    )

    with urllib.request.urlopen(req, timeout=120) as response:
        result = json.loads(response.read().decode("utf-8"))

    content = result["choices"][0]["message"]["content"].strip()
    content = content.replace("```json", "").replace("```", "").strip()
    return json.loads(content)


@app.route("/admin/ai-generate", methods=["GET", "POST"])
def ai_generate():
    if not admin_required():
        return redirect("/admin")

    if request.method == "POST":
        topic = request.form.get("topic", "")
        level = request.form.get("level", "")

        if topic not in TOPICS or level not in LEVELS:
            return redirect("/admin/ai-generate")

        try:
            questions = ask_openai(topic, level, TEST_AMOUNT)
            if not isinstance(questions, list):
                raise ValueError("AI noto‘g‘ri format qaytardi.")

            con = connect()
            added = 0

            for item in questions:
                answer = str(item.get("answer", "")).upper().strip()
                question = str(item.get("question", "")).strip()
                a = str(item.get("a", "")).strip()
                b = str(item.get("b", "")).strip()
                c = str(item.get("c", "")).strip()
                d = str(item.get("d", "")).strip()

                if (
                    not question or not a or not b or not c or not d
                    or answer not in ["A", "B", "C", "D"]
                ):
                    continue

                con.execute("""
                    INSERT INTO pending_questions
                    (topic, level, question, a, b, c, d,
                     answer, explanation, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))
                """, (
                    topic, level, question, a, b, c, d,
                    answer, str(item.get("explanation", ""))
                ))
                added += 1

            con.commit()
            con.close()

            return page("AI savollari", f"""
            <h2>✅ AI {added} ta savol tayyorladi!</h2>
            <p>Savollar admin tekshiruvidan keyin test bazasiga qo‘shiladi.</p>
            <a href="/admin/ai-review">Savollarni tekshirish</a><br>
            <a href="/admin/panel">Admin paneli</a>
            """)

        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", errors="replace")
            return page("AI xatosi", f"""
            <h2>AI xizmatida xatolik</h2>
            <pre>{esc(detail[:2000])}</pre>
            <a href="/admin/ai-generate">Orqaga</a>
            """)
        except Exception as e:
            return page("AI xatosi", f"""
            <h2>AI savol yarata olmadi</h2>
            <p>{esc(e)}</p>
            <a href="/admin/ai-generate">Orqaga</a>
            """)

    body = """
    <h1>🤖 AI bilan savol yaratish</h1>
    <p>AI 30 ta savol yaratadi. Ular avval tekshiruvga yuboriladi.</p>
    <form method="POST">
      <label>Mavzu:</label>
      <select name="topic">
    """
    for topic in TOPICS:
        body += f"<option>{esc(topic)}</option>"

    body += """
      </select>
      <label>Qiyinlik:</label>
      <select name="level">
        <option>Oson</option>
        <option>O‘rta</option>
        <option>Qiyin</option>
      </select>
      <button type="submit">AI bilan yaratish</button>
    </form>
    <a href="/admin/panel">Orqaga</a>
    """
    return page("AI savol yaratish", body)


@app.route("/admin/ai-review")
def ai_review():
    if not admin_required():
        return redirect("/admin")

    con = connect()
    questions = con.execute(
        "SELECT * FROM pending_questions ORDER BY id DESC"
    ).fetchall()
    con.close()

    body = "<h1>📝 AI savollarini tekshirish</h1>"

    if not questions:
        body += "<p>Tekshiriladigan savollar yo‘q.</p>"

    for q in questions:
        body += f"""
        <div class="card">
          <h3>{esc(q['question'])}</h3>
          <p>Mavzu: {esc(q['topic'])} | Daraja: {esc(q['level'])}</p>
          <p>A) {esc(q['a'])}</p>
          <p>B) {esc(q['b'])}</p>
          <p>C) {esc(q['c'])}</p>
          <p>D) {esc(q['d'])}</p>
          <p>To‘g‘ri javob: <b>{esc(q['answer'])}</b></p>
          <p>Izoh: {esc(q['explanation'])}</p>
          <form class="inline" method="POST"
                action="/admin/ai-review/{q['id']}/approve">
            <button class="success">Tasdiqlash</button>
          </form>
          <form class="inline" method="POST"
                action="/admin/ai-review/{q['id']}/reject"
                onsubmit="return confirm('Savol rad etilsinmi?')">
            <button class="danger">Rad etish</button>
          </form>
        </div>
        """

    body += "<a href='/admin/panel'>Admin paneli</a>"
    return page("AI savollarini tekshirish", body)


@app.route(
    "/admin/ai-review/<int:question_id>/<action>",
    methods=["POST"]
)
def ai_review_action(question_id, action):
    if not admin_required():
        return redirect("/admin")

    con = connect()
    q = con.execute(
        "SELECT * FROM pending_questions WHERE id=?",
        (question_id,)
    ).fetchone()

    if q and action == "approve":
        con.execute("""
            INSERT INTO questions
            (topic, level, question, a, b, c, d, answer, explanation)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            q["topic"], q["level"], q["question"],
            q["a"], q["b"], q["c"], q["d"],
            q["answer"], q["explanation"]
        ))
        con.execute(
            "DELETE FROM pending_questions WHERE id=?",
            (question_id,)
        )

    elif q and action == "reject":
        con.execute(
            "DELETE FROM pending_questions WHERE id=?",
            (question_id,)
        )

    con.commit()
    con.close()
    return redirect("/admin/ai-review")


@app.route("/admin/delete-result/<int:result_id>", methods=["POST"])
def delete_result(result_id):
    if not admin_required():
        return redirect("/admin")

    con = connect()
    con.execute("DELETE FROM results WHERE id=?", (result_id,))
    con.commit()
    con.close()
    return redirect("/admin/panel")


@app.route("/admin/delete-results", methods=["POST"])
def delete_results():
    if not admin_required():
        return redirect("/admin")

    con = connect()
    con.execute("DELETE FROM results")
    con.commit()
    con.close()
    return redirect("/admin/panel")


init_db()

if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 5000)),
        debug=False
    )
