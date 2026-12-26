"""Interop scorer for the attenu-guard draft -02 vectors (DECISIONS D-028).

Runs the `attenu` normalizer and the core verifier over every vendored vector in
``bench/attenu_02/vectors/`` and compares the verdict with the outcome the file
declares. Payloads only: no signature, algorithm or par_hash is verified.

SubGrant's verdict is ``accept`` when the chain loads with no findings, and
``reject`` when there is a finding or the normalizer reports an input error.
The manifest carries the classification of each row. This script checks that it
fits the measured result, and fails when a divergence is unclassified, when a
row marked ``agree`` diverges, or when a vector's sha256 has changed.

Offline and deterministic: rewrites ``score_attenu_02.json`` and ``RESULTS.md``
byte-identically on every run.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from subgrant.checks import load_policy_pack, run_checks  # noqa: E402
from subgrant.graph import GraphError, load_graph  # noqa: E402
from subgrant.normalizers import normalize  # noqa: E402

CORPUS_DIR = os.path.join(_REPO_ROOT, "bench", "attenu_02")
MANIFEST = os.path.join(CORPUS_DIR, "manifest.json")
SCORE_PATH = os.path.join(CORPUS_DIR, "score_attenu_02.json")
RESULTS_PATH = os.path.join(CORPUS_DIR, "RESULTS.md")
DIVERGENCES = ("by-design", "mapping gap", "real disagreement")


def run_vector(doc, pack):
    """Return (verdict, findings, input_error) for one vector document."""
    try:
        findings = run_checks(load_graph(normalize("attenu", doc)), pack)
    except GraphError as exc:
        return "reject", [], str(exc)
    return ("reject" if findings else "accept"), [f.as_dict() for f in findings], None


def score():
    with open(MANIFEST, encoding="utf-8") as fh:
        manifest = json.load(fh)
    pack = load_policy_pack()
    rows, problems = [], []
    for case in manifest["cases"]:
        name = case["vector"]
        with open(os.path.join(CORPUS_DIR, case["path"]), "rb") as fh:
            raw = fh.read()
        if hashlib.sha256(raw).hexdigest() != case["sha256"]:
            problems.append(f"{name}: sha256 differs from the manifest")
        doc = json.loads(raw)
        if (doc.get("expect") or doc.get("expect_reject_reason")) != case["expected"]:
            problems.append(f"{name}: expected outcome differs from the vector file")
        verdict, findings, error = run_vector(doc, pack)
        agree = verdict == ("accept" if case["expected"] == "accept" else "reject")
        cls = case["classification"]
        if agree != (cls == "agree") or (not agree and cls not in DIVERGENCES):
            problems.append(f"{name}: classification {cls!r} does not fit the result (agree={agree})")
        rows.append({
            "vector": name,
            "expected": case["expected"],
            "subgrant": verdict,
            "findings": findings,
            "input_error": error,
            "classification": cls,
            "verdict_only": case.get("verdict_only", False),
            "note": case.get("note"),
        })
    counts = {c: sum(r["classification"] == c for r in rows) for c in ("agree",) + DIVERGENCES}
    return {
        "total": len(rows),
        "counts": counts,
        "agree_verdict_only": sum(r["verdict_only"] for r in rows),
        "problems": problems,
        "rows": rows,
    }


def _result_cell(row):
    if row["input_error"]:
        return "input error"
    return ", ".join(f"{f['class']} on {f['edge']}" for f in row["findings"]) or "no findings"


def to_markdown(result):
    c = result["counts"]
    out = [
        "# SubGrant on the attenu-guard draft -02 vectors",
        "",
        "Written by `python -m bench.score_attenu_02`. Do not edit by hand. Source and",
        "hashes: `PROVENANCE.md`. Mapping decisions: DECISIONS D-028, D-029, D-030.",
        "",
        f"{result['total']} vectors: {c['agree']} agree, {c['by-design']} by-design, "
        f"{c['mapping gap']} mapping gap, {c['real disagreement']} real disagreement.",
        f"Agreements on the verdict only: {result['agree_verdict_only']} of {c['agree']} "
        "(marked \"agree, other reason\").",
        "",
        "An `accept` row shows only that SubGrant raises no false finding. It does not show that",
        "SubGrant checks the construct in the file: `aud`, `min`, `rank` and unknown constraint",
        "types are not read, and there is no current-time check.",
        "",
        "`iat` order is not compared (D-030). The draft has no rule on it: `par_hash` commits a",
        "child to the exact bytes of its parent, comparing `iat` across two issuers would make the",
        "verdict depend on both clocks, Rule 4 of Section 4.3 compares only `exp`, and step 5",
        "checks `nbf` and `exp` of every token against the current time. SubGrant itself checks",
        "neither `par_hash` nor the current time, and does not read `nbf`.",
        "",
        "| vector | attenu-guard expected | SubGrant result | classification |",
        "| --- | --- | --- | --- |",
    ]
    for r in result["rows"]:
        cls = "agree, other reason" if r["verdict_only"] else r["classification"]
        out.append(f"| {r['vector']} | {r['expected']} | {_result_cell(r)} | {cls} |")
    out += ["", "## Notes on the rows that differ", ""]
    out += [f"- **{r['vector']}**: {r['note']}" for r in result["rows"] if r["note"]]
    return "\n".join(out) + "\n"


def main():
    result = score()
    with open(SCORE_PATH, "w", encoding="utf-8") as fh:
        json.dump(result, fh, sort_keys=True, indent=2)
        fh.write("\n")
    with open(RESULTS_PATH, "w", encoding="utf-8") as fh:
        fh.write(to_markdown(result))
    for r in result["rows"]:
        print(f"{r['vector']:38}{r['expected']:20}{_result_cell(r):14}{r['classification']}")
    print(f"total {result['total']}  " + "  ".join(f"{k}: {v}" for k, v in result["counts"].items()))
    for p in result["problems"]:
        print(f"PROBLEM {p}")
    return 1 if result["problems"] else 0


if __name__ == "__main__":
    sys.exit(main())
