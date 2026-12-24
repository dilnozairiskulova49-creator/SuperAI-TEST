from flask import Flask, request, redirect, session, render_template_string
import sqlite3
import os
import random
import hmac
import json
import html
import time

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "local-secret-key-change-before-publishing")
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = os.environ.get("RENDER") is not None

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE_DIR, "database.db")
ADMIN_CODE = os.environ.get("ADMIN_CODE", "12345")
TEST_AMOUNT = 30

TOPICS = [
    "Matematika", "Natural sonlar", "Sonlarni taqqoslash",
    "Qo‘shish va ayirish", "Ko‘paytirish va bo‘lish", "Qoldiqli bo‘lish",
    "Bo‘linish belgilari", "Tub va murakkab sonlar", "EKUB", "EKUK",
    "Oddiy kasrlar", "O‘nli kasrlar", "Foizlar", "Nisbat va proporsiya",
    "Tenglamalar", "Sonli ifodalar", "Darajalar", "Kvadrat va kub",
    "Perimetr va yuza", "Geometrik shakllar", "Burchaklar",
    "Uzunlik, massa va vaqt birliklari", "Tezlik, vaqt va masofa",
    "Matnli masalalar", "Mantiqiy masalalar", "Sonlar ketma-ketligi",
    "Kombinatorika va ehtimollik", "Informatika", "Ingliz tili", "Tabiiy fanlar"
]
LEVELS = ["Oson", "O‘rta", "Qiyin"]

SAMPLE_QUESTIONS = [
    ("Matematika", "Oson", "25 + 17 nechaga teng?", "32", "42", "52", "40", "B"),
    ("Matematika", "Oson", "80 - 35 nechaga teng?", "45", "55", "35", "50", "A"),
    ("Matematika", "Oson", "6 × 7 nechaga teng?", "36", "40", "42", "48", "C"),
    ("Matematika", "Oson", "72 : 8 nechaga teng?", "8", "9", "7", "6", "B"),
    ("Matematika", "Oson", "Eng kichik ikki xonali son qaysi?", "1", "9", "10", "11", "C"),
    ("Matematika", "Oson", "100 ning yarmi nechaga teng?", "25", "40", "50", "60", "C"),
    ("Matematika", "Oson", "9 × 9 nechaga teng?", "72", "81", "90", "99", "B"),
    ("Matematika", "Oson", "144 : 12 nechaga teng?", "10", "11", "12", "13", "C"),
    ("Matematika", "Oson", "36 + 49 nechaga teng?", "75", "85", "95", "86", "B"),
    ("Matematika", "Oson", "90 - 46 nechaga teng?", "44", "46", "54", "42", "A"),
    ("Matematika", "Oson", "5 ning kvadrati nechaga teng?", "10", "15", "20", "25", "D"),
    ("Matematika", "Oson", "1 kilometr necha metr?", "100", "500", "1000", "10000", "C"),
    ("Matematika", "Oson", "1 soat necha minut?", "30", "45", "60", "100", "C"),
    ("Matematika", "Oson", "3 × 8 nechaga teng?", "21", "24", "27", "32", "B"),
    ("Matematika", "Oson", "64 : 8 nechaga teng?", "6", "7", "8", "9", "C"),
    ("Matematika", "Oson", "15 + 28 nechaga teng?", "33", "43", "53", "42", "B"),
    ("Matematika", "Oson", "70 - 29 nechaga teng?", "39", "40", "41", "42", "C"),
    ("Matematika", "Oson", "4 × 6 nechaga teng?", "20", "22", "24", "26", "C"),
    ("Matematika", "Oson", "81 : 9 nechaga teng?", "7", "8", "9", "10", "C"),
    ("Matematika", "Oson", "200 ning yarmi nechaga teng?", "50", "100", "150", "200", "B"),
    ("Matematika", "Oson", "Eng katta bir xonali son qaysi?", "8", "9", "10", "11", "B"),
    ("Matematika", "Oson", "12 × 3 nechaga teng?", "24", "30", "36", "42", "C"),
    ("Matematika", "Oson", "100 - 37 nechaga teng?", "53", "63", "73", "67", "B"),
    ("Matematika", "Oson", "7 × 8 nechaga teng?", "54", "56", "58", "64", "B"),
    ("Matematika", "Oson", "45 : 5 nechaga teng?", "8", "9", "10", "11", "B"),
    ("Matematika", "Oson", "Bir haftada necha kun bor?", "5", "6", "7", "8", "C"),
    ("Matematika", "Oson", "2 metr necha santimetr?", "20", "100", "200", "2000", "C"),
    ("Matematika", "Oson", "18 + 24 nechaga teng?", "40", "41", "42", "43", "C"),
    ("Matematika", "Oson", "50 - 18 nechaga teng?", "22", "32", "38", "42", "B"),
    ("Matematika", "Oson", "11 × 5 nechaga teng?", "45", "50", "55", "60", "C"),
]


def esc(value):
    return html.escape(str(value), quote=True)


def connect():
    con = sqlite3.connect(DB, timeout=20)
    con.row_factory = sqlite3.Row
    return con


def ensure_column(con, table, column, definition):
    columns = [row[1] for row in con.execute(
        f"PRAGMA table_info({table})"
    ).fetchall()]

    if column not in columns:
        con.execute(
            f"ALTER TABLE {table} ADD COLUMN {column} {definition}"
        )


def init_db():
    con = connect()
    cur = con.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS pending_questions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            topic TEXT NOT NULL,
            level TEXT NOT NULL,
            question TEXT NOT NULL,
            a TEXT NOT NULL,
            b TEXT NOT NULL,
            c TEXT NOT NULL,
            d TEXT NOT NULL,
            answer TEXT NOT NULL,
            explanation TEXT DEFAULT '',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    cur.execute("""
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

    ensure_column(con, "questions", "explanation", "TEXT DEFAULT ''")

    cur.execute("""
        CREATE TABLE IF NOT EXISTS results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            topic TEXT NOT NULL,
            score INTEGER NOT NULL,
            total INTEGER NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS settings (
            id INTEGER PRIMARY KEY,
            topic TEXT NOT NULL,
            level TEXT NOT NULL,
            amount INTEGER NOT NULL
        )
    """)

    cur.execute("""
        INSERT OR IGNORE INTO settings (id, topic, level, amount)
        VALUES (1, '["Matematika"]', 'Oson', 30)
    """)

    cur.execute("UPDATE settings SET amount=30 WHERE id=1")

    cur.execute("""
        CREATE TABLE IF NOT EXISTS tests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            topics TEXT NOT NULL,
            level TEXT NOT NULL,
            amount INTEGER NOT NULL DEFAULT 30,
            duration_minutes INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'draft',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            started_at INTEGER,
            ends_at INTEGER
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS attempts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            test_id INTEGER NOT NULL,
            username TEXT NOT NULL,
            question_ids TEXT NOT NULL,
            started_at INTEGER NOT NULL,
            submitted_at INTEGER,
            score INTEGER,
            status TEXT NOT NULL DEFAULT 'started',
            FOREIGN KEY(test_id) REFERENCES tests(id)
        )
    """)

    count = cur.execute(
        "SELECT COUNT(*) FROM questions"
    ).fetchone()[0]

    if count == 0:
        cur.executemany("""
            INSERT INTO questions
            (topic, level, question, a, b, c, d, answer)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, SAMPLE_QUESTIONS)

    con.commit()
    con.close()


def page(title, body):
    return render_template_string("""
    <!doctype html>
    <html lang="uz">
    <head>
        <meta charset="utf-8">
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <title>{{ title }} | SuperAI TEST</title>
        <meta name="description" content="SuperAI TEST — bilimni sinash platformasi.">
        <style>
            * { box-sizing: border-box; }
            body {
                margin: 0;
                padding: 18px;
                background: #101827;
                color: #f1f5f9;
                font-family: Arial, sans-serif;
            }
            .container {
                max-width: 960px;
                margin: 25px auto;
                background: #1e293b;
                padding: 24px;
                border-radius: 16px;
                box-shadow: 0 8px 30px #0005;
            }
            h1, h2 { color: #38bdf8; }
            input, select, textarea {
                width: 100%;
                padding: 12px;
                margin: 7px 0 15px;
                border: 1px solid #475569;
                border-radius: 8px;
                background: #0f172a;
                color: white;
                font-size: 16px;
            }
            input[type=checkbox], input[type=radio] {
                width: auto;
                margin-right: 8px;
            }
            button, .btn {
                display: inline-block;
                background: #0284c7;
                color: white;
                padding: 11px 16px;
                border: 0;
                border-radius: 8px;
                cursor: pointer;
                text-decoration: none;
                font-size: 15px;
                margin: 4px 3px;
            }
            button:hover, .btn:hover { background: #0369a1; }
            .danger { background: #dc2626; }
            .danger:hover { background: #b91c1c; }
            .secondary { background: #475569; }
            .success { background: #15803d; }
            .question, .topic-item, .panel {
                background: #0f172a;
                padding: 14px;
                margin: 12px 0;
                border-radius: 10px;
            }
            .option {
                display: block;
                padding: 9px;
                margin: 6px 0;
                background: #1e293b;
                border-radius: 7px;
            }
            .topic-list {
                display: grid;
                grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
                gap: 8px;
                margin-bottom: 18px;
            }
            .message {
                background: #164e63;
                padding: 13px;
                border-radius: 8px;
                margin: 12px 0;
            }
            .error {
                background: #7f1d1d;
                padding: 13px;
                border-radius: 8px;
                margin: 12px 0;
            }
            table {
                width: 100%;
                border-collapse: collapse;
                margin-top: 15px;
                display: block;
                overflow-x: auto;
            }
            th, td {
                border: 1px solid #475569;
                padding: 9px;
                text-align: left;
                vertical-align: top;
            }
            th { background: #0f172a; }
            .muted { color: #cbd5e1; }
            .timer {
                font-size: 24px;
                font-weight: bold;
                color: #fbbf24;
            }
            .tag {
                display: inline-block;
                padding: 4px 8px;
                background: #334155;
                border-radius: 6px;
                font-size: 13px;
            }
            label { line-height: 1.5; }
            hr {
                border: 0;
                border-top: 1px solid #475569;
                margin: 22px 0;
            }
            pre {
                white-space: pre-wrap;
                overflow-wrap: anywhere;
                background: #0f172a;
                padding: 12px;
                border-radius: 8px;
            }
            @media(max-width:600px) {
                body { padding: 7px; }
                .container { padding: 15px; margin: 8px auto; }
            }
        </style>
    </head>
    <body>
        <div class="container">{{ body|safe }}</div>
    </body>
    </html>
    """, title=title, body=body)


def admin_required():
    return session.get("is_admin") is True


def topics_from_json(value):
    try:
        result = json.loads(value)
        if isinstance(result, list):
            return [item for item in result if item in TOPICS]
    except (ValueError, TypeError):
        pass

    return [value] if value in TOPICS else []


def update_expired_tests():
    con = connect()
    con.execute("""
        UPDATE tests
        SET status='finished'
        WHERE status='active' AND ends_at <= ?
    """, (int(time.time()),))
    con.commit()
    con.close()


def get_active_test():
    update_expired_tests()
    con = connect()
    row = con.execute("""
        SELECT * FROM tests
        WHERE status='active'
        ORDER BY id DESC LIMIT 1
    """).fetchone()
    con.close()
    return row


def question_count_for(topics, level):
    if not topics:
        return 0

    placeholders = ",".join("?" for _ in topics)
    con = connect()

    count = con.execute(
        f"""
        SELECT COUNT(*) FROM questions
        WHERE topic IN ({placeholders}) AND level=?
        """,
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
    return (
        "User-agent: *\n"
        "Allow: /\n"
        "Disallow: /admin\n"
        "Disallow: /test\n"
        "Disallow: /submit\n"
        "Sitemap: https://superai-test.onrender.com/sitemap.xml\n"
    ), 200, {"Content-Type": "text/plain; charset=utf-8"}


@app.route("/sitemap.xml")
def sitemap():
    xml = """<?xml version="1.0" encoding="UTF-8"?>
    <urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
      <url><loc>https://superai-test.onrender.com/</loc></url>
    </urlset>"""

    return xml, 200, {"Content-Type": "application/xml; charset=utf-8"}


@app.route("/")
def home():
    active = get_active_test()
    message = ""

    if request.args.get("error") == "name":
        message = '<div class="error">Ismingizni kiriting.</div>'

    elif request.args.get("error") == "few":
        message = (
            '<div class="error">Bu test uchun 30 ta savol kerak, '
            f'bazada esa {esc(request.args.get("available", "0"))} ta bor. '
            'Admin bilan bog‘laning.</div>'
        )

    elif request.args.get("error") == "closed":
        message = '<div class="error">Test hozir faol emas yoki vaqti tugagan.</div>'

    if active:
        topics = ", ".join(topics_from_json(active["topics"]))
        remain = max(0, active["ends_at"] - int(time.time()))
        mins = remain // 60
        secs = remain % 60

        test_info = f"""
        <div class="panel">
            <h2>{esc(active["title"])}</h2>
            <p>Mavzular: <b>{esc(topics)}</b></p>
            <p>Qiyinlik: <b>{esc(active["level"])}</b></p>
            <p>Savollar: <b>{TEST_AMOUNT} ta</b></p>
            <p>Qolgan vaqt: <b>{mins:02d}:{secs:02d}</b></p>
            <form method="POST" action="/start">
                <label>Ismingiz:</label>
                <input name="username" maxlength="40" required
                       placeholder="Ismingizni yozing">
                <button type="submit">Testga kirish</button>
            </form>
        </div>
        """
    else:
        test_info = """
        <div class="message">
            Hozircha faol test yo‘q. Admin testni boshlaganidan
            keyin shu yerda ko‘rinadi.
        </div>
        """

    body = f"""
        <h1>🤖 SuperAI TEST</h1>
        <p class="muted">Bilimingizni sinab ko‘ring!</p>
        {message}
        {test_info}
        <hr>
        <p><a href="/admin">⚙️ Admin paneliga kirish</a></p>
    """

    return page("Bosh sahifa", body)


@app.route("/start", methods=["POST"])
def start():
    username = request.form.get("username", "").strip()

    if not username:
        return redirect("/?error=name")

    username = username[:40]
    active = get_active_test()

    if not active or int(active["ends_at"] or 0) <= int(time.time()):
        return redirect("/?error=closed")

    con = connect()

    existing = con.execute("""
        SELECT * FROM attempts
        WHERE test_id=? AND username=?
        ORDER BY id DESC LIMIT 1
    """, (active["id"], username)).fetchone()

    if existing:
        if existing["status"] == "submitted":
            con.close()
            return page(
                "Test bajarilgan",
                f'<h1>Test bajarilgan</h1>'
                f'<p>{esc(username)}, siz bu testni oldin topshirgansiz.</p>'
                f'<a class="btn" href="/">Bosh sahifa</a>'
            )

        session["attempt_id"] = existing["id"]
        con.close()
        return redirect("/test")

    topics = topics_from_json(active["topics"])
    placeholders = ",".join("?" for _ in topics)

    rows = con.execute(
        f"""
        SELECT id FROM questions
        WHERE topic IN ({placeholders}) AND level=?
        """,
        (*topics, active["level"])
    ).fetchall()

    if len(rows) < TEST_AMOUNT:
        con.close()
        return redirect(f"/?error=few&available={len(rows)}")

    chosen_ids = random.sample(
        [row["id"] for row in rows],
        TEST_AMOUNT
    )

    cur = con.execute("""
        INSERT INTO attempts
        (test_id, username, question_ids, started_at, status)
        VALUES (?, ?, ?, ?, 'started')
    """, (
        active["id"],
        username,
        json.dumps(chosen_ids),
        int(time.time())
    ))

    attempt_id = cur.lastrowid

    con.commit()
    con.close()

    session["attempt_id"] = attempt_id
    return redirect("/test")


@app.route("/test")
def test_page():
    attempt_id = session.get("attempt_id")

    if not attempt_id:
        return redirect("/")

    con = connect()

    attempt = con.execute(
        "SELECT * FROM attempts WHERE id=?",
        (attempt_id,)
    ).fetchone()

    if not attempt or attempt["status"] != "started":
        con.close()
        session.pop("attempt_id", None)
        return redirect("/")

    test = con.execute(
        "SELECT * FROM tests WHERE id=?",
        (attempt["test_id"],)
    ).fetchone()

    if not test:
        con.close()
        return redirect("/")

    now = int(time.time())
    deadline = int(test["ends_at"] or 0)

    if now > deadline + 10:
        con.close()
        return page(
            "Vaqt tugadi",
            '<h1>Vaqt tugadi</h1>'
            '<p>Test vaqti tugagan. Admin panelidan natijalarni tekshiring.</p>'
            '<a class="btn" href="/">Bosh sahifa</a>'
        )

    ids = json.loads(attempt["question_ids"])
    placeholders = ",".join("?" for _ in ids)

    found = con.execute(
        f"SELECT * FROM questions WHERE id IN ({placeholders})",
        tuple(ids)
    ).fetchall()

    con.close()

    by_id = {row["id"]: row for row in found}
    ordered = [by_id[qid] for qid in ids if qid in by_id]

    if len(ordered) != TEST_AMOUNT:
        return page(
            "Xatolik",
            '<div class="error">Test savollari topilmadi. Admin bilan bog‘laning.</div>'
        )

    body = f"""
        <h1>📝 {esc(test["title"])}</h1>
        <p>O‘quvchi: <b>{esc(attempt["username"])}</b></p>
        <p class="timer">Qolgan vaqt: <span id="timer">--:--</span></p>
        <p class="muted">
            Savollar: {TEST_AMOUNT} ta. Vaqt tugaganda javoblar avtomatik yuboriladi.
        </p>
        <form id="testForm" action="/submit" method="POST">
    """

    for number, row in enumerate(ordered, 1):
        qid = row["id"]

        body += f"""
        <div class="question">
            <h3>{number}. {esc(row["question"])}</h3>
            <label class="option">
                <input type="radio" name="q_{qid}" value="A">
                A) {esc(row["a"])}
            </label>
            <label class="option">
                <input type="radio" name="q_{qid}" value="B">
                B) {esc(row["b"])}
            </label>
            <label class="option">
                <input type="radio" name="q_{qid}" value="C">
                C) {esc(row["c"])}
            </label>
            <label class="option">
                <input type="radio" name="q_{qid}" value="D">
                D) {esc(row["d"])}
            </label>
        </div>
        """

    body += """
        <button type="submit">Testni yakunlash</button>
        </form>

        <script>
            const deadline = DEADLINE_VALUE;
            const timerEl = document.getElementById('timer');
            let sent = false;

            function tick() {
                const left = Math.max(
                    0,
                    Math.floor((deadline - Date.now()) / 1000)
                );

                const m = String(Math.floor(left / 60)).padStart(2, '0');
                const s = String(left % 60).padStart(2, '0');

                timerEl.textContent = m + ':' + s;

                if (left <= 0 && !sent) {
                    sent = true;
                    timerEl.textContent = '00:00';
                    document.getElementById('testForm').submit();
                }
            }

            tick();
            setInterval(tick, 500);

            document.getElementById('testForm').addEventListener(
                'submit',
                function() { sent = true; }
            );
        </script>
    """

    body = body.replace("DEADLINE_VALUE", str(deadline * 1000))

    return page("Test", body)


@app.route("/submit", methods=["POST"])
def submit():
    attempt_id = session.get("attempt_id")

    if not attempt_id:
        return redirect("/")

    con = connect()

    attempt = con.execute(
        "SELECT * FROM attempts WHERE id=?",
        (attempt_id,)
    ).fetchone()

    if not attempt or attempt["status"] != "started":
        con.close()
        session.pop("attempt_id", None)
        return redirect("/")

    test = con.execute(
        "SELECT * FROM tests WHERE id=?",
        (attempt["test_id"],)
    ).fetchone()

    if not test:
        con.close()
        return redirect("/")

    now = int(time.time())
    deadline = int(test["ends_at"] or 0)
    expired = now > deadline + 10

    ids = json.loads(attempt["question_ids"])
    placeholders = ",".join("?" for _ in ids)

    rows = con.execute(
        f"SELECT * FROM questions WHERE id IN ({placeholders})",
        tuple(ids)
    ).fetchall()

    by_id = {row["id"]: row for row in rows}
    score = 0

    if not expired:
        for qid in ids:
            row = by_id.get(qid)

            if row and request.form.get(f"q_{qid}", "") == row["answer"]:
                score += 1

    topics = ", ".join(topics_from_json(test["topics"]))
    result_title = f"{test['title']} — {topics}"

    con.execute("""
        UPDATE attempts
        SET submitted_at=?, score=?, status='submitted'
        WHERE id=?
    """, (now, score, attempt_id))

    con.execute("""
        INSERT INTO results (username, topic, score, total)
        VALUES (?, ?, ?, ?)
    """, (attempt["username"], result_title, score, TEST_AMOUNT))

    con.commit()
    con.close()

    session.pop("attempt_id", None)

    percent = round(score * 100 / TEST_AMOUNT)

    extra = (
        '<div class="error">Vaqt tugagani sababli javoblar qabul qilinmadi.</div>'
        if expired else ""
    )

    body = f"""
        <h1>🏆 Test yakunlandi!</h1>
        {extra}
        <h2>{esc(attempt["username"])}</h2>
        <div class="message">
            <h2>Natija: {score}/{TEST_AMOUNT}</h2>
            <h2>{percent}%</h2>
        </div>
        <p>To‘g‘ri javoblar: {score}</p>
        <p>Noto‘g‘ri yoki belgilanmagan javoblar: {TEST_AMOUNT-score}</p>
        <a class="btn" href="/">Bosh sahifaga qaytish</a>
    """

    return page("Natija", body)


@app.route("/admin", methods=["GET", "POST"])
def admin_login():
    if admin_required():
        return redirect("/admin/panel")

    error = ""

    if request.method == "POST":
        code = request.form.get("code", "")

        if hmac.compare_digest(code, ADMIN_CODE):
            session["is_admin"] = True
            return redirect("/admin/panel")

        error = '<div class="error">Admin kodi noto‘g‘ri!</div>'

    body = f"""
        <h1>🔐 Admin paneliga kirish</h1>
        {error}
        <form method="POST">
            <label>Admin kodi:</label>
            <input type="password" name="code" required
                   placeholder="Admin kodini kiriting">
            <button type="submit">Kirish</button>
        </form>
        <a href="/">Bosh sahifa</a>
    """

    return page("Admin kirish", body)


@app.route("/admin/logout")
def admin_logout():
    session.pop("is_admin", None)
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

    tests = con.execute(
        "SELECT * FROM tests ORDER BY id DESC LIMIT 20"
    ).fetchall()

    results = con.execute(
        "SELECT * FROM results ORDER BY id DESC LIMIT 100"
    ).fetchall()

    con.close()

    body = f"""
        <h1>⚙️ Admin paneli</h1>

        <div class="message">
            <p>Jami savollar: <b>{question_count}</b></p>
            <p>Jami natijalar: <b>{result_count}</b></p>
        </div>

        <p>
            <a class="btn" href="/admin/create-test">➕ Test yaratish</a>
            <a class="btn" href="/admin/add-question">Savol qo‘shish</a>
            <a class="btn" href="/admin/import-questions">AI savollarini import qilish</a>
            <a class="btn success" href="/admin/ai-generate">🤖 AI bilan savol yaratish</a>
            <a class="btn secondary" href="/admin/ai-review">📝 AI savollarini tekshirish</a>
            <a class="btn secondary" href="/admin/logout">Chiqish</a>
        </p>

        <h2>Testlarni boshqarish</h2>
    """

    if tests:
        body += """
            <table>
            <tr>
                <th>Test</th><th>Mavzular</th><th>Daraja</th>
                <th>Vaqt</th><th>Holat</th><th>Amal</th>
            </tr>
        """

        for test in tests:
            topics = ", ".join(topics_from_json(test["topics"]))

            body += f"""
                <tr>
                    <td>{esc(test["title"])}</td>
                    <td>{esc(topics)}</td>
                    <td>{esc(test["level"])}</td>
                    <td>{test["duration_minutes"]} daqiqa</td>
                    <td><span class="tag">{status_label(test["status"])}</span></td>
                    <td>
            """

            if test["status"] == "draft":
                body += f"""
                    <form method="POST"
                          action="/admin/start-test/{test['id']}"
                          style="display:inline">
                        <button class="success" type="submit">Testni boshlash</button>
                    </form>
                    <form method="POST"
                          action="/admin/delete-test/{test['id']}"
                          style="display:inline"
                          onsubmit="return confirm('Testni o‘chirasizmi?')">
                        <button class="danger" type="submit">O‘chirish</button>
                    </form>
                """

            elif test["status"] == "active":
                body += f"""
                    <form method="POST"
                          action="/admin/finish-test/{test['id']}"
                          onsubmit="return confirm('Testni yakunlaysizmi?')">
                        <button class="danger" type="submit">Testni yakunlash</button>
                    </form>
                """

            else:
                body += f"""
                    <form method="POST"
                          action="/admin/delete-test/{test['id']}"
                          onsubmit="return confirm('Testni o‘chirasizmi?')">
                        <button class="danger" type="submit">O‘chirish</button>
                    </form>
                """

            body += "</td></tr>"

        body += "</table>"

    else:
        body += "<p>Hali test yaratilmagan.</p>"

    body += "<hr><h2>O‘quvchilar natijalari</h2>"

    if results:
        body += """
            <table>
            <tr>
                <th>Ism</th><th>Test</th><th>Natija</th>
                <th>Sana</th><th>Amal</th>
            </tr>
        """

        for result in results:
            body += f"""
                <tr>
                    <td>{esc(result["username"])}</td>
                    <td>{esc(result["topic"])}</td>
                    <td>{result["score"]}/{result["total"]}</td>
                    <td>{esc(result["created_at"])}</td>
                    <td>
                        <form method="POST"
                              action="/admin/delete-result/{result['id']}"
                              onsubmit="return confirm('Natijani o‘chirasizmi?')">
                            <button class="danger" type="submit">O‘chirish</button>
                        </form>
                    </td>
                </tr>
            """

        body += """
            </table>
            <form method="POST" action="/admin/delete-results"
                  onsubmit="return confirm('Barcha natijalar o‘chirilsinmi?')">
                <button class="danger" type="submit">Barcha natijalarni o‘chirish</button>
            </form>
        """

    else:
        body += "<p>Hozircha natijalar yo‘q.</p>"

    body += '<p><a href="/">Sayt bosh sahifasi</a></p>'

    return page("Admin paneli", body)


@app.route("/admin/create-test", methods=["GET", "POST"])
def create_test():
    if not admin_required():
        return redirect("/admin")

    message = ""

    if request.method == "POST":
        title = request.form.get("title", "").strip()[:80]
        topics = [
            t for t in request.form.getlist("topics")
            if t in TOPICS
        ]
        level = request.form.get("level", "")

        try:
            duration = int(request.form.get("duration", "20"))
        except ValueError:
            duration = 0

        if not title:
            message = '<div class="error">Test nomini kiriting.</div>'

        elif not topics:
            message = '<div class="error">Kamida bitta mavzu tanlang.</div>'

        elif level not in LEVELS:
            message = '<div class="error">Qiyinlik darajasini tanlang.</div>'

        elif not 1 <= duration <= 240:
            message = '<div class="error">Vaqt 1 dan 240 daqiqagacha bo‘lishi kerak.</div>'

        else:
            available = question_count_for(topics, level)

            if available < TEST_AMOUNT:
                message = (
                    f'<div class="error">Tanlangan mavzu va darajada '
                    f'{available} ta savol bor. Test yaratish uchun 30 ta kerak. '
                    'Savol qo‘shing yoki AI JSON import qiling.</div>'
                )

            else:
                con = connect()

                con.execute("""
                    INSERT INTO tests
                    (title, topics, level, amount, duration_minutes, status)
                    VALUES (?, ?, ?, ?, ?, 'draft')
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

    body = f"""
        <h1>➕ Yangi test yaratish</h1>
        {message}

        <form method="POST">
            <label>Test nomi:</label>
            <input name="title" maxlength="80" required
                   placeholder="Masalan: Matematika nazorat ishi">

            <h2>Mavzular</h2>
            <p class="muted">Bir nechta mavzuni tanlashingiz mumkin.</p>
            <div class="topic-list">
    """

    for topic in TOPICS:
        body += f"""
            <label class="topic-item">
                <input type="checkbox" name="topics" value="{esc(topic)}">
                {esc(topic)}
            </label>
        """

    body += """
            </div>
            <h2>Qiyinlik darajasi</h2>
            <select name="level" required>
    """

    for level in LEVELS:
        body += f'<option value="{esc(level)}">{esc(level)}</option>'

    body += """
            </select>

            <label>Test vaqti (daqiqada):</label>
            <input type="number" name="duration" min="1" max="240"
                   value="30" required>

            <div class="message">
                Har bir testda 30 ta savol bo‘ladi.
                Test yaratilgach, admin panelida “Testni boshlash”
                tugmasini bosasiz. Shundan keyin o‘quvchilar testga kira oladi.
            </div>

            <button type="submit">Testni tayyorlash</button>
        </form>

        <p><a href="/admin/panel">← Admin paneli</a></p>
    """

    return page("Test yaratish", body)


@app.route("/admin/start-test/<int:test_id>", methods=["POST"])
def start_test(test_id):
    if not admin_required():
        return redirect("/admin")

    update_expired_tests()

    con = connect()

    other_active = con.execute(
        "SELECT id FROM tests WHERE status='active' LIMIT 1"
    ).fetchone()

    test = con.execute(
        "SELECT * FROM tests WHERE id=?",
        (test_id,)
    ).fetchone()

    if not test or test["status"] != "draft":
        con.close()
        return redirect("/admin/panel")

    if other_active:
        con.close()
        return page(
            "Faol test mavjud",
            '<div class="error">Boshqa test hozir faol. Avval uni yakunlang.</div>'
            '<a class="btn" href="/admin/panel">Admin paneliga qaytish</a>'
        )

    topics = topics_from_json(test["topics"])
    placeholders = ",".join("?" for _ in topics)

    available = con.execute(
        f"""
        SELECT COUNT(*) FROM questions
        WHERE topic IN ({placeholders}) AND level=?
        """,
        (*topics, test["level"])
    ).fetchone()[0]

    if available < TEST_AMOUNT:
        con.close()
        return page(
            "Savollar yetarli emas",
            f'<div class="error">Faqat {available} ta savol bor. 30 ta savol kerak.</div>'
            '<a class="btn" href="/admin/panel">Orqaga</a>'
        )

    now = int(time.time())
    ends = now + int(test["duration_minutes"]) * 60

    con.execute("""
        UPDATE tests
        SET status='active', started_at=?, ends_at=?
        WHERE id=?
    """, (now, ends, test_id))

    con.commit()
    con.close()

    return redirect("/admin/panel")


@app.route("/admin/finish-test/<int:test_id>", methods=["POST"])
def finish_test(test_id):
    if not admin_required():
        return redirect("/admin")

    con = connect()
    now = int(time.time())

    con.execute("""
        UPDATE tests
        SET status='finished', ends_at=?
        WHERE id=? AND status='active'
    """, (now - 20, test_id))

    con.commit()
    con.close()

    return redirect("/admin/panel")


@app.route("/admin/delete-test/<int:test_id>", methods=["POST"])
def delete_test(test_id):
    if not admin_required():
        return redirect("/admin")

    con = connect()

    test = con.execute(
        "SELECT status FROM tests WHERE id=?",
        (test_id,)
    ).fetchone()

    if test and test["status"] != "active":
        con.execute("DELETE FROM attempts WHERE test_id=?", (test_id,))
        con.execute("DELETE FROM tests WHERE id=?", (test_id,))
        con.commit()

    con.close()
    return redirect("/admin/panel")


@app.route("/admin/add-question", methods=["GET", "POST"])
def add_question():
    if not admin_required():
        return redirect("/admin")

    message = ""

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
            topic not in TOPICS
            or level not in LEVELS
            or not all([question, a, b, c, d])
            or answer not in ["A", "B", "C", "D"]
        ):
            message = '<div class="error">Barcha maydonlarni to‘g‘ri to‘ldiring.</div>'

        else:
            con = connect()

            con.execute("""
                INSERT INTO questions
                (topic, level, question, a, b, c, d, answer, explanation)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                topic, level, question, a, b, c, d,
                answer, explanation
            ))

            con.commit()
            con.close()

            message = '<div class="message">Savol saqlandi!</div>'

    body = f"""
        <h1>➕ Savol qo‘shish</h1>
        {message}

        <form method="POST">
            <label>Mavzu:</label>
            <select name="topic">
    """

    for topic in TOPICS:
        body += f'<option value="{esc(topic)}">{esc(topic)}</option>'

    body += """
            </select>
            <label>Qiyinlik:</label>
            <select name="level">
    """

    for level in LEVELS:
        body += f'<option value="{esc(level)}">{esc(level)}</option>'

    body += """
            </select>

            <label>Savol:</label>
            <textarea name="question" rows="3" required></textarea>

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
                <option>A</option>
                <option>B</option>
                <option>C</option>
                <option>D</option>
            </select>

            <label>Izoh (ixtiyoriy):</label>
            <textarea name="explanation" rows="2"></textarea>

            <button type="submit">Savolni saqlash</button>
        </form>

        <p><a href="/admin/panel">← Admin paneli</a></p>
    """

    return page("Savol qo‘shish", body)


@app.route("/admin/import-questions", methods=["GET", "POST"])
def import_questions():
    if not admin_required():
        return redirect("/admin")

    message = ""

    if request.method == "POST":
        raw = request.form.get("json_data", "").strip()

        try:
            data = json.loads(raw)

            if isinstance(data, dict):
                data = data.get("questions", [])

            if not isinstance(data, list) or not data:
                raise ValueError("JSON ichida savollar ro‘yxati bo‘lishi kerak.")

            if len(data) > 200:
                raise ValueError("Bir martada eng ko‘pi bilan 200 ta savol import qilinadi.")

            clean = []

            for index, item in enumerate(data, 1):
                if not isinstance(item, dict):
                    raise ValueError(f"{index}-savol JSON obyekti emas.")

                topic = str(item.get("topic", "")).strip()
                level = str(item.get("level", "")).strip()
                question = str(item.get("question", "")).strip()
                a = str(item.get("a", "")).strip()
                b = str(item.get("b", "")).strip()
                c = str(item.get("c", "")).strip()
                d = str(item.get("d", "")).strip()
                answer = str(item.get("answer", "")).strip().upper()
                explanation = str(item.get("explanation", "")).strip()

                if topic not in TOPICS:
                    raise ValueError(
                        f"{index}-savolda mavzu nomi noto‘g‘ri: {topic}"
                    )

                if level not in LEVELS:
                    raise ValueError(
                        f"{index}-savolda qiyinlik noto‘g‘ri: {level}"
                    )

                if (
                    not all([question, a, b, c, d])
                    or answer not in ["A", "B", "C", "D"]
                ):
                    raise ValueError(
                        f"{index}-savolda savol, 4 javob yoki answer maydoni xato."
                    )

                clean.append((
                    topic, level, question, a, b, c, d,
                    answer, explanation
                ))

            con = connect()

            con.executemany("""
                INSERT INTO questions
                (topic, level, question, a, b, c, d, answer, explanation)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, clean)

            con.commit()
            con.close()

            message = (
                f'<div class="message">{len(clean)} ta savol bazaga qo‘shildi. '
                'Endi test yaratishdan oldin savollarni tekshiring.</div>'
            )

        except (ValueError, json.JSONDecodeError) as error:
            message = f'<div class="error">Import xatosi: {esc(error)}</div>'

    prompt = """Menga quyidagi shartlar asosida 30 ta original test savoli tuz.
Mavzu: [MAVZUNI YOZING]
Qiyinlik: [Oson / O‘rta / Qiyin]
Talablar: har savolda 4 ta variant (a, b, c, d), faqat bitta to‘g‘ri javob;
javoblarni sinchiklab tekshir; masalalar yechiladigan va shartlari aniq bo‘lsin.
Har savol uchun qisqa explanation ham yoz.
Faqat quyidagi JSON formatida javob qaytar, izoh yoki markdown qo‘shma:
[
  {"topic":"EKUB","level":"Oson","question":"...","a":"...","b":"...","c":"...","d":"...","answer":"B","explanation":"..."}
]
Mavzu nomi va qiyinlik qiymatini aynan ko‘rsatilgan ro‘yxatdagi nom bilan yoz."""

    body = f"""
        <h1>🧠 AI savollarini import qilish</h1>
        {message}

        <div class="message">
            Bu usulda alohida API key kerak emas.
            ChatGPT'dan JSON formatida savollar oldirasiz,
            javoblarini tekshirasiz va shu yerga joylaysiz.
            Import qilingan savollar darhol test bo‘lib ketmaydi —
            admin alohida test yaratib, uni boshlaydi.
        </div>

        <h2>1. AI uchun topshiriq</h2>
        <pre>{esc(prompt)}</pre>

        <h2>2. AI qaytargan JSON'ni shu yerga joylang</h2>

        <form method="POST">
            <textarea name="json_data" rows="16" required
                      placeholder='[{{"topic":"EKUB", ...}}]'></textarea>
            <button type="submit">Savollarni import qilish</button>
        </form>

        <p class="muted">Mavzu nomlari: {esc(", ".join(TOPICS))}</p>
        <p class="muted">Qiyinlik qiymatlari: Oson, O‘rta, Qiyin.</p>
        <p><a href="/admin/panel">← Admin paneli</a></p>
    """

    return page("AI savollar importi", body)

@app.route("/admin/ai-generate", methods=["GET", "POST"])
def ai_generate():
    if not admin_required():
        return redirect("/admin")

    message = ""

    if request.method == "POST":
        topics = [
            t for t in request.form.getlist("topics")
            if t in TOPICS
        ]
        level = request.form.get("level", "")

        if not topics:
            message = '<div class="error">Kamida bitta mavzu tanlang.</div>'
        elif level not in LEVELS:
            message = '<div class="error">Qiyinlikni tanlang.</div>'
        elif not os.environ.get("OPENAI_API_KEY"):
            message = '<div class="error">OPENAI_API_KEY Render sozlamalarida topilmadi.</div>'
        else:
            try:
                from openai import OpenAI

                client = OpenAI(
                    api_key=os.environ["OPENAI_API_KEY"]
                )

                prompt = f"""
Sen matematika testlari tuzuvchi yordamchisan.

30 ta original test savoli yarat.

Mavzular: {json.dumps(topics, ensure_ascii=False)}
Qiyinlik: {level}

Talablar:
- Jami aynan 30 ta savol.
- Har savolda 4 ta javob varianti bo'lsin.
- Faqat bitta javob to'g'ri bo'lsin.
- Matematik hisoblarni tekshir.
- Savollar bir-birini takrorlamasin.
- Mavzu nomlari ro'yxatdagidek aynan yozilsin.
- Qiyinlik qiymati aynan {level} bo'lsin.
- Har savolga qisqa tushuntirish yoz.
- Faqat JSON qaytar, Markdown ishlatma.

JSON shakli:
[
  {{
    "topic": "EKUB",
    "level": "Oson",
    "question": "12 va 18 sonlarining EKUBini toping.",
    "a": "2",
    "b": "3",
    "c": "6",
    "d": "9",
    "answer": "C",
    "explanation": "12 va 18 ning eng katta umumiy bo'luvchisi 6."
  }}
]
"""

                response = client.responses.create(
                    model=os.environ.get(
                        "OPENAI_MODEL", "gpt-6-luna"
                    ),
                    input=prompt,
                    max_output_tokens=7000
                )

                raw = response.output_text.strip()

                if raw.startswith("```"):
                    raw = raw.replace("```json", "", 1)
                    raw = raw.replace("```", "").strip()

                data = json.loads(raw)

                if not isinstance(data, list) or len(data) != 30:
                    raise ValueError(
                        "AI aynan 30 ta savol qaytarmadi. Qayta urinib ko'ring."
                    )

                clean = []

                for index, item in enumerate(data, 1):
                    if not isinstance(item, dict):
                        raise ValueError(f"{index}-savol formati noto'g'ri.")

                    topic = str(item.get("topic", "")).strip()
                    item_level = str(item.get("level", "")).strip()
                    question = str(item.get("question", "")).strip()
                    a = str(item.get("a", "")).strip()
                    b = str(item.get("b", "")).strip()
                    c = str(item.get("c", "")).strip()
                    d = str(item.get("d", "")).strip()
                    answer = str(item.get("answer", "")).strip().upper()
                    explanation = str(item.get("explanation", "")).strip()

                    if topic not in topics:
                        raise ValueError(
                            f"{index}-savolda mavzu noto'g'ri."
                        )

                    if item_level != level:
                        raise ValueError(
                            f"{index}-savolda qiyinlik noto'g'ri."
                        )

                    if (
                        not all([question, a, b, c, d])
                        or answer not in ["A", "B", "C", "D"]
                    ):
                        raise ValueError(
                            f"{index}-savolning ma'lumotlari noto'g'ri."
                        )

                    clean.append((
                        topic, item_level, question,
                        a, b, c, d, answer, explanation
                    ))

                con = connect()

                con.executemany("""
                    INSERT INTO pending_questions
                    (topic, level, question, a, b, c, d,
                     answer, explanation)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, clean)

                con.commit()
                con.close()

                return redirect("/admin/ai-review?generated=30")

            except ImportError:
                message = (
                    '<div class="error">'
                    'OpenAI kutubxonasi o‘rnatilmagan. '
                    'requirements.txt faylini tekshiring.'
                    '</div>'
                )

            except Exception as error:
                message = (
                    f'<div class="error">AI xatosi: {esc(error)}</div>'
                )

    body = f"""
        <h1>🤖 AI bilan 30 ta savol yaratish</h1>
        {message}

        <form method="POST">
            <h2>Mavzularni tanlang</h2>
            <div class="topic-list">
    """

    for topic in TOPICS:
        body += f"""
            <label class="topic-item">
                <input type="checkbox" name="topics"
                       value="{esc(topic)}">
                {esc(topic)}
            </label>
        """

    body += """
            </div>

            <h2>Qiyinlik darajasi</h2>
            <select name="level">
    """

    for level in LEVELS:
        body += (
            f'<option value="{esc(level)}">{esc(level)}</option>'
        )

    body += """
            </select>

            <div class="message">
                AI jami 30 ta savol yaratadi.
                Savollar avval tekshiruv ro‘yxatiga tushadi.
            </div>

            <button type="submit">🤖 30 ta savol yaratish</button>
        </form>

        <p><a href="/admin/panel">← Admin paneli</a></p>
    """

    return page("AI savol yaratish", body)


@app.route("/admin/ai-review", methods=["GET"])
def ai_review():
    if not admin_required():
        return redirect("/admin")

    con = connect()

    questions = con.execute("""
        SELECT * FROM pending_questions
        ORDER BY id ASC
    """).fetchall()

    con.close()

    message = ""

    if request.args.get("generated") == "30":
        message = (
            '<div class="message">'
            '30 ta savol yaratildi. Endi ularni tekshiring.'
            '</div>'
        )

    body = f"""
        <h1>📝 AI savollarini tekshirish</h1>
        {message}
        <p>Tekshiruvda: <b>{len(questions)}</b> ta savol</p>
    """

    if not questions:
        body += '<div class="message">Tekshiriladigan savollar yo‘q.</div>'

    for q in questions:
        body += f"""
            <div class="question">
                <h3>{esc(q["question"])}</h3>
                <p>
                    Mavzu: {esc(q["topic"])}
                    | Qiyinlik: {esc(q["level"])}
                </p>

                <p>A) {esc(q["a"])}</p>
                <p>B) {esc(q["b"])}</p>
                <p>C) {esc(q["c"])}</p>
                <p>D) {esc(q["d"])}</p>

                <p>To‘g‘ri javob:
                    <b>{esc(q["answer"])}</b>
                </p>

                <p>Izoh: {esc(q["explanation"])}</p>

                <form method="POST"
                      action="/admin/ai-review/{q['id']}/approve">
                    <button class="success" type="submit">
                        ✅ Tasdiqlash
                    </button>
                </form>

                <form method="POST"
                      action="/admin/ai-review/{q['id']}/reject">
                    <button class="danger" type="submit">
                        ❌ Rad etish
                    </button>
                </form>
            </div>
        """

    body += '<p><a href="/admin/panel">← Admin paneli</a></p>'

    return page("AI savollarini tekshirish", body)


@app.route(
    "/admin/ai-review/<int:question_id>/<action>",
    methods=["POST"]
)
def ai_review_action(question_id, action):
    if not admin_required():
        return redirect("/admin")

    if action not in ["approve", "reject"]:
        return redirect("/admin/ai-review")

    con = connect()

    question = con.execute("""
        SELECT * FROM pending_questions WHERE id=?
    """, (question_id,)).fetchone()

    if question:
        if action == "approve":
            con.execute("""
                INSERT INTO questions
                (topic, level, question, a, b, c, d,
                 answer, explanation)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                question["topic"],
                question["level"],
                question["question"],
                question["a"],
                question["b"],
                question["c"],
                question["d"],
                question["answer"],
                question["explanation"]
            ))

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
def delete_all_results():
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
        host="127.0.0.1",
        port=int(os.environ.get("PORT", 5000)),
        debug=False
    )