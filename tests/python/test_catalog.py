"""Tests for the competency catalog model, the committed catalog and the SharePoint builder.

Run: .venv/Scripts/python -m pytest -q tests/python   (CI: python -m pytest -q tests/python)
Tests that need the local-only master workbook are skipped when it is absent (for example in CI).

Project: auto-competencies | Last updated in project version 0.2.0 (2026-12-10)
"""

from __future__ import annotations

import re
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "python"))

import catalog_model as cm  # noqa: E402
import build_sp_catalog_workbook as spb  # noqa: E402


@pytest.fixture(scope="module")
def document() -> dict:
    path = cm.latest_catalog_json(ROOT)
    assert path is not None, "no committed catalog JSON in src/data/catalog"
    return cm.load_catalog_json(path)  # also verifies catalogHash


# --- helpers -------------------------------------------------------------------------------


def test_sanitize_url_removes_personal_and_tracking_parameters():
    personal = "ovuser"  # personal-identifier parameter (kept out of literal URLs so the hygiene scan stays clean)
    url = ("https://dvagov.sharepoint.com/sites/X/Shared%20Documents/Forms/AllItems.aspx?csf=1&web=1&e=abc&CID=1"
           f"&id=%2Fsites%2FX%2FShared%20Documents%2FGuide&{personal}=tenant%2Cperson%40example%2Eorg&clickparams=xyz")
    clean = cm.sanitize_url(url)
    assert clean == "https://dvagov.sharepoint.com/sites/X/Shared%20Documents/Forms/AllItems.aspx?id=%2Fsites%2FX%2FShared%20Documents%2FGuide"
    assert personal not in clean and "example" not in clean
    assert cm.sanitize_url("https://www.va.gov/vhapublications/publications.cfm?Pub=1") == "https://www.va.gov/vhapublications/publications.cfm?Pub=1"
    assert cm.sanitize_url(" https://epas.example.org ") == "https://epas.example.org"
    assert cm.sanitize_url("n/a") == ""


def test_roles_and_scope():
    assert cm.normalize_roles("Enrollment; AODs; Supervisors;") == "Enrollment; AOD; Supervisor"
    assert cm.normalize_roles("Supervisors;") == "Supervisor"
    assert cm.normalize_roles("All") == "All"
    scope = cm.role_scope("All")
    assert all(scope.values())
    scope = cm.role_scope("Enrollment; Supervisor")
    assert scope["ScopeEnrollment_bool"] and scope["ScopeSupervisor_bool"]
    assert not scope["ScopeScheduler_bool"] and not scope["ScopeAll_bool"]
    with pytest.raises(cm.CatalogError):
        cm.normalize_roles("Nurses")


def test_verification_codes():
    assert cm.normalize_verification("Observation; Demonstration; Verbalize; ") == "OB/D/V"
    assert cm.normalize_verification("Verbalize; ") == "V"
    assert cm.normalize_verification("V/D/OB") == "OB/D/V"
    assert cm.verification_words("OB/D/V") == "Observation; Demonstration; Verbalization"


def test_short_text_limit():
    text = "word " * 100
    short = cm.short_text(text)
    assert len(short) <= cm.SP_TEXT_MAX and short.endswith("…")
    assert cm.short_text("Line one\n• bullet") == "Line one • bullet"


def test_column_names_follow_d019():
    assert cm.check_column_names() == []
    assert all(len(c.name) <= cm.SP_INTERNAL_NAME_MAX for c in cm.CATALOG_COLUMNS)
    assert len(set(cm.CATALOG_COLUMN_NAMES)) == len(cm.CATALOG_COLUMN_NAMES)


# --- committed catalog -----------------------------------------------------------------------


def test_catalog_integrity(document):
    skills = document["skills"]
    keys = [s["key"] for s in skills]
    indexes = [s["index"] for s in skills]
    assert len(keys) == len(set(keys)) == document["counts"]["skills"]
    assert len(indexes) == len(set(indexes))
    assert min(indexes) == 1 and max(indexes) == document["counts"]["maxResponseIndex"]
    topics = {t["code"]: t for t in document["topics"]}
    subtopics = {s["code"]: s for s in document["subtopics"]}
    for s in skills:
        assert cm.SKILL_KEY_RE.fullmatch(s["key"]), s["key"]
        assert s["topic"] in topics
        if s["subtopic"]:
            assert subtopics[s["subtopic"]]["topic"] == s["topic"]
        assert s["text"].strip() and len(s["text"]) <= cm.SP_NOTE_MAX
        assert s["verification"] and all(c in cm.VERIFICATION_NAMES for c in s["verification"].split("/"))
        assert cm.normalize_roles(s["targetRoles"]) == s["targetRoles"]
        assert s["scopeAll"] == (s["targetRoles"] == "All")
    for t in document["topics"]:
        assert t["skillCount"] == sum(1 for s in skills if s["topic"] == t["code"])


def test_catalog_has_no_private_data(document):
    blob = str(document)
    assert not re.search(r"(?i)[a-z0-9._%+-]+@va\.gov", blob)
    assert "ovuser" not in blob.lower()
    for s in document["skills"]:
        if s["link"]:
            assert cm.sanitize_url(s["link"]) == s["link"]


def test_published_text_outputs_have_no_private_data():
    patterns = ["src/data/catalog/*", "src/sharePoint/*.json", "dist/*.js", "docs/catalog/*.html"]
    files = sorted({p for pattern in patterns for p in ROOT.glob(pattern) if p.is_file()})
    assert files, "no published outputs found"
    for path in files:
        text = path.read_text(encoding="utf-8-sig").lower()
        assert not re.search(r"[a-z0-9._%+-]+@va\.gov", text), f"e-mail address in {path.name}"
        assert "ovuser" not in text, f"personal link parameter in {path.name}"


def test_catalog_cleanup_decisions(document):
    names = {t["code"]: t["name"] for t in document["topics"]}
    assert names["CPRS-CON"] == "CPRS: Consults"  # R4
    assert {"EPAS-NAV", "EPAS-REQ", "EPAS-ACC"} <= set(names)  # R5
    texts = [s["text"] for s in document["skills"]]
    assert not any("Verbalize;" in t for t in texts)  # R2
    assert not any("AudiCARE" in t or "Edibility" in t for t in texts)  # R6
    audits = [s for s in document["skills"] if s["topic"] == "AUDT"]
    assert audits and all(s["targetRoles"] == "Supervisor" for s in audits)  # D-017


# --- builders --------------------------------------------------------------------------------


def _xlsx_entries(path: Path) -> list[tuple[str, bytes]]:
    with zipfile.ZipFile(path) as archive:
        return [(info.filename, archive.read(info.filename)) for info in archive.infolist()]


def test_sp_outputs_are_current_and_deterministic(tmp_path):
    paths = spb.build(ROOT, tmp_path / "dist", tmp_path / "sp")
    for generated in paths:
        committed = ROOT / ("src/sharePoint" if generated.parent.name == "sp" else "dist") / generated.name
        assert committed.is_file(), f"missing committed output {committed.name} - run build_sp_catalog_workbook.py"
        if generated.suffix == ".xlsx":
            # Deflate output differs between zlib builds (e.g. zlib-ng on Windows), so compare the unzipped parts.
            assert _xlsx_entries(generated) == _xlsx_entries(committed), f"{committed.name} is out of date - rebuild it"
        else:
            assert generated.read_bytes() == committed.read_bytes(), f"{committed.name} is out of date - rebuild it"


def test_schema_matches_columns(document):
    schema = spb.list_schema(document, document["projectVersion"])
    names = [f["name"] for f in schema["fields"]]
    assert names == [c for c in cm.CATALOG_COLUMN_NAMES if c != "Title"]
    for field in schema["fields"]:
        assert f'Name="{field["name"]}"' in field["schemaXml"] and f'StaticName="{field["name"]}"' in field["schemaXml"]
    items = spb.provisioning_items(document)
    assert len(items) == len(document["skills"])
    assert set(items[0]) == set(cm.CATALOG_COLUMN_NAMES)


def test_master_rebuild_matches_committed_catalog(document):
    try:
        master = cm.find_master(ROOT)
    except cm.CatalogError:
        pytest.skip("local-only master workbook not present")
    catalog = cm.load_master(master)
    rebuilt = cm.catalog_document(catalog, document["projectVersion"])
    assert rebuilt["catalogHash"] == document["catalogHash"], "committed catalog is out of date - run build_catalog.py"
