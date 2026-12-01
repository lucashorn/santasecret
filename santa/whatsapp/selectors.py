"""Seletores do WhatsApp Web, isolados por papel.

Cada papel é uma lista ordenada de candidatos (primeiro que casar vence).
Calibrados com o HTML real (pt-BR) em openspec/changes/amigo-secreto-whatsapp/wpp.html.
O WhatsApp muda o DOM com frequência: ajuste SOMENTE este arquivo.
"""

# Campo de busca da lista de conversas.
SEARCH_BOX = [
    'input[role="textbox"][data-tab="3"]',
    '#side input[role="textbox"]',
    '[aria-label="Pesquisar ou começar uma nova conversa"]',
    '[aria-label="Search or start a new chat"]',
]

# Presença indica sessão autenticada.
LOGGED_IN = ['#pane-side']

# Presença indica tela de QR Code / login.
QR_SCREEN = [
    'canvas[aria-label*="QR" i]',
    '[data-ref]',
    'text=/Use o WhatsApp no computador|Use WhatsApp on your computer|Log in to WhatsApp|Entrar no WhatsApp/',
]

# Linha da conversa "Você" (mensagens para si mesmo) nos resultados da busca.
SELF_CHAT_ROW = [
    '[data-testid="message-yourself-row"]',
    '#pane-side [role="row"]:has([data-testid="you-label"])',
]

# Campo de mensagem (o aria-label traz "Digite uma mensagem para <contato/número>").
COMPOSER = [
    '[data-testid="conversation-compose-box-input"]',
    '#main footer div[contenteditable="true"][role="textbox"]',
    '#main footer div[contenteditable="true"]',
]

# Marcadores do cabeçalho da conversa "Você" (calibrado com wpp.html): selo "(você)" e "Mensagens para mim".
SELF_CHAT_MARKERS = [
    '#main header [data-testid="you-label"]',
    '#main header [title="Mensagens para mim"]',
    '#main header [title="Message yourself"]',
    '#main header [data-testid="chat-subtitle"]:has-text("Mensagens para mim")',
]

CHAT_TITLE = ['[data-testid="conversation-info-header-chat-title"]']

# Cada mensagem da conversa aberta (usada para confirmar que o envio aconteceu).
MESSAGE_ROWS = ['#main [data-testid^="conv-msg-"]']

# Opção exibida após clicar no link do número (se o WhatsApp mostrar menu).
CHAT_WITH_OPTION = [
    '[role="menuitem"]:has-text("Conversar")',
    '[role="button"]:has-text("Conversar com")',
    '[role="button"]:has-text("Enviar mensagem")',
    '[role="menuitem"]:has-text("Chat with")',
    '[role="button"]:has-text("Message ")',
    'text=/^(Conversar com|Enviar mensagem|Chat with) /',
]

# Diálogo informando que o número não tem WhatsApp.
NOT_ON_WHATSAPP = [
    'text=/não está no WhatsApp|não usa o WhatsApp|não está registrado|is not on WhatsApp|isn.t on WhatsApp|número de telefone.*inválido|phone number.*invalid/i',
]

# Avisos de bloqueio/limitação (apenas dentro de diálogos).
BLOCK_WARNING = [
    '[role="dialog"]:has-text("banid")',
    '[role="dialog"]:has-text("banned")',
    '[role="dialog"]:has-text("spam")',
    '[role="dialog"]:has-text("suspens")',
]

DIALOG_CLOSE = [
    '[role="dialog"] button:has-text("OK")',
    '[role="dialog"] [aria-label="Fechar"]',
    '[role="dialog"] [aria-label="Close"]',
]


# Menu da mensagem (aberto com clique direito ou pela seta ao passar o mouse).
MSG_MENU_ARROW = [
    '[aria-label="Menu de contexto"]', '[aria-label="Context menu"]',
    '[data-icon="ic-chevron-down-menu"]', '[data-icon="down-context"]',
]
# Item "Apagar" do menu da mensagem (calibrado com menu.html: button[role=menuitem][aria-label=Apagar]).
MSG_DELETE_OPTION = [
    '[role="menu"] button[role="menuitem"][aria-label="Apagar"]',
    '[role="menu"] button[role="menuitem"][aria-label="Delete"]',
    '[role="menu"] [role="menuitem"]:has-text("Apagar")',
    '[role="menu"] [role="menuitem"]:has-text("Delete")',
]
# Depois de clicar em "Apagar" a mensagem fica selecionada e surge uma barra com:
SELECTED_COUNT = [
    'span[aria-live="polite"]:text-matches("^1 (selecionada|selected)$")',
]
DELETE_SELECTION_BTN = [
    'button[data-tab="10"][aria-label="Apagar"]', 'button[data-tab="10"][aria-label="Delete"]',
]
CANCEL_SELECTION_BTN = [
    'button[aria-label="Cancelar ação de apagar"]', 'button[aria-label="Cancel delete action"]',
]
# Aviso do próprio WhatsApp após apagar ("Mensagem apagada para mim." + botão Desfazer).
DELETE_TOAST = [
    'li[data-id="toastr"]:has-text("apagada para mim")', 'li[data-id="toastr"]:has-text("deleted for me")',
    '[role="status"]:has-text("apagada para mim")', '[role="status"]:has-text("deleted for me")',
]
CONFIRM_POPUP = ['[data-testid="confirm-popup"]']
# SOMENTE "para mim" (nunca "para todos"). Há dois popups: o do chat "Você" (data-testid=confirm-popup,
# 2 botões) e o de conversas com outras pessoas (role=dialog, 3 botões: todos / mim / cancelar).
DELETE_FOR_ME = [
    '[data-testid="confirm-popup"] button:has-text("Apagar para mim")',
    '[data-testid="confirm-popup"] button:has-text("Delete for me")',
    '[role="dialog"] [role="group"] button:has-text("Apagar para mim")',
    '[role="dialog"] [role="group"] button:has-text("Delete for me")',
    '[role="dialog"] button:has-text("Apagar para mim")',
    '[role="dialog"] button:has-text("Delete for me")',
]
CONFIRM_CANCEL = [
    '[data-testid="confirm-popup"] button:has-text("Cancelar")', '[data-testid="confirm-popup"] button:has-text("Cancel")',
    '[role="dialog"] [role="group"] button:has-text("Cancelar")', '[role="dialog"] [role="group"] button:has-text("Cancel")',
    '[role="dialog"] button:has-text("Cancelar")',
]
# Elementos do menu/diálogo salvos em data/debug quando a exclusão falha (para calibrar os seletores).
DEBUG_POPUPS = '[role="menu"], [role="dialog"], [data-testid="confirm-popup"], [aria-live="polite"], button[aria-label="Apagar"]'


def number_link(phone):
    """Link do número dentro de uma mensagem (usa o href para casar o telefone exato)."""
    return [
        '#main a[href*="phone={}"]'.format(phone),
        '#main a[href*="wa.me/{}"]'.format(phone),
    ]
