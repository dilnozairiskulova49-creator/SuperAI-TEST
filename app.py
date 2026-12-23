
from flask import Flask, request, redirect, session, Response
from markupsafe import Markup, escape
import sqlite3
import os
import random
import hmac

app = Flask(__name__)

app.secret_key = os.environ.get(
    "SECRET_KEY",
    "superai-test-change-this-secret-key"
)

app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = True

DB = "database.db"
ADMIN_CODE = os.environ.get("ADMIN_CODE", "12345")

SITE_URL = "https://superai-test.onrender.com"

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

SAMPLE_QUESTIONS = [
    ("Matematika", "Oson", "25 + 15 nechaga teng?", "30", "40", "45", "50", "B"),
    ("Matematika", "Oson", "9 × 7 nechaga teng?", "56", "63", "72", "81", "B"),
    ("Matematika", "O‘rta", "144 : 12 nechaga teng?", "10", "11", "12", "13", "C"),
    ("Matematika", "O‘rta", "125 + 275 nechaga teng?", "300", "350", "400", "450", "C"),
    ("Matematika", "Qiyin", "15 × 12 + 20 nechaga teng?", "180", "190", "200", "210", "C"),

    ("EKUB", "Oson", "12 va 18 sonlarining EKUBini toping.", "3", "6", "9", "12", "B"),
    ("EKUB", "Oson", "8 va 12 sonlarining EKUBi nechaga teng?", "2", "4", "6", "8", "B"),
    ("EKUB", "O‘rta", "24 va 36 sonlarining EKUBini toping.", "6", "8", "12", "18", "C"),
    ("EKUB", "O‘rta", "30 va 45 sonlarining EKUBi nechaga teng?", "5", "10", "15", "20", "C"),
    ("EKUB", "Qiyin", "48 va 72 sonlarining EKUBini toping.", "12", "18", "24", "36", "C"),

    ("EKUK", "Oson", "4 va 6 sonlarining EKUKini toping.", "8", "10", "12", "24", "C"),
    ("EKUK", "Oson", "3 va 5 sonlarining EKUKi nechaga teng?", "8", "10", "15", "20", "C"),
    ("EKUK", "O‘rta", "12 va 18 sonlarining EKUKini toping.", "24", "30", "36", "48", "C"),
    ("EKUK", "O‘rta", "8 va 10 sonlarining EKUKi nechaga teng?", "20", "30", "40", "80", "C"),
    ("EKUK", "Qiyin", "15 va 20 sonlarining EKUKini toping.", "30", "40", "50", "60", "D"),

    ("Informatika", "Oson", "Kompyuterning miyasi deb qaysi qurilma ataladi?", "Monitor", "Protsessor", "Sichqoncha", "Klaviatura", "B"),
    ("Ingliz tili", "Oson", "'Apple' so‘zining tarjimasi nima?", "Olma", "Kitob", "Uy", "Maktab", "A"),
    ("Tabiiy fanlar", "Oson", "Yerning tabiiy yo‘ldoshi nima?", "Quyosh", "Mars", "Oy", "Yulduz", "C")
]

STYLE = """
<style>
* {
    box-sizing: border-box;
}

body {
    background: #101827;
    color: white;
    font-family: Arial, sans-serif;
    margin: 0;
    padding: 20px;
}

.container {
    background: #1e293b;
    max-width: 750px;
    margin: 35px auto;
    padding: 28px;
    border-radius: 16px;
    box-shadow: 0 8px 30px rgba(0,0,0,0.2);
}

h1, h2 {
    text-align: center;
}

input, select, textarea {
    width: 100%;
    padding: 12px;
    margin: 8px 0 15px;
    border: 1px solid #475569;
    border-radius: 8px;
    background: #0f172a;
    color: white;
}

input[type=radio] {
    width: auto;
    margin-right: 8px;
}

textarea {
    min-height: 90px;
}

button, .btn {
    display: inline-block;
    background: #00aeca;
    color: white;
    padding: 12px 18px;
    border: none;
    border-radius: 8px;
    cursor: pointer;
    text-decoration: none;
    margin: 5px 3px;
    font-weight: bold;
}

button:hover, .btn:hover {
    background: #008da5;
}

.admin-link {
    color: #facc15;
    text-decoration: none;
}

.card {
    background: #263449;
    padding: 16px;
    border-radius: 10px;
    margin: 12px 0;
}

.option {
    display: block;
    margin: 12px 0;
}

table {
    width: 100%;
    border-collapse: collapse;
    margin-top: 15px;
}

td, th {
    border: 1px solid #475569;
    padding: 9px;
    text-align: left;
}

.small {
    color: #cbd5e1;
    font-size: 14px;
}

.error {
    color: #fca5a5;
}

.success {
    color: #86efac;
}

a {
    overflow-wrap: anywhere;
}

@media(max-width: 600px) {
    body {
        padding: 8px;
    }

    .container {
        margin: 12px auto;
        padding: 18px;
    }

    table {
        font-size: 12px;
    }

    td, th {
        padding: 5px;
    }
}
</style>
"""


def connect():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    return con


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
        INSERT OR IGNORE INTO settings
        (id, topic, level, amount)
        VALUES (1, 'Matematika', 'Oson', 5)
    """)

    for q in SAMPLE_QUESTIONS:
        exists = cur.execute(
            "SELECT id FROM questions WHERE topic=? AND question=?",
            (q[0], q[2])
        ).fetchone()

        if not exists:
            cur.execute("""
                INSERT INTO questions
                (topic, level, question, a, b, c, d, answer)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, q)

    con.commit()
    con.close()


def page(title, body, description=None):
    if description is None:
        description = (
            "SuperAI TEST — matematika, informatika va "
            "boshqa fanlardan onlayn bilim sinovi."
        )

    noindex = request.path.startswith("/admin") or request.path in (
        "/start", "/submit"
    )

    robots = "noindex, nofollow" if noindex else "index, follow"
    canonical = SITE_URL + request.path

    html = """
    <!DOCTYPE html>
    <html lang="uz">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport"
              content="width=device-width, initial-scale=1">

        <title>{{ title }}</title>

        <meta name="description" content="{{ description }}">
        <meta name="robots" content="{{ robots }}">
        <link rel="canonical" href="{{ canonical }}">

        <meta property="og:title" content="{{ title }}">
        <meta property="og:description" content="{{ description }}">
        <meta property="og:url" content="{{ canonical }}">
        <meta property="og:type" content="website">

        <meta name="theme-color" content="#101827">

        """ + STYLE + """
    </head>
    <body>
        {{ body|safe }}
    </body>
    </html>
    """

    return app.response_class(
        response=__import__("flask").render_template_string(
            html,
            title=title,
            description=description,
            robots=robots,
            canonical=canonical,
            body=Markup(body)
        ),
        status=200,
        mimetype="text/html"
    )


def admin_required():
    return session.get("admin") is True


@app.route("/")
def home():
    body = """
    <div class="container" style="max-width:430px;text-align:center">
        <h1>🤖 SuperAI TEST</h1>

        <h3>Bilimingizni sinab ko‘ring!</h3>

        <p class="small">
            Matematika, informatika va boshqa fanlardan
            onlayn testlar.
        </p>

        <form action="/start" method="POST">
            <input
                name="name"
                maxlength="40"
                placeholder="Ismingizni kiriting"
                required
            >

            <button type="submit" style="width:100%">
                Testni boshlash
            </button>
        </form>

        <hr style="border-color:#475569;margin:25px 0">

        <a class="admin-link" href="/admin">
            🔐 Admin panelga kirish
        </a>

        <p class="small" style="margin-top:25px">
            SuperAI TEST © 2026
        </p>
    </div>
    """

    return page(
        "SuperAI TEST — Onlayn bilim sinovi",
        body,
        "SuperAI TEST — matematika, informatika va boshqa "
        "fanlardan onlayn testlar. Bilimingizni sinab ko‘ring!"
    )


@app.route("/robots.txt")
def robots():
    content = f"""User-agent: *
Allow: /
Disallow: /admin
Disallow: /start
Disallow: /submit

Sitemap: {SITE_URL}/sitemap.xml
"""
    return Response(content, mimetype="text/plain")


@app.route("/sitemap.xml")
def sitemap():
    content = f"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
    <url>
        <loc>{SITE_URL}/</loc>
        <changefreq>weekly</changefreq>
        <priority>1.0</priority>
    </url>
</urlset>
"""
    return Response(content, mimetype="application/xml")


@app.route("/start", methods=["POST"])
def start():
    name = request.form.get("name", "").strip()

    if not name or len(name) > 40:
        return page(
            "Xatolik",
            """
            <div class="container">
                <h2 class="error">Ism noto‘g‘ri kiritildi!</h2>
                <a class="btn" href="/">Orqaga</a>
            </div>
            """
        )

    con = connect()

    settings = con.execute(
        "SELECT * FROM settings WHERE id=1"
    ).fetchone()

    if not settings:
        con.close()
        return page(
            "Xatolik",
            """
            <div class="container">
                <h2>Test sozlamalari topilmadi.</h2>
                <a class="btn" href="/">Bosh sahifa</a>
            </div>
            """
        )

    rows = con.execute("""
        SELECT * FROM questions
        WHERE topic=? AND level=?
    """, (settings["topic"], settings["level"])).fetchall()

    con.close()

    if not rows:
        return page(
            "Savollar yo‘q",
            """
            <div class="container">
                <h2 class="error">
                    Bu mavzu va darajada savollar yo‘q!
                </h2>
                <p>Admin yangi savollar qo‘shishi kerak.</p>
                <a class="btn" href="/">Bosh sahifa</a>
            </div>
            """
        )

    selected = random.sample(
        rows,
        min(settings["amount"], len(rows))
    )

    session["student_name"] = name
    session["test_topic"] = settings["topic"]
    session["test_questions"] = [q["id"] for q in selected]

    body = f"""
    <div class="container">
        <h1>📝 SuperAI TEST</h1>

        <p><b>O‘quvchi:</b> {escape(name)}</p>
        <p><b>Mavzu:</b> {escape(settings['topic'])}</p>
        <p><b>Savollar:</b> {len(selected)} ta</p>

        <form action="/submit" method="POST">
    """

    for i, q in enumerate(selected, 1):
        body += f"""
        <div class="card">
            <h3>{i}. {escape(q['question'])}</h3>

            <label class="option">
                <input type="radio"
                       name="q_{q['id']}"
                       value="A"
                       required>
                A) {escape(q['a'])}
            </label>

            <label class="option">
                <input type="radio"
                       name="q_{q['id']}"
                       value="B">
                B) {escape(q['b'])}
            </label>

            <label class="option">
                <input type="radio"
                       name="q_{q['id']}"
                       value="C">
                C) {escape(q['c'])}
            </label>

            <label class="option">
                <input type="radio"
                       name="q_{q['id']}"
                       value="D">
                D) {escape(q['d'])}
            </label>
        </div>
        """

    body += """
            <button type="submit" style="width:100%">
                Javoblarni yuborish
            </button>
        </form>
    </div>
    """

    return page("Test ishlash — SuperAI TEST", body)


@app.route("/submit", methods=["POST"])
def submit():
    name = session.get("student_name")
    topic = session.get("test_topic")
    question_ids = session.get("test_questions")

    if not name or not topic or not question_ids:
        return redirect("/")

    if len(question_ids) > 30:
        return redirect("/")

    con = connect()

    placeholders = ",".join("?" for _ in question_ids)

    questions = con.execute(
        f"SELECT * FROM questions WHERE id IN ({placeholders})",
        question_ids
    ).fetchall()

    score = 0
    total = len(question_ids)

    if len(questions) != total:
        con.close()
        session.clear()
        return redirect("/")

    for q in questions:
        answer = request.form.get(f"q_{q['id']}", "")

        if answer == q["answer"]:
            score += 1

    con.execute("""
        INSERT INTO results
        (username, topic, score, total)
        VALUES (?, ?, ?, ?)
    """, (name, topic, score, total))

    con.commit()
    con.close()

    session.pop("student_name", None)
    session.pop("test_topic", None)
    session.pop("test_questions", None)

    percent = round(score / total * 100) if total else 0

    body = f"""
    <div class="container" style="text-align:center">
        <h1>🎉 Test yakunlandi!</h1>

        <h2>{escape(name)}</h2>

        <h2>Natija: {score} / {total}</h2>

        <p class="success">
            To‘g‘ri javoblar: {score} ta
        </p>

        <p>Foiz: {percent}%</p>

        <a class="btn" href="/">
            Bosh sahifaga qaytish
        </a>
    </div>
    """

    return page("Test natijasi — SuperAI TEST", body)


@app.route("/admin", methods=["GET", "POST"])
def admin():
    if admin_required():
        return redirect("/admin/panel")

    error = ""

    if request.method == "POST":
        code = request.form.get("code", "")

        if hmac.compare_digest(code, ADMIN_CODE):
            session["admin"] = True
            return redirect("/admin/panel")

        error = '<p class="error">Admin kodi noto‘g‘ri!</p>'

    body = f"""
    <div class="container" style="max-width:420px">
        <h1>🔐 Admin kirish</h1>

        {error}

        <form method="POST">
            <input
                type="password"
                name="code"
                placeholder="Admin kodini kiriting"
                required
            >

            <button type="submit" style="width:100%">
                Kirish
            </button>
        </form>

        <p style="text-align:center">
            <a class="admin-link" href="/">
                Bosh sahifaga qaytish
            </a>
        </p>
    </div>
    """

    return page("Admin kirish — SuperAI TEST", body)


@app.route("/admin/panel")
def admin_panel():
    if not admin_required():
        return redirect("/admin")

    con = connect()

    count_questions = con.execute(
        "SELECT COUNT(*) FROM questions"
    ).fetchone()[0]

    count_results = con.execute(
        "SELECT COUNT(*) FROM results"
    ).fetchone()[0]

    results = con.execute("""
        SELECT * FROM results
        ORDER BY id DESC
        LIMIT 30
    """).fetchall()

    settings = con.execute(
        "SELECT * FROM settings WHERE id=1"
    ).fetchone()

    con.close()

    body = f"""
    <div class="container">
        <h1>⚙️ Admin panel</h1>

        <div class="card">
            <h3>📊 Statistika</h3>

            <p>Jami savollar: <b>{count_questions}</b></p>

            <p>Topshirilgan testlar:
                <b>{count_results}</b>
            </p>
        </div>

        <div class="card">
            <h3>Hozirgi test sozlamalari</h3>

            <p>Mavzu: {escape(settings['topic'])}</p>
            <p>Daraja: {escape(settings['level'])}</p>
            <p>Savollar soni: {settings['amount']}</p>
        </div>

        <a class="btn" href="/admin/settings">
            ⚙️ Test sozlamalari
        </a>

        <a class="btn" href="/admin/add">
            ➕ Savol qo‘shish
        </a>

        <h2>O‘quvchilar natijalari</h2>

        <table>
            <tr>
                <th>Ism</th>
                <th>Mavzu</th>
                <th>Natija</th>
                <th>Sana</th>
            </tr>
    """

    for r in results:
        body += f"""
            <tr>
                <td>{escape(r['username'])}</td>
                <td>{escape(r['topic'])}</td>
                <td>{r['score']} / {r['total']}</td>
                <td>{escape(r['created_at'])}</td>
            </tr>
        """

    body += """
        </table>

        <p style="margin-top:25px">
            <a class="btn" href="/admin/logout">
                Chiqish
            </a>

            <a class="btn" href="/">
                Bosh sahifa
            </a>
        </p>
    </div>
    """

    return page("Admin panel — SuperAI TEST", body)


@app.route("/admin/settings", methods=["GET", "POST"])
def admin_settings():
    if not admin_required():
        return redirect("/admin")

    error = ""

    con = connect()

    if request.method == "POST":
        topic = request.form.get("topic", "")
        level = request.form.get("level", "")
        amount_text = request.form.get("amount", "5")

        try:
            amount = int(amount_text)
        except ValueError:
            amount = 0

        if topic in TOPICS and level in LEVELS and 1 <= amount <= 30:
            con.execute("""
                UPDATE settings
                SET topic=?, level=?, amount=?
                WHERE id=1
            """, (topic, level, amount))

            con.commit()
            con.close()

            return redirect("/admin/panel")

        error = "Ma’lumotlarni to‘g‘ri kiriting."

    settings = con.execute(
        "SELECT * FROM settings WHERE id=1"
    ).fetchone()

    con.close()

    topic_options = ""

    for t in TOPICS:
        selected = "selected" if t == settings["topic"] else ""

        topic_options += (
            f'<option value="{escape(t)}" {selected}>'
            f'{escape(t)}</option>'
        )

    level_options = ""

    for level in LEVELS:
        selected = "selected" if level == settings["level"] else ""

        level_options += (
            f'<option value="{escape(level)}" {selected}>'
            f'{escape(level)}</option>'
        )

    body = f"""
    <div class="container">
        <h1>⚙️ Test sozlamalari</h1>

        <p class="error">{escape(error)}</p>

        <form method="POST">
            <label>Test mavzusi:</label>

            <select name="topic">
                {topic_options}
            </select>

            <label>Qiyinlik darajasi:</label>

            <select name="level">
                {level_options}
            </select>

            <label>Savollar soni (1–30):</label>

            <input
                type="number"
                name="amount"
                min="1"
                max="30"
                value="{settings['amount']}"
                required
            >

            <button type="submit">
                Saqlash
            </button>
        </form>

        <a class="btn" href="/admin/panel">
            Orqaga
        </a>
    </div>
    """

    return page("Test sozlamalari — SuperAI TEST", body)


@app.route("/admin/add", methods=["GET", "POST"])
def admin_add():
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

        answer = request.form.get("answer", "")

        if (
            topic in TOPICS
            and level in LEVELS
            and question
            and a and b and c and d
            and answer in ["A", "B", "C", "D"]
        ):
            con = connect()

            con.execute("""
                INSERT INTO questions
                (topic, level, question, a, b, c, d, answer)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (topic, level, question, a, b, c, d, answer))

            con.commit()
            con.close()

            message = """
            <p class="success">
                Savol muvaffaqiyatli qo‘shildi!
            </p>
            """
        else:
            message = """
            <p class="error">
                Barcha maydonlarni to‘ldiring!
            </p>
            """

    topic_options = "".join(
        f'<option value="{escape(t)}">{escape(t)}</option>'
        for t in TOPICS
    )

    level_options = "".join(
        f'<option value="{escape(l)}">{escape(l)}</option>'
        for l in LEVELS
    )

    body = f"""
    <div class="container">
        <h1>➕ Yangi savol qo‘shish</h1>

        {message}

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

            <button type="submit">
                Savolni saqlash
            </button>
        </form>

        <a class="btn" href="/admin/panel">
            Orqaga
        </a>
    </div>
    """

    return page("Savol qo‘shish — SuperAI TEST", body)


@app.route("/admin/logout")
def admin_logout():
    session.pop("admin", None)
    return redirect("/admin")


# Gunicorn ham bazani yaratishi uchun init_db modul yuklanganda bajariladi.
init_db()


if __name__ == "__main__":
    app.run(debug=False)
