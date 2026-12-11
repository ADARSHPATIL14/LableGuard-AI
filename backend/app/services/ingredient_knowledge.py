import json
import re
import unicodedata
from functools import lru_cache
from urllib.parse import urlsplit

from app.config import BACKEND_DIR

DATASET = BACKEND_DIR / "app" / "data" / "ingredients" / "v1.json"
SOURCE_HOSTS = {"www.healthstarrating.gov.au", "www.fao.org", "codex.fao.org"}
CODE = re.compile(r"(?:ins\s*|e\s*)(\d{3,4}[a-z]?(?:\s*\([ivx]+\))?)", re.I)


def normalize_name(value):
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split()).strip(" .:")


def _alias_key(value):
    key = normalize_name(value)
    if CODE.fullmatch(key):
        return re.sub(r"\s+", "", key)
    return key


@lru_cache(maxsize=1)
def load_ingredients():
    data = json.loads(DATASET.read_text(encoding="utf-8"))
    sources = data["sources"]
    for source in sources.values():
        url = urlsplit(source["url"])
        if url.scheme != "https" or url.hostname not in SOURCE_HOSTS or url.username:
            raise ValueError("Invalid ingredient reference")
    by_alias = {}
    ids = set()
    for record in data["ingredients"]:
        if record["id"] in ids or record["fvnl"] not in {"none", "ordinary", "concentrated"}:
            raise ValueError("Invalid ingredient record")
        ids.add(record["id"])
        published = {**record, "sources": [sources[key] for key in record["sources"]]}
        for alias in (record["name"], *record["aliases"]):
            key = _alias_key(alias)
            if key in by_alias:
                raise ValueError(f"Duplicate ingredient alias: {key}")
            by_alias[key] = published
    return data["version"], by_alias


def identify_ingredient(name, aliases):
    key = _alias_key(name)
    direct = aliases.get(key)
    if direct:
        return "MATCHED", direct
    codes = list(CODE.finditer(key)) if re.search(r"\b(?:ins\s*|e\s*)\d", key) else []
    matches = {item["id"]: item for code in codes if (item := aliases.get(_alias_key(code.group())))}
    # A code can identify an ingredient on its own or under a functional heading.
    prefix = key[: codes[0].start()].strip(" :(-") if codes else ""
    if len(codes) == 1 and len(matches) == 1 and prefix in {
        "", "preservative", "emulsifier", "antioxidant", "acidity regulator", "raising agent", "stabilizer",
    }:
        return "MATCHED", next(iter(matches.values()))
    return ("AMBIGUOUS" if codes else "UNIDENTIFIED"), None
