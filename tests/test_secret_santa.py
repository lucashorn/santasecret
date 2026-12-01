import random
import re
import threading

import pytest

from santa import config, draw, participants, storage
from santa.dispatch import Dispatcher, DispatchError, load_state, build_message, load_auth, set_auth
from santa.whatsapp import human
from santa.whatsapp.client import digits_match
from tests.conftest import FakeClient


def seed(n=4):
    for i in range(n):
        participants.add("P{}".format(i), "1199999000{}".format(i))
    drawn = draw.generate_pairs(participants.load(), random.Random(1))
    draw.save(drawn)
    set_auth("authenticated", "ok")
    return drawn


# ---- participantes ----------------------------------------------------
def test_phone_normalization():
    assert participants.normalize_phone("(11) 91234-5678") == "5511912345678"
    assert participants.normalize_phone("+55 11 91234-5678") == "5511912345678"
    assert participants.normalize_phone("(55) 91234-5678") == "5555912345678"
    assert participants.normalize_phone("123") == ""
    assert participants.format_phone_display("5511912345678") == "+55 (11) 91234-5678"


def test_add_validation_and_duplicates():
    participants.add("Ana", "11912345678")
    with pytest.raises(participants.ValidationError):
        participants.add("", "11912345679")
    with pytest.raises(participants.ValidationError):
        participants.add("Bia", "123")
    with pytest.raises(participants.ValidationError):
        participants.add("ana", "11912345679")
    participants.add("Bia", "(11) 91234-5678")  # mesmo telefone é permitido
    assert len(participants.load()) == 2


def test_international_numbers():
    assert participants.normalize_phone("912 345 678", "351") == "351912345678"
    assert participants.normalize_phone("+351 912 345 678") == "351912345678"
    assert participants.normalize_phone("+34 612 345 678") == "34612345678"
    assert participants.normalize_phone("12345", "351") == ""
    assert participants.format_phone_display("351912345678") == "+351 912 345 678"
    assert participants.country_of("351912345678")[1] == "🇵🇹"
    participants.add("Carla", "912 345 678", "351")
    assert participants.load()[0]["phone"] == "351912345678"


# ---- sorteio ----------------------------------------------------------
def test_draw_is_derangement():
    people = [{"id": str(i)} for i in range(6)]
    for seed_ in range(50):
        pairs = draw.generate_pairs(people, random.Random(seed_))
        assert all(p["giver_id"] != p["receiver_id"] for p in pairs)
        assert sorted(p["receiver_id"] for p in pairs) == sorted(str(i) for i in range(6))


def test_draw_requires_three():
    with pytest.raises(draw.DrawError):
        draw.generate_pairs([{"id": "1"}, {"id": "2"}])


# ---- delay ------------------------------------------------------------
def test_delay_range_default_and_bounds(monkeypatch):
    assert config.delay_range() == (30.0, 90.0)
    rng = random.Random(0)
    vals = [human.delay_seconds(30, 90, rng) for _ in range(500)]
    assert min(vals) >= 30 and max(vals) <= 90


def test_digits_match_tolerates_format():
    assert digits_match("+55 11 91234-5678", "5511912345678")
    assert not digits_match("+55 11 91234-0000", "5511912345678")


def test_message_uses_template():
    msg = build_message("Ana", "Bruno", "Natal 2026")
    assert "*Ana*" in msg and "*Bruno*" in msg and "*Natal 2026*" in msg
    assert "{{" not in msg and "Amigo Secreto" in msg


def test_normalize_text_ignores_emoji_and_formatting():
    from santa.whatsapp.client import normalize_text
    sent = build_message("VPN FJP", "Lucas")
    # como o WhatsApp exibe: sem marcadores *negrito* e `mono`, emoji como imagem (sem texto), + horário
    rendered = re.sub(r"[*`]", "", sent)
    rendered = re.sub(r"[^\w\s.,!:;()\-áàâãéêíóôõúçÁÀÂÃÉÊÍÓÔÕÚÇ]", "", rendered) + "\n15:18"
    assert normalize_text(sent) in normalize_text(rendered)


# ---- dispatcher -------------------------------------------------------
def make_dispatcher(client, sleeps=None):
    sleeps = sleeps if sleeps is not None else []
    return Dispatcher(lambda: client, sleeper=lambda s: sleeps.append(s), rng=random.Random(2)), sleeps


def test_dispatch_sends_all_with_delays_in_range():
    seed(4)
    client = FakeClient()
    d, sleeps = make_dispatcher(client)
    d.start(); d.join(5)
    state = load_state()
    assert state["run"] == "done"
    assert len(client.sent) == 4
    assert all(i["status"] == "sent" for i in state["items"].values())
    assert client.closed
    # 3 intervalos (entre 4 envios), cada um somando 30..90s em fatias <=1s
    assert 3 * 30 <= sum(sleeps) <= 3 * 90 + 3


def test_message_goes_to_giver_and_names_receiver():
    drawn = seed(3)
    people = {p["id"]: p for p in participants.load()}
    client = FakeClient()
    d, _ = make_dispatcher(client)
    d.start(); d.join(5)
    by_phone = {p["phone"]: p for p in people.values()}
    pair = {pr["giver_id"]: pr["receiver_id"] for pr in drawn}
    for phone, msg in client.sent:
        giver = by_phone[phone]
        assert people[pair[giver["id"]]]["name"] in msg


def test_resume_does_not_duplicate_sent():
    seed(3)
    c1 = FakeClient(results=[{"status": "sent", "reason": ""}, {"status": "failed", "reason": "x"}, {"status": "sent", "reason": ""}])
    d, _ = make_dispatcher(c1)
    d.start(); d.join(5)
    c2 = FakeClient()
    d2, _ = make_dispatcher(c2)
    d2.start(); d2.join(5)
    assert len(c2.sent) == 1  # só o que falhou


def test_stops_after_three_consecutive_failures():
    seed(6)
    client = FakeClient(results=[{"status": "failed", "reason": "x"}] * 6)
    d, _ = make_dispatcher(client)
    d.start(); d.join(5)
    assert load_state()["run"] == "paused_failures"
    assert len(client.sent) == 3


def test_login_required_pauses_without_sending():
    seed(3)
    client = FakeClient(auth=False)
    d, _ = make_dispatcher(client)
    d.start(); d.join(5)
    assert load_state()["run"] == "paused_login"
    assert client.sent == []


def test_concurrent_start_refused():
    seed(3)
    gate = threading.Event()

    class Slow(FakeClient):
        def send_to(self, phone, message):
            gate.wait(5)
            return super().send_to(phone, message)

    d, _ = make_dispatcher(Slow())
    d.start()
    with pytest.raises(DispatchError):
        d.start()
    gate.set(); d.join(5)


def test_cancel_stops_before_next():
    seed(4)
    holder = {}

    class Cancelling(FakeClient):
        def send_to(self, phone, message):
            holder["d"]._cancel.set()
            return super().send_to(phone, message)

    d, _ = make_dispatcher(Cancelling())
    holder["d"] = d
    d.start(); d.join(5)
    st = load_state()
    assert st["run"] == "cancelled"
    assert sum(1 for i in st["items"].values() if i["status"] == "sent") == 1


def test_stale_sending_becomes_uncertain_and_not_resent():
    seed(3)
    ids = [p["id"] for p in participants.load()]
    storage.write_json("dispatch_state.json", {"run": "running", "message": "", "items": {ids[0]: {"status": "sending"}}})
    client = FakeClient()
    d, _ = make_dispatcher(client)
    d.start(); d.join(5)
    assert load_state()["items"][ids[0]]["status"] == "uncertain"
    assert len(client.sent) == 2


def test_log_does_not_contain_receiver():
    seed(3)
    d, _ = make_dispatcher(FakeClient())
    d.start(); d.join(5)
    for entry in storage.read_json("dispatch_log.json", []):
        assert set(entry) <= {"participant", "phone", "status", "reason", "at", "deleted", "delete_reason", "deleted_at", "kept"}
        assert "5511999990" not in entry["phone"] and "*" in entry["phone"]


# ---- web --------------------------------------------------------------
def login(client):
    client.get("/login")
    with client.session_transaction() as s:
        token = s["csrf"]
    client.post("/login", data={"username": "admin", "password": "admin", "csrf_token": token})
    return token


def test_web_flow_hides_pairs():
    import app as app_module
    app = app_module.create_app(lambda: FakeClient())
    c = app.test_client()
    assert c.get("/").status_code == 302
    t = login(c)
    for i in range(3):
        r = c.post("/participants", data={"name": "Pessoa{}".format(i), "phone": "(11) 9999{}-0000".format(i), "csrf_token": t})
        assert r.status_code == 302
    assert c.post("/draw", data={"csrf_token": t, "name": "Natal 2026"}).status_code == 302
    html = c.get("/").get_data(as_text=True)
    assert '"draw_name": "Natal 2026"' in html and "Quem recebe" not in html
    # refazer exige confirmação
    assert c.post("/draw", data={"csrf_token": t, "name": "X"}).status_code == 400
    assert c.post("/draw", data={"csrf_token": t, "confirm": "1"}).status_code == 400  # sem nome
    assert c.post("/draw", data={"csrf_token": t, "confirm": "1", "name": "Páscoa"}).status_code == 302


def test_csrf_required():
    import app as app_module
    c = app_module.create_app().test_client()
    assert c.post("/login", data={"username": "admin", "password": "admin"}).status_code == 400


def test_bad_login_and_prod_guard(monkeypatch):
    import app as app_module
    c = app_module.create_app().test_client()
    c.get("/login")
    with c.session_transaction() as s:
        t = s["csrf"]
    assert c.post("/login", data={"username": "admin", "password": "x", "csrf_token": t}).status_code == 401
    monkeypatch.setenv("APP_ENV", "production")
    with pytest.raises(RuntimeError):
        app_module.create_app()


# ---- autenticação ------------------------------------------------------
def test_start_requires_authentication():
    seed(3)
    set_auth("unauthenticated", "")
    d, _ = make_dispatcher(FakeClient())
    with pytest.raises(DispatchError):
        d.start()


def test_connect_authenticates_and_closes_browser():
    set_auth("unauthenticated", "")
    client = FakeClient(auth=True)
    d, _ = make_dispatcher(client)
    d.connect(); d.join(5)
    assert load_auth()["status"] == "authenticated"
    assert client.closed and client.sent == []


def test_connect_timeout_keeps_locked():
    set_auth("unauthenticated", "")
    d, _ = make_dispatcher(FakeClient(auth=False))
    d.connect(); d.join(5)
    assert load_auth()["status"] == "unauthenticated"


def test_lost_session_during_dispatch_relocks():
    seed(3)
    d, _ = make_dispatcher(FakeClient(auth=False))
    d.start(); d.join(5)
    assert load_auth()["status"] == "unauthenticated"


def test_br_date_filter():
    import app as app_module
    assert app_module.br_date("2026-11-10 17:20:56") == "10/11/2026 17:20:56"
    assert app_module.br_date("2026-11-10") == "10/11/2026"
    assert app_module.br_date("") == ""


# ---- boletim -----------------------------------------------------------
def test_mask_phone():
    assert participants.mask_phone("5551987654321") == "+55 (51) 9****-4321"
    assert participants.mask_phone("351912345678") == "+351 *****5678"


def test_report_is_anonymous_hashed_and_hides_pairs():
    import hashlib
    from santa import report
    from santa.dispatch import audit
    drawn = seed(3)
    audit("Sorteio realizado", "3 participantes")
    d, _ = make_dispatcher(FakeClient())
    d.start(); d.join(5)
    text = report.build_text()
    assert "BOLETIM DE URNA" in text and "Mensagem para P0" in text
    for p in participants.load():
        assert p["phone"] not in text  # número completo nunca aparece
    assert "+55 (11) 9****-" in text
    body, _, digest = text.rpartition("\n" + report.LINE + "\nHASH SHA-256 (do conteúdo acima):\n")
    assert hashlib.sha256(body.encode()).hexdigest() == digest.split("\n")[0]
    # nenhum par sorteado no texto: mensagem enviada não é registrada
    assert "Seu amigo secreto" not in text
    csv_text = report.build_csv()
    assert csv_text.startswith("\ufeffdata_hora;tipo")
    assert len(csv_text.strip().splitlines()) > 4


def test_report_route_downloads():
    import app as app_module
    c = app_module.create_app().test_client()
    t = login(c)
    r = c.get("/report")
    assert r.status_code == 200 and "attachment" in r.headers["Content-Disposition"]
    assert c.get("/report?format=csv").headers["Content-Disposition"].endswith(".csv")
    assert app_module.create_app().test_client().get("/report").status_code == 302


def test_report_pdf():
    import app as app_module
    from santa import report
    seed(3)
    pdf = report.build_pdf()
    assert pdf.startswith(b"%PDF") and len(pdf) > 1500
    c = app_module.create_app().test_client()
    login(c)
    r = c.get("/report?format=pdf")
    assert r.mimetype == "application/pdf" and r.headers["Content-Disposition"].endswith(".pdf")


def test_draw_name_clean_rename_and_message():
    with pytest.raises(draw.DrawError):
        draw.clean_name("   ")
    with pytest.raises(draw.DrawError):
        draw.clean_name("x" * 61)
    assert draw.clean_name("  *Natal*  _da_   `Família` ") == "Natal da Família"
    seed(3)
    assert draw.rename("Churrasco") == "Churrasco"
    assert draw.name_of(draw.load()) == "Churrasco"
    client = FakeClient()
    d, _ = make_dispatcher(client)
    d.start(); d.join(5)
    assert all("*Churrasco*" in msg for _, msg in client.sent)


def test_draw_name_web_and_report():
    import app as app_module
    from santa import report
    c = app_module.create_app(lambda: FakeClient()).test_client()
    t = login(c)
    for i in range(3):
        c.post("/participants", data={"name": "N{}".format(i), "phone": "(11) 9999{}-0000".format(i), "csrf_token": t})
    assert c.post("/draw", data={"csrf_token": t}).status_code == 400  # sem nome
    assert c.post("/draw", data={"csrf_token": t, "name": "Natal 2026"}).status_code == 302
    assert "Natal 2026" in report.build_text()
    r = c.post("/draw/rename", data={"csrf_token": t, "name": "Ano Novo"})
    assert r.get_json()["draw_name"] == "Ano Novo"
    assert c.post("/draw/rename", data={"csrf_token": t, "name": ""}).status_code == 400


def test_reset_all_wipes_data_but_keeps_session_by_default():
    import app as app_module
    from santa import dispatch
    seed(3)
    set_auth("authenticated", "ok")
    (config.profile_dir()).mkdir(parents=True, exist_ok=True)
    (config.profile_dir() / "cookie").write_text("x")
    c = app_module.create_app().test_client()
    t = login(c)
    assert c.post("/reset", data={"csrf_token": t}).get_json()["ok"]
    assert participants.load() == [] and draw.load() is None
    assert storage.read_json("dispatch_log.json", []) == []
    assert load_auth()["status"] == "authenticated" and (config.profile_dir() / "cookie").exists()
    assert [e["action"] for e in storage.read_json("audit_log.json", [])] == ["Sistema resetado"]
    assert c.post("/reset", data={"csrf_token": t, "wipe_session": "1"}).get_json()["ok"]
    assert load_auth()["status"] == "unauthenticated" and not config.profile_dir().exists()


def test_reset_refused_while_running():
    import app as app_module
    seed(3)
    gate = threading.Event()

    class Slow(FakeClient):
        def send_to(self, phone, message):
            gate.wait(5)
            return super().send_to(phone, message)

    app = app_module.create_app(lambda: Slow())
    c = app.test_client(); t = login(c)
    app.dispatcher.start()
    assert c.post("/reset", data={"csrf_token": t}).status_code == 409
    gate.set(); app.dispatcher.join(5)


def test_deletion_is_recorded_in_state_log_and_report():
    from santa import report
    seed(3)
    client = FakeClient(results=[
        {"status": "sent", "reason": "ok", "deleted": True, "delete_reason": ""},
        {"status": "sent", "reason": "ok", "deleted": False, "delete_reason": "opção 'Apagar' não encontrada no menu"},
        {"status": "sent", "reason": "ok", "deleted": None, "delete_reason": "exclusão desativada"},
    ])
    d, _ = make_dispatcher(client)
    d.start(); d.join(5)
    items = list(load_state()["items"].values())
    assert [i["deleted"] for i in items].count(True) == 1 and [i["deleted"] for i in items].count(False) == 1
    assert any(i["deleted_at"] for i in items)
    text = report.build_text()
    assert "APAGADA do WhatsApp do remetente (apagar para mim) em" in text
    assert "ATENÇÃO: NÃO APAGADA — opção 'Apagar' não encontrada" in text
    assert "Mensagens apagadas após envio .: 1" in text.replace("  ", " ") or "apagadas após envio" in text
    csv_text = report.build_csv()
    assert "exclusao" in csv_text.splitlines()[0] and "NÃO APAGADA" in csv_text
    assert report.build_pdf().startswith(b"%PDF")
    view = d.view()
    assert any(r["deleted"] is False for r in view["rows"])


def test_kept_message_when_recipient_is_operator():
    from santa import report
    seed(3)
    client = FakeClient(results=[{"status": "sent", "reason": "ok", "deleted": None, "kept": True,
                                  "delete_reason": "destinatário é o próprio operador; mensagem mantida"}])
    d, _ = make_dispatcher(client)
    d.start(); d.join(5)
    items = list(load_state()["items"].values())
    assert any(i.get("kept") for i in items)
    assert any(r["kept"] for r in d.view()["rows"])
    text = report.build_text()
    assert "MANTIDA no WhatsApp do operador" in text and "Mantidas (destinatário = operador)" in text
