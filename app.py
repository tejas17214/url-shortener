import random
import sqlite3
import string
import io
import segno
from flask import Flask, Response, request, redirect, abort, render_template
from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse

app = Flask(__name__)
DB = "urls.db"
EXPIRY = {
    "1h": timedelta(hours=1),
    "1d": timedelta(days=1),
    "7d": timedelta(days=7),
}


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
    cols = [r["name"] for r in conn.execute("PRAGMA table_info(urls)")]
    if "expires_at" not in cols:
        conn.execute("ALTER TABLE urls ADD COLUMN expires_at TEXT")
    conn.commit()
    conn.close()


@app.route("/")
def home():
    return render_template("index.html")


def make_code(length=6):
    chars = string.ascii_letters + string.digits
    return "".join(random.choice(chars) for _ in range(length))

def valid_url(url, own_host):
    if len(url) > 2048 or any(c.isspace() for c in url):
        return False, "That doesn't look like a valid URL"
    parts = urlparse(url)
    if parts.scheme not in ("http", "https") or not parts.netloc:
        return False, "Give a URL starting with http:// or https://"
    if parts.netloc.lower() == own_host.lower():
        return False, "You can't shorten a link to this site itself"
    return True, ""

@app.route("/shorten")
def shorten():
    long_url = request.args.get("url", "")
    alias = request.args.get("alias", "").strip()
    expires = request.args.get("expires", "")
    ok, msg = valid_url(long_url, request.host)
    if not ok:
        return render_template("error.html", message=msg), 400
    expires_at = None
    if expires:
        expires_at = (datetime.now(timezone.utc) + EXPIRY[expires]).isoformat()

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
                "INSERT INTO urls (code, long_url, expires_at) VALUES (?, ?, ?)",
                (code, long_url, expires_at),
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

def is_expired(expires_at):
    if not expires_at:
        return False
    return datetime.now(timezone.utc) > datetime.fromisoformat(expires_at)

@app.route("/<code>")
def follow(code):
    conn = get_db()
    row = conn.execute(
        "SELECT long_url, expires_at FROM urls WHERE code = ?", (code,)
    ).fetchone()
    if row is None:
        conn.close()
        abort(404)
    if is_expired(row["expires_at"]):
        conn.close()
        return render_template("error.html", message="This link has expired"), 410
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
        expires_iso=row["expires_at"],
        expires_at=row["expires_at"][:16].replace("T", " ") + " UTC" if row["expires_at"] else None,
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
