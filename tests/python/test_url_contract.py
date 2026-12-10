"""Tests for the URL parameter contract (pv=1, rle-v1) and its shared test vectors.

Run: .venv/Scripts/python -m pytest -q tests/python   (CI: python -m pytest -q tests/python)

Project: auto-competencies | Last updated in project version 0.3.0 (2026-12-10)
"""

from __future__ import annotations

import json
import random
import sys
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "python"))

import url_contract as uc  # noqa: E402


@pytest.fixture(scope="module")
def fixture() -> dict:
    return json.loads(uc.fixture_path(ROOT).read_text(encoding="utf-8"))


def test_rle_round_trip_and_never_longer():
    rng = random.Random(509)
    for _ in range(300):
        raw = "".join(rng.choice("CCCCNXU") for _ in range(rng.randint(1, 700)))
        rle = uc.rle_encode(raw)
        assert uc.rle_decode(rle, len(raw)) == raw
        assert len(rle) <= len(raw)
    assert uc.rle_encode("CCCCCN") == "C5N"
    assert uc.rle_decode("C3X2U") == "CCCXXU"


@pytest.mark.parametrize("bad", ["", "C0", "c3", "3C", "Z2", "C01", "C 2", "C2-"])
def test_rle_rejects_invalid_strings(bad):
    with pytest.raises(uc.ContractError):
        uc.rle_decode(bad)


def test_rle_rejects_wrong_length():
    with pytest.raises(uc.ContractError):
        uc.rle_decode("C3", expected_length=4)


def test_encode_uri_component_matches_javascript():
    assert uc.encode_uri_component("a b&c=d/é😀") == "a%20b%26c%3Dd%2F%C3%A9%F0%9F%98%80"
    assert uc.encode_uri_component("-_.!~*'()") == "-_.!~*'()"
    assert uc.encode_uri_component("#?+:;,@$") == "%23%3F%2B%3A%3B%2C%40%24"


def test_parameter_names_avoid_reserved_names():
    assert not {p.lower() for p in uc.PARAM_ORDER} & uc.RESERVED_PARAMS
    assert uc.REQUIRED <= set(uc.PARAM_ORDER)


def test_build_url_validates_parameters():
    with pytest.raises(uc.ContractError):
        uc.build_url({"pv": "1"})  # required parameters missing
    with pytest.raises(uc.ContractError):
        uc.build_url({"pv": "1", "source": "html"})  # unknown (and reserved) name


def test_vectors_are_current():
    path, text = uc.render(ROOT)
    assert path.is_file(), "missing URL contract vectors - run scripts/python/url_contract.py"
    assert path.read_text(encoding="utf-8") == text, "URL contract vectors are out of date - run scripts/python/url_contract.py"


def test_vectors_are_consistent(fixture):
    assert fixture["contract"] == "pv=1" and fixture["encoding"] == "rle-v1"
    ids = [v["id"] for v in fixture["vectors"]]
    assert len(ids) == len(set(ids))
    assert any(v["expected"]["commentsTruncated"] for v in fixture["vectors"])
    for v in fixture["vectors"]:
        raw = uc.rle_decode(v["rs"], fixture["maxResponseIndex"])
        assert raw == v["raw"]
        assert uc.counts(raw) == v["counts"]
        url = v["expected"]["url"]
        assert url.startswith(fixture["appUrl"] + "&") and len(url) == v["expected"]["length"] <= fixture["urlBudget"]
        params = dict(parse_qsl(urlsplit(url).query, keep_blank_values=True))
        assert params["rs"] == v["rs"] and params["role"] == v["role"]
        assert {k: int(params[k]) for k in ("ni", "nc", "nn", "nu")} == v["counts"]
        assert params["ni"] == str(int(params["nc"]) + int(params["nn"]) + int(params["nu"]))
        names = [k for k, _ in parse_qsl(urlsplit(url).query)][1:]  # skip tenantId
        assert names == [k for k in uc.PARAM_ORDER if k in names], "parameters must follow PARAM_ORDER"
        if v["expected"]["commentsTruncated"]:
            assert params["ct"] == "1"
            sent = params.get("cmt", "")
            assert v["comments"].startswith(sent) and len(sent) < len(v["comments"])
            assert sent == sent.rstrip() and (not sent or v["comments"][len(sent)].isspace())  # cut at a word boundary
        elif v["comments"]:
            assert params["cmt"] == v["comments"] and "ct" not in params


def test_scope_mask_matches_catalog_counts(fixture):
    document = uc.cm.load_catalog_json(uc.cm.latest_catalog_json(ROOT))
    for role in uc.ROLE_CODES:
        assert sum(uc.scope_mask(document, role)) == document["counts"]["activeSkillsByRole"][role]
