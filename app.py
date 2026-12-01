import hmac
import re
import secrets
import time

from flask import Flask, Response, jsonify, redirect, render_template, request, session, url_for

from santa import config, draw, participants, storage
from santa import report
from santa.dispatch import DispatchError, Dispatcher, audit, load_state, reset_all, reset_state

PUBLIC_ENDPOINTS = {"login_page", "login_action", "health_check", "static"}


def br_date(value):
    """'2026-11-10 17:20:56' -> '10/11/2026 17:20:56' (formato brasileiro)."""
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})(?:[ T](\d{2}:\d{2}(?::\d{2})?))?", str(value or ""))
    if not m:
        return value or ""
    y, mo, d, t = m.groups()
    return "{}/{}/{}".format(d, mo, y) + (" " + t if t else "")


def _default_client_factory():
    from santa.whatsapp.client import WhatsAppClient

    return WhatsAppClient()


def create_app(client_factory=None):
    if config.is_production():
        user, password = config.admin_credentials()
        if password == "admin" or config.secret_key() == config.DEFAULT_SECRET:
            raise RuntimeError("Em produção defina ADMIN_PASSWORD e SECRET_KEY seguros.")

    app = Flask(__name__)
    app.secret_key = config.secret_key()
    app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax")
    dispatcher = Dispatcher(client_factory or _default_client_factory)
    app.dispatcher = dispatcher

    def csrf_token():
        if "csrf" not in session:
            session["csrf"] = secrets.token_hex(16)
        return session["csrf"]

    app.jinja_env.globals["csrf_token"] = csrf_token
    app.jinja_env.filters["phone_fmt"] = participants.format_phone_display
    app.jinja_env.filters["flag"] = lambda phone: participants.country_of(phone)[1]
    app.jinja_env.globals["countries"] = participants.COUNTRIES
    app.jinja_env.filters["br_date"] = br_date

    @app.before_request
    def guard():
        if request.method == "POST":
            sent = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token") or ""
            expected = session.get("csrf", "")
            if not expected or not hmac.compare_digest(sent, expected):
                return jsonify(ok=False, message="Token CSRF inválido."), 400
        if request.endpoint in PUBLIC_ENDPOINTS or request.endpoint is None:
            return None
        if "user" not in session:
            return redirect(url_for("login_page"))
        return None

    def dashboard(status=200, **ctx):
        view = dispatcher.view()
        drawn = draw.load()
        return render_template(
            "dashboard.html",
            participants=participants.load(),
            draw_generated_at=drawn["generated_at"] if drawn else None,
            view=view,
            log=list(reversed(storage.read_json("dispatch_log.json", [])))[:50],
            novnc_port=config.novnc_port(),
            vnc_password=config.vnc_password(),
            **ctx
        ), status

    @app.get("/")
    def index():
        return dashboard()

    @app.get("/login")
    def login_page():
        return render_template("login.html")

    @app.post("/login")
    def login_action():
        user, password = config.admin_credentials()
        ok_user = hmac.compare_digest((request.form.get("username") or "").strip(), user)
        ok_pass = hmac.compare_digest(request.form.get("password") or "", password)
        if ok_user and ok_pass:
            session["user"] = user
            return redirect(url_for("index"))
        return render_template("login.html", error="Usuário ou senha inválidos."), 401

    @app.get("/logout")
    def logout():
        session.clear()
        return redirect(url_for("login_page"))

    @app.post("/participants")
    def save_participant():
        try:
            participants.add(request.form.get("name"), request.form.get("phone"), request.form.get("country") or "55")
        except participants.ValidationError as exc:
            return dashboard(400, error=str(exc))
        audit("Participante cadastrado")
        return redirect(url_for("index"))

    @app.post("/participants/remove")
    def remove_participant():
        if dispatcher.is_running():
            return dashboard(409, error="Aguarde o disparo terminar antes de remover participantes.")
        participants.remove(request.form.get("id") or "")
        draw.clear()  # sorteio fica inválido
        reset_state()
        audit("Participante removido", "sorteio invalidado")
        return redirect(url_for("index"))

    @app.post("/draw")
    def draw_participants():
        if dispatcher.is_running():
            return dashboard(409, error="Aguarde o disparo terminar antes de sortear.")
        if draw.load() and request.form.get("confirm") != "1":
            return dashboard(400, error="Já existe um sorteio. Confirme para refazê-lo.")
        try:
            name = draw.clean_name(request.form.get("name"))
            pairs = draw.generate_pairs(participants.load())
        except draw.DrawError as exc:
            return dashboard(400, error=str(exc))
        had_draw = bool(draw.load())
        draw.save(pairs, name)
        reset_state()
        audit("Sorteio refeito" if had_draw else "Sorteio realizado", "\"{}\" — {} participantes".format(name, len(pairs)))
        return redirect(url_for("index"))

    @app.post("/draw/rename")
    def draw_rename():
        try:
            name = draw.rename(request.form.get("name"))
        except draw.DrawError as exc:
            return jsonify(ok=False, message=str(exc)), 400
        audit("Sorteio renomeado", "\"{}\"".format(name))
        return jsonify(ok=True, **dispatcher.view())

    def _action(fn, *args):
        try:
            fn(*args)
            return jsonify(ok=True, **dispatcher.view())
        except DispatchError as exc:
            return jsonify(ok=False, message=str(exc)), 409

    @app.post("/dispatch/connect")
    def dispatch_connect():
        return _action(dispatcher.connect)

    @app.post("/dispatch/start")
    def dispatch_start():
        return _action(dispatcher.start)

    @app.post("/dispatch/cancel")
    def dispatch_cancel():
        return _action(dispatcher.cancel)

    @app.post("/dispatch/resend")
    def dispatch_resend():
        return _action(dispatcher.resend, request.form.get("id") or "")

    @app.post("/dispatch/retry-delete")
    def dispatch_retry_delete():
        return _action(dispatcher.retry_delete, request.form.get("id") or "")

    @app.get("/dispatch/status")
    def dispatch_status():
        return jsonify(ok=True, **dispatcher.view())

    @app.post("/reset")
    def reset_everything():
        if dispatcher.is_running():
            return jsonify(ok=False, message="Aguarde o término da operação em andamento (envio ou autenticação)."), 409
        reset_all(wipe_session=request.form.get("wipe_session") == "1")
        return jsonify(ok=True)

    @app.get("/report")
    def download_report():
        stamp = time.strftime("%Y%m%d-%H%M%S")
        fmt = request.args.get("format")
        if fmt == "csv":
            body, mime, ext = report.build_csv(), "text/csv; charset=utf-8", "csv"
        elif fmt == "pdf":
            body, mime, ext = report.build_pdf(), "application/pdf", "pdf"
        else:
            body, mime, ext = report.build_text(), "text/plain; charset=utf-8", "txt"
        return Response(body, mimetype=mime, headers={
            "Content-Disposition": "attachment; filename=boletim-urna-{}.{}".format(stamp, ext)})

    @app.get("/health")
    def health_check():
        return jsonify(status="ok")

    return app


app = create_app()

if __name__ == "__main__":
    import os

    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "5000")), threaded=True, use_reloader=False)
