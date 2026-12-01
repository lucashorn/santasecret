"""Persistência em JSON com escrita atômica e lock."""
import json
import os
import tempfile
import threading

from . import config

_lock = threading.RLock()


def path(name):
    return config.data_dir() / name


def read_json(name, default):
    with _lock:
        try:
            with open(path(name), "r", encoding="utf-8") as fh:
                return json.load(fh)
        except (FileNotFoundError, json.JSONDecodeError):
            return default


def write_json(name, payload):
    with _lock:
        target = path(name)
        target.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=str(target.parent), suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(payload, fh, ensure_ascii=False, indent=2)
                fh.write("\n")
            os.replace(tmp, target)
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)


def update_json(name, default, fn):
    """Lê, aplica fn(obj)->obj e grava sob o mesmo lock."""
    with _lock:
        obj = fn(read_json(name, default))
        write_json(name, obj)
        return obj
