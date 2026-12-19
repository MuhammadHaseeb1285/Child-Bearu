"""Child Bearu: case records for a child care centre, stored in JSON files."""
import csv
import io
import os
import re
import secrets
from collections import Counter
from datetime import date, datetime, timedelta
from functools import wraps

from flask import Flask, abort, flash, g, redirect, render_template, request, send_file, send_from_directory, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

import reports
import store
from schema import TYPES, fields

store.setup()
app = Flask(__name__)

key_file = store.LIVE / "secret.key"
if not key_file.exists():
    key_file.write_text(secrets.token_hex(32))
app.config.update(SECRET_KEY=key_file.read_text(), MAX_CONTENT_LENGTH=5 * 1024 * 1024,
                  SESSION_COOKIE_SAMESITE="Lax", PERMANENT_SESSION_LIFETIME=timedelta(hours=8))

IMAGES = {b"\xff\xd8\xff": ".jpg", b"\x89PNG": ".png", b"RIFF": ".webp"}
failures = {}


# ---------- helpers ----------

def users():
    return store.load("users")


def find_user(username):
    return next((u for u in users() if u["username"].lower() == username.lower()), None)


def has_admin():
    return any(u["role"] == "admin" for u in users())


def children_by_id():
    return {c["id"]: c for c in store.load("child_registration")}


def when(kind, record):
    return (record.get(TYPES[kind]["date"]) or record.get("created_at") or "")[:10]


def pretty(value):
    try:
        return datetime.strptime(value[:10], "%Y-%m-%d").strftime("%d %b %Y")
    except (TypeError, ValueError):
        return value or ""


def show(field, record, kids):
    """A field as readable text."""
    value = record.get(field["name"])
    if field["type"] == "child":
        return kids.get(value, {}).get("child_name", "")
    if field["type"] == "children":
        return ", ".join(kids[i]["child_name"] for i in value or [] if i in kids)
    if field["type"] == "many":
        return ", ".join(value or [])
    if field["type"] == "date":
        return pretty(value)
    return "" if value is None else str(value)


def subject(kind, record, kids):
    """What a record is about, for lists and timelines."""
    if kind == "child_registration":
        return record["child_name"]
    if record.get("child_id") in kids:
        return kids[record["child_id"]]["child_name"]
    if kind == "group_sessions":
        return show({"name": "child_ids", "type": "children"}, record, kids)
    return record.get("family_name") or record.get("staff_role") or record.get("officer") or TYPES[kind]["title"]


def summary(kind, record):
    for name in ("session_details", "session_notes", "remarks", "psychological_history", "session_activity", "notes", "admission_location"):
        if record.get(name):
            return record[name]
    return ""


def activity(kids, child=None):
    """Every record, newest first; for one child when given."""
    items = []
    for kind in TYPES:
        for record in store.load(kind):
            if child is not None:
                mine = (record["id"] == child if kind == "child_registration"
                        else record.get("child_id") == child or child in (record.get("child_ids") or []))
                if not mine:
                    continue
            items.append({"kind": kind, "type": TYPES[kind], "id": record["id"], "date": when(kind, record),
                          "subject": subject(kind, record, kids), "summary": summary(kind, record), "record": record})
    return sorted(items, key=lambda i: (i["date"], i["record"].get("created_at", "")), reverse=True)


def read_form(kind, existing=None):
    """Validate the submitted form. Returns (values, errors)."""
    values, errors, kids = {}, {}, children_by_id()
    for field in fields(kind):
        name, kind_of, required = field["name"], field["type"], field["required"]
        if kind_of == "photo":
            upload = request.files.get(name)
            values[name] = (existing or {}).get(name)
            if upload and upload.filename:
                head = upload.stream.read(12)
                upload.stream.seek(0)
                suffix = next((ext for magic, ext in IMAGES.items() if head.startswith(magic)), None)
                if suffix:
                    values[name] = upload  # saved only once the whole form is valid
                else:
                    errors[name] = "Use a JPG, PNG or WEBP picture."
            continue
        if kind_of in ("many", "children"):
            chosen = request.form.getlist(name)
            if kind_of == "many":
                values[name] = [v for v in chosen if v in field["options"]]
            else:
                values[name] = [int(v) for v in chosen if v.isdigit() and int(v) in kids]
                if len(values[name]) < 2:
                    errors[name] = "Choose at least two children."
            continue
        raw = request.form.get(name, "").strip()
        values[name] = raw
        if not raw:
            if required:
                errors[name] = "This is needed."
            if kind_of in ("child", "number"):
                values[name] = None
        elif kind_of == "child":
            if raw.isdigit() and int(raw) in kids:
                values[name] = int(raw)
            else:
                errors[name] = "Choose a child from the list."
        elif kind_of == "number":
            if raw.isdigit() and int(raw) <= 30:
                values[name] = int(raw)
            else:
                errors[name] = "Enter a whole number from 0 to 30."
        elif kind_of == "date":
            try:
                if datetime.strptime(raw, "%Y-%m-%d").date() > date.today():
                    errors[name] = "The date cannot be in the future."
            except ValueError:
                errors[name] = "Enter a real date."
        elif kind_of == "choice" and raw not in field["options"]:
            errors[name] = "Choose from the list."
        elif len(raw) > (1000 if kind_of == "long" else 120):
            errors[name] = "This is too long."
    return values, errors


def keep_photo(values):
    upload = values.get("child_photo")
    if upload is not None and not isinstance(upload, str):
        head = upload.stream.read(12)
        upload.stream.seek(0)
        name = secrets.token_hex(12) + next(ext for magic, ext in IMAGES.items() if head.startswith(magic))
        upload.save(store.PHOTOS / name)
        values["child_photo"] = name


# ---------- request hooks ----------

@app.before_request
def guard():
    g.user = find_user(session.get("user", "")) if session.get("user") else None
    if g.user and not g.user["active"]:
        g.user = None
    if request.method == "POST":
        token = session.get("csrf")
        if not token or not secrets.compare_digest(request.form.get("csrf", ""), token):
            flash("That page had expired. Please try again.", "bad")
            return redirect(request.path)


@app.after_request
def headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    if g.get("user"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.context_processor
def shared():
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    pending = sum(not u["active"] for u in users()) if g.get("user") and g.user["role"] == "admin" else 0
    return {"csrf": session["csrf"], "user": g.get("user"), "types": TYPES, "pretty": pretty, "pending": pending, "today": date.today().isoformat()}


def signed_in(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not g.user:
            flash("Please sign in first.", "bad")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


def admin_only(view):
    @wraps(view)
    @signed_in
    def wrapped(*args, **kwargs):
        if g.user["role"] != "admin":
            abort(403)
        return view(*args, **kwargs)
    return wrapped


def known(kind):
    if kind not in TYPES:
        abort(404)
    return TYPES[kind]


# ---------- public pages and accounts ----------

@app.route("/")
def home():
    return render_template("landing.html", counts={k: len(store.load(k)) for k in TYPES})


def check_new_account(username, password):
    if not re.fullmatch(r"[A-Za-z0-9._-]{3,30}", username):
        return "Use 3 to 30 letters, numbers, dots or dashes for the username."
    if len(password) < 8:
        return "The password needs at least 8 characters."
    if find_user(username):
        return "That username is taken."


@app.route("/setup", methods=["GET", "POST"])
def setup():
    if has_admin():
        return redirect(url_for("login"))
    if request.method == "POST":
        password = request.form.get("password", "")
        problem = check_new_account("admin", password)
        if not problem:
            store.add("users", {"username": "admin", "password": generate_password_hash(password), "role": "admin", "active": True})
            flash("Admin account created. Sign in with the username admin.", "good")
            return redirect(url_for("login"))
        flash(problem, "bad")
    return render_template("account.html", mode="setup")


@app.route("/register", methods=["GET", "POST"])
def register():
    if not has_admin():
        return redirect(url_for("setup"))
    if request.method == "POST":
        username, password = request.form.get("username", "").strip(), request.form.get("password", "")
        problem = "That name is reserved." if username.lower() == "admin" else check_new_account(username, password)
        if not problem:
            store.add("users", {"username": username, "password": generate_password_hash(password), "role": "user", "active": False})
            flash("Account requested. You can sign in once the admin approves it.", "good")
            return redirect(url_for("login"))
        flash(problem, "bad")
    return render_template("account.html", mode="register")


@app.route("/login", methods=["GET", "POST"])
def login():
    if not has_admin():
        return redirect(url_for("setup"))
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        now = datetime.now()
        recent = [t for t in failures.get(username.lower(), []) if now - t < timedelta(minutes=5)]
        user = find_user(username)
        if len(recent) >= 5:
            flash("Too many tries. Wait five minutes.", "bad")
        elif not user or not check_password_hash(user["password"], request.form.get("password", "")):
            failures[username.lower()] = recent + [now]
            flash("Wrong username or password.", "bad")
        elif not user["active"]:
            flash("Your account is waiting for the admin to approve it.", "bad")
        else:
            session.clear()
            session.permanent = True
            session["user"] = user["username"]
            failures.pop(username.lower(), None)
            flash(f"Welcome, {user['username']}.", "good")
            return redirect(url_for("overview"))
    return render_template("account.html", mode="login")


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("You are signed out.", "good")
    return redirect(url_for("login"))


# ---------- the app ----------

@app.route("/dashboard")
@signed_in
def overview():
    kids = children_by_id()
    today = date.today().replace(day=1)
    months = []
    for back in range(11, -1, -1):
        year, month = divmod(today.year * 12 + today.month - 1 - back, 12)
        months.append((f"{year}-{month + 1:02d}", date(year, month + 1, 1).strftime("%b")))
    admitted = Counter(c["admission_date"][:7] for c in kids.values())
    places = Counter(c["admission_location"] for c in kids.values()).most_common(5)
    everything = activity(kids)
    seen = {r.get("child_id") for k in ("counselling_sessions", "individual_sessions") for r in store.load(k)
            if when(k, r) >= (date.today() - timedelta(days=30)).isoformat()}
    waiting = [c for c in kids.values() if c["id"] not in seen]
    stats = [("Children in care", len(kids)),
             ("Counselling sessions", len(store.load("counselling_sessions"))),
             ("One-to-one and group", len(store.load("individual_sessions")) + len(store.load("group_sessions"))),
             ("Official visits", len(store.load("cpi_visits")) + len(store.load("csp_visits")))]
    return render_template("overview.html", stats=stats, months=[(label, admitted.get(key, 0)) for key, label in months],
                           places=places, recent=everything[:8], waiting=waiting[:5], waiting_total=len(waiting))


@app.route("/children")
@signed_in
def children():
    sessions = Counter(r.get("child_id") for k in ("counselling_sessions", "individual_sessions") for r in store.load(k))
    kids = sorted(store.load("child_registration"), key=lambda c: c["admission_date"], reverse=True)
    return render_template("children.html", children=kids, sessions=sessions,
                           places=sorted({c["admission_location"] for c in kids}))


@app.route("/children/<int:child_id>")
@signed_in
def child(child_id):
    kids = children_by_id()
    if child_id not in kids:
        abort(404)
    timeline = activity(kids, child_id)
    done = {item["kind"] for item in timeline}
    steps = [(TYPES[k]["title"], k in done, k) for k in ("child_registration", "initial_assessment", "case_history", "counselling_sessions", "family_counselling")]
    return render_template("child.html", child=kids[child_id], timeline=timeline, steps=steps)


@app.route("/children/<int:child_id>/report.pdf")
@admin_only
def child_report(child_id):
    kids = children_by_id()
    if child_id not in kids:
        abort(404)
    blocks = [(f"{item['type']['title']} - {pretty(item['date'])}",
               [(f["label"], show(f, item["record"], kids)) for f in fields(item["kind"]) if f["type"] != "photo"])
              for item in reversed(activity(kids, child_id))]
    return send_file(reports.build(f"Case file: {kids[child_id]['child_name']}", blocks), mimetype="application/pdf",
                     as_attachment=True, download_name=f"case_file_{child_id}.pdf")


@app.route("/photo/<name>")
@signed_in
def photo(name):
    return send_from_directory(store.PHOTOS, name)


@app.route("/new")
@signed_in
def new():
    return render_template("new.html", child=request.args.get("child", type=int))


@app.route("/new/<kind>", methods=["GET", "POST"])
@signed_in
def add(kind):
    info = known(kind)
    values, errors = {"child_id": request.args.get("child", type=int)}, {}
    if request.method == "POST":
        values, errors = read_form(kind)
        if not errors:
            keep_photo(values)
            record = store.add(kind, {**values, "added_by": g.user["username"]})
            flash(f"{info['title']} saved.", "good")
            target = record["id"] if kind == "child_registration" else record.get("child_id")
            return redirect(url_for("child", child_id=target) if target else url_for("new"))
    return render_template("form.html", kind=kind, info=info, values=values, errors=errors,
                           children=store.load("child_registration"), editing=None)


@app.route("/records/<kind>")
@admin_only
def records(kind):
    info, kids = known(kind), children_by_id()
    columns = [f for f in fields(kind) if f["type"] not in ("photo", "long", "child", "many") and f["name"] not in ("child_name",)][:3]
    rows = [{"id": r["id"], "subject": subject(kind, r, kids), "date": when(kind, r),
             "cells": [show(f, r, kids) for f in columns if f["type"] != "date"]}
            for r in store.load(kind)]
    rows.sort(key=lambda r: r["date"], reverse=True)
    return render_template("records.html", kind=kind, info=info, rows=rows, columns=[f["label"] for f in columns if f["type"] != "date"])


@app.route("/records/<kind>/<int:record_id>/edit", methods=["GET", "POST"])
@admin_only
def edit(kind, record_id):
    info, record = known(kind), store.get(kind, record_id)
    if not record:
        abort(404)
    values, errors = record, {}
    if request.method == "POST":
        values, errors = read_form(kind, record)
        if not errors:
            keep_photo(values)
            store.update(kind, record_id, values)
            flash("Changes saved.", "good")
            return redirect(url_for("records", kind=kind))
    return render_template("form.html", kind=kind, info=info, values=values, errors=errors,
                           children=store.load("child_registration"), editing=record_id)


@app.route("/records/<kind>/<int:record_id>/delete", methods=["POST"])
@admin_only
def remove(kind, record_id):
    known(kind)
    with store.lock:
        store.delete(kind, record_id)
        if kind == "child_registration":  # a child's records go with them
            for other in TYPES:
                rows = store.load(other)
                kept = [r for r in rows if r.get("child_id") != record_id]
                for r in kept:
                    if record_id in (r.get("child_ids") or []):
                        r["child_ids"].remove(record_id)
                if other != kind:
                    store.save(other, kept)
    flash("Record deleted.", "good")
    return redirect(url_for("records", kind=kind))


@app.route("/records/<kind>/<int:record_id>/report.pdf")
@admin_only
def record_report(kind, record_id):
    info, record, kids = known(kind), store.get(kind, record_id), children_by_id()
    if not record:
        abort(404)
    blocks = [(heading, [(f["label"], show(f, record, kids)) for f in group if f["type"] != "photo"]) for heading, group in info["sections"]]
    return send_file(reports.build(f"{info['title']}: {subject(kind, record, kids)}", blocks), mimetype="application/pdf",
                     as_attachment=True, download_name=f"{kind}_{record_id}.pdf")


@app.route("/records/<kind>.csv")
@admin_only
def export(kind):
    known(kind)
    kids, out = children_by_id(), io.StringIO()
    writer = csv.writer(out)
    shown = [f for f in fields(kind) if f["type"] != "photo"]
    writer.writerow(["ID"] + [f["label"] for f in shown])
    for record in store.load(kind):
        cells = [show(f, record, kids) for f in shown]
        writer.writerow([record["id"]] + ["'" + c if c[:1] in "=+-@" else c for c in cells])  # no spreadsheet formulas
    return send_file(io.BytesIO(out.getvalue().encode("utf-8-sig")), mimetype="text/csv", as_attachment=True, download_name=f"{kind}.csv")


@app.route("/staff", methods=["GET", "POST"])
@admin_only
def staff():
    if request.method == "POST":
        user = store.get("users", request.form.get("id", type=int))
        if user and user["role"] != "admin":
            if request.form.get("action") == "remove":
                store.delete("users", user["id"])
                flash(f"{user['username']} removed.", "good")
            else:
                store.update("users", user["id"], {"active": not user["active"]})
                flash(f"{user['username']} {'paused' if user['active'] else 'approved'}.", "good")
        return redirect(url_for("staff"))
    return render_template("staff.html", people=users())


@app.errorhandler(403)
@app.errorhandler(404)
@app.errorhandler(413)
def problem(error):
    text = {403: "Only the admin can open this page.", 404: "We could not find that page.", 413: "That picture is over 5 MB."}[error.code]
    return render_template("error.html", code=error.code, text=text), error.code


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5055))
    print(f"Child Bearu is running at http://127.0.0.1:{port}")
    app.run(host="127.0.0.1", port=port, debug=False)
