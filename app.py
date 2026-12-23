from flask import Flask, request, redirect, session, render_template_string
import sqlite3
import os
import random
import hmac
import json
import html

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "local-secret-key-change-before-publishing")
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = os.environ.get("RENDER") is not None

DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "database.db")
ADMIN_CODE = os.environ.get("ADMIN_CODE", "12345")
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


# ---------------------------------
# YORDAMCHI FUNKSIYALAR
# ---------------------------------

def esc(value):
    return html.escape(str(value), quote=True)


def connect():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    return con


def page(title, body):
    return render_template_string("""
    <!DOCTYPE html>
    <html lang="uz">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <title>{{ title }} | SuperAI TEST</title>
        <meta name="description" content="SuperAI TEST — bilimni sinash platformasi.">
        <style>
            * { box-sizing: border-box; }
            body {
                margin: 0;
                padding: 20px;
                background: #101827;
                color: #f1f5f9;
                font-family: Arial, sans-serif;
            }
            .container {
                max-width: 900px;
                margin: 30px auto;
                background: #1e293b;
                padding: 25px;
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
            input[type=checkbox] {
                width: auto;
                margin-right: 8px;
            }
            button, .btn {
                display: inline-block;
                background: #0284c7;
                color: white;
                padding: 12px 18px;
                border: 0;
                border-radius: 8px;
                cursor: pointer;
                text-decoration: none;
                font-size: 15px;
                margin: 5px 3px;
            }
            button:hover, .btn:hover { background: #0369a1; }
            .danger { background: #dc2626; }
            .danger:hover { background: #b91c1c; }
            .secondary { background: #475569; }
            .question {
                background: #0f172a;
                padding: 16px;
                margin: 14px 0;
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
                margin-bottom: 20px;
            }
            .topic-item {
                background: #0f172a;
                padding: 10px;
                border-radius: 8px;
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
                padding: 10px;
                text-align: left;
            }
            th { background: #0f172a; }
            .muted { color: #cbd5e1; }
            a { color: #7dd3fc; }
            label { line-height: 1.5; }
            @media(max-width:600px) {
                body { padding: 8px; }
                .container { padding: 16px; margin: 10px auto; }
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
    return session.get("is_admin") is True


def get_topics_setting(value):
    try:
        result = json.loads(value)
        if isinstance(result, list):
            valid = [topic for topic in result if topic in TOPICS]
            if valid:
                return valid
    except (ValueError, TypeError):
        pass

    if value in TOPICS:
        return [value]

    return ["Matematika"]


def get_settings():
    con = connect()
    row = con.execute("SELECT * FROM settings WHERE id=1").fetchone()
    con.close()

    if row is None:
        return {
            "topic": json.dumps(["Matematika"], ensure_ascii=False),
            "level": "Oson",
            "amount": TEST_AMOUNT
        }

    return row


# ---------------------------------
# MA'LUMOTLAR BAZASI
# ---------------------------------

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


def init_db():
    con = connect()
    cur = con.cursor()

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

    # Testlar doimo 30 ta bo'lishi uchun sozlamani yangilaymiz.
    cur.execute("UPDATE settings SET amount=? WHERE id=1", (TEST_AMOUNT,))

    count = cur.execute("SELECT COUNT(*) FROM questions").fetchone()[0]

    if count == 0:
        cur.executemany("""
            INSERT INTO questions
            (topic, level, question, a, b, c, d, answer)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, SAMPLE_QUESTIONS)

    con.commit()
    con.close()


# ---------------------------------
# ROBOTS.TXT VA SITEMAP
# ---------------------------------

@app.route("/robots.txt")
def robots():
    return (
        "User-agent: *\n"
        "Allow: /\n"
        "Disallow: /admin\n"
        "Disallow: /start\n"
        "Disallow: /test\n"
        "Disallow: /submit\n"
        "Sitemap: https://superai-test.onrender.com/sitemap.xml\n"
    ), 200, {"Content-Type": "text/plain; charset=utf-8"}


@app.route("/sitemap.xml")
def sitemap():
    xml = """<?xml version="1.0" encoding="UTF-8"?>
    <urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
        <url>
            <loc>https://superai-test.onrender.com/</loc>
        </url>
    </urlset>
    """
    return xml, 200, {"Content-Type": "application/xml; charset=utf-8"}


# ---------------------------------
# O'QUVCHI BOSH SAHIFASI
# ---------------------------------

@app.route("/")
def home():
    message = ""

    if request.args.get("error") == "few":
        available = request.args.get("available", "0")
        message = (
            '<div class="error">Hozir tanlangan mavzu va darajada '
            f'<b>{esc(available)}</b> ta savol bor. Test uchun 30 ta savol kerak. '
            'Admin ko‘proq savol qo‘shishi kerak.</div>'
        )

    elif request.args.get("error") == "name":
        message = '<div class="error">Iltimos, ismingizni kiriting.</div>'

    body = f"""
        <h1>🤖 SuperAI TEST</h1>
        <p class="muted">Bilimingizni sinab ko‘ring!</p>
        {message}

        <form action="/start" method="POST">
            <label>Ismingiz:</label>
            <input type="text" name="username" maxlength="40"
                   placeholder="Ismingizni yozing" required>
            <button type="submit">Testni boshlash</button>
        </form>

        <hr>
        <p><a href="/admin">⚙️ Admin paneliga kirish</a></p>
    """
    return page("Bosh sahifa", body)


# ---------------------------------
# TESTNI BOSHLASH
# ---------------------------------

@app.route("/start", methods=["POST"])
def start():
    username = request.form.get("username", "").strip()

    if not username:
        return redirect("/?error=name")

    if len(username) > 40:
        username = username[:40]

    settings = get_settings()
    selected_topics = get_topics_setting(settings["topic"])
    level = settings["level"]

    placeholders = ",".join("?" for _ in selected_topics)

    con = connect()
    rows = con.execute(
        f"""
        SELECT * FROM questions
        WHERE topic IN ({placeholders}) AND level=?
        """,
        (*selected_topics, level)
    ).fetchall()
    con.close()

    if len(rows) < TEST_AMOUNT:
        return redirect(f"/?error=few&available={len(rows)}")

    chosen = random.sample(rows, TEST_AMOUNT)

    session["student_name"] = username
    session["test_topics"] = selected_topics
    session["test_question_ids"] = [row["id"] for row in chosen]

    return redirect("/test")


# ---------------------------------
# TEST SAHIFASI
# ---------------------------------

@app.route("/test")
def test():
    question_ids = session.get("test_question_ids")

    if not question_ids:
        return redirect("/")

    placeholders = ",".join("?" for _ in question_ids)

    con = connect()
    rows = con.execute(
        f"SELECT * FROM questions WHERE id IN ({placeholders})",
        tuple(question_ids)
    ).fetchall()
    con.close()

    row_map = {row["id"]: row for row in rows}
    ordered_rows = [row_map[qid] for qid in question_ids if qid in row_map]

    if len(ordered_rows) != TEST_AMOUNT:
        session.pop("test_question_ids", None)
        return redirect("/")

    body = f"""
        <h1>📝 Test</h1>
        <p>O‘quvchi: <b>{esc(session.get("student_name", ""))}</b></p>
        <p class="muted">Savollar soni: 30 ta</p>
        <form action="/submit" method="POST">
    """

    for index, row in enumerate(ordered_rows, start=1):
        qid = row["id"]

        body += f"""
        <div class="question">
            <h3>{index}. {esc(row["question"])}</h3>
            <label class="option">
                <input type="radio" name="q_{qid}" value="A" required>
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
    """

    return page("Test", body)


# ---------------------------------
# TEST NATIJASINI HISOBLASH
# ---------------------------------

@app.route("/submit", methods=["POST"])
def submit():
    question_ids = session.get("test_question_ids")

    if not question_ids:
        return redirect("/")

    placeholders = ",".join("?" for _ in question_ids)

    con = connect()
    rows = con.execute(
        f"SELECT * FROM questions WHERE id IN ({placeholders})",
        tuple(question_ids)
    ).fetchall()

    row_map = {row["id"]: row for row in rows}
    ordered_rows = [row_map[qid] for qid in question_ids if qid in row_map]

    if len(ordered_rows) != TEST_AMOUNT:
        con.close()
        session.pop("test_question_ids", None)
        return redirect("/")

    score = 0

    for row in ordered_rows:
        chosen_answer = request.form.get(f'q_{row["id"]}', "")
        if chosen_answer == row["answer"]:
            score += 1

    username = session.get("student_name", "O‘quvchi")
    topics = session.get("test_topics", ["Matematika"])
    topic_text = ", ".join(topics)

    con.execute("""
        INSERT INTO results (username, topic, score, total)
        VALUES (?, ?, ?, ?)
    """, (username, topic_text, score, TEST_AMOUNT))

    con.commit()
    con.close()

    session.pop("test_question_ids", None)
    session.pop("test_topics", None)
    session.pop("student_name", None)

    percent = round(score / TEST_AMOUNT * 100)

    body = f"""
        <h1>🏆 Test yakunlandi!</h1>
        <h2>{esc(username)}</h2>
        <div class="message">
            <h2>Natijangiz: {score} / {TEST_AMOUNT}</h2>
            <h2>{percent}%</h2>
        </div>
        <p>To‘g‘ri javoblar: {score}</p>
        <p>Noto‘g‘ri javoblar: {TEST_AMOUNT - score}</p>
        <a class="btn" href="/">Bosh sahifaga qaytish</a>
    """

    return page("Natija", body)


# ---------------------------------
# ADMIN LOGIN
# ---------------------------------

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
        else:
            error = '<div class="error">Admin kodi noto‘g‘ri!</div>'

    body = f"""
        <h1>🔐 Admin paneliga kirish</h1>
        {error}
        <form method="POST">
            <label>Admin kodi:</label>
            <input type="password" name="code" placeholder="Admin kodini kiriting" required>
            <button type="submit">Kirish</button>
        </form>
        <a href="/">Bosh sahifaga qaytish</a>
    """

    return page("Admin kirish", body)


@app.route("/admin/logout")
def admin_logout():
    session.pop("is_admin", None)
    return redirect("/")


# ---------------------------------
# ADMIN PANEL
# ---------------------------------

@app.route("/admin/panel")
def admin_panel():
    if not admin_required():
        return redirect("/admin")

    con = connect()

    question_count = con.execute(
        "SELECT COUNT(*) FROM questions"
    ).fetchone()[0]

    result_count = con.execute(
        "SELECT COUNT(*) FROM results"
    ).fetchone()[0]

    results = con.execute("""
        SELECT * FROM results
        ORDER BY id DESC
        LIMIT 100
    """).fetchall()

    con.close()

    body = f"""
        <h1>⚙️ Admin paneli</h1>

        <div class="message">
            <p>📚 Jami savollar: <b>{question_count}</b></p>
            <p>📊 Jami natijalar: <b>{result_count}</b></p>
        </div>

        <p>
            <a class="btn" href="/admin/settings">Mavzu va darajani tanlash</a>
            <a class="btn" href="/admin/add-question">Savol qo‘shish</a>
            <a class="btn secondary" href="/admin/logout">Chiqish</a>
        </p>

        <h2>📊 O‘quvchilar natijalari</h2>
    """

    if results:
        body += """
        <table>
            <tr>
                <th>Ism</th>
                <th>Mavzu</th>
                <th>Natija</th>
                <th>Sana</th>
                <th>Amal</th>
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
                          onsubmit="return confirm('Bu natijani o‘chirasizmi?')">
                        <button class="danger" type="submit">O‘chirish</button>
                    </form>
                </td>
            </tr>
            """

        body += "</table>"

        body += """
        <form method="POST" action="/admin/delete-results"
              onsubmit="return confirm('BARCHA natijalar o‘chirilsinmi?')">
            <button class="danger" type="submit">Barcha natijalarni o‘chirish</button>
        </form>
        """
    else:
        body += "<p>Hozircha natijalar yo‘q.</p>"

    body += "<p><a href='/'>Sayt bosh sahifasi</a></p>"

    return page("Admin paneli", body)


# ---------------------------------
# ADMIN: MAVZU VA DARAJANI SOZLASH
# ---------------------------------

@app.route("/admin/settings", methods=["GET", "POST"])
def admin_settings():
    if not admin_required():
        return redirect("/admin")

    message = ""

    if request.method == "POST":
        selected_topics = request.form.getlist("topics")
        selected_topics = [t for t in selected_topics if t in TOPICS]
        level = request.form.get("level", "Oson")

        if not selected_topics:
            message = '<div class="error">Kamida bitta mavzuni tanlang!</div>'
        elif level not in LEVELS:
            message = '<div class="error">Qiyinlik darajasi noto‘g‘ri.</div>'
        else:
            con = connect()
            con.execute("""
                UPDATE settings
                SET topic=?, level=?, amount=?
                WHERE id=1
            """, (
                json.dumps(selected_topics, ensure_ascii=False),
                level,
                TEST_AMOUNT
            ))
            con.commit()
            con.close()

            message = '<div class="message">Sozlamalar saqlandi!</div>'

    settings = get_settings()
    current_topics = get_topics_setting(settings["topic"])
    current_level = settings["level"]

    body = f"""
        <h1>🛠 Test sozlamalari</h1>
        {message}
        <form method="POST">
            <h2>Mavzularni tanlang</h2>
            <p class="muted">Bir nechta mavzuni tanlash mumkin.</p>
            <div class="topic-list">
    """

    for topic in TOPICS:
        checked = "checked" if topic in current_topics else ""
        body += f"""
            <label class="topic-item">
                <input type="checkbox" name="topics"
                       value="{esc(topic)}" {checked}>
                {esc(topic)}
            </label>
        """

    body += """
            </div>
            <h2>Qiyinlik darajasi</h2>
            <select name="level">
    """

    for level in LEVELS:
        selected = "selected" if level == current_level else ""
        body += f'<option value="{esc(level)}" {selected}>{esc(level)}</option>'

    body += f"""
            </select>

            <div class="message">
                Har bir test: <b>{TEST_AMOUNT} ta savol</b>.
                Savollar sonini o‘zgartirib bo‘lmaydi.
            </div>

            <button type="submit">Sozlamalarni saqlash</button>
        </form>

        <p><a href="/admin/panel">← Admin paneliga qaytish</a></p>
    """

    return page("Test sozlamalari", body)


# ---------------------------------
# ADMIN: SAVOL QO'SHISH
# ---------------------------------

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

        if (
            topic not in TOPICS
            or level not in LEVELS
            or not question
            or not a or not b or not c or not d
            or answer not in ["A", "B", "C", "D"]
        ):
            message = '<div class="error">Barcha maydonlarni to‘g‘ri to‘ldiring.</div>'
        else:
            con = connect()
            con.execute("""
                INSERT INTO questions
                (topic, level, question, a, b, c, d, answer)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (topic, level, question, a, b, c, d, answer))
            con.commit()
            con.close()

            message = '<div class="message">Savol muvaffaqiyatli qo‘shildi!</div>'

    body = f"""
        <h1>➕ Savol qo‘shish</h1>
        {message}

        <form method="POST">
            <label>Mavzu:</label>
            <select name="topic" required>
    """

    for topic in TOPICS:
        body += f'<option value="{esc(topic)}">{esc(topic)}</option>'

    body += """
            </select>

            <label>Qiyinlik darajasi:</label>
            <select name="level" required>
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
            <select name="answer" required>
                <option value="A">A</option>
                <option value="B">B</option>
                <option value="C">C</option>
                <option value="D">D</option>
            </select>

            <button type="submit">Savolni saqlash</button>
        </form>

        <p><a href="/admin/panel">← Admin paneliga qaytish</a></p>
    """

    return page("Savol qo‘shish", body)


# ---------------------------------
# ADMIN: NATIJANI O'CHIRISH
# ---------------------------------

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


# ---------------------------------
# DASTURNI ISHGA TUSHIRISH
# ---------------------------------

init_db()

if __name__ == "__main__":
    app.run(debug=False)