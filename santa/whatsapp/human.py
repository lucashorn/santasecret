"""Helpers que imitam interação humana."""
import random


def delay_seconds(lo, hi, rng=random):
    """Intervalo aleatório entre mensagens (inclusive nos limites)."""
    return rng.uniform(lo, hi)


def keystroke_delay_ms(rng=random):
    base = rng.uniform(60, 220)
    if rng.random() < 0.08:  # pausa ocasional, como quem pensa
        base += rng.uniform(250, 700)
    return base


def pause(page, lo_ms=400, hi_ms=1400, rng=random):
    page.wait_for_timeout(rng.uniform(lo_ms, hi_ms))


def _viewport_height(page):
    try:
        return page.evaluate("window.innerHeight")
    except Exception:
        return None


def move_and_click(page, locator, rng=random, timeout=4000):
    """Move o mouse até o elemento e clica. Se o elemento sumir (menu que fecha), falha em ~4 s, não em 30 s.
    Se o elemento estiver fora da área visível (ex.: menu cortado no rodapé), rola até ele ou clica via DOM,
    em vez de clicar em coordenadas fora da página."""
    box = locator.bounding_box(timeout=timeout)
    if box:
        vh = _viewport_height(page)
        if vh and (box["y"] < 0 or box["y"] + box["height"] > vh):
            try:
                locator.scroll_into_view_if_needed(timeout=2000)
                box = locator.bounding_box(timeout=timeout) or box
            except Exception:
                pass
            if box["y"] < 0 or box["y"] + box["height"] > vh:
                locator.evaluate("e => e.click()")  # menu fixo que não rola: clica pelo DOM
                return
        x = box["x"] + box["width"] * rng.uniform(0.25, 0.75)
        y = box["y"] + box["height"] * rng.uniform(0.3, 0.7)
        page.mouse.move(x, y, steps=rng.randint(8, 25))
        page.wait_for_timeout(rng.uniform(80, 300))
        page.mouse.click(x, y)
    else:
        locator.click(timeout=timeout)


def type_text(page, text, rng=random):
    """Digita caractere a caractere com atraso variável."""
    for ch in text:
        if ch == "\n":
            page.keyboard.press("Shift+Enter")
        else:
            page.keyboard.type(ch)
        page.wait_for_timeout(keystroke_delay_ms(rng))


def paste_text(page, text, rng=random):
    """Cola o texto de uma vez (Ctrl+V com área de transferência; fallback: inserção direta)."""
    page.wait_for_timeout(rng.uniform(300, 800))
    try:
        page.evaluate("t => navigator.clipboard.writeText(t)", text)
        page.keyboard.press("Control+V")
    except Exception:
        page.keyboard.insert_text(text)
