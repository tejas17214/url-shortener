# URL Shortener

A small URL shortener built with Flask and SQLite. Paste a long link, get a short one, and see how many times it's been clicked.

## Features

- Shorten any http/https URL into a 6-character code
- Custom aliases (e.g. `/my-link`) with validation and duplicate checks
- Optional link expiry (1 hour, 1 day or 7 days)
- QR code for every short link, with SVG download
- Click counting and a stats page for each link
- URL validation: rejects malformed, overly long or self-referencing links
- Responsive dark UI with a one-click Copy button
- Styled error and 404 pages

## Tech stack

Python, Flask, SQLite, Jinja2 templates, plain HTML/CSS

## Run it locally

```bash
git clone https://github.com/tejas17214/url-shortener.git
cd url-shortener
python -m venv venv
venv\Scripts\activate        # macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
python app.py
```

Then open http://127.0.0.1:5000

## How it works

- `POST`-free design: the form sends a `GET` request to `/shorten?url=...&alias=...`
- Each link is a row in an SQLite table with a unique `code`
- Visiting `/<code>` looks up the row, increments `clicks`, and redirects
- A `UNIQUE` constraint on `code` prevents duplicates

## Screenshots

![Home page](screenshots/home.png)
![Result page](screenshots/result.png)
![Stats page](screenshots/stats.png)