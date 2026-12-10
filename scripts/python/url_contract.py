#!/usr/bin/env python3
"""Reference implementation of the HTML -> canvas app URL parameter contract (pv=1, rle-v1).

The HTML form (Phase 4) and the canvas app (Phase 5) implement the same rules; both are
tested against the shared vectors this script generates from the committed catalog::

    tests/fixtures/vX.Y.Z_UrlContractVectors.json   (prefix = newest existing fixture, else VERSION)

Specification: docs/architecture/v0.3.0_UrlParameterContract.md

Usage (from the repository root)::

    py -3 scripts/python/url_contract.py            # write the vectors
    py -3 scripts/python/url_contract.py --check    # verify the committed vectors are current

Project: auto-competencies | Last updated in project version 0.3.0 (2026-12-10)
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parent))

import catalog_model as cm  # noqa: E402

CONTRACT_VERSION = 1
ENCODING = "rle-v1"
URL_BUDGET = 2000
APP_URL = ("https://apps.gov.powerapps.us/play/e/default-e95f1b23-abaf-45ee-821d-b7ab251ab3bf/a/"
           "8f59c3a8-aa0b-4ee7-8745-b13da291bebe?tenantId=e95f1b23-abaf-45ee-821d-b7ab251ab3bf")
PARAM_ORDER = ["pv", "src", "fv", "cv", "ch", "role", "at", "ctd", "ps", "pe", "trn", "pos",
               "rs", "ni", "nc", "nn", "nu", "st", "ft", "ct", "cmt"]
REQUIRED = {"pv", "src", "fv", "cv", "role", "at", "ctd", "rs", "ni", "nc", "nn", "nu", "ft"}
ROLE_CODES = ["SCH", "ENR", "AOD", "SUP", "ALL"]
CODES = "CNXU"  # Competent, Needs additional training, not in scope (or retired), Unanswered
RLE_RE = re.compile(r"(?:[CNXU](?:[1-9]\d*)?)+")
RESERVED_PARAMS = {
    "amp%3bauthmode", "amp%3benableonbehalfof", "amp%3bhidenavbar", "amp%3blocale", "appmetadataversion", "authmode",
    "channeltype", "cordovapath", "correlationid", "debug", "delegatelaunchurl", "disablepreviewredirect", "embedderorigin",
    "enableonbehalfof", "groupid", "hideappsplash", "hidenavbar", "hint", "hostclienttype", "hostmode", "iframecontainerid",
    "isfullscreen", "ispreviewmode", "loader", "loadertype", "locale", "location", "packagekind", "packageproperties",
    "playerresourcespath", "playersessionid", "powerappslanguage", "screencolor", "sdkversion", "site", "skipappmetadata",
    "skipiframecreation", "skiplaunchappcache", "source", "sourcetime", "standaloneconsent", "teamid", "teamtype", "tenantid",
    "theme", "uselocalpackagehostresources", "userteamrole",
}
FIXTURE_GLOB = "v*_UrlContractVectors.json"


class ContractError(ValueError):
    pass


def encode_uri_component(value: str) -> str:
    """Exactly JavaScript's encodeURIComponent (UTF-8; A-Z a-z 0-9 - _ . ! ~ * ' ( ) unescaped)."""
    return quote(value, safe="-_.!~*'()")


def rle_encode(raw: str) -> str:
    if not raw or any(ch not in CODES for ch in raw):
        raise ContractError("raw responses must be a non-empty string of C, N, X, U")
    out, i = [], 0
    while i < len(raw):
        j = i
        while j < len(raw) and raw[j] == raw[i]:
            j += 1
        out.append(raw[i] + (str(j - i) if j - i > 1 else ""))
        i = j
    return "".join(out)


def rle_decode(rle: str, expected_length: int | None = None) -> str:
    if not RLE_RE.fullmatch(rle or ""):
        raise ContractError(f"invalid rle-v1 string: {rle[:40]!r}")
    raw = "".join(code * int(run or 1) for code, run in re.findall(r"([CNXU])(\d*)", rle))
    if expected_length is not None and len(raw) != expected_length:
        raise ContractError(f"decoded length {len(raw)} != expected {expected_length}")
    return raw


def counts(raw: str) -> dict[str, int]:
    nc, nn, nu = raw.count("C"), raw.count("N"), raw.count("U")
    return {"ni": nc + nn + nu, "nc": nc, "nn": nn, "nu": nu}


def scope_mask(document: dict, role: str) -> list[bool]:
    """In-scope flag per ResponseIndex 1..max (index 0 unused): active skills tagged for the role."""
    if role not in ROLE_CODES:
        raise ContractError(f"unknown role {role}")
    mask = [False] * (document["counts"]["maxResponseIndex"] + 1)
    for skill in document["skills"]:
        if skill["active"] and (skill["scopeAll"] if role == "ALL" else role in skill["roles"]):
            mask[skill["index"]] = True
    return mask


def fit_comments(url_without_comments: str, comments: str, budget: int = URL_BUDGET) -> tuple[str, bool]:
    """Return (comments to send, truncated). Cuts by code points, then back to the last whitespace."""
    if not comments:
        return "", False
    if len(url_without_comments) + len("&cmt=") + len(encode_uri_component(comments)) <= budget:
        return comments, False
    room = budget - len(url_without_comments) - len("&ct=1") - len("&cmt=")
    chars = list(comments)
    lo, hi = 0, len(chars)
    while lo < hi:  # longest prefix whose encoding fits
        mid = (lo + hi + 1) // 2
        if len(encode_uri_component("".join(chars[:mid]))) <= room:
            lo = mid
        else:
            hi = mid - 1
    cut = lo
    if cut < len(chars) and not chars[cut].isspace():
        back = next((k for k in range(cut - 1, -1, -1) if chars[k].isspace()), -1)
        if back > 0:
            cut = back
    return "".join(chars[:cut]).rstrip(), True


def build_url(params: dict[str, str], comments: str = "", base: str = APP_URL, budget: int = URL_BUDGET) -> tuple[str, dict]:
    """Canonical URL: parameters in PARAM_ORDER, empty values omitted, comments last and fitted to the budget."""
    unknown = set(params) - set(PARAM_ORDER)
    if unknown or {"ct", "cmt"} & set(params):
        raise ContractError(f"unexpected parameters: {sorted(unknown | ({'ct', 'cmt'} & set(params)))}")
    missing = REQUIRED - {k for k, v in params.items() if v not in (None, "")}
    if missing:
        raise ContractError(f"missing required parameters: {sorted(missing)}")
    parts = [f"{k}={encode_uri_component(str(params[k]))}" for k in PARAM_ORDER if params.get(k) not in (None, "")]
    url = base + ("&" if "?" in base else "?") + "&".join(parts)
    text, truncated = fit_comments(url, comments, budget)
    if truncated:
        url += "&ct=1"
    if text:
        url += "&cmt=" + encode_uri_component(text)
    if len(url) > budget:
        raise ContractError(f"URL is {len(url)} characters (budget {budget}) even without comments")
    return url, {"cmt": text, "commentsTruncated": truncated, "length": len(url)}


# --------------------------------------------------------------------------------------
# Test vectors
# --------------------------------------------------------------------------------------

LONG_COMMENT = ("I would like more practice with the CPRS Consults tab (status codes s, c, x, dc and pr) and with "
                "pulling VistA clinic reports before I work on my own. ")
UNICODE_COMMENT = "Café & résumé: need help with VEText 😀 – please schedule 30 min (2/3 sessions)."


def _raw(document: dict, role: str, pattern: str) -> str:
    mask = scope_mask(document, role)
    positions = [i for i in range(1, len(mask)) if mask[i]]
    raw = ["X"] * (len(mask) - 1)
    for k, index in enumerate(positions):
        code = "C"
        if pattern == "two-nat" and k in (0, len(positions) - 1):
            code = "N"
        elif pattern == "mixed":
            code = "N" if k in (4, 49) else "U" if k in (9, 99) else "C"
        elif pattern == "worst-case":
            code = "C" if k % 2 == 0 else "N"
        raw[index - 1] = code
    return "".join(raw)


def vectors(document: dict, project_ver: str) -> dict:
    ch = document["catalogHash"].split(":", 1)[1][:12]
    base_params = {"pv": str(CONTRACT_VERSION), "src": "html", "fv": "0.0.0-test", "cv": document["catalogVersion"], "ch": ch,
                   "at": "I", "ctd": "2026-12-09", "trn": "trainer@example.org", "pos": "Medical Support Assistant",
                   "st": "2026-12-10T09:00", "ft": "2026-12-10T09:45"}
    cases = [(role, pattern, "") for role in ROLE_CODES for pattern in ("all-competent", "two-nat", "mixed")]
    cases += [("SUP", "worst-case", ""), ("SCH", "two-nat", "Short comment: please review ISS with me."),
              ("ENR", "mixed", LONG_COMMENT * 12), ("AOD", "all-competent", UNICODE_COMMENT), ("SUP", "worst-case", LONG_COMMENT * 8)]
    out = []
    for role, pattern, comment in cases:
        raw = _raw(document, role, pattern)
        rs = rle_encode(raw)
        n = counts(raw)
        params = dict(base_params, role=role, rs=rs, **{k: str(v) for k, v in n.items()})
        if role == "ENR":
            params.update({"ps": "2026-12-01", "pe": "2026-12-31"})
        url, meta = build_url(params, comment)
        suffix = "" if not comment else "-comment" if not meta["commentsTruncated"] else "-comment-truncated"
        out.append({
            "id": f"{role}-{pattern}{suffix}", "role": role, "pattern": pattern,
            "raw": raw, "rs": rs, "counts": n, "comments": comment or None,
            "expected": {"url": url, "length": meta["length"], "commentsTruncated": meta["commentsTruncated"], "cmt": meta["cmt"] or None},
        })
    return {
        "contract": f"pv={CONTRACT_VERSION}", "encoding": ENCODING, "projectVersion": project_ver,
        "catalogVersion": document["catalogVersion"], "catalogHash": document["catalogHash"],
        "maxResponseIndex": document["counts"]["maxResponseIndex"], "appUrl": APP_URL, "urlBudget": URL_BUDGET,
        "paramOrder": PARAM_ORDER, "required": sorted(REQUIRED),
        "vectors": out,
    }


def fixture_path(root: Path) -> Path:
    folder = root / "tests" / "fixtures"
    existing = sorted(folder.glob(FIXTURE_GLOB), key=lambda p: cm.version_tuple(p.name.split("_", 1)[0][1:]))
    return existing[-1] if existing else folder / f"v{cm.project_version(root)}_UrlContractVectors.json"


def render(root: Path) -> tuple[Path, str]:
    path = fixture_path(root)
    document = cm.load_catalog_json(cm.latest_catalog_json(root))
    text = json.dumps(vectors(document, path.name.split("_", 1)[0][1:]), ensure_ascii=False, indent=1) + "\n"
    return path, text


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate or check the URL contract test vectors.")
    parser.add_argument("--check", action="store_true", help="Fail if the committed vectors are not current.")
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    root = cm.find_repo_root()
    path, text = render(root)
    rel = path.relative_to(root).as_posix()
    if args.check:
        current = path.is_file() and path.read_text(encoding="utf-8") == text
        print(f"{rel}: {'current' if current else 'OUT OF DATE - run url_contract.py'}")
        return 0 if current else 1
    cm.write_text(root, path, text)
    print(f"wrote {rel}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (cm.CatalogError, ContractError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
