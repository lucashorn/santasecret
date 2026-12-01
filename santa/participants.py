"""Cadastro, validação e normalização de participantes."""
import re
import uuid

from . import storage

FILE = "participants.json"


class ValidationError(ValueError):
    pass


# (DDI, bandeira, nome, tamanhos válidos do número nacional)
COUNTRIES = [
    ("55", "🇧🇷", "Brasil", (10, 11)),
    ("351", "🇵🇹", "Portugal", (9,)),
    ("1", "🇺🇸", "EUA/Canadá", (10,)),
    ("54", "🇦🇷", "Argentina", (10, 11)),
    ("595", "🇵🇾", "Paraguai", (9,)),
    ("598", "🇺🇾", "Uruguai", (8,)),
    ("56", "🇨🇱", "Chile", (9,)),
    ("34", "🇪🇸", "Espanha", (9,)),
]
_BY_CODE = {c[0]: c for c in COUNTRIES}


def country_of(phone):
    """Retorna (ddi, bandeira) pelo prefixo (o mais longo vence)."""
    digits = re.sub(r"\D", "", str(phone or ""))
    for code in sorted(_BY_CODE, key=len, reverse=True):
        if digits.startswith(code):
            return code, _BY_CODE[code][1]
    return "", "🌐"


def normalize_phone(raw, country="55"):
    """Retorna dígitos com DDI (ex.: 5511912345678) ou '' se inválido."""
    text = str(raw or "").strip()
    digits = re.sub(r"\D", "", text)
    if text.startswith("+") or text.startswith("00"):  # formato internacional
        digits = digits[2:] if text.startswith("00") else digits
        code, _ = country_of(digits)
        if code:
            nat = digits[len(code):]
            return digits if len(nat) in _BY_CODE[code][3] else ""
        return digits if 8 <= len(digits) <= 15 else ""
    country = country if country in _BY_CODE else "55"
    sizes = _BY_CODE[country][3]
    digits = digits.lstrip("0") if country != "55" else digits
    if len(digits) in sizes:
        return country + digits
    if digits.startswith(country) and len(digits) - len(country) in sizes:
        return digits
    return ""


def format_phone_display(digits):
    """5511912345678 -> +55 (11) 91234-5678 ; 351912345678 -> +351 912 345 678"""
    digits = re.sub(r"\D", "", str(digits or ""))
    code, _ = country_of(digits)
    nat = digits[len(code):] if code else digits
    if code == "55" and len(nat) >= 10:
        return "+55 ({}) {}-{}".format(nat[:2], nat[2:-4], nat[-4:])
    groups = [nat[i:i + 3] for i in range(0, len(nat), 3)]
    return "+{} {}".format(code, " ".join(groups)).strip()


def load():
    items = storage.read_json(FILE, [])
    if not isinstance(items, list):
        return []
    changed = False
    for item in items:
        if not item.get("id"):
            item["id"] = uuid.uuid4().hex[:8]
            changed = True
        only_digits = re.sub(r"\D", "", str(item.get("phone") or ""))
        if only_digits != item.get("phone"):
            item["phone"] = only_digits
            changed = True
    if changed:
        storage.write_json(FILE, items)
    return items


def add(name, phone, country="55"):
    name = (name or "").strip()
    if not name:
        raise ValidationError("Informe o nome do participante.")
    digits = normalize_phone(phone, country)
    if not digits:
        raise ValidationError("Telefone inválido para o país selecionado.")

    def _add(items):
        items = list(items) if isinstance(items, list) else []
        if any((i.get("name") or "").lower() == name.lower() for i in items):
            raise ValidationError("Já existe um participante com esse nome.")
        # Telefone duplicado é permitido por enquanto (testes com o mesmo número).
        items.append({"id": uuid.uuid4().hex[:8], "name": name, "phone": digits})
        return items

    storage.update_json(FILE, [], _add)


def remove(participant_id):
    storage.update_json(FILE, [], lambda items: [i for i in items if i.get("id") != participant_id])


def mask_phone(digits):
    """+55 (51) 9****-1234 : mantém DDI, DDD, 1º dígito e os 4 últimos."""
    digits = re.sub(r"\D", "", str(digits or ""))
    code, _ = country_of(digits)
    nat = digits[len(code):] if code else digits
    if len(nat) < 6:
        return "+" + code + " ****"
    if code == "55" and len(nat) >= 10:
        mid = nat[2:-4]
        return "+55 ({}) {}{}-{}".format(nat[:2], mid[0], "*" * (len(mid) - 1), nat[-4:])
    return "+{} {}{}".format(code, "*" * (len(nat) - 4), nat[-4:]).strip()


_PHONE_IN_TEXT = re.compile(r"\+?\d[\d\s().-]{8,}\d")


def mask_phones_in_text(text):
    """Mascara qualquer telefone que apareça dentro de um texto livre (ex.: motivo de falha)."""
    def _sub(m):
        digits = re.sub(r"\D", "", m.group(0))
        return mask_phone(digits) if 10 <= len(digits) <= 15 else m.group(0)
    return _PHONE_IN_TEXT.sub(_sub, str(text or ""))
