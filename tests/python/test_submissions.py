"""Tests for the submissions list schema (D3) and its generated SharePoint deliverables.

Run: .venv/Scripts/python -m pytest -q tests/python   (CI: python -m pytest -q tests/python)

Project: auto-competencies | Last updated in project version 0.3.0 (2026-12-10)
"""

from __future__ import annotations

import json
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "python"))

import build_sp_submissions_workbook as bsw  # noqa: E402
import catalog_model as cm  # noqa: E402
import sp_schema as sps  # noqa: E402
import submissions_model as sm  # noqa: E402
import url_contract as uc  # noqa: E402


@pytest.fixture(scope="module")
def document() -> dict:
    return cm.load_catalog_json(cm.latest_catalog_json(ROOT))


@pytest.fixture(scope="module")
def columns(document) -> list[sps.ListColumn]:
    return sm.submission_columns(document)


def test_names_types_and_choices_are_valid(columns):
    assert sps.check_columns(columns) == []
    assert columns[0].name == "Title"
    assert all(len(c.name) <= sps.INTERNAL_NAME_MAX for c in columns)


def test_requested_column_groups_exist(columns, document):
    names = {c.name for c in columns}
    for prefix in ("Employee", "Supervisor", "Trainer"):
        assert {f"{prefix}_person", f"{prefix}Name_text", f"{prefix}Email_text", f"{prefix}UPN_text", f"{prefix}JobTitle_text"} <= names
    for who in ("Trainer", "Supervisor"):  # received / signed date-times and comments per approver (D-025, D-026)
        assert {f"{who}NotifiedOn_dt", f"{who}ReceivedOn_dt", f"{who}SignedOn_dt", f"{who}Decision_choice", f"{who}Comments_mtext"} <= names
    assert {"ClassroomCompletedOn_dt", "SubmittedOn_dt", "EmployeeComments_mtext", "SkillsReport_html", "CatalogReferenceUrl_url"} <= names
    for year in range(1, sm.RECERT_YEARS + 1):
        assert {f"Recert{year:02d}Due_date", f"Recert{year:02d}EmployeeSignedOn_dt", f"Recert{year:02d}SupervisorSignedOn_dt"} <= names
    systems = [c for c in columns if c.group == "K"]
    assert [c.name for c in systems] == [f"Sys{s['code']}_choice" for s in document["systems"]]
    topics = next(c for c in columns if c.name == "TopicsNeedTraining_choices")
    assert list(topics.choices) == [t["name"] for t in document["topics"]] and topics.fill_in


def test_url_parameters_map_to_columns(columns):
    mapped = {c.param for c in columns if c.param}
    assert mapped <= set(uc.PARAM_ORDER)
    assert set(uc.PARAM_ORDER) - mapped == set(), "every contract parameter is stored in a column"


def test_row_size_and_lookup_budget(columns):
    size = sps.row_size(columns)
    assert size["totalBytes"] < size["usableBytes"] * 0.75
    assert size["lookupColumns"] <= size["lookupThreshold"]


def test_schema_xml_is_well_formed(columns):
    for c in columns[1:]:
        field = ET.fromstring(sps.schema_xml(c))
        assert field.get("Name") == field.get("StaticName") == field.get("DisplayName") == c.name
        if c.sp_type in ("Choice", "MultiChoice"):
            assert [e.text for e in field.iter("CHOICE")] == list(c.choices)
        if c.sp_type == "NoteHtml":
            assert field.get("RichTextMode") == "FullHtml"


def _xlsx_entries(path: Path) -> list[tuple[str, bytes]]:
    with zipfile.ZipFile(path) as archive:
        return [(info.filename, archive.read(info.filename)) for info in archive.infolist()]


def test_outputs_are_current_and_deterministic(tmp_path):
    prefix = bsw.output_prefix(ROOT)
    paths = bsw.build(ROOT, tmp_path / "dist", tmp_path / "sp", prefix)
    for generated in paths:
        committed = ROOT / ("src/sharePoint" if generated.parent.name == "sp" else "dist") / generated.name
        assert committed.is_file(), f"missing committed output {committed.name} - run build_sp_submissions_workbook.py"
        if generated.suffix == ".xlsx":
            assert _xlsx_entries(generated) == _xlsx_entries(committed), f"{committed.name} is out of date - rebuild it"
        else:
            assert generated.read_bytes() == committed.read_bytes(), f"{committed.name} is out of date - rebuild it"


def test_provisioning_script_never_touches_items():
    script = next((ROOT / "dist").glob(f"{bsw.output_prefix(ROOT)}_SP_HASCompetencySubmissions_Provision.js")).read_text(encoding="utf-8")
    assert "skipItems: true" in script and "var ITEMS = /*__ITEMS__*/[];" in script
    schema = json.loads(next((ROOT / "src" / "sharePoint").glob(bsw.SCHEMA_GLOB)).read_text(encoding="utf-8"))
    assert schema["list"]["title"] == sm.LIST_TITLE and len(schema["views"]) == 6
