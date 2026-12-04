"""Paths and settings shared by every pipeline step."""

from __future__ import annotations

import functools
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
SITE_SRC = ROOT / "site"


@functools.lru_cache(maxsize=None)
def settings() -> dict:
    with open(ROOT / "config.yml", encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_yaml(path: Path):
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


@functools.lru_cache(maxsize=None)
def companies() -> list[dict]:
    return load_yaml(DATA / "companies.yaml") or []


@functools.lru_cache(maxsize=None)
def universities() -> list[dict]:
    return load_yaml(DATA / "universities.yaml") or []


@functools.lru_cache(maxsize=None)
def taxonomy() -> dict:
    return load_yaml(DATA / "taxonomy.yaml")


def user_agent() -> str:
    s = settings()["site"]
    return f"{s['name'].replace(' ', '')}/2.0 (+https://github.com/{s['repo']})"
