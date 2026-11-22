"""Check every reference: the DOI must resolve at doi.org and its registered title must match ours.

Writes evidence/references_check.json, which build_report.py refuses to build without (all must pass).
Only DOIs/URLs are sent; nothing about the project.
"""

import json
import re
import sys
import urllib.request
from difflib import SequenceMatcher
from pathlib import Path

HERE = Path(__file__).parent
UA = {"User-Agent": "xai-stability-studio-refcheck/1.0"}


def get(url: str) -> dict:
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        return json.loads(r.read())


def norm(s: str) -> str:
    return re.sub(r"[^a-z0-9 ]", "", re.sub(r"<[^>]+>", "", s.lower())).strip()


def registered_title(doi: str) -> str:
    try:
        m = get(f"https://api.crossref.org/works/{doi}")["message"]
        return ": ".join([m["title"][0], *m.get("subtitle", [])[:1]])
    except Exception:  # DataCite DOIs (arXiv, UCI, Research Square)
        return get(f"https://api.datacite.org/dois/{doi}")["data"]["attributes"]["titles"][0]["title"]


def check(ref: dict) -> dict:
    if "doi" not in ref:
        with urllib.request.urlopen(urllib.request.Request(ref["url"], headers=UA), timeout=30) as r:
            return {"key": ref["key"], "url": ref["url"], "status": r.status, "ok": r.status == 200}
    handle = get(f"https://doi.org/api/handles/{ref['doi']}")
    title = registered_title(ref["doi"])
    sim = SequenceMatcher(None, norm(title), norm(ref["title"])).ratio()
    return {
        "key": ref["key"],
        "doi": ref["doi"],
        "resolves": handle.get("responseCode") == 1,
        "registered_title": title,
        "similarity": round(sim, 3),
        "ok": handle.get("responseCode") == 1 and sim > 0.85,
    }


if __name__ == "__main__":
    out = []
    for ref in json.loads((HERE / "references.json").read_text(encoding="utf8")):
        try:
            out.append(check(ref))
        except Exception as e:  # noqa: BLE001 - recorded as a failed check
            out.append({"key": ref["key"], "ok": False, "error": str(e)})
        print(("ok  " if out[-1]["ok"] else "FAIL"), json.dumps(out[-1], ensure_ascii=False))
    (HERE / "evidence" / "references_check.json").write_text(
        json.dumps(out, indent=1, ensure_ascii=False), encoding="utf8"
    )
    sys.exit(0 if all(r["ok"] for r in out) else 1)
