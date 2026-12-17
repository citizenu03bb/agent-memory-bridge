"""Private candidate collection for E3d. Discard metadata and all later turns."""
import json
import re
from urllib.parse import urlencode
from urllib.request import urlopen

from .e3cd import RUNS, norm

URL = "https://datasets-server.huggingface.co/filter?"
LANGS = {"fr": "French", "en": "English"}


def candidate(row, language):
    if row["language"] != language or row["toxic"] or row["redacted"] or not row["conversation"]:
        return None
    turn = row["conversation"][0]
    if (turn["role"] != "user" or turn["language"] != language or turn["toxic"] or turn["redacted"]):
        return None
    q = turn["content"].strip()
    if not 15 <= len(q) <= 170 or q.count("?") != 1 or not q.endswith("?"):
        return None
    if re.search(r"[\r\n@<>/{}\[\]`_=]|https?|www|\d{3}|\w\.\w|\b(?:my|our|mon|ma|mes|notre|email|address|adresse|password|phone|téléphone)\b", q, re.I):
        return None
    return q


def collect(lang):
    path = RUNS / f"candidates-{lang}.txt"
    if path.exists():
        raise FileExistsError(path)
    language = LANGS[lang]
    found = {}
    for offset in range(0, 4000, 100):
        params = dict(dataset="allenai/WildChat-1M", config="default", split="train",
                      where=f'''"language"='{language}' AND "toxic"=false AND "redacted"=false''',
                      offset=offset, length=100)
        with urlopen(URL + urlencode(params), timeout=80) as f:
            rows = json.load(f)["rows"]
        for item in rows:
            text = candidate(item["row"], language)
            if text:
                found.setdefault(norm(text), text)
        print(lang, offset, len(found), flush=True)
        if len(found) >= 70 or not rows:
            break
    with path.open("x") as f:
        for text in list(found.values())[:70]:
            print(text, file=f)


if __name__ == "__main__":
    for key in LANGS:
        if not (RUNS / f"candidates-{key}.txt").exists():
            collect(key)
