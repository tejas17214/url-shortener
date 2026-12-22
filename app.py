import random
import sqlite3
import string
import io
import segno
from flask import Flask, Response, request, redirect, abort, render_template

app = Flask(__name__)
DB = "urls.db"


def get_db():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS urls (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            code TEXT UNIQUE NOT NULL,
            long_url TEXT NOT NULL,
            clicks INTEGER NOT NULL DEFAULT 0
        )
    """)
    conn.commit()
    conn.close()


@app.route("/")
def home():
    return render_template("index.html")


def make_code(length=6):
    chars = string.ascii_letters + string.digits
    return "".join(random.choice(chars) for _ in range(length))


@app.route("/shorten")
def shorten():
    long_url = request.args.get("url", "")
    alias = request.args.get("alias", "").strip()

    if not long_url.startswith(("http://", "https://")):
        return render_template("error.html", message="Give a URL starting with http:// or https://"), 400
    if alias and not all(c.isalnum() or c in "-_" for c in alias):
        return render_template("error.html", message="Use only letters, numbers, - and _"), 400
    if alias in ("shorten", "stats"):
        return render_template("error.html", message="That name is reserved"), 400

    conn = get_db()
    while True:
        code = alias or make_code()
        try:
            conn.execute(
                "INSERT INTO urls (code, long_url) VALUES (?, ?)",
                (code, long_url),
            )
            break
        except sqlite3.IntegrityError:
            if alias:
                conn.close()
                return render_template("error.html", message="That name is already taken"), 409
    conn.commit()
    conn.close()

    short_url = request.host_url + code
    return render_template("result.html", short_url=short_url, code=code)


@app.route("/<code>")
def follow(code):
    conn = get_db()
    row = conn.execute("SELECT long_url FROM urls WHERE code = ?", (code,)).fetchone()
    if row is None:
        conn.close()
        abort(404)
    conn.execute("UPDATE urls SET clicks = clicks + 1 WHERE code = ?", (code,))
    conn.commit()
    conn.close()
    return redirect(row["long_url"])

@app.route("/stats/<code>")
def stats(code):
    conn = get_db()
    row = conn.execute("SELECT * FROM urls WHERE code = ?", (code,)).fetchone()
    conn.close()
    if row is None:
        abort(404)
    return render_template(
        "stats.html",
        clicks=row["clicks"],
        long_url=row["long_url"],
        short_url=request.host_url + row["code"],
    )

@app.errorhandler(404)
def not_found(e):
    return render_template("error.html", message="That short link doesn't exist"), 404

@app.route("/qr/<code>")
def qr(code):
    conn = get_db()
    row = conn.execute("SELECT code FROM urls WHERE code = ?", (code,)).fetchone()
    conn.close()
    if row is None:
        abort(404)

    img = segno.make(request.host_url + code, error="m")
    buf = io.BytesIO()
    img.save(buf, kind="svg", scale=8, border=2, dark="#0b1020", light="#ffffff")
    return Response(buf.getvalue(), mimetype="image/svg+xml")

if __name__ == "__main__":
    init_db()
    app.run(debug=True)
