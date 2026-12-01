"""Cliente WhatsApp Web (Playwright). Deve ser usado sempre na mesma thread."""
import random
import re
import time

from .. import config
from . import human
from . import selectors as S

URL = "https://web.whatsapp.com/"
LINK_TEMPLATE = "https://api.whatsapp.com/send/?phone={phone}&text&type=phone_number&app_absent=0"

SENT = "sent"
FAILED = "failed"
NO_WHATSAPP = "no_whatsapp"
LOGIN_REQUIRED = "login_required"
BLOCKED = "blocked"
UNCERTAIN = "uncertain"
INVALID_RE = re.compile(r"inv[aá]lid|n[aã]o est[aá] (no|registrad)|n[aã]o usa o WhatsApp|not on WhatsApp|invalid", re.I)


def digits_match(text, phone):
    """Compara pelos últimos 8 dígitos (tolera o 9º dígito e formatação)."""
    only = re.sub(r"\D", "", text or "")
    return len(only) >= 8 and only[-8:] == phone[-8:]


def normalize_text(text):
    """Só letras e números: ignora emoji (imagens no WhatsApp), pontuação, *negrito* e _itálico_."""
    return re.sub(r"[\W_]+", "", text or "").lower()


def result(status, reason="", **extra):
    return dict({"status": status, "reason": reason}, **extra)


class WhatsAppClient:
    def __init__(self, rng=random):
        self.rng = rng
        self._pw = None
        self.context = None
        self.page = None
        self.last_popup_text = ""

    # ---- ciclo de vida -------------------------------------------------
    def start(self):
        from playwright.sync_api import sync_playwright

        profile = config.profile_dir()
        profile.mkdir(parents=True, exist_ok=True)
        for name in ("SingletonLock", "SingletonCookie", "SingletonSocket"):
            try:
                (profile / name).unlink()
            except OSError:
                pass
        self._pw = sync_playwright().start()
        self.context = self._pw.chromium.launch_persistent_context(
            str(profile),
            headless=False,
            no_viewport=True,  # a janela ocupa a tela virtual (1366x768) inteira
            locale="pt-BR",
            timezone_id="America/Sao_Paulo",
            permissions=["clipboard-read", "clipboard-write"],
            args=[
                "--no-sandbox",
                "--disable-dev-shm-usage",
                "--disable-blink-features=AutomationControlled",
                "--window-position=0,0",
                "--window-size=1366,768",
                "--start-maximized",
                "--test-type",  # oculta o aviso de --no-sandbox
                "--hide-crash-restore-bubble",
                "--disable-session-crashed-bubble",
            ],
            ignore_default_args=["--enable-automation"],
        )
        self.page = self.context.pages[0] if self.context.pages else self.context.new_page()
        self.page.goto(URL, wait_until="domcontentloaded")

    def close(self):
        try:
            if self.page:
                self.page.wait_for_timeout(3000)  # deixa qualquer sincronização pendente terminar
        except Exception:
            pass
        for fn in (
            lambda: self.context and self.context.close(),
            lambda: self._pw and self._pw.stop(),
        ):
            try:
                fn()
            except Exception:
                pass
        self.context = self._pw = self.page = None

    # ---- utilidades ----------------------------------------------------
    def _find(self, candidates, timeout_ms=0, last=False):
        deadline = time.monotonic() + timeout_ms / 1000.0
        while True:
            for sel in candidates:
                try:
                    loc = self.page.locator(sel)
                    n = loc.count()
                    if n > 0:
                        el = loc.last if last else loc.first
                        if el.is_visible():
                            return el
                except Exception:
                    continue
            if time.monotonic() >= deadline:
                return None
            self.page.wait_for_timeout(300)

    def is_authenticated(self):
        return self._find(S.LOGGED_IN) is not None and self._find(S.SEARCH_BOX) is not None

    def wait_authenticated(self, timeout_s, on_qr=None):
        deadline = time.monotonic() + timeout_s
        notified = False
        while time.monotonic() < deadline:
            if self.is_authenticated():
                return True
            if not notified and on_qr and self._find(S.QR_SCREEN):
                on_qr()
                notified = True
            self.page.wait_for_timeout(2000)
        return False

    def _screenshot(self, tag):
        try:
            d = config.debug_dir()
            d.mkdir(parents=True, exist_ok=True)
            self.page.screenshot(path=str(d / "{}-{}.png".format(time.strftime("%Y%m%d-%H%M%S"), tag)))
        except Exception:
            pass

    def _blocked(self):
        return self._find(S.BLOCK_WARNING) is not None

    def _clear_search(self):
        box = self._find(S.SEARCH_BOX, 5000)
        if box is None:
            raise RuntimeError("Campo de busca não encontrado.")
        human.move_and_click(self.page, box, self.rng)
        self.page.keyboard.press("Control+A")
        self.page.keyboard.press("Backspace")
        return box

    # ---- abertura de conversa -----------------------------------------
    def _open_self_chat(self):
        self._clear_search()
        human.type_text(self.page, "Você", self.rng)
        human.pause(self.page, 1200, 2200, self.rng)
        row = self._find(S.SELF_CHAT_ROW, 6000)
        if row is None:
            raise RuntimeError("Conversa 'Você' não encontrada na busca.")
        human.move_and_click(self.page, row, self.rng)
        human.pause(self.page, 800, 1600, self.rng)
        if self._find(S.COMPOSER, 8000) is None:
            raise RuntimeError("Campo de mensagem não encontrado na conversa 'Você'.")

    def _composer_target(self):
        comp = self._find(S.COMPOSER, 0)
        return (comp.get_attribute("aria-label") or "") if comp else ""

    def _open_via_number_link(self, phone):
        """Envia o link do número para si mesmo, clica nele e abre o chat com o número."""
        self._open_self_chat()
        composer = self._find(S.COMPOSER, 3000)
        human.move_and_click(self.page, composer, self.rng)
        human.type_text(self.page, LINK_TEMPLATE.format(phone=phone), self.rng)
        self.page.keyboard.press("Enter")
        human.pause(self.page, 1800, 3000, self.rng)

        self.last_popup_text = ""
        self._ensure_clean_state()  # sobras de seleção/popup fariam o clique só selecionar a mensagem
        for attempt in range(3):
            link = self._find(S.number_link(phone), 8000, last=True)
            if link is None:
                raise RuntimeError("Link do número não apareceu na mensagem enviada.")
            self._wait_stable(link)  # o cartão de pré-visualização empurra o layout
            human.move_and_click(self.page, link, self.rng)
            outcome = self._wait_chat_outcome(phone, timeout_s=10)
            if outcome:
                return outcome
        self._screenshot("after-click")
        return None

    def _wait_stable(self, locator, timeout_s=6):
        """Espera a posição do elemento parar de mudar."""
        last, stable = None, 0
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline and stable < 3:
            try:
                box = locator.bounding_box(timeout=1500)
            except Exception:
                box = None
            stable = stable + 1 if box and box == last else 0
            last = box
            self.page.wait_for_timeout(400)

    def _wait_chat_outcome(self, phone, timeout_s):
        """'ok' (chat aberto), NO_WHATSAPP, ou None se nada aconteceu."""
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            popup = self._popup_text()
            if popup:
                self.last_popup_text = popup
                if INVALID_RE.search(popup):
                    btn = self._find(S.DIALOG_CLOSE)
                    if btn:
                        human.move_and_click(self.page, btn, self.rng)
                    return NO_WHATSAPP
            if self._find(S.NOT_ON_WHATSAPP):
                return NO_WHATSAPP
            option = self._find(S.CHAT_WITH_OPTION)
            if option is not None:
                human.move_and_click(self.page, option, self.rng)
                human.pause(self.page, 1200, 2200, self.rng)
            if self._chat_is_for(phone):
                return "ok"
            self.page.wait_for_timeout(400)
        return None

    def _popup_text(self):
        """Texto de diálogos/toasts visíveis (avisos do WhatsApp)."""
        try:
            loc = self.page.locator('[role="dialog"], [role="alert"], [data-testid="popup-contents"]')
            texts = [loc.nth(i).inner_text().strip() for i in range(min(loc.count(), 3))]
            return " | ".join(t for t in texts if t)
        except Exception:
            return ""

    def _chat_is_for(self, phone):
        """True se a conversa aberta é a do número (não a conversa 'Você')."""
        label = self._composer_target()
        if not label or "Digite uma mensagem para" not in label and "Type a message to" not in label:
            return False
        title = self._find(S.CHAT_TITLE)
        title_text = title.inner_text() if title else ""
        is_self_chat = "(você)" in title_text.lower() or "(you)" in title_text.lower()
        shown = re.sub(r"\D", "", label + " " + title_text)
        if len(shown) >= 8:  # mostra número: precisa ser o mesmo
            return digits_match(shown, phone)
        return not is_self_chat  # contato salvo aparece pelo nome

    def _confirm_sent(self, message, timeout_s=12):
        """Retorna a linha (locator) da mensagem enviada, ou None se não foi possível confirmar."""
        expected = normalize_text(message)
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            try:
                rows = self.page.locator(", ".join(S.MESSAGE_ROWS))
                n = rows.count()
                for i in range(n - 1, max(-1, n - 4), -1):  # últimas linhas (lista virtualizada)
                    if expected in normalize_text(rows.nth(i).inner_text()):
                        return rows.nth(i)
            except Exception:
                pass
            self.page.wait_for_timeout(500)
        return None

    def _dump_popups(self, tag):
        """Salva screenshot + HTML dos menus/diálogos abertos (para calibrar seletores)."""
        self._screenshot(tag)
        try:
            d = config.debug_dir()
            d.mkdir(parents=True, exist_ok=True)
            html = self.page.evaluate(
                "sel => Array.from(document.querySelectorAll(sel)).map(e => e.outerHTML).join('\\n\\n')", S.DEBUG_POPUPS)
            (d / "{}-{}.html".format(time.strftime("%Y%m%d-%H%M%S"), tag)).write_text(html or "(nenhum menu aberto)", encoding="utf-8")
        except Exception:
            pass

    def _focus_composer(self):
        """Clica no campo de mensagem e garante que ele ficou com o foco (o layout pode mudar com mensagens chegando)."""
        comp = None
        for _ in range(3):
            comp = self._find(S.COMPOSER, 3000)
            if comp is None:
                return None
            human.move_and_click(self.page, comp, self.rng)
            human.pause(self.page, 500, 1000, self.rng)
            focused = self.page.evaluate(
                "sel => { const c = document.querySelector(sel); return !!c && (c === document.activeElement || c.contains(document.activeElement)); }",
                S.COMPOSER[0])
            if focused:
                return comp
            try:
                comp.focus()
            except Exception:
                pass
        return comp

    def _menu_open(self):
        return self._find(['[role="menu"]', '[role="dialog"]', '[data-testid="confirm-popup"]']) is not None

    def _escape_if_open(self):
        """Esc só quando há menu/diálogo aberto: com a conversa aberta e nada por cima, o Esc a FECHA."""
        if self._menu_open():
            self.page.keyboard.press("Escape")

    def _ensure_clean_state(self):
        """Sai de popups e do modo de seleção que tenham sobrado, sem fechar a conversa."""
        for _ in range(3):
            btn = self._find(S.CONFIRM_CANCEL) or self._find(S.CANCEL_SELECTION_BTN)
            if btn is not None:
                try:
                    human.move_and_click(self.page, btn, self.rng)
                    human.pause(self.page, 300, 700, self.rng)
                except Exception:
                    pass
            elif self._menu_open():
                self.page.keyboard.press("Escape")
                human.pause(self.page, 300, 600, self.rng)
            else:
                break

    def _state_hint(self):
        """Resumo do que está na tela, para diagnosticar falhas."""
        try:
            title = self._find(S.CHAT_TITLE)
            return " [tela: conversa={}; seleção ativa={}; menu/popup={}]".format(
                (title.inner_text().strip()[:30] if title else "nenhuma"),
                "sim" if self._find(S.CANCEL_SELECTION_BTN) else "não",
                "sim" if self._menu_open() else "não")
        except Exception:
            return ""

    def _chat_is_self(self):
        """True se a conversa aberta é a do próprio operador ('Você' / 'Mensagens para mim')."""
        if self._find(S.SELF_CHAT_MARKERS) is not None:
            return True
        title = self._find(S.CHAT_TITLE)
        text = (title.inner_text() if title else "").lower()
        return "(você)" in text or "(you)" in text

    def _exit_delete(self):
        """Sai do popup/modo de seleção de exclusão sem apagar nada."""
        for cands in (S.CONFIRM_CANCEL, S.CANCEL_SELECTION_BTN):
            btn = self._find(cands)
            if btn is not None:
                try:
                    human.move_and_click(self.page, btn, self.rng)
                    human.pause(self.page, 300, 700, self.rng)
                except Exception:
                    pass
        self._escape_if_open()

    # ---- leitura do chat (conteúdo, não posição) ----------------------------
    def _mounted_rows(self):
        """[(data-testid, texto normalizado, texto bruto)] das linhas montadas, na ordem da tela."""
        try:
            raw = self.page.evaluate(
                "sel => Array.from(document.querySelectorAll(sel)).map(r => [r.getAttribute('data-testid'), r.innerText])",
                ", ".join(S.MESSAGE_ROWS))
        except Exception:
            return []
        return [(tid, normalize_text(txt), txt) for tid, txt in raw]

    def _row_id_by_text(self, message):
        expected = normalize_text(message)
        for tid, norm, _ in reversed(self._mounted_rows()):
            if expected in norm:
                return tid
        return None

    def _selected_ids(self):
        """ids das mensagens com a caixa de seleção marcada (modo de exclusão)."""
        try:
            return self.page.evaluate(
                "sel => Array.from(document.querySelectorAll(sel)).filter(r => r.querySelector('input[type=checkbox]:checked')).map(r => r.getAttribute('data-testid'))",
                ", ".join(S.MESSAGE_ROWS))
        except Exception:
            return []

    def _wait_chat_quiet(self, timeout_s=8, quiet_polls=4):
        """Espera a conversa parar de mudar (resposta chegando, rolagem automática)."""
        last, same = None, 0
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline and same < quiet_polls:
            rows = self._mounted_rows()
            sig = (len(rows), rows[-1][0] if rows else None)
            same = same + 1 if sig == last else 0
            last = sig
            self.page.wait_for_timeout(500)

    def _scroll_chat(self, dy):
        try:
            box = self.page.locator("#main").first.bounding_box(timeout=2000)
            self.page.mouse.move(box["x"] + box["width"] * 0.5, box["y"] + box["height"] * 0.45)
            self.page.mouse.wheel(0, dy)
        except Exception:
            pass
        self.page.wait_for_timeout(500)

    def _id_present(self, our_id, scans=4):
        """True/False se a mensagem com ESTE id ainda existe (rolando p/ cima: a lista é virtualizada).
        Texto igual de envios anteriores não conta. None se a conversa não está montada."""
        mounted_any = False
        for _ in range(scans):
            rows = self._mounted_rows()
            if rows:
                mounted_any = True
                if any(tid == our_id for tid, _, _ in rows):
                    return True
            self._scroll_chat(-500)
        return False if mounted_any else None

    # ---- exclusão ------------------------------------------------------------
    def _scroll_bottom(self):
        """Leva a conversa ao FIM por JavaScript (não depende da roda do mouse nem de histórico longo)."""
        for _ in range(3):
            try:
                self.page.evaluate("""sel => {
                    const row = document.querySelector(sel);
                    let e = row;
                    while (e && e !== document.body) {
                        if (e.scrollHeight > e.clientHeight + 5 && /(auto|scroll)/.test(getComputedStyle(e).overflowY)) {
                            e.scrollTop = e.scrollHeight; return true;
                        }
                        e = e.parentElement;
                    }
                    return false;
                }""", ", ".join(S.MESSAGE_ROWS))
            except Exception:
                pass
            self.page.wait_for_timeout(400)
        self._scroll_chat(+20000)  # reforço: roda do mouse

    def _scroll_to_message(self, our_id, message, max_steps=6):
        """Vai ao fim da conversa (onde a mensagem recém-enviada está) e a leva ao topo da área visível.
        Se o id não existir mais, usa a última linha com o mesmo texto. Sobe só alguns passos, nunca 'infinito'.
        Retorna o id ou None."""
        self._scroll_bottom()
        for step in range(max_steps + 1):
            found = our_id if our_id and self.page.locator('[data-testid="{}"]'.format(our_id)).count() else None
            if not found:
                found = self._row_id_by_text(message)  # última linha montada com o nosso texto
            if found:
                try:
                    self.page.locator('[data-testid="{}"]'.format(found)).first.evaluate(
                        "e => e.scrollIntoView({block: 'start'})")
                except Exception:
                    pass
                self.page.wait_for_timeout(500)
                return found
            if step < max_steps:
                self._scroll_chat(-600)
        return None

    def _click_point(self, target):
        """Ponto de clique dentro do balão e dentro da área visível (entre cabeçalho e campo de mensagem)."""
        box = target.bounding_box(timeout=4000)
        if not box:
            return None
        top, bottom = 80.0, 600.0
        try:
            head = self.page.locator("#main header").first.bounding_box(timeout=1000)
            foot = self.page.locator("#main footer").first.bounding_box(timeout=1000)
            top, bottom = head["y"] + head["height"] + 8, foot["y"] - 8
        except Exception:
            pass
        y0, y1 = max(box["y"], top), min(box["y"] + box["height"], bottom)
        if y1 - y0 < 12:
            return None  # balão fora da área visível
        x = box["x"] + box["width"] * self.rng.uniform(0.3, 0.7)
        y = y0 + (min(y1 - y0, 80)) * self.rng.uniform(0.3, 0.7)
        return x, y

    def _open_delete_selection(self, testid, message):
        """Uma tentativa: rola até a NOSSA mensagem, abre o menu, 'Apagar', e confere que só ela ficou selecionada.
        Retorna (botão_da_barra, id) ou (None, motivo)."""
        our_id = self._scroll_to_message(testid, message)
        if not our_id:
            return None, "mensagem não encontrada no fim da conversa"
        self._wait_chat_quiet()  # mensagem chegando muda a posição de tudo
        our_id = self._scroll_to_message(our_id, message, max_steps=2)
        if not our_id:
            return None, "mensagem saiu da tela durante a espera"
        row = self.page.locator('[data-testid="{}"]'.format(our_id))
        bubble = row.locator('[data-testid="msg-container"]')
        target = bubble.first if bubble.count() else row.first
        point = self._click_point(target)
        if point is None:
            return None, "mensagem fora da área visível"
        x, y = point
        self.page.mouse.move(x, y, steps=self.rng.randint(8, 20))
        self.page.mouse.click(x, y, button="right")  # abre o menu da mensagem
        option = self._find(S.MSG_DELETE_OPTION, 5000)
        if option is None:  # alternativa: seta que aparece ao passar o mouse
            self._escape_if_open()
            self.page.mouse.move(x, y, steps=4)
            arrow = self._find(S.MSG_MENU_ARROW, 2000)
            if arrow is not None:
                human.move_and_click(self.page, arrow, self.rng)
                option = self._find(S.MSG_DELETE_OPTION, 3000)
        if option is None:
            self._dump_popups("delete-menu")
            self._escape_if_open()
            return None, "menu da mensagem não abriu"
        self._wait_stable(option, timeout_s=3)  # o menu anima ao abrir: espera assentar
        human.move_and_click(self.page, option, self.rng)
        bar_btn = self._find(S.DELETE_SELECTION_BTN, 4000)
        if bar_btn is None:
            self._dump_popups("delete-selection")
            self._exit_delete()
            return None, "a barra de exclusão não apareceu"
        if self._selected_ids() != [our_id]:  # NUNCA apagar se a selecionada não for a nossa mensagem
            self._dump_popups("delete-selection-mismatch")
            self._exit_delete()
            return None, "a mensagem selecionada não é a enviada"
        return bar_btn, our_id

    def _settle_after_delete(self, toast_timeout_s=20, extra_s=6):
        """O aviso 'Mensagem apagada para mim' aparece antes da exclusão sincronizar com o servidor. Fechar o
        navegador cedo perde a exclusão nos outros aparelhos: espera o aviso sumir, a rede assentar e um tempo extra."""
        deadline = time.monotonic() + toast_timeout_s
        while time.monotonic() < deadline and self._find(S.DELETE_TOAST) is not None:
            self.page.wait_for_timeout(500)
        try:
            self.page.wait_for_load_state("networkidle", timeout=8000)
        except Exception:
            pass
        self.page.wait_for_timeout(extra_s * 1000)

    def _delete_attempt(self, testid, message):
        """Uma tentativa completa de apagar. Retorna (ok, motivo)."""
        bar_btn, info = self._open_delete_selection(testid, message)
        if bar_btn is None:
            return False, info
        our_id = info
        human.move_and_click(self.page, bar_btn, self.rng)

        btn = self._find(S.DELETE_FOR_ME, 5000)
        if btn is None:
            self._dump_popups("delete-dialog")
            self._exit_delete()
            return False, "botão 'Apagar para mim' não encontrado"
        label = (btn.inner_text() or "").lower()
        if "mim" not in label and "for me" not in label:  # nunca clicar em 'para todos'
            self._dump_popups("delete-dialog")
            self._exit_delete()
            return False, "botão encontrado não é 'Apagar para mim'"
        human.move_and_click(self.page, btn, self.rng)

        # confirmação principal: o aviso do próprio WhatsApp ("Mensagem apagada para mim.")
        if self._find(S.DELETE_TOAST, 8000) is not None:
            self._settle_after_delete()  # espera o aviso sumir e a exclusão sincronizar ANTES de conferir/fechar
            if self.page.locator('[data-testid="{}"]'.format(our_id)).count():
                # o aviso apareceu mas a NOSSA linha continua na conversa: não conta como apagada
                self._dump_popups("delete-toast-but-present")
                self._exit_delete()
                return False, "o aviso de exclusão apareceu, mas a mensagem continua na conversa"
            return True, ""
        # sem aviso: confere pelo ID (nunca pelo texto, que pode ser igual ao de envios anteriores)
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline and (self._find(S.CONFIRM_POPUP) or self._find(S.DELETE_SELECTION_BTN)):
            self.page.wait_for_timeout(400)
        present = self._id_present(our_id)
        if present is False:
            self._settle_after_delete(toast_timeout_s=1)
            return True, ""
        self._dump_popups("delete-unconfirmed")
        self._exit_delete()
        if present is None:
            return False, "conversa não estava visível para confirmar a exclusão"
        return False, "a mensagem ainda está na conversa após apagar"

    def _delete_for_me(self, row, message, attempts=4):
        """Apaga a mensagem SOMENTE para o usuário ('Apagar para mim'), tentando algumas vezes e rolando até ela.
        Retorna (ok, motivo)."""
        try:
            testid = row.get_attribute("data-testid")
        except Exception:
            testid = None
        human.pause(self.page, 1500, 2500, self.rng)  # deixa o envio assentar (relógio -> enviado)
        why = "sem tentativa"
        for n in range(1, attempts + 1):
            try:
                ok, why = self._delete_attempt(testid, message)
            except Exception as exc:
                self._dump_popups("delete-error")
                self._exit_delete()
                ok, why = False, "erro: {}{}".format(str(exc).splitlines()[0][:100], self._state_hint())
            if ok:
                return True, ""
            if n < attempts:
                self._exit_delete()
                human.pause(self.page, 1500, 3000, self.rng)  # dá tempo da conversa assentar
        return False, "{} (após {} tentativas)".format(why, attempts)

    # ---- envio ---------------------------------------------------------
    def delete_sent(self, phone, message):
        """Só tenta APAGAR (para mim) a mensagem já enviada a `phone`; não envia nada.
        Retorna result(...) com deleted/delete_reason."""
        try:
            if self._blocked():
                return result(BLOCKED, "Aviso de bloqueio/limitação detectado no WhatsApp.")
            if not self.is_authenticated():
                return result(LOGIN_REQUIRED, "Sessão do WhatsApp Web não autenticada.")
            self._ensure_clean_state()
            status = self._open_via_number_link(phone)
            if status == NO_WHATSAPP:
                return result(NO_WHATSAPP, "Número sem WhatsApp.")
            if status != "ok" or not self._chat_is_for(phone):
                self._screenshot("retry-delete-open")
                return result(FAILED, "Não foi possível abrir a conversa com o número.")
            if self._chat_is_self():
                return result(SENT, "", deleted=None, kept=True,
                              delete_reason="destinatário é o próprio operador; mensagem mantida")
            self._scroll_bottom()
            tid = self._row_id_by_text(message)
            if tid is None:
                self._scroll_chat(-600)
                tid = self._row_id_by_text(message)
            if tid is None:
                return result(SENT, "", deleted=False,
                              delete_reason="mensagem não encontrada no fim da conversa (já apagada?)")
            row = self.page.locator('[data-testid="{}"]'.format(tid)).first
            deleted, why = self._delete_for_me(row, message)
            return result(SENT, "", deleted=deleted, delete_reason=why)
        except Exception as exc:
            self._screenshot("retry-delete-error")
            return result(FAILED, "Erro: {}".format(exc))

    def send_to(self, phone, message):
        try:
            if self._blocked():
                return result(BLOCKED, "Aviso de bloqueio/limitação detectado no WhatsApp.")
            if not self.is_authenticated():
                return result(LOGIN_REQUIRED, "Sessão do WhatsApp Web não autenticada.")
            self._ensure_clean_state()

            status = self._open_via_number_link(phone)
            if status == NO_WHATSAPP:
                return result(NO_WHATSAPP, "Número sem WhatsApp.")
            if status != "ok":
                self._screenshot("open-chat")
                extra = " Aviso do WhatsApp: {}".format(self.last_popup_text[:200]) if self.last_popup_text else ""
                return result(FAILED, "Não foi possível abrir a conversa com o número." + extra + self._state_hint())
            if not self._chat_is_for(phone):
                self._screenshot("header-mismatch")
                return result(FAILED, "Conversa aberta não corresponde ao número; envio cancelado.")

            composer = self._find(S.COMPOSER, 5000)
            if composer is None:
                self._screenshot("composer")
                return result(FAILED, "Campo de mensagem não encontrado.")
            is_self = self._chat_is_self()  # detectado antes de enviar
            for attempt in range(3):
                composer = self._focus_composer()  # colar só funciona com o campo em foco
                if composer is None:
                    break
                human.paste_text(self.page, message, self.rng)
                human.pause(self.page, 500, 1200, self.rng)
                composer = self._find(S.COMPOSER, 2000)
                typed = (composer.inner_text() or "").strip() if composer else ""
                if normalize_text(typed) == normalize_text(message):
                    break
                if composer is not None and typed:  # texto errado no campo: limpa (com o foco no campo!)
                    composer.press("Control+A")
                    composer.press("Backspace")
                human.pause(self.page, 600, 1200, self.rng)
            else:
                self._screenshot("typing-mismatch")
                return result(FAILED, "Texto colado não confere (campo sem foco ou texto diferente); envio cancelado." + self._state_hint())
            self.page.keyboard.press("Enter")
            row = self._confirm_sent(message)
            if row is not None:
                if is_self:  # destinatário é o próprio operador: mantém a mensagem para ele poder ler
                    return result(SENT, "Mensagem enviada.", deleted=None, kept=True,
                                  delete_reason="destinatário é o próprio operador; mensagem mantida")
                if config.delete_after_send() and not self._chat_is_self():
                    deleted, why = self._delete_for_me(row, message)
                else:
                    deleted, why = None, "exclusão desativada"
                return result(SENT, "Mensagem enviada.", deleted=deleted, delete_reason=why)
            self._screenshot("unconfirmed")
            return result(UNCERTAIN, "Não foi possível confirmar o envio; verifique no WhatsApp.")
        except Exception as exc:  # fluxo dependente do DOM externo
            self._screenshot("error")
            return result(FAILED, "Erro: {}".format(exc))
