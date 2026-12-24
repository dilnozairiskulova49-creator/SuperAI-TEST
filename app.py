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
app.secret_key = os.environ.get(
    "SECRET_KEY",
    "local-secret-key-change-before-publishing"
)

app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

DB_NAME = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "database.db"
)
ADMIN_CODE = os.environ.get("ADMIN_CODE", "KarimjonovElzodbek")
TEST_AMOUNT = 30

TOPICS = [
    "Matematika",
    "Natural sonlar",
    "Sonlarni taqqoslash",
    "Qo‘shish va ayirish",
    "Ko‘paytirish va bo‘lish",
    "Qoldiqli bo‘lish",
    "Bo‘linish belgilari",
    "Tub va murakkab sonlar",
    "EKUB",
    "EKUK",
    "Oddiy kasrlar",
    "O‘nli kasrlar",
    "Foizlar",
    "Nisbat va proporsiya",
    "Tenglamalar",
    "Sonli ifodalar",
    "Darajalar",
    "Kvadrat va kub",
    "Perimetr va yuza",
    "Geometrik shakllar",
    "Burchaklar",
    "Uzunlik, massa va vaqt birliklari",
    "Tezlik, vaqt va masofa",
    "Matnli masalalar",
    "Mantiqiy masalalar",
    "Sonlar ketma-ketligi",
    "Kombinatorika va ehtimollik",
    "Informatika",
    "Ingliz tili",
    "Tabiiy fanlar"
]

LEVELS = ["Oson", "O‘rta", "Qiyin"]


def connect():
    con = sqlite3.connect(DB_NAME)
    con.row_factory = sqlite3.Row
    return con


def ensure_column(con, table, column, definition):
    columns = [
        row["name"]
        for row in con.execute(
            f"PRAGMA table_info({table})"
        ).fetchall()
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

    ensure_column(
        con, "questions", "explanation", "TEXT DEFAULT ''"
    )

    ensure_column(con, "tests", "started_at", "REAL")
    ensure_column(con, "tests", "ends_at", "REAL")

    ensure_column(con, "attempts", "submitted_at", "REAL")
    ensure_column(con, "attempts", "score", "INTEGER")
    ensure_column(
        con, "attempts", "status", "TEXT DEFAULT 'started'"
    )

    con.commit()
    con.close()


def esc(value):
    return html.escape(str(value or ""))


def admin_required():
    return session.get("admin") is True


def topics_from_json(value):
    try:
        data = json.loads(value or "[]")
        return data if isinstance(data, list) else []
    except Exception:
        return []


def status_label(status):
    return {
        "draft": "Tayyorlanmoqda",
        "active": "Faol",
        "finished": "Yakunlangan"
    }.get(status, status)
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

        h1, h2, h3 {
          color: #55d6ff;
        }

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

        button:hover, .btn:hover {
          background: #0785aa;
        }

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
          grid-template-columns:
            repeat(auto-fit, minmax(220px, 1fr));
          gap: 8px;
        }

        .topic {
          background: #223149;
          padding: 9px;
          border-radius: 8px;
        }

        .topic input {
          width: auto;
          margin: 0 7px 0 0;
        }

        .inline { display: inline-block; }
        .question { margin: 20px 0; }

        label { line-height: 1.7; }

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

        a { color: #55d6ff; }

        @media(max-width:600px) {
          body { padding: 8px; }
          .container {
            padding: 15px;
            margin: 5px auto;
          }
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


def update_expired_tests():
    con = connect()
    now = time.time()

    active = con.execute("""
        SELECT id FROM tests
        WHERE status='active'
        AND ends_at IS NOT NULL
        AND ends_at<=?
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
        SELECT * FROM tests
        WHERE status='active'
        ORDER BY id DESC
        LIMIT 1
    """).fetchone()

    con.close()
    return test


def question_count_for(topics, level):
    if not topics:
        return 0

    con = connect()

    placeholders = ",".join("?" for _ in topics)

    count = con.execute(
        f"""
        SELECT COUNT(*) FROM questions
        WHERE topic IN ({placeholders})
        AND level=?
        """,
        (*topics, level)
    ).fetchone()[0]

    con.close()
    return count


@app.route("/robots.txt")
def robots():
    return "User-agent: *\nAllow: /\n"


@app.route("/sitemap.xml")
def sitemap():
    return """<?xml version="1.0" encoding="UTF-8"?>
    <urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
      <url>
        <loc>https://superai-test.onrender.com/</loc>
      </url>
    </urlset>"""


@app.route("/")
def home():
    update_expired_tests()

    body = """
    <h1>🧠 SuperAI TEST</h1>
    <p class="muted">
      Bilimingizni sinab ko‘ring!
    </p>

    <form method="POST" action="/start">
      <label>Ismingiz:</label>

      <input
        name="username"
        maxlength="40"
        required
        placeholder="Ismingizni yozing"
      >

      <button type="submit">
        Testni boshlash
      </button>
    </form>

    <hr>

    <a class="btn secondary" href="/admin">
      🔐 Admin paneliga kirish
    </a>
    """

    return page("SuperAI TEST", body)


@app.route("/start", methods=["POST"])
def start():
    username = request.form.get(
        "username", ""
    ).strip()

    if not username:
        return redirect("/")

    session["username"] = username[:40]

    return redirect("/test")
@app.route("/test")
def test_page():
    username = session.get("username")

    if not username:
        return redirect("/")

    test = get_active_test()

    if not test:
        return page(
            "Test mavjud emas",
            """
            <h1>Hozircha faol test yo‘q</h1>
            <p>Admin testni faollashtirishini kuting.</p>
            <a class="btn" href="/">Bosh sahifa</a>
            """
        )

    con = connect()

    attempt = con.execute("""
        SELECT * FROM attempts
        WHERE test_id=? AND username=? AND status='started'
        ORDER BY id DESC LIMIT 1
    """, (test["id"], username)).fetchone()

    if not attempt:
        topics = topics_from_json(test["topics"])

        placeholders = ",".join("?" for _ in topics)

        questions = con.execute(
            f"""
            SELECT * FROM questions
            WHERE topic IN ({placeholders})
            AND level=?
            ORDER BY RANDOM()
            LIMIT ?
            """,
            (*topics, test["level"], test["amount"])
        ).fetchall()

        if not questions:
            con.close()
            return page(
                "Savollar topilmadi",
                """
                <h1>Savollar topilmadi</h1>
                <p>Admin panelida test savollarini tekshiring.</p>
                <a class="btn" href="/">Bosh sahifa</a>
                """
            )

        question_ids = [q["id"] for q in questions]

        cur = con.execute("""
            INSERT INTO attempts
            (test_id, username, question_ids, started_at, status)
            VALUES (?, ?, ?, ?, 'started')
        """, (
            test["id"],
            username,
            json.dumps(question_ids),
            time.time()
        ))

        attempt_id = cur.lastrowid
        con.commit()

    else:
        attempt_id = attempt["id"]
        question_ids = json.loads(
            attempt["question_ids"] or "[]"
        )

        if not question_ids:
            con.close()
            return redirect("/test")

        placeholders = ",".join(
            "?" for _ in question_ids
        )

        questions = con.execute(
            f"""
            SELECT * FROM questions
            WHERE id IN ({placeholders})
            """,
            question_ids
        ).fetchall()

        question_map = {
            q["id"]: q for q in questions
        }

        questions = [
            question_map[qid]
            for qid in question_ids
            if qid in question_map
        ]

    con.close()

    if not questions:
        return redirect("/")

    end_time = test["ends_at"] or (
        time.time() + test["duration_minutes"] * 60
    )

    remaining = max(0, int(end_time - time.time()))

    body = f"""
    <h1>{esc(test['title'])}</h1>
    <p>O‘quvchi: {esc(username)}</p>

    <div class="timer" id="timer">
      Qolgan vaqt: <span id="time"></span>
    </div>

    <form method="POST" action="/submit">
      <input type="hidden" name="attempt_id"
             value="{attempt_id}">

      <input type="hidden" name="question_count"
             value="{len(questions)}">
    """

    for index, q in enumerate(questions, 1):
        body += f"""
        <div class="card question">
          <h3>{index}. {esc(q['question'])}</h3>

          <label>
            <input type="radio" name="q_{q['id']}"
                   value="A" required>
            A) {esc(q['a'])}
          </label><br>

          <label>
            <input type="radio" name="q_{q['id']}"
                   value="B">
            B) {esc(q['b'])}
          </label><br>

          <label>
            <input type="radio" name="q_{q['id']}"
                   value="C">
            C) {esc(q['c'])}
          </label><br>

          <label>
            <input type="radio" name="q_{q['id']}"
                   value="D">
            D) {esc(q['d'])}
          </label>
        </div>
        """

    body += """
      <button type="submit">
        Testni yakunlash
      </button>
    </form>

    <script>
      let seconds = """ + str(remaining) + """;

      function updateTimer() {
        let minutes = Math.floor(seconds / 60);
        let secs = seconds % 60;

        document.getElementById("time").textContent =
          minutes + ":" + String(secs).padStart(2, "0");

        if (seconds <= 0) {
          document.querySelector("form").submit();
          return;
        }

        seconds--;
        setTimeout(updateTimer, 1000);
      }

      updateTimer();
    </script>
    """

    return page("Test ishlash", body)


@app.route("/submit", methods=["POST"])
def submit():
    username = session.get("username")

    if not username:
        return redirect("/")

    attempt_id = request.form.get("attempt_id", type=int)

    if not attempt_id:
        return redirect("/")

    con = connect()

    attempt = con.execute("""
        SELECT * FROM attempts
        WHERE id=? AND username=?
    """, (attempt_id, username)).fetchone()

    if not attempt:
        con.close()
        return redirect("/")

    if attempt["status"] != "started":
        con.close()
        return redirect("/result")

    question_ids = json.loads(
        attempt["question_ids"] or "[]"
    )

    if not question_ids:
        con.close()
        return redirect("/")

    placeholders = ",".join(
        "?" for _ in question_ids
    )

    questions = con.execute(
        f"""
        SELECT * FROM questions
        WHERE id IN ({placeholders})
        """,
        question_ids
    ).fetchall()

    question_map = {
        q["id"]: q for q in questions
    }

    score = 0

    for qid in question_ids:
        q = question_map.get(qid)

        if not q:
            continue

        selected = request.form.get(
            f"q_{qid}", ""
        ).upper()

        if selected == q["answer"].upper():
            score += 1

    total = len(question_ids)

    con.execute("""
        UPDATE attempts
        SET score=?, submitted_at=?, status='submitted'
        WHERE id=?
    """, (score, time.time(), attempt_id))

    con.execute("""
        INSERT INTO results
        (username, topic, score, total, created_at)
        VALUES (?, ?, ?, ?, ?)
    """, (
        username,
        "Aralash test",
        score,
        total,
        time.strftime("%Y-%m-%d %H:%M:%S")
    ))

    con.commit()
    con.close()

    session["last_score"] = score
    session["last_total"] = total

    return redirect("/result")


@app.route("/result")
def result():
    username = session.get("username")

    if not username:
        return redirect("/")

    score = session.get("last_score", 0)
    total = session.get("last_total", 0)

    percent = round(
        score / total * 100
    ) if total else 0

    body = f"""
    <h1>🏆 Test natijasi</h1>

    <div class="card">
      <h2>{esc(username)}</h2>
      <h1>{score} / {total}</h1>
      <h2>{percent}%</h2>
    </div>

    <a class="btn" href="/">Bosh sahifa</a>
    """

    return page("Test natijasi", body)
@app.route("/admin", methods=["GET", "POST"])
def admin():
    if request.method == "POST":
        code = request.form.get("code", "")

        if hmac.compare_digest(code, ADMIN_CODE):
            session["admin"] = True
            return redirect("/admin/dashboard")

        return page(
            "Xatolik",
            """
            <h2>Parol noto‘g‘ri!</h2>
            <a href="/admin">Qayta urinish</a>
            """
        )

    return page(
        "Admin paneliga kirish",
        """
        <h1>🔐 Admin paneli</h1>

        <form method="POST">
          <label>Admin kodi:</label>
          <input
            type="password"
            name="code"
            required
            placeholder="Admin kodini kiriting"
          >

          <button type="submit">Kirish</button>
        </form>

        <a class="btn secondary" href="/">Bosh sahifa</a>
        """
    )


@app.route("/admin/dashboard")
def admin_dashboard():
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

    tests = con.execute("""
        SELECT * FROM tests
        ORDER BY id DESC
        LIMIT 20
    """).fetchall()

    con.close()

    body = f"""
    <h1>🛠 Admin paneli</h1>

    <div class="card">
      <h3>Jami savollar: {question_count}</h3>
      <h3>Jami natijalar: {result_count}</h3>
      <h3>Tekshiriladigan yangi savollar: {pending_count}</h3>
    </div>

    <a class="btn" href="/admin/create-test">
      + Test yaratish
    </a>

    <a class="btn" href="/admin/manage-tests">
      Testlarni boshqarish
    </a>

    <a class="btn" href="/admin/add-question">
      Savol qo‘shish
    </a>

    <a class="btn" href="/admin/import">
      JSON import
    </a>

    <a class="btn" href="/admin/ai-generate">
      Bepul savol yaratish
    </a>

    <a class="btn" href="/admin/pending">
      Yangi savollarni tekshirish
    </a>

    <a class="btn secondary" href="/admin/results">
      Natijalarni ko‘rish
    </a>

    <a class="btn danger" href="/admin/logout">
      Chiqish
    </a>

    <h2>Oxirgi testlar</h2>
    """

    if not tests:
        body += "<p>Hali test yaratilmagan.</p>"

    for test in tests:
        body += f"""
        <div class="card">
          <h3>{esc(test['title'])}</h3>
          <p>Holati: {esc(status_label(test['status']))}</p>
          <p>Daraja: {esc(test['level'])}</p>
          <p>Savollar: {test['amount']}</p>
        </div>
        """

    return page("Admin paneli", body)


@app.route("/admin/logout")
def admin_logout():
    session.pop("admin", None)
    return redirect("/admin")


@app.route("/admin/create-test", methods=["GET", "POST"])
def create_test():
    if not admin_required():
        return redirect("/admin")

    if request.method == "POST":
        title = request.form.get(
            "title", ""
        ).strip()

        selected_topics = request.form.getlist(
            "topics"
        )

        level = request.form.get("level", "")
        amount = request.form.get("amount", 30, type=int)
        duration = request.form.get(
            "duration", 30, type=int
        )

        selected_topics = [
            topic for topic in selected_topics
            if topic in TOPICS
        ]

        if (
            not title
            or not selected_topics
            or level not in LEVELS
            or amount < 1
            or amount > 100
            or duration < 1
            or duration > 180
        ):
            return page(
                "Xatolik",
                """
                <h2>Ma’lumotlarni tekshiring!</h2>
                <a href="/admin/create-test">Orqaga</a>
                """
            )

        con = connect()

        cur = con.execute("""
            INSERT INTO tests
            (
                title, topics, level, amount,
                duration_minutes, status, created_at
            )
            VALUES (?, ?, ?, ?, ?, 'draft', ?)
        """, (
            title,
            json.dumps(selected_topics, ensure_ascii=False),
            level,
            amount,
            duration,
            time.strftime("%Y-%m-%d %H:%M:%S")
        ))

        test_id = cur.lastrowid

        con.commit()
        con.close()

        return redirect(
            f"/admin/test/{test_id}"
        )

    topic_html = ""

    for topic in TOPICS:
        topic_html += f"""
        <label class="topic">
          <input
            type="checkbox"
            name="topics"
            value="{esc(topic)}"
          >
          {esc(topic)}
        </label>
        """

    level_options = "".join(
        f'<option value="{esc(level)}">{esc(level)}</option>'
        for level in LEVELS
    )

    body = f"""
    <h1>➕ Test yaratish</h1>

    <form method="POST">

      <label>Test nomi:</label>
      <input
        name="title"
        required
        maxlength="100"
        placeholder="Masalan: Matematika testi"
      >

      <h3>Mavzularni tanlang:</h3>

      <div class="topic-grid">
        {topic_html}
      </div>

      <label>Qiyinlik darajasi:</label>
      <select name="level">
        {level_options}
      </select>

      <label>Savollar soni:</label>
      <input
        type="number"
        name="amount"
        value="30"
        min="1"
        max="100"
      >

      <label>Vaqt (daqiqada):</label>
      <input
        type="number"
        name="duration"
        value="30"
        min="1"
        max="180"
      >

      <button type="submit">
        Testni yaratish
      </button>
    </form>

    <a class="btn secondary" href="/admin/dashboard">
      Orqaga
    </a>
    """

    return page("Test yaratish", body)


@app.route("/admin/test/<int:test_id>", methods=["GET", "POST"])
def admin_test_detail(test_id):
    if not admin_required():
        return redirect("/admin")

    con = connect()

    test = con.execute(
        "SELECT * FROM tests WHERE id=?",
        (test_id,)
    ).fetchone()

    if not test:
        con.close()
        return redirect("/admin/dashboard")

    topics = topics_from_json(test["topics"])

    if request.method == "POST":
        action = request.form.get("action")

        if action == "activate":
            count = question_count_for(
                topics, test["level"]
            )

            if count < test["amount"]:
                con.close()

                return page(
                    "Savollar yetarli emas",
                    f"""
                    <h2>Savollar yetarli emas!</h2>
                    <p>Kerak: {test['amount']}</p>
                    <p>Mavjud: {count}</p>
                    <a href="/admin/test/{test_id}">
                      Orqaga
                    </a>
                    """
                )

            now = time.time()

            con.execute("""
                UPDATE tests
                SET status='active',
                    started_at=?,
                    ends_at=?
                WHERE id=?
            """, (
                now,
                now + test["duration_minutes"] * 60,
                test_id
            ))

        elif action == "finish":
            con.execute("""
                UPDATE tests
                SET status='finished'
                WHERE id=?
            """, (test_id,))

        con.commit()
        con.close()

        return redirect(
            f"/admin/test/{test_id}"
        )

    con.close()

    topic_text = ", ".join(topics)

    body = f"""
    <h1>{esc(test['title'])}</h1>

    <div class="card">
      <p>Mavzular: {esc(topic_text)}</p>
      <p>Daraja: {esc(test['level'])}</p>
      <p>Savollar: {test['amount']}</p>
      <p>Vaqt: {test['duration_minutes']} daqiqa</p>
      <p>Holat: {esc(status_label(test['status']))}</p>
    </div>

    <form method="POST">
      <button name="action" value="activate">
        Testni faollashtirish
      </button>

      <button
        name="action"
        value="finish"
        class="danger"
      >
        Testni yakunlash
      </button>
    </form>

    <a class="btn secondary" href="/admin/dashboard">
      Orqaga
    </a>
    """

    return page("Test ma’lumotlari", body)
@app.route("/admin/manage-tests")
def manage_tests():
    if not admin_required():
        return redirect("/admin")

    con = connect()

    tests = con.execute("""
        SELECT * FROM tests
        ORDER BY id DESC
    """).fetchall()

    con.close()

    body = """
    <h1>📋 Testlarni boshqarish</h1>
    """

    if not tests:
        body += """
        <p>Hali test yaratilmagan.</p>
        """

    for test in tests:
        body += f"""
        <div class="card">
          <h3>{esc(test['title'])}</h3>

          <p>
            Holati:
            {esc(status_label(test['status']))}
          </p>

          <p>Savollar: {test['amount']}</p>

          <a class="btn"
             href="/admin/test/{test['id']}">
             Ochish
          </a>

          <form class="inline"
                method="POST"
                action="/admin/delete-test/{test['id']}"
                onsubmit="return confirm('Testni o‘chirasizmi?')">

            <button class="danger" type="submit">
              O‘chirish
            </button>
          </form>
        </div>
        """

    body += """
    <a class="btn secondary"
       href="/admin/dashboard">
       Orqaga
    </a>
    """

    return page("Testlarni boshqarish", body)


@app.route("/admin/delete-test/<int:test_id>", methods=["POST"])
def delete_test(test_id):
    if not admin_required():
        return redirect("/admin")

    con = connect()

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

    return redirect("/admin/manage-tests")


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

        answer = request.form.get("answer", "").upper()
        explanation = request.form.get(
            "explanation", ""
        ).strip()

        if (
            topic not in TOPICS
            or level not in LEVELS
            or not question
            or not all([a, b, c, d])
            or answer not in ["A", "B", "C", "D"]
        ):
            return page(
                "Xatolik",
                """
                <h2>Ma’lumotlarni to‘g‘ri kiriting!</h2>
                <a href="/admin/add-question">Orqaga</a>
                """
            )

        con = connect()

        con.execute("""
            INSERT INTO questions
            (
                topic, level, question,
                a, b, c, d, answer, explanation
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            topic, level, question,
            a, b, c, d, answer, explanation
        ))

        con.commit()
        con.close()

        return page(
            "Saqlandi",
            """
            <h2>✅ Savol muvaffaqiyatli qo‘shildi!</h2>

            <a class="btn" href="/admin/add-question">
              Yana savol qo‘shish
            </a>

            <a class="btn secondary"
               href="/admin/dashboard">
              Admin paneli
            </a>
            """
        )

    topic_options = "".join(
        f'<option value="{esc(t)}">{esc(t)}</option>'
        for t in TOPICS
    )

    level_options = "".join(
        f'<option value="{esc(l)}">{esc(l)}</option>'
        for l in LEVELS
    )

    body = f"""
    <h1>➕ Savol qo‘shish</h1>

    <form method="POST">

      <label>Mavzu:</label>
      <select name="topic">
        {topic_options}
      </select>

      <label>Daraja:</label>
      <select name="level">
        {level_options}
      </select>

      <label>Savol:</label>
      <textarea name="question" required></textarea>

      <label>A javob:</label>
      <input name="a" required>

      <label>B javob:</label>
      <input name="b" required>

      <label>C javob:</label>
      <input name="c" required>

      <label>D javob:</label>
      <input name="d" required>

      <label>To‘g‘ri javob:</label>
      <select name="answer">
        <option value="A">A</option>
        <option value="B">B</option>
        <option value="C">C</option>
        <option value="D">D</option>
      </select>

      <label>Izoh:</label>
      <textarea name="explanation"></textarea>

      <button type="submit">
        Savolni saqlash
      </button>
    </form>

    <a class="btn secondary"
       href="/admin/dashboard">
       Orqaga
    </a>
    """

    return page("Savol qo‘shish", body)


@app.route("/admin/results")
def admin_results():
    if not admin_required():
        return redirect("/admin")

    con = connect()

    results = con.execute("""
        SELECT * FROM results
        ORDER BY id DESC
        LIMIT 200
    """).fetchall()

    con.close()

    body = """
    <h1>📊 Test natijalari</h1>
    """

    if not results:
        body += "<p>Hali natijalar yo‘q.</p>"

    for result in results:
        body += f"""
        <div class="card">
          <h3>{esc(result['username'])}</h3>
          <p>Mavzu: {esc(result['topic'])}</p>
          <p>
            Natija:
            {result['score']} / {result['total']}
          </p>
          <p class="muted">
            {esc(result['created_at'])}
          </p>
        </div>
        """

    body += """
    <a class="btn secondary"
       href="/admin/dashboard">
       Orqaga
    </a>
    """

    return page("Natijalar", body)
def make_question(topic, level):
    if level == "Oson":
        low, high = 2, 20
    elif level == "O‘rta":
        low, high = 10, 100
    else:
        low, high = 20, 500

    x = random.randint(low, high)
    y = random.randint(low, high)

    if topic in ["Matematika", "Natural sonlar"]:
        question = f"{x} + {y} nechaga teng?"
        answer = str(x + y)
        wrong = [
            str(x + y + 2),
            str(x + y - 2),
            str(x * y)
        ]

    elif topic == "Sonlarni taqqoslash":
        question = f"{x} va {y} sonlarini taqqoslang."
        answer = (
            "Birinchi son katta" if x > y
            else "Ikkinchi son katta" if y > x
            else "Teng"
        )
        wrong = [
            "Teng" if answer != "Teng" else "Birinchi son katta",
            "Ikkinchi son katta" if answer != "Ikkinchi son katta" else "Birinchi son katta",
            "Birinchi son katta" if answer != "Birinchi son katta" else "Ikkinchi son katta"
        ]

    elif topic == "Qo‘shish va ayirish":
        if random.choice([True, False]):
            question = f"{x} + {y} = ?"
            answer = str(x + y)
        else:
            question = f"{x + y} - {x} = ?"
            answer = str(y)

        wrong = [
            str(int(answer) + 1),
            str(int(answer) + 2),
            str(max(0, int(answer) - 1))
        ]

    elif topic == "Ko‘paytirish va bo‘lish":
        if random.choice([True, False]):
            question = f"{x} × {y} = ?"
            answer = str(x * y)
        else:
            product = x * y
            question = f"{product} ÷ {x} = ?"
            answer = str(y)

        wrong = [
            str(int(answer) + 1),
            str(int(answer) + 2),
            str(max(0, int(answer) - 1))
        ]

    elif topic == "Qoldiqli bo‘lish":
        divisor = random.randint(2, 12)
        quotient = random.randint(2, 20)
        remainder = random.randint(0, divisor - 1)
        number = divisor * quotient + remainder

        question = (
            f"{number} ni {divisor} ga bo‘lganda "
            f"qoldiq nechaga teng?"
        )
        answer = str(remainder)
        wrong = [
            str((remainder + 1) % divisor),
            str((remainder + 2) % divisor),
            str((remainder + 3) % divisor)
        ]

    elif topic == "Bo‘linish belgilari":
        divisor = random.choice([2, 3, 5, 10])
        number = random.randint(10, 999)

        while number % divisor != 0:
            number += 1

        question = (
            f"{number} soni qaysi songa qoldiqsiz bo‘linadi?"
        )
        answer = str(divisor)
        wrong = [
            str(n) for n in [2, 3, 5, 10]
            if n != divisor
        ][:3]

    elif topic == "Tub va murakkab sonlar":
        number = random.randint(2, 50)

        def is_prime(n):
            if n < 2:
                return False
            for i in range(2, int(n ** 0.5) + 1):
                if n % i == 0:
                    return False
            return True

        answer = "Tub" if is_prime(number) else "Murakkab"
        question = f"{number} qanday son?"
        wrong = [
            "Murakkab" if answer == "Tub" else "Tub",
            "Juft",
            "Toq"
        ]

    elif topic == "EKUB":
        import math
        question = f"{x} va {y} sonlarining EKUBini toping."
        answer = str(math.gcd(x, y))
        wrong = [
            str(math.gcd(x, y) + 1),
            str(math.gcd(x, y) + 2),
            str(max(x, y))
        ]

    elif topic == "EKUK":
        import math
        answer = str(abs(x * y) // math.gcd(x, y))
        question = f"{x} va {y} sonlarining EKUKini toping."
        wrong = [
            str(int(answer) + 1),
            str(int(answer) + 2),
            str(x * y)
        ]

    elif topic == "Oddiy kasrlar":
        denominator = random.randint(2, 12)
        numerator = random.randint(1, denominator - 1)

        question = (
            f"{numerator}/{denominator} kasrining "
            f"surati nechaga teng?"
        )
        answer = str(numerator)
        wrong = [
            str(denominator),
            str(numerator + 1),
            str(max(1, numerator - 1))
        ]

    elif topic == "O‘nli kasrlar":
        a = random.randint(1, 99) / 10
        b = random.randint(1, 99) / 10
        result = round(a + b, 1)

        question = f"{a} + {b} = ?"
        answer = str(result)
        wrong = [
            str(round(result + 1, 1)),
            str(round(result + 2, 1)),
            str(round(result - 1, 1))
        ]

    elif topic == "Foizlar":
        percent = random.choice([10, 20, 25, 50])
        number = random.choice([100, 200, 400, 500])

        question = f"{number} ning {percent}% ini toping."
        answer = str(number * percent // 100)
        wrong = [
            str(number // 2),
            str(number // 4),
            str(number * percent)
        ]

    elif topic == "Nisbat va proporsiya":
        a = random.randint(2, 10)
        b = random.randint(2, 10)
        k = random.randint(2, 5)

        question = (
            f"{a}:{b} nisbatga teng nisbatni toping."
        )
        answer = f"{a*k}:{b*k}"
        wrong = [
            f"{a+1}:{b}",
            f"{a}:{b+1}",
            f"{a*k}:{b}"
        ]

    elif topic == "Tenglamalar":
        a = random.randint(2, 15)
        b = random.randint(2, 30)
        result = a + b

        question = f"x + {a} = {result}. x ni toping."
        answer = str(b)
        wrong = [
            str(b + 1),
            str(b + 2),
            str(max(0, b - 1))
        ]

    elif topic == "Sonli ifodalar":
        question = f"({x} + {y}) × 2 = ?"
        answer = str((x + y) * 2)
        wrong = [
            str(x + y),
            str(x * y),
            str((x + y) + 2)
        ]

    elif topic == "Darajalar":
        number = random.randint(2, 10)
        question = f"{number} ning kvadrati nechaga teng?"
        answer = str(number ** 2)
        wrong = [
            str(number * 2),
            str(number ** 3),
            str(number + 2)
        ]

    elif topic == "Kvadrat va kub":
        number = random.randint(2, 8)
        question = f"{number} ning kubini toping."
        answer = str(number ** 3)
        wrong = [
            str(number ** 2),
            str(number * 3),
            str(number ** 3 + 1)
        ]

    elif topic == "Perimetr va yuza":
        a = random.randint(2, 20)
        b = random.randint(2, 20)

        question = (
            f"Tomonlari {a} sm va {b} sm bo‘lgan "
            f"to‘g‘ri to‘rtburchakning yuzini toping."
        )
        answer = str(a * b)
        wrong = [
            str(2 * (a + b)),
            str(a + b),
            str(a * b + 2)
        ]

    elif topic == "Geometrik shakllar":
        question = "Uchburchakning nechta tomoni bor?"
        answer = "3"
        wrong = ["2", "4", "5"]

    elif topic == "Burchaklar":
        angle = random.choice([30, 45, 60, 90, 120, 150])
        question = f"{angle}° burchak qanday burchak?"
        answer = (
            "O‘tkir" if angle < 90
            else "To‘g‘ri" if angle == 90
            else "O‘tmas"
        )
        wrong = [
            "To‘g‘ri" if answer != "To‘g‘ri" else "O‘tkir",
            "O‘tmas" if answer != "O‘tmas" else "O‘tkir",
            "Yoyiq"
        ]

    elif topic == "Uzunlik, massa va vaqt birliklari":
        question = "1 kilometr necha metr?"
        answer = "1000"
        wrong = ["10", "100", "10000"]

    elif topic == "Tezlik, vaqt va masofa":
        speed = random.randint(2, 20)
        hours = random.randint(2, 5)
        question = (
            f"Tezlik {speed} km/soat, vaqt {hours} soat. "
            f"Masofani toping."
        )
        answer = str(speed * hours)
        wrong = [
            str(speed + hours),
            str(speed * (hours + 1)),
            str(speed)
        ]

    elif topic == "Matnli masalalar":
        question = (
            f"Aliда {x} ta qalam bor edi. "
            f"Unga yana {y} ta qalam berildi. "
            f"Jami nechta qalam bo‘ldi?"
        )
        answer = str(x + y)
        wrong = [
            str(x + y + 1),
            str(abs(x - y)),
            str(x * y)
        ]

    elif topic == "Mantiqiy masalalar":
        number = random.randint(2, 20)
        question = (
            f"Ketma-ketlikni davom ettiring: "
            f"{number}, {number+2}, {number+4}, ?"
        )
        answer = str(number + 6)
        wrong = [
            str(number + 5),
            str(number + 7),
            str(number + 8)
        ]

    elif topic == "Sonlar ketma-ketligi":
        start = random.randint(1, 20)
        step = random.randint(2, 10)
        question = (
            f"{start}, {start+step}, {start+2*step}, ?"
        )
        answer = str(start + 3 * step)
        wrong = [
            str(start + 2 * step + 1),
            str(start + 4 * step),
            str(start + 3 * step + 1)
        ]

    elif topic == "Kombinatorika va ehtimollik":
        question = (
            "Oddiy kubikda nechta turli natija chiqishi mumkin?"
        )
        answer = "6"
        wrong = ["4", "5", "8"]

    else:
        raise ValueError(
            "Bepul generator hozircha faqat matematika "
            "mavzularini qo‘llab-quvvatlaydi."
        )

    options = [answer] + wrong
    options = list(dict.fromkeys(options))

    while len(options) < 4:
        options.append(str(random.randint(1, 999)))

    random.shuffle(options)

    letters = ["A", "B", "C", "D"]
    correct_letter = letters[options.index(answer)]

    return {
        "topic": topic,
        "level": level,
        "question": question,
        "a": options[0],
        "b": options[1],
        "c": options[2],
        "d": options[3],
        "answer": correct_letter,
        "explanation": "Savol matematik qoida asosida tuzildi."
    }


def generate_free_questions(topic, level, amount):
    math_topics = [
        t for t in TOPICS
        if t not in ["Informatika", "Ingliz tili", "Tabiiy fanlar"]
    ]

    if topic not in math_topics:
        raise ValueError(
            "Bu mavzu bepul generator tomonidan "
            "hozircha qo‘llab-quvvatlanmaydi."
        )

    if level not in LEVELS:
        raise ValueError("Qiyinlik darajasi noto‘g‘ri.")

    if amount < 1 or amount > 100:
        raise ValueError("Savollar soni noto‘g‘ri.")

    questions = []

    for _ in range(amount):
        questions.append(
            make_question(topic, level)
        )

    return questions


@app.route("/admin/ai-generate", methods=["GET", "POST"])
def ai_generate():
    if not admin_required():
        return redirect("/admin")

    if request.method == "POST":
        topic = request.form.get("topic", "")
        level = request.form.get("level", "")
        amount = request.form.get(
            "amount", TEST_AMOUNT, type=int
        )

        try:
            questions = generate_free_questions(
                topic, level, amount
            )

            con = connect()

            for q in questions:
                con.execute("""
                    INSERT INTO pending_questions
                    (
                        topic, level, question,
                        a, b, c, d, answer,
                        explanation, created_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    q["topic"],
                    q["level"],
                    q["question"],
                    q["a"],
                    q["b"],
                    q["c"],
                    q["d"],
                    q["answer"],
                    q["explanation"],
                    time.strftime("%Y-%m-%d %H:%M:%S")
                ))

            con.commit()
            con.close()

            return page(
                "Savollar yaratildi",
                f"""
                <h1>✅ Savollar tayyor!</h1>
                <p>{len(questions)} ta savol tekshiruvga yuborildi.</p>
                <a class="btn" href="/admin/pending">
                  Savollarni tekshirish
                </a>
                <a class="btn secondary"
                   href="/admin/dashboard">
                  Admin paneli
                </a>
                """
            )

        except ValueError as error:
            return page(
                "Xatolik",
                f"""
                <h2>{esc(error)}</h2>
                <a href="/admin/ai-generate">Orqaga</a>
                """
            )

    topic_options = "".join(
        f'<option value="{esc(t)}">{esc(t)}</option>'
        for t in TOPICS
    )

    level_options = "".join(
        f'<option value="{esc(l)}">{esc(l)}</option>'
        for l in LEVELS
    )

    body = f"""
    <h1>🧮 Bepul savol yaratish</h1>

    <p class="muted">
      Internet va API kreditsiz matematik savollar yaratish.
    </p>

    <form method="POST">

      <label>Mavzu:</label>
      <select name="topic">
        {topic_options}
      </select>

      <label>Qiyinlik:</label>
      <select name="level">
        {level_options}
      </select>

      <label>Savollar soni:</label>
      <input
        type="number"
        name="amount"
        value="30"
        min="1"
        max="100"
      >

      <button type="submit">
        Bepul yaratish
      </button>
    </form>

    <a class="btn secondary"
       href="/admin/dashboard">
       Orqaga
    </a>
    """

    return page("Bepul savol yaratish", body)
# Ma'lumotlar bazasini ishga tayyorlash
init_db()

# Dasturni kompyuterda ishga tushirish
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)