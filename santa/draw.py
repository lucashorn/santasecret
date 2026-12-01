"""Sorteio do amigo secreto (permutação sem pontos fixos)."""
import random
import re
import time

from . import storage

FILE = "draw_result.json"
MIN_PARTICIPANTS = 3


class DrawError(ValueError):
    pass


def generate_pairs(participants, rng=random):
    if len(participants) < MIN_PARTICIPANTS:
        raise DrawError("São necessários ao menos {} participantes para sortear.".format(MIN_PARTICIPANTS))
    ids = [p["id"] for p in participants]
    for _ in range(5000):
        shuffled = ids[:]
        rng.shuffle(shuffled)
        if all(a != b for a, b in zip(ids, shuffled)):
            return [{"giver_id": a, "receiver_id": b} for a, b in zip(ids, shuffled)]
    raise DrawError("Não foi possível gerar um sorteio válido.")


def load():
    data = storage.read_json(FILE, {})
    return data if isinstance(data, dict) and data.get("pairs") else None


DEFAULT_NAME = "Amigo Secreto"
MAX_NAME = 60


def clean_name(raw):
    """Nome do sorteio: sem marcadores de formatação do WhatsApp (* _ `), espaços normalizados."""
    name = re.sub(r"[*_`~]", "", str(raw or ""))
    name = re.sub(r"\s+", " ", name).strip()
    if not name:
        raise DrawError("Informe o nome do sorteio.")
    if len(name) > MAX_NAME:
        raise DrawError("O nome do sorteio pode ter no máximo {} caracteres.".format(MAX_NAME))
    return name


def name_of(data):
    return (data or {}).get("name") or ""


def rename(raw):
    data = load()
    if not data:
        raise DrawError("Realize o sorteio antes de dar um nome.")
    data["name"] = clean_name(raw)
    storage.write_json(FILE, data)
    return data["name"]


def save(pairs, name=DEFAULT_NAME):
    payload = {"generated_at": time.strftime("%Y-%m-%d %H:%M:%S"), "name": clean_name(name), "pairs": pairs}
    storage.write_json(FILE, payload)
    return payload


def clear():
    storage.write_json(FILE, {})
