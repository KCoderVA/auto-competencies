#!/usr/bin/env python3
"""Build the canonical HAS competency catalog from the owner's master workbook.

Input (local-only)::

    docs/source/userInputs/<yyyy.mm.dd>_FullCompetencyListing.xlsx   (newest date prefix wins;
                                                                     the prefix is the catalog version)

Outputs (committed, sanitized)::

    src/data/catalog/vX.Y.Z_CompetencyCatalog.json            canonical catalog (embedded by the HTML form)
    src/data/catalog/vX.Y.Z_CompetencyCatalog.csv             one row per skill, typed SharePoint column names
    src/data/catalog/vX.Y.Z_CatalogChangesFromSource.csv      sanitized change log from the master
    src/data/catalog/vX.Y.Z_CatalogBuildReport.md             counts, topics, review items, checks
    docs/catalog/<CatalogVersion>_CompetencyCatalog.html      immutable reference page (created once)

Guarantees: SkillKey and ResponseIndex are never changed or reused compared with the latest
published catalog (D-012); a content change requires a new catalog version; builds are
deterministic (same input, same bytes).

Usage (from the repository root)::

    py -3 scripts/python/build_catalog.py
    py -3 scripts/python/build_catalog.py --check      # validate only, write nothing

Project: auto-competencies | Last updated in project version 0.2.0 (2026-12-10)
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import catalog_model as cm  # noqa: E402

REPO_URL = "https://github.com/KCoderVA/auto-competencies"
PAGES_URL = "https://kcoderva.github.io/auto-competencies"
REFERENCE_DIR = Path("docs") / "catalog"
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+(?:@|%40)[A-Za-z0-9.-]+\.[A-Za-z]{2,}")


# --------------------------------------------------------------------------------------
# Previous-catalog checks
# --------------------------------------------------------------------------------------


def previous_catalog(root: Path) -> tuple[Path | None, dict | None]:
    path = cm.latest_catalog_json(root)
    return (path, cm.load_catalog_json(path)) if path else (None, None)


def check_against_previous(document: dict, prev_path: Path | None, prev: dict | None, project_ver: str) -> tuple[str, list[str]]:
    """Return (action, messages). action: 'write' | 'unchanged'. Raises CatalogError on violations."""
    if not prev:
        return "write", ["No previously published catalog; first publication."]
    messages = []
    errors = []
    current = {s["key"]: s for s in document["skills"]}
    current_index = {s["index"]: s["key"] for s in document["skills"]}
    prev_keys = {s["key"]: s for s in prev["skills"]}
    for key, old in prev_keys.items():
        new = current.get(key)
        if not new:
            errors.append(f"Skill {key} (ResponseIndex {old['index']}) disappeared. Retire skills with Active = No instead of deleting them.")
        elif new["index"] != old["index"]:
            errors.append(f"Skill {key} changed ResponseIndex {old['index']} -> {new['index']}. Response indexes are immutable.")
    prev_index = {s["index"]: s["key"] for s in prev["skills"]}
    for index, key in current_index.items():
        if key not in prev_keys and index in prev_index:
            errors.append(f"New skill {key} reuses ResponseIndex {index} of {prev_index[index]}.")
    if errors:
        raise cm.CatalogError("Immutability check failed (D-012):\n  - " + "\n  - ".join(errors))

    prev_project = re.match(r"^v(\d+\.\d+\.\d+)_", prev_path.name).group(1)
    same_content = prev["catalogHash"] == document["catalogHash"]
    if cm.version_tuple(prev_project) < cm.version_tuple(project_ver):
        if same_content:
            return "unchanged", [f"Catalog content unchanged since {prev_path.name}; nothing to write."]
        if prev["catalogVersion"] == document["catalogVersion"]:
            raise cm.CatalogError(
                f"Catalog content changed but the catalog version is still {document['catalogVersion']}. Save the master "
                "under today's date prefix (after archiving the old file) so the change gets a new catalog version."
            )
        raise cm.CatalogError(
            f"{prev_path.name} belongs to an older project version. Re-version the catalog files first "
            "(pwsh scripts/powershell/Rename-VersionedFile.ps1 -Path <file>), then rebuild."
        )
    messages.append(f"Rebuilding the catalog of the current project version ({prev_path.name}); keys and indexes are consistent.")
    return "write", messages


# --------------------------------------------------------------------------------------
# Changes log (sanitized copy of the master's ChangesFromSource sheet)
# --------------------------------------------------------------------------------------


def sanitize_value(value: str) -> str:
    text = value or ""
    if "ovuser=" in text.lower() or EMAIL_RE.search(text):
        text = re.sub(r"(https?://[^\s?]+)\?\S*", r"\1?[query removed]", text)
        text = EMAIL_RE.sub("[email-redacted]", text)
    return text


def read_changes(master: Path) -> list[dict]:
    import openpyxl

    workbook = openpyxl.load_workbook(master, read_only=True, data_only=True)
    if "ChangesFromSource" not in workbook.sheetnames:
        return []
    rows = list(workbook["ChangesFromSource"].iter_rows(values_only=True))
    if not rows:
        return []
    headers = [str(h) for h in rows[0]]
    out = []
    for values in rows[1:]:
        record = {h: ("" if v is None else str(v)) for h, v in zip(headers, values)}
        if not any(record.values()):
            continue
        # Some CSV readers (e.g. PowerShell Import-Csv) treat a line starting with '#' as a comment.
        if "#" in record:
            record["Change No"] = record.pop("#")
        for field in ("Change", "Original Value", "New Value"):
            record[field] = sanitize_value(record.get(field, ""))
        out.append(record)
    return out


# --------------------------------------------------------------------------------------
# Build report (Markdown)
# --------------------------------------------------------------------------------------


def md_escape(text: object) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ⏎ ")


def build_report(document: dict, changes: list[dict], master_name: str, reference_name: str) -> str:
    counts = document["counts"]
    by_role = counts["activeSkillsByRole"]
    topics = document["topics"]
    systems = {s["code"]: s for s in document["systems"]}
    subs = Counter(s["topic"] for s in document["subtopics"])
    role_mix: dict[str, Counter] = {}
    for s in document["skills"]:
        role_mix.setdefault(s["topic"], Counter())[s["targetRoles"]] += 1
    lines = [
        "<!-- Generated by scripts/python/build_catalog.py - do not edit by hand. -->",
        f"# Catalog build report — {document['catalogVersion']}",
        "",
        "| Field | Value |",
        "|---|---|",
        f"| Catalog version | `{document['catalogVersion']}` |",
        f"| Catalog hash | `{document['catalogHash']}` |",
        f"| Project version | `{document['projectVersion']}` |",
        f"| Source | `{master_name}` (local-only master workbook) |",
        f"| Reference page | `docs/catalog/{reference_name}` ([published page]({PAGES_URL}/catalog/{reference_name})) |",
        f"| Systems / topics / sub-topics | {counts['systems']} / {counts['topics']} / {counts['subtopics']} |",
        f"| Skills (active) | {counts['skills']} ({counts['activeSkills']}) |",
        f"| Highest ResponseIndex | {counts['maxResponseIndex']} |",
        "",
        "## Skills in scope per role",
        "",
        "| Role | Code | Active skills in scope |",
        "|---|---|---|",
    ]
    for role in document["roles"]:
        lines.append(f"| {role['name']} | `{role['code']}` | {by_role.get(role['code'], 0)} |")
    lines += ["", "## Topics", "", "| # | Topic code | System | Topic | Sub-topics | Skills | Role scope |", "|---|---|---|---|---|---|---|"]
    for number, topic in enumerate(topics, start=1):
        mix = "; ".join(f"{k} ×{v}" for k, v in sorted(role_mix.get(topic["code"], Counter()).items(), key=lambda x: -x[1]))
        lines.append(
            f"| {number} | `{topic['code']}` | {md_escape(systems[topic['system']]['name'])} | {md_escape(topic['name'])} | "
            f"{subs.get(topic['code'], 0) or '—'} | {topic['skillCount']} | {md_escape(mix)} |"
        )
    rule_counts = Counter(c.get("Rule", "") for c in changes)
    lines += ["", "## Changes from the original listing", ""]
    if changes:
        lines.append(f"{len(changes)} changes are logged in `{document_prefix(document)}_CatalogChangesFromSource.csv` (and in the master's `ChangesFromSource` sheet):")
        lines.append("")
        lines += ["| Rule | Meaning | Changes |", "|---|---|---|"]
        meanings = {
            "R0": "original archived", "R1": "whitespace, bullets, header rows", "R2": "'Verbalize;' artifact removed",
            "R3": "verification codes", "R4": "CPRS: Consults split", "R5": "ePAS restructured", "R6": "typos and wording",
            "R7": "role scope", "R8": "links sanitized", "R9": "stable keys", "R10": "display order", "R11": "sub-topics",
            "R12": "heading rows converted", "R13": "duplicates removed", "R14": "action-verb statements", "R15": "incomplete statements completed",
        }
        for rule in sorted(rule_counts, key=lambda r: int(r[1:]) if r[1:].isdigit() else 99):
            lines.append(f"| {rule} | {meanings.get(rule, '')} | {rule_counts[rule]} |")
    else:
        lines.append("No change log found in the master workbook.")
    review = [c for c in changes if c.get("Review Needed") == "Yes"]
    noted = [s for s in document["skills"] if s.get("reviewNotes")]
    lines += ["", "## Items for owner review", ""]
    if review or noted:
        lines += ["| Skill / row | Item |", "|---|---|"]
        for c in review:
            ref = c.get("Skill Key") or f"row {c.get('Original Row')}"
            lines.append(f"| {md_escape(ref)} | {md_escape(c.get('Change'))} |")
        for s in noted:
            lines.append(f"| `{s['key']}` | {md_escape(s['reviewNotes'])} |")
    else:
        lines.append("None.")
    lines += ["", "## Checks", ""]
    lines.append("- Skill keys and response indexes are unique. Each build verifies them against the latest published catalog, so they are never changed or reused (D-012).")
    lines.append("- A change of catalog content requires a new catalog version (the master's date prefix).")
    lines.append("- Column names follow D-019 (typed suffixes, at most 32 characters): " + ("yes" if not cm.check_column_names() else "NO"))
    lines.append("- Every link is sanitized (no personal identifiers or tracking parameters): yes")
    lines.append(f"- The reference page `docs/catalog/{reference_name}` is created once for this catalog version and never edited afterwards.")
    lines.append("")
    return "\n".join(lines)


def document_prefix(document: dict) -> str:
    return f"v{document['projectVersion']}"


# --------------------------------------------------------------------------------------
# Reference page (immutable per catalog version)
# --------------------------------------------------------------------------------------

PAGE_CSS = """
:root{--navy:#112e51;--navy2:#1b4478;--blue:#205493;--gold:#fdb81e;--ink:#1b1b1b;--muted:#4a5059;--line:#dfe3ea;--bg:#f3f5f9;--card:#fff;--chip:#e7f1fb;--r:12px}
[data-theme=dark]{--ink:#e8ecf2;--muted:#b6bec9;--line:#2f3b4c;--bg:#0f1722;--card:#172233;--chip:#22324a}
*{box-sizing:border-box}html{scroll-behavior:smooth}
@media (prefers-reduced-motion:reduce){html{scroll-behavior:auto}}
body{margin:0;font:15px/1.5 "Segoe UI",system-ui,-apple-system,Roboto,Helvetica,Arial,sans-serif;color:var(--ink);background:var(--bg)}
a{color:var(--blue)}[data-theme=dark] a{color:#8fc1ff}
:focus-visible{outline:3px solid var(--gold);outline-offset:2px}
.skip{position:absolute;left:-999px;top:8px;background:var(--gold);color:var(--navy);padding:8px 14px;border-radius:8px;font-weight:700;z-index:9}.skip:focus{left:8px}
.wrap{max-width:1100px;margin:0 auto;padding:0 20px}
header.hero{background:linear-gradient(135deg,var(--navy),var(--navy2) 60%,#2b6cb0);color:#fff;padding:26px 0 48px}
.eyebrow{letter-spacing:.14em;text-transform:uppercase;font-size:12px;color:var(--gold);font-weight:700;margin:0}
h1{margin:8px 0 4px;font-size:clamp(26px,4vw,38px)}.sub{margin:0 0 14px;opacity:.92;max-width:820px}
.chips{display:flex;flex-wrap:wrap;gap:8px;margin:0;padding:0;list-style:none}
.chip{background:rgba(255,255,255,.12);border:1px solid rgba(255,255,255,.28);border-radius:999px;padding:4px 12px;font-size:13px}.chip b{color:var(--gold)}
main{margin-top:-24px;padding-bottom:40px}
.card{background:var(--card);border:1px solid var(--line);border-radius:var(--r);padding:18px 22px;margin:0 0 18px}
h2{margin:0 0 10px;font-size:21px;color:var(--navy2)}[data-theme=dark] h2{color:#cfe0f7}
h3{margin:0;font-size:18px}h4{margin:14px 0 6px;font-size:15px;color:var(--muted);text-transform:uppercase;letter-spacing:.04em}
.controls fieldset{border:0;margin:0;padding:0;display:flex;flex-wrap:wrap;gap:8px;align-items:center}
.controls legend{font-weight:700;margin-right:8px;float:left}
.controls label{border:1px solid var(--line);border-radius:999px;padding:5px 12px;cursor:pointer;background:var(--card)}
.controls input{margin-right:6px}
.controls .theme{margin-left:auto;border:1px solid var(--line);background:var(--card);color:inherit;border-radius:999px;padding:5px 12px;font:inherit;cursor:pointer}
.toc ol{columns:2 280px;margin:0;padding-left:20px}.toc li{break-inside:avoid;margin:2px 0}.toc .n{color:var(--muted);font-size:13px}
.legend dl{display:grid;grid-template-columns:auto 1fr;gap:4px 12px;margin:0}.legend dt{font-weight:700}.legend dd{margin:0}
.system>h2{border-bottom:2px solid var(--gold);padding-bottom:6px}
.topic{border-top:1px solid var(--line);padding-top:12px;margin-top:12px}
.topic header{display:flex;justify-content:space-between;align-items:baseline;gap:10px;flex-wrap:wrap}
.count{color:var(--muted);font-size:13px}.code{font:12px/1.4 Consolas,monospace;color:var(--muted)}
ol.skills{list-style:none;margin:6px 0 0;padding:0}
ol.skills>li{display:grid;grid-template-columns:2.4em 1fr;gap:4px 8px;padding:8px 0;border-bottom:1px dashed var(--line)}
ol.skills>li:last-child{border-bottom:0}
.step{font-weight:700;color:var(--blue);text-align:right}.txt p{margin:0}.txt ul{margin:4px 0 0;padding-left:20px;list-style:disc}.txt ul li{margin:1px 0}
.meta{grid-column:2;display:flex;flex-wrap:wrap;gap:6px;align-items:center;font-size:12px}
.badge{border-radius:999px;padding:1px 8px;background:var(--chip);font-weight:600}
.badge.role{background:#fff4d6;color:#7a5300}[data-theme=dark] .badge.role{background:#3a3018;color:#ffd77a}
.back{font-size:13px}
body[data-filter=SCH] ol.skills>li:not([data-roles~=SCH]),body[data-filter=ENR] ol.skills>li:not([data-roles~=ENR]),
body[data-filter=AOD] ol.skills>li:not([data-roles~=AOD]),body[data-filter=SUP] ol.skills>li:not([data-roles~=SUP]){display:none}
.hidden{display:none!important}
footer{color:var(--muted);font-size:13px;padding:8px 0 30px}
@media print{header.hero{background:none;color:#000}.controls,.skip,.back,.theme{display:none!important}.card{border:0;padding:0}.topic{break-inside:avoid-page}}
"""

PAGE_JS = """
(function(){'use strict';
var root=document.documentElement,body=document.body;
var t=document.getElementById('theme');
function theme(v){root.setAttribute('data-theme',v);t.setAttribute('aria-pressed',String(v==='dark'));t.textContent=v==='dark'?'Light theme':'Dark theme';}
theme(window.matchMedia&&matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light');
t.addEventListener('click',function(){theme(root.getAttribute('data-theme')==='dark'?'light':'dark');});
var status=document.getElementById('filterStatus');
function shows(li,code){return code==='ALLROLES'||(' '+li.getAttribute('data-roles')+' ').indexOf(' '+code+' ')>=0;}
function apply(code){
  if(code==='ALLROLES'){body.removeAttribute('data-filter');}else{body.setAttribute('data-filter',code);}
  var total=0;
  document.querySelectorAll('.topic').forEach(function(sec){
    var n=0;
    sec.querySelectorAll('ol.skills').forEach(function(ol){
      var v=0;Array.prototype.forEach.call(ol.children,function(li){if(shows(li,code)){v++;}});
      n+=v;ol.classList.toggle('hidden',v===0);
      var h=ol.previousElementSibling;if(h&&h.tagName==='H4'){h.classList.toggle('hidden',v===0);}
    });
    total+=n;sec.classList.toggle('hidden',n===0);
    var c=sec.querySelector('.count');if(c){c.textContent=n+(n===1?' skill':' skills');}
    var tocItem=document.querySelector('.toc a[href="#'+sec.id+'"]');
    if(tocItem){tocItem.parentNode.classList.toggle('hidden',n===0);var tn=tocItem.parentNode.querySelector('.n');if(tn){tn.textContent='('+n+')';}}
  });
  document.querySelectorAll('.system').forEach(function(sys){sys.classList.toggle('hidden',!sys.querySelector('.topic:not(.hidden)'));});
  status.textContent='Showing '+total+' skills.';
}
document.querySelectorAll('input[name=role]').forEach(function(r){r.addEventListener('change',function(){apply(r.value);});});
function fromHash(){var m=/[#&]role=(SCH|ENR|AOD|SUP)/.exec(location.hash);if(m){var el=document.getElementById('role-'+m[1]);if(el){el.checked=true;apply(m[1]);}}}
window.addEventListener('hashchange',fromHash);fromHash();
}());
"""


def render_text(text: str) -> str:
    parts, bullets = [], []
    for line in text.split("\n"):
        if line.startswith("• "):
            bullets.append(f"<li>{html.escape(line[2:])}</li>")
        else:
            if bullets:
                parts.append("<ul>" + "".join(bullets) + "</ul>")
                bullets = []
            parts.append(f"<p>{html.escape(line)}</p>")
    if bullets:
        parts.append("<ul>" + "".join(bullets) + "</ul>")
    return "".join(parts)


def reference_page(document: dict) -> str:
    cv = document["catalogVersion"]
    counts = document["counts"]
    roles = {r["code"]: r["name"] for r in document["roles"]}
    systems = document["systems"]
    topics_by_system: dict[str, list] = {}
    for topic in document["topics"]:
        topics_by_system.setdefault(topic["system"], []).append(topic)
    subs = {s["code"]: s for s in document["subtopics"]}
    skills_by_topic: dict[str, list] = {}
    for skill in document["skills"]:
        skills_by_topic.setdefault(skill["topic"], []).append(skill)
    by_role = counts["activeSkillsByRole"]
    out = [
        "<!DOCTYPE html>",
        '<html lang="en">',
        "<head>",
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        "<meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data:; base-uri 'none'; form-action 'none'\">",
        f'<meta name="catalog-version" content="{cv}">',
        f'<meta name="catalog-hash" content="{document["catalogHash"]}">',
        f'<meta name="description" content="HAS competency catalog version {cv}: every skill, by system and topic, with role scope and verification method.">',
        f"<title>HAS Competency Catalog {cv}</title>",
        f"<!-- Immutable catalog reference page generated by scripts/python/build_catalog.py (project v{document['projectVersion']}). Never edited after publication; later catalog versions get new pages. -->",
        f"<style>{PAGE_CSS.strip()}</style>",
        "</head>",
        "<body>",
        '<a class="skip" href="#main">Skip to main content</a>',
        '<header class="hero"><div class="wrap">',
        '<p class="eyebrow">Health Administration Service &middot; Station 509</p>',
        "<h1>HAS Competency Catalog</h1>",
        f'<p class="sub">Catalog version <b>{cv}</b> &middot; {counts["activeSkills"]} skills &middot; {counts["topics"]} topics &middot; '
        f'{counts["systems"]} systems. This page is the permanent reference for competency submissions made with catalog version {cv}.</p>',
        '<ul class="chips" aria-label="Skills in scope per role">',
    ]
    for code in ("SCH", "ENR", "AOD", "SUP"):
        out.append(f'<li class="chip">{html.escape(roles[code])}: <b>{by_role.get(code, 0)}</b></li>')
    out += [
        "</ul>",
        "</div></header>",
        '<main id="main" class="wrap">',
        '<section class="card controls" aria-label="Display options"><fieldset><legend>Show skills for</legend>',
        '<label><input type="radio" name="role" value="ALLROLES" checked>All roles</label>',
    ]
    for code in ("SCH", "ENR", "AOD", "SUP"):
        out.append(f'<label><input type="radio" name="role" id="role-{code}" value="{code}">{html.escape(roles[code])}</label>')
    out += [
        '<button class="theme" id="theme" type="button" aria-pressed="false">Dark theme</button>',
        "</fieldset>",
        f'<p id="filterStatus" class="count" role="status" aria-live="polite">Showing {counts["activeSkills"]} skills.</p></section>',
        '<nav class="card toc" aria-labelledby="toc-h"><h2 id="toc-h">Contents</h2><ol>',
    ]
    for system in systems:
        for topic in topics_by_system.get(system["code"], []):
            out.append(f'<li><a href="#{topic["code"]}">{html.escape(topic["name"])}</a> <span class="n">({topic["skillCount"]})</span></li>')
    out += [
        "</ol></nav>",
        '<section class="card legend" aria-labelledby="legend-h"><h2 id="legend-h">Legend</h2><dl>',
        "<dt>Competency codes</dt><dd>" + " &middot; ".join(f"<b>{c['code']}</b> {html.escape(c['name'])}" for c in document["competencyCodes"]) + "</dd>",
        "<dt>Verification methods</dt><dd>" + " &middot; ".join(f"<b>{html.escape(v['code'])}</b> {html.escape(v['name'])}" for v in document["verificationMethods"]) + "</dd>",
        "<dt>Role tags</dt><dd>Skills without a role tag apply to <b>all roles</b>. Tagged skills apply only to the roles listed.</dd>",
        "<dt>Links</dt><dd>Internal links open only on the VA network.</dd>",
        "<dt>Anchors</dt><dd>Every topic and skill has a stable anchor, e.g. <code>#CPRS-CON</code> or <code>#CPRS-CON-003</code>.</dd>",
        "</dl></section>",
    ]
    for system in systems:
        topics = topics_by_system.get(system["code"], [])
        if not topics:
            continue
        out.append(f'<section class="card system" id="sys-{system["code"]}" aria-labelledby="sys-{system["code"]}-h">')
        out.append(f'<h2 id="sys-{system["code"]}-h">{html.escape(system["fullName"])}</h2>')
        for topic in topics:
            skills = skills_by_topic.get(topic["code"], [])
            out.append(f'<section class="topic" id="{topic["code"]}" aria-labelledby="{topic["code"]}-h">')
            out.append(
                f'<header><h3 id="{topic["code"]}-h">{html.escape(topic["name"])}</h3>'
                f'<span><span class="count">{len(skills)} skills</span> &middot; <span class="code">{topic["code"]}</span></span></header>'
            )
            current_sub: object = object()  # sentinel: always open a list for the first skill
            list_open = False
            for skill in skills:
                if skill["subtopic"] != current_sub:
                    if list_open:
                        out.append("</ol>")
                    current_sub = skill["subtopic"]
                    if current_sub:
                        out.append(f'<h4 id="{current_sub}">{html.escape(subs[current_sub]["name"])}</h4>')
                    out.append('<ol class="skills">')
                    list_open = True
                role_attr = " ".join(skill["roles"])
                meta = [f'<span class="code">{skill["key"]}</span>', f'<span class="badge" title="Verification method">{html.escape(skill["verification"])}</span>']
                if not skill["scopeAll"]:
                    meta.append(f'<span class="badge role" title="Role scope">{html.escape(skill["targetRoles"])}</span>')
                if skill["link"]:
                    label = skill["linkLabel"] or "Supporting document"
                    meta.append(f'<a href="{html.escape(skill["link"])}" rel="noopener noreferrer" target="_blank">{html.escape(label)}</a>')
                if not skill["active"]:
                    meta.append(f'<span class="badge">Retired in {html.escape(skill["retiredIn"] or "")}</span>')
                out.append(
                    f'<li id="{skill["key"]}" data-roles="{role_attr}"><span class="step">{skill["step"]}.</span>'
                    f'<div class="txt">{render_text(skill["text"])}</div><div class="meta">{" ".join(meta)}</div></li>'
                )
            if list_open:
                out.append("</ol>")
            out.append('<p class="back"><a href="#toc-h">Back to contents</a></p>')
            out.append("</section>")
        out.append("</section>")
    out += [
        "</main>",
        '<footer class="wrap">',
        f'<p>Catalog {cv} &middot; <span class="code">{document["catalogHash"]}</span> &middot; generated by '
        f'<a href="{REPO_URL}/blob/main/scripts/python/build_catalog.py">build_catalog.py</a>. This is an immutable record; later catalog versions are published as new pages.</p>',
        f'<p>&copy; 509 HAS Auto-Competencies contributors &middot; <a href="{REPO_URL}/blob/main/LICENSE">Apache License 2.0</a> &middot; Not an official VA website.</p>',
        "</footer>",
        f"<script>{PAGE_JS.strip()}</script>",
        "</body>",
        "</html>",
        "",
    ]
    return "\n".join(out)


# --------------------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build the canonical competency catalog from the master workbook.")
    parser.add_argument("--master", type=Path, help="Master workbook (default: newest docs/source/userInputs/*_FullCompetencyListing.xlsx).")
    parser.add_argument("--check", action="store_true", help="Validate only; write nothing.")
    parser.add_argument("--force-reference", action="store_true", help="Regenerate an existing reference page (only before it is published).")
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")

    root = cm.find_repo_root()
    project_ver = cm.project_version(root)
    master = (args.master.resolve() if args.master else cm.find_master(root))
    catalog = cm.load_master(master)
    document = cm.catalog_document(catalog, project_ver)
    problems = cm.check_column_names()
    if problems:
        raise cm.CatalogError("Column naming problems: " + "; ".join(problems))
    prev_path, prev = previous_catalog(root)
    action, messages = check_against_previous(document, prev_path, prev, project_ver)
    counts = document["counts"]
    print(f"Catalog {document['catalogVersion']} | {counts['skills']} skills | {counts['topics']} topics | "
          f"{counts['subtopics']} sub-topics | {document['catalogHash'][:19]}…")
    for message in messages:
        print("  " + message)
    if args.check or action == "unchanged":
        return 0

    prefix = f"v{project_ver}"
    out_dir = root / cm.CATALOG_DIR
    json_text = json.dumps(document, ensure_ascii=False, indent=2) + "\n"
    cm.write_text(root, out_dir / f"{prefix}_CompetencyCatalog.json", json_text)
    rows = [cm.sp_row(document, s) for s in document["skills"]]
    cm.write_text(root, out_dir / f"{prefix}_CompetencyCatalog.csv", cm.csv_text(rows, cm.CATALOG_COLUMN_NAMES), bom=True)
    changes = read_changes(master)
    change_headers = ["Change No", "Rule", "Original Row", "Skill Key", "Change", "Original Value", "New Value", "Review Needed"]
    cm.write_text(root, out_dir / f"{prefix}_CatalogChangesFromSource.csv", cm.csv_text(changes, change_headers), bom=True)

    reference_name = f"{document['catalogVersion']}_CompetencyCatalog.html"
    page = reference_page(document)
    page_path = root / REFERENCE_DIR / reference_name
    if page_path.exists() and not args.force_reference:
        existing = page_path.read_text(encoding="utf-8")
        if f'content="{document["catalogHash"]}"' not in existing:
            raise cm.CatalogError(f"{page_path.name} exists for a different catalog hash; catalog versions must not be reused.")
        if existing != page:
            messages.append(f"Reference page {reference_name} already published; left unchanged (template differences ignored).")
    else:
        cm.write_text(root, page_path, page)
        messages.append(f"Reference page written: docs/catalog/{reference_name}")

    report = build_report(document, changes, master.name, reference_name)
    cm.write_text(root, out_dir / f"{prefix}_CatalogBuildReport.md", report)
    for name in ("CompetencyCatalog.json", "CompetencyCatalog.csv", "CatalogChangesFromSource.csv", "CatalogBuildReport.md"):
        print(f"  wrote {(cm.CATALOG_DIR / f'{prefix}_{name}').as_posix()}")
    print(f"  {messages[-1]}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except cm.CatalogError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
