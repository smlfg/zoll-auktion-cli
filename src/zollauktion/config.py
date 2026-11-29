from __future__ import annotations

import json
import os
import stat
from pathlib import Path

from .errors import UsageError

APP_NAME = "zoll-auktion-cli"


def _base(env_name: str, default_parts: tuple[str, ...]) -> Path:
    value = os.environ.get(env_name)
    if value:
        return Path(value)
    return Path.home().joinpath(*default_parts)


def config_dir() -> Path:
    return _base("XDG_CONFIG_HOME", (".config",)) / APP_NAME


def state_dir() -> Path:
    return _base("XDG_STATE_HOME", (".local", "state")) / APP_NAME


def cache_dir() -> Path:
    return _base("XDG_CACHE_HOME", (".cache",)) / APP_NAME


def ensure_private_dir(path: Path) -> None:
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        path.chmod(0o700)
    except OSError:
        pass


def write_private_json(path: Path, data: object) -> None:
    ensure_private_dir(path.parent)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(
        json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    try:
        temporary.chmod(0o600)
    except OSError:
        pass
    os.replace(temporary, path)
    try:
        path.chmod(0o600)
    except OSError:
        pass


def read_json(path: Path, default):
    try:
        with path.open(encoding="utf-8") as handle:
            return json.load(handle)
    except FileNotFoundError:
        return default
    except (OSError, json.JSONDecodeError):
        return default


class Config:
    def __init__(self, path: Path | None = None):
        self.path = path or (config_dir() / "config.json")
        raw = read_json(self.path, {})
        self.data = raw if isinstance(raw, dict) else {}

    @property
    def plz(self) -> str | None:
        value = self.data.get("plz")
        return str(value) if isinstance(value, str) and value else None

    @property
    def umkreis(self) -> int | None:
        value = self.data.get("umkreis")
        return int(value) if isinstance(value, int) and value > 0 else None

    def save(self) -> None:
        write_private_json(self.path, self.data)

    def set_plz(self, plz: str) -> None:
        if not (len(plz) == 5 and plz.isdigit()):
            raise UsageError(
                f"Ungültige PLZ {plz!r}. Erwartet werden fünf Ziffern.",
                "zollauktion config plz 74072",
            )
        self.data["plz"] = plz
        self.save()

    def set_umkreis(self, umkreis: str) -> None:
        try:
            value = int(umkreis)
        except (TypeError, ValueError):
            value = 0
        if value <= 0:
            raise UsageError(
                f"Ungültiger Umkreis {umkreis!r}. Erwartet wird eine positive Ganzzahl in km.",
                "zollauktion config umkreis 50",
            )
        self.data["umkreis"] = value
        self.save()

    def reset(self) -> None:
        try:
            self.path.unlink()
        except FileNotFoundError:
            pass
        except OSError as exc:
            raise UsageError(
                f"Konfiguration konnte nicht entfernt werden: {exc}",
                f"Datei {self.path} manuell löschen.",
            ) from None
        self.data = {}


class WatchStore:
    def __init__(self, path: Path | None = None):
        self.path = path or (state_dir() / "watch.json")
        raw = read_json(self.path, {})
        self.data = raw if isinstance(raw, dict) else {}
        searches = self.data.get("suchen")
        self.searches = searches if isinstance(searches, dict) else {}

    def get(self, key: str) -> dict | None:
        value = self.searches.get(key)
        return value if isinstance(value, dict) else None

    def set(self, key: str, entry: dict) -> None:
        self.searches[key] = entry
        self.data["suchen"] = self.searches
        write_private_json(self.path, self.data)


def file_mode(path: Path) -> int | None:
    try:
        return stat.S_IMODE(path.stat().st_mode)
    except OSError:
        return None
