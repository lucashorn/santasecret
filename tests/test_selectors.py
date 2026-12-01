"""Valida os seletores contra um DOM mínimo que reproduz a estrutura real do WhatsApp Web."""
import pytest

from santa.whatsapp import selectors as S

HTML = """
<div id="side"><input role="textbox" data-tab="3" type="text"></div>
<div id="pane-side"><div aria-label="Resultados da pesquisa." role="grid">
  <div role="row"><div data-testid="message-yourself-row"><span data-testid="you-label">(você)</span></div></div>
</div></div>
<div id="main"><header data-testid="conversation-header">
  <span data-testid="conversation-info-header-chat-title">+55 51 99999-0000</span></header>
  <div data-testid="conv-msg-A1"><a href="https://api.whatsapp.com/send/?phone=5551999990000&text&type=phone_number&app_absent=0">x</a></div>
  <footer><div contenteditable="true" role="textbox" data-testid="conversation-compose-box-input"
      aria-label="Digite uma mensagem para +55 51 99999-0000"></div></footer></div>
"""


@pytest.fixture(scope="module")
def page():
    sync_playwright = pytest.importorskip("playwright.sync_api").sync_playwright
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch()
        except Exception:
            pytest.skip("Chromium não instalado")
        pg = browser.new_page()
        pg.set_content(HTML)
        yield pg
        browser.close()


@pytest.mark.parametrize("role", ["SEARCH_BOX", "LOGGED_IN", "SELF_CHAT_ROW", "COMPOSER", "CHAT_TITLE", "MESSAGE_ROWS"])
def test_role_matches_first_candidate(page, role):
    assert page.locator(getattr(S, role)[0]).count() == 1


def test_number_link_matches_exact_phone(page):
    assert page.locator(S.number_link("5551999990000")[0]).count() == 1
    assert page.locator(S.number_link("5551888880000")[0]).count() == 0
