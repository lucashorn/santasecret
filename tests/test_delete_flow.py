"""Fluxo de exclusão contra um DOM simulado (mesma estrutura do WhatsApp Web: linhas com checkbox,
menu role=menu, barra com 'Apagar', modal de 3 botões). Pula se o Chromium não estiver instalado."""
import pytest

from santa.whatsapp.client import WhatsAppClient

MSG="Olá, Lucão! O sorteio do Amigo Secreto Natal foi realizado e o seu amigo é: Ana"
def html(mode):
    fill = "".join('<div class="row" data-testid="conv-msg-F%d"><input type="checkbox"><div data-testid="msg-container">conversa %d</div></div>' % (i, i) for i in range(40)) if mode == "scroll" else ""
    return """
<style>#main{height:500px;overflow:auto;position:relative;margin-top:100px} .row{padding:14px;border-bottom:1px solid #ccc}</style>
<div id="main">
 <div class="row" data-testid="conv-msg-OLD"><input type="checkbox"><div data-testid="msg-container">mensagem antiga qualquer</div></div>
 <div class="row" data-testid="conv-msg-OLDSAME"><input type="checkbox"><div data-testid="msg-container">%(m)s</div></div>
 <div class="row" data-testid="conv-msg-OURS"><input type="checkbox"><div data-testid="msg-container">%(m)s</div></div>
 <div class="row" data-testid="conv-msg-REPLY"><input type="checkbox"><div data-testid="msg-container">kkk valeu</div></div>
 %(fill)s
</div>
<script>
const MODE="%(mode)s"; window.log=[]; let ours=document.querySelector('[data-testid=conv-msg-OURS]'); const oursHTML=ours.outerHTML;
function sel(row){document.querySelectorAll('#main input').forEach(i=>i.checked=false); row.querySelector('input').checked=true;}
document.querySelectorAll('.row').forEach(row=>row.addEventListener('contextmenu',e=>{e.preventDefault();
 const target = (MODE==='wrong') ? document.querySelector('[data-testid=conv-msg-REPLY]') : row;  // 'wrong': o menu abre na resposta
 const m=document.createElement('div');m.setAttribute('role','menu');m.style.cssText='position:fixed;left:600px;top:100px';
 m.innerHTML='<button role="menuitem" aria-label="Apagar" id="del">Apagar</button>';document.body.appendChild(m);
 window.menus=(window.menus||0)+1; if(MODE==='flaky' && window.menus===1){ setTimeout(()=>m.remove(), 1200); }  // mensagem nova fecha o menu
 m.querySelector('#del').onclick=()=>{m.remove(); sel(target);
  const bar=document.createElement('div');bar.style.cssText='position:fixed;left:600px;top:300px';
  bar.innerHTML='<button data-tab="10" aria-label="Cancelar ação de apagar" id="c">x</button><span aria-live="polite">1 selecionada</span><button data-tab="10" aria-label="Apagar" id="b">lixeira</button>';document.body.appendChild(bar);
  bar.querySelector('#c').onclick=()=>{bar.remove();document.querySelectorAll('#main input').forEach(i=>i.checked=false);window.log.push('cancelou-selecao')};
  bar.querySelector('#b').onclick=()=>{const d=document.createElement('div');d.setAttribute('role','dialog');d.style.cssText='position:fixed;left:600px;top:200px';
   d.innerHTML='<div role="group"><button id=all>Apagar para todos</button><button id=me>Apagar para mim</button><button id=no>Cancelar</button></div>';document.body.appendChild(d);
   d.querySelector('#all').onclick=()=>window.log.push('TODOS!!');
   d.querySelector('#no').onclick=()=>{d.remove();window.log.push('cancelou-popup')};
   d.querySelector('#me').onclick=()=>{window.log.push('apagou:'+target.dataset.testid); d.remove(); bar.remove(); target.remove();
     if(MODE==='normal'||MODE==='notoast'){ if(MODE==='normal'){const t=document.createElement('ul');t.innerHTML='<li data-id="toastr" role="status"><span>Mensagem apagada para mim.</span><button>Desfazer</button></li>';document.body.appendChild(t);} }
     if(MODE==='virtual'){ // ilusão de virtualização: a linha some do DOM, mas NÃO foi apagada; volta quando rola
        window.addEventListener('wheel',()=>{ if(!document.querySelector('[data-testid=conv-msg-OURS]')) document.querySelector('#main').insertAdjacentHTML('afterbegin', oursHTML); },{once:true}); }};};
 };}));
</script>""" % {"m":MSG,"mode":mode,"fill":fill}


@pytest.fixture(scope="module")
def browser():
    sync_playwright = pytest.importorskip("playwright.sync_api").sync_playwright
    with sync_playwright() as p:
        try:
            b = p.chromium.launch()
        except Exception:
            pytest.skip("Chromium não instalado")
        yield b
        b.close()


def run(browser, mode, attempts=3):
    pg = browser.new_page(viewport={"width": 900, "height": 650})
    pg.set_content(html(mode))
    c = WhatsAppClient()
    c.page = pg
    result = c._delete_for_me(pg.locator('[data-testid="conv-msg-OURS"]'), MSG, attempts=attempts)
    return result, pg.evaluate("window.log")


def test_deletes_for_me_and_confirms_by_content(browser):
    (ok, why), log = run(browser, "normal")
    assert ok and log == ["apagou:conv-msg-OURS"]


def test_never_deletes_when_selection_is_not_our_message(browser):
    (ok, why), log = run(browser, "wrong")
    assert not ok and "selecionada não é a enviada" in why
    assert not any(l.startswith("apagou") or l == "TODOS!!" for l in log)


def test_row_vanishing_by_virtualization_is_not_reported_as_deleted(browser):
    (ok, why), log = run(browser, "virtual", attempts=1)  # 1 tentativa: a linha só sumiu, nada foi apagado
    assert not ok and "ainda está na conversa" in why


def test_identical_older_message_does_not_confuse_confirmation_without_toast(browser):
    # sem o aviso do WhatsApp, a confirmação por ID deve ignorar a mensagem antiga com texto idêntico
    (ok, why), log = run(browser, "notoast")
    assert ok and log == ["apagou:conv-msg-OURS"]


def test_scrolls_to_message_far_above_the_visible_area(browser):
    (ok, why), log = run(browser, "scroll")
    assert ok and log == ["apagou:conv-msg-OURS"]


def test_retries_when_menu_closes_midway(browser):
    (ok, why), log = run(browser, "flaky")
    assert ok and log == ["apagou:conv-msg-OURS"]
