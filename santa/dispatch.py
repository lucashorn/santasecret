"""Disparo em segundo plano, com estado persistido, retomada e sem duplicidade."""
import threading
import time
from pathlib import Path

from . import config, draw, participants, storage
from .whatsapp import human

STATE_FILE = "dispatch_state.json"
LOG_FILE = "dispatch_log.json"
AUDIT_FILE = "audit_log.json"
AUTH_FILE = "auth_state.json"
AUTH_OK, AUTH_NO, AUTH_BUSY = "authenticated", "unauthenticated", "connecting"

PENDING, SENDING, SENT, FAILED = "pending", "sending", "sent", "failed"
UNCERTAIN, NO_WHATSAPP = "uncertain", "no_whatsapp"
ELIGIBLE = (PENDING, FAILED)


class DispatchError(RuntimeError):
    pass


TEMPLATE_FILE = Path(__file__).with_name("message_template.txt")


def build_message(giver_name, receiver_name, draw_name=draw.DEFAULT_NAME):
    text = TEMPLATE_FILE.read_text(encoding="utf-8").strip()
    return (text.replace("{{NOME_PESSOA}}", giver_name)
                .replace("{{NOME_SORTEADO}}", receiver_name)
                .replace("{{NOME_SORTEIO}}", draw_name or draw.DEFAULT_NAME))


def now():
    return time.strftime("%Y-%m-%d %H:%M:%S")


def _empty_state():
    return {"run": "idle", "message": "", "items": {}, "updated_at": now()}


def load_state():
    state = storage.read_json(STATE_FILE, None)
    if not isinstance(state, dict) or "items" not in state:
        state = _empty_state()
    return state


def reset_state():
    """Zera status de envio (após novo sorteio ou remoção de participante)."""
    storage.write_json(STATE_FILE, _empty_state())


def _mutate(fn):
    return storage.update_json(STATE_FILE, _empty_state(), lambda s: _touch(fn(s if "items" in s else _empty_state())))


def _touch(state):
    state["updated_at"] = now()
    return state


def load_auth():
    auth = storage.read_json(AUTH_FILE, None)
    if not isinstance(auth, dict) or "status" not in auth:
        auth = {"status": AUTH_NO, "message": "WhatsApp ainda não autenticado.", "at": ""}
    return auth


def set_auth(status, message=""):
    storage.write_json(AUTH_FILE, {"status": status, "message": message, "at": now()})


def audit(action, detail=""):
    """Evento do sistema (sorteio, autenticação, início/fim do envio) para o boletim."""
    storage.update_json(
        AUDIT_FILE, [], lambda items: (items if isinstance(items, list) else []) + [
            {"action": action, "detail": detail, "at": now()}
        ]
    )


def _log(name, phone, status, reason, **extra):
    entry = dict({"participant": name, "phone": participants.mask_phone(phone), "status": status,
                  "reason": participants.mask_phones_in_text(reason), "at": now()}, **extra)
    storage.update_json(LOG_FILE, [], lambda items: (items if isinstance(items, list) else []) + [entry])


class Dispatcher:
    def __init__(self, client_factory, sleeper=time.sleep, rng=None):
        import random

        self.client_factory = client_factory
        self.sleeper = sleeper
        self.rng = rng or random.Random()
        self._lock = threading.Lock()
        self._thread = None
        self._cancel = threading.Event()
        self._kind = ""

    # ---- consulta -----------------------------------------------------
    def is_running(self):
        return bool(self._thread and self._thread.is_alive())

    def join(self, timeout=None):
        if self._thread:
            self._thread.join(timeout)

    def view(self):
        """Estado seguro para a tela (não revela quem tirou quem)."""
        state = load_state()
        people = participants.load()
        rows = []
        for p in people:
            item = state["items"].get(p["id"], {})
            rows.append({
                "id": p["id"], "name": p["name"],
                "status": item.get("status", PENDING if draw.load() else "-"),
                "reason": item.get("reason", ""), "at": item.get("at", ""),
                "deleted": item.get("deleted"), "delete_reason": item.get("delete_reason", ""),
                "kept": bool(item.get("kept")),
            })
        run = state["run"]
        if run in ("running", "cancelling") and not self.is_running():
            run = "interrupted"
        total = len(rows) if draw.load() else 0
        sent = sum(1 for r in rows if r["status"] == SENT)
        finished = sum(1 for r in rows if r["status"] in (SENT, NO_WHATSAPP, FAILED, UNCERTAIN))
        progress = {"total": total, "sent": sent, "finished": finished,
                    "percent": int(round(100.0 * sent / total)) if total else 0}
        auth = load_auth()
        if auth["status"] == AUTH_BUSY and not self.is_running():
            auth = {"status": AUTH_NO, "message": "Autenticação interrompida.", "at": auth["at"]}
        return {"run": run, "message": state.get("message", ""), "rows": rows,
                "running": self.is_running(), "kind": self._kind if self.is_running() else "",
                "progress": progress, "auth": auth,
                "drawn": bool(draw.load()), "draw_name": draw.name_of(draw.load()),
                "participants": len(rows)}

    # ---- controle -----------------------------------------------------
    def start(self):
        with self._lock:
            if self.is_running():
                raise DispatchError("Já existe um disparo em andamento.")
            if load_auth()["status"] != AUTH_OK:
                raise DispatchError("Autentique o WhatsApp antes de iniciar o envio.")
            drawn = draw.load()
            if not drawn:
                raise DispatchError("Realize o sorteio antes de disparar.")
            people = {p["id"]: p for p in participants.load()}
            ids = [pr["giver_id"] for pr in drawn["pairs"]]

            def prepare(state):
                state = state if "items" in state else _empty_state()
                for pid in ids:
                    item = state["items"].setdefault(pid, {"status": PENDING})
                    if item["status"] == SENDING:  # processo caiu no meio do envio
                        item.update(status=UNCERTAIN, reason="Envio interrompido; confirme no WhatsApp e reenvie se preciso.")
                return state

            state = _mutate(prepare)
            todo = [pid for pid in ids if pid in people and state["items"][pid]["status"] in ELIGIBLE]
            if not todo:
                raise DispatchError("Não há envios pendentes.")
            self._cancel.clear()
            _mutate(lambda s: s.update(run="running", message="Iniciando navegador...") or s)
            self._kind = "dispatch"
            audit("Envio iniciado", "{} mensagem(ns) pendente(s)".format(len(todo)))
            self._thread = threading.Thread(target=self._run, daemon=True, name="dispatch")
            self._thread.start()

    def connect(self):
        """Abre o navegador, aguarda o login (QR Code) e libera o envio."""
        with self._lock:
            if self.is_running():
                raise DispatchError("Já existe uma operação em andamento.")
            self._cancel.clear()
            self._kind = "connect"
            set_auth(AUTH_BUSY, "Abrindo o WhatsApp Web...")
            audit("Autenticação iniciada")
            self._thread = threading.Thread(target=self._connect, daemon=True, name="connect")
            self._thread.start()

    def _connect(self):
        client = None
        try:
            client = self.client_factory()
            client.start()
            set_auth(AUTH_BUSY, "Aguardando login (escaneie o QR Code no navegador do WhatsApp, se aparecer)...")
            ok = client.wait_authenticated(
                config.auth_wait_seconds(),
                on_qr=lambda: set_auth(AUTH_BUSY, "Escaneie o QR Code no navegador do WhatsApp (link abaixo)."),
            )
            if ok:
                set_auth(AUTH_OK, "WhatsApp autenticado.")
                audit("Autenticação concluída", "WhatsApp autenticado")
            else:
                set_auth(AUTH_NO, "Tempo esgotado sem login. Tente autenticar novamente.")
                audit("Autenticação não concluída", "tempo esgotado sem login")
        except Exception as exc:
            set_auth(AUTH_NO, "Erro ao autenticar: {}".format(exc))
            audit("Autenticação com erro", str(exc))
        finally:
            if client is not None:
                try:
                    client.close()
                except Exception:
                    pass

    def cancel(self):
        if not self.is_running() or self._kind != "dispatch":
            raise DispatchError("Nenhum disparo em andamento.")
        self._cancel.set()
        audit("Cancelamento solicitado")
        _mutate(lambda s: s.update(run="cancelling", message="Cancelando após o envio atual...") or s)

    def resend(self, participant_id):
        if self.is_running():
            raise DispatchError("Aguarde o disparo terminar.")

        def fn(state):
            state = state if "items" in state else _empty_state()
            state["items"][participant_id] = {"status": PENDING, "reason": "", "at": ""}
            return state
        _mutate(fn)

    def retry_delete(self, participant_id):
        """Só tenta apagar a mensagem já enviada (cuja exclusão falhou). NÃO reenvia."""
        with self._lock:
            if self.is_running():
                raise DispatchError("Aguarde a operação em andamento terminar.")
            if load_auth()["status"] != AUTH_OK:
                raise DispatchError("Autentique o WhatsApp antes de apagar.")
            drawn = draw.load()
            person = {p["id"]: p for p in participants.load()}.get(participant_id)
            item = load_state()["items"].get(participant_id, {})
            if not drawn or not person:
                raise DispatchError("Participante ou sorteio não encontrado.")
            if item.get("status") != SENT or item.get("deleted") is not False:
                raise DispatchError("Só dá para tentar apagar mensagens enviadas cuja exclusão falhou.")
            pairs = {pr["giver_id"]: pr["receiver_id"] for pr in drawn["pairs"]}
            receiver = {p["id"]: p for p in participants.load()}.get(pairs.get(participant_id))
            if receiver is None:
                raise DispatchError("Sorteado não existe mais.")
            text = build_message(person["name"], receiver["name"], draw.name_of(drawn))
            self._cancel.clear()
            self._kind = "delete"
            self._prev_run = load_state().get("run", "done")
            self._set_run("running", "Apagando a mensagem de {}...".format(person["name"]))
            audit("Nova tentativa de apagar", person["name"])
            self._thread = threading.Thread(target=self._retry_delete, args=(participant_id, person, text),
                                            daemon=True, name="retry-delete")
            self._thread.start()

    def _retry_delete(self, pid, person, text):
        client = None
        prev = getattr(self, "_prev_run", "done")
        try:
            client = self.client_factory()
            client.start()
            if not client.wait_authenticated(config.auth_wait_seconds()):
                set_auth(AUTH_NO, "Sessão do WhatsApp expirada. Autentique novamente.")
                self._set_run(prev, "WhatsApp Web não autenticado. Autentique novamente.")
                return
            res = client.delete_sent(person["phone"], text)
            if res["status"] != "sent":
                self._set_run(prev, "Não foi possível apagar: {}".format(res["reason"]))
                return
            deleted = res.get("deleted")
            extra = {"deleted": deleted, "delete_reason": res.get("delete_reason", ""),
                     "deleted_at": now() if deleted else "", "kept": bool(res.get("kept"))}
            self._set_item(pid, SENT, "Mensagem enviada.", **extra)
            _log(person["name"], person["phone"], SENT, "Nova tentativa de apagar", **extra)
            audit("Mensagem apagada" if deleted else "Apagar falhou de novo",
                  "{}{}".format(person["name"], "" if deleted else " — " + res.get("delete_reason", "")))
            self._set_run(prev, "Mensagem apagada." if deleted else "Não foi possível apagar: " + res.get("delete_reason", ""))
        except Exception as exc:
            self._set_run(prev, "Erro ao apagar: {}".format(exc))
            audit("Apagar com erro", str(exc))
        finally:
            if client is not None:
                try:
                    client.close()
                except Exception:
                    pass

    # ---- worker -------------------------------------------------------
    def _set_item(self, pid, status, reason="", **extra):
        if extra.get("delete_reason"):
            extra["delete_reason"] = participants.mask_phones_in_text(extra["delete_reason"])
        item = dict({"status": status, "reason": participants.mask_phones_in_text(reason), "at": now()}, **extra)
        _mutate(lambda s: s["items"].__setitem__(pid, item) or s)

    def _set_run(self, run, message=""):
        _mutate(lambda s: s.update(run=run, message=message) or s)

    def _sleep_cancellable(self, seconds):
        remaining = seconds
        while remaining > 0 and not self._cancel.is_set():
            step = min(1.0, remaining)
            self.sleeper(step)
            remaining -= step

    def _run(self):
        client = None
        try:
            drawn = draw.load()
            people = {p["id"]: p for p in participants.load()}
            pairs = {pr["giver_id"]: pr["receiver_id"] for pr in drawn["pairs"]}
            state = load_state()
            todo = [pid for pid in pairs if pid in people and state["items"].get(pid, {}).get("status") in ELIGIBLE]

            client = self.client_factory()
            client.start()
            self._set_run("running", "Aguardando login no WhatsApp Web (escaneie o QR Code se necessário)...")
            if not client.wait_authenticated(
                config.auth_wait_seconds(),
                on_qr=lambda: self._set_run("running", "Escaneie o QR Code no navegador do WhatsApp (link noVNC abaixo)."),
            ):
                set_auth(AUTH_NO, "Sessão do WhatsApp expirada. Autentique novamente.")
                audit("Envio interrompido", "sessão do WhatsApp não autenticada")
                self._set_run("paused_login", "WhatsApp Web não autenticado. Autentique novamente.")
                return
            set_auth(AUTH_OK, "WhatsApp autenticado.")

            lo, hi = config.delay_range()
            max_fail = config.max_consecutive_failures()
            failures = 0
            for index, pid in enumerate(todo):
                if self._cancel.is_set():
                    break
                if index > 0:
                    wait = human.delay_seconds(lo, hi, self.rng)
                    self._set_run("running", "Aguardando {:.0f}s antes do próximo envio...".format(wait))
                    self._sleep_cancellable(wait)
                    if self._cancel.is_set():
                        break
                giver, receiver = people[pid], people.get(pairs[pid])
                if receiver is None:
                    self._set_item(pid, FAILED, "Sorteado não existe mais.")
                    continue
                self._set_item(pid, SENDING, "")
                self._set_run("running", "Enviando para {}...".format(giver["name"]))
                res = client.send_to(giver["phone"], build_message(giver["name"], receiver["name"], draw.name_of(drawn)))
                status = res["status"]
                if status in ("login_required", "blocked"):
                    self._set_item(pid, PENDING, res["reason"])
                    _log(giver["name"], giver["phone"], status, res["reason"])
                    if status == "login_required":
                        set_auth(AUTH_NO, "Sessão do WhatsApp perdida. Autentique novamente.")
                    self._set_run("paused_login" if status == "login_required" else "paused_blocked", res["reason"])
                    return
                mapped = {"sent": SENT, "no_whatsapp": NO_WHATSAPP, "uncertain": UNCERTAIN}.get(status, FAILED)
                extra = {}
                if mapped == SENT:
                    deleted = res.get("deleted")
                    extra = {"deleted": deleted, "delete_reason": res.get("delete_reason", ""),
                             "deleted_at": now() if deleted else "", "kept": bool(res.get("kept"))}
                self._set_item(pid, mapped, res["reason"], **extra)
                _log(giver["name"], giver["phone"], mapped, res["reason"], **extra)
                failures = failures + 1 if mapped in (FAILED, UNCERTAIN) else 0
                if failures >= max_fail:
                    self._set_run("paused_failures", "Pausado por {} falhas consecutivas.".format(failures))
                    audit("Envio pausado", "{} falhas consecutivas".format(failures))
                    return
            if self._cancel.is_set():
                self._set_run("cancelled", "Disparo cancelado.")
                audit("Envio cancelado")
            else:
                self._set_run("done", "Disparo concluído.")
                audit("Envio concluído")
        except Exception as exc:
            self._set_run("error", "Erro no disparo: {}".format(exc))
            audit("Envio com erro", str(exc))
        finally:
            if client is not None:
                try:
                    client.close()
                except Exception:
                    pass


def reset_all(wipe_session=False):
    """Apaga participantes, sorteio, estado, histórico e eventos. Opcionalmente a sessão do WhatsApp."""
    import shutil

    for name in ("participants.json", "draw_result.json", STATE_FILE, LOG_FILE, AUDIT_FILE):
        try:
            storage.path(name).unlink()
        except FileNotFoundError:
            pass
    shutil.rmtree(str(config.debug_dir()), ignore_errors=True)
    if wipe_session:
        shutil.rmtree(str(config.profile_dir()), ignore_errors=True)
        set_auth(AUTH_NO, "Sessão do WhatsApp apagada. Autentique novamente.")
    audit("Sistema resetado", "sessão do WhatsApp apagada" if wipe_session else "sessão do WhatsApp mantida")
