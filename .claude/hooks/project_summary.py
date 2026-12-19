#!/usr/bin/env python3
"""SessionStart hook: print a summary of the loan default project so far.

Reads git state, the skills in .claude/skills and the reports each pipeline
stage writes, then emits JSON so the summary is shown to the user
(systemMessage) and given to Claude as context (additionalContext).
Standard library only, so it runs with any python3.
"""

import json
import os
import re
import subprocess
from datetime import datetime
from pathlib import Path

ROOT = Path(os.environ.get("CLAUDE_PROJECT_DIR") or Path(__file__).resolve().parents[2])

# (stage name, skill folder, report file, output folder)
STAGES = [
    ("EDA", "eda", "eda_output/report.md", "eda_output"),
    ("Preprocessing", "pre-processing", "preprocessing_output/report.md", "preprocessing_output"),
    ("Feature engineering", "feature-engineering", "preprocessing_output/feature_report.md", None),
    ("Model comparison", "model-comparison", "model_output/report.md", "model_output"),
]


def git(*args):
    try:
        out = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, timeout=5)
        return out.stdout.rstrip() if out.returncode == 0 else ""
    except Exception:
        return ""


def read(rel):
    p = ROOT / rel
    return p.read_text(errors="replace") if p.is_file() else None


def modified(rel):
    p = ROOT / rel
    return datetime.fromtimestamp(p.stat().st_mtime).strftime("%Y-%m-%d %H:%M") if p.exists() else ""


def section(md, heading_regex):
    """Text of the first '## ...' section whose heading matches heading_regex."""
    m = re.search(rf"^##\s+{heading_regex}.*?$\n(.*?)(?=^##\s|\Z)", md, re.M | re.S)
    return m.group(1).strip() if m else ""


def bullets(text, limit=6):
    return [l.strip() for l in text.splitlines() if l.strip().startswith("- ")][:limit]


def eda_facts(md):
    return bullets(section(md, r"\d*\.?\s*Executive Summary"), 4)


def preprocessing_facts(md):
    facts = []
    if "All validation checks passed" in md:
        facts.append("- All validation checks passed.")
    rows = re.findall(r"^\|\s*(train|validation|test)\s*\|\s*(\d+)\s*\|\s*(\d+)\s*\|\s*([\d.]+)", md, re.M)
    if rows:
        facts.append("- Split: " + ", ".join(f"{n} {r} rows ({p}% default)" for n, r, _, p in rows))
    out = re.search(r"Output \((\d+)\)", md)
    if out:
        facts.append(f"- Pipeline saved as pipeline.joblib, {out.group(1)} output features.")
    return facts


def feature_facts(md):
    facts = []
    base = re.search(r"Baseline ROC-AUC ([\d.]+)", md)
    if base:
        facts.append(f"- Baseline ROC-AUC {base.group(1)}.")
    rows = re.findall(r"^\|\s*(\w+)\s*\|\s*[\d.]+\s*\|\s*([+-]?[\d.]+)\s*\|.*?\|\s*(keep|drop)\s*\|", md, re.M)
    if rows:
        kept = [f for f, _, d in rows if d == "keep"]
        facts.append(f"- Tested {len(rows)} features; kept: {', '.join(kept) if kept else 'none'}.")
    return facts


def model_facts(md):
    facts = []
    chosen = re.search(r"^## Chosen model:\s*(.+)$", md, re.M)
    if chosen:
        facts.append(f"- Chosen model: {chosen.group(1).strip()}.")
    thr = re.search(r"Decision threshold ([\d.]+)", md)
    if thr:
        facts.append(f"- Decision threshold {thr.group(1)}.")
    test = section(md, r"Final test evaluation")
    if test:
        table = [l for l in test.splitlines() if l.startswith("|") and "---" not in l]
        if len(table) >= 2:
            head = [c.strip() for c in table[0].strip("|").split("|")]
            vals = [c.strip() for c in table[1].strip("|").split("|")]
            pairs = [f"{h} {v}" for h, v in zip(head, vals) if h and h != "index"]
            facts.append("- Test set: " + ", ".join(pairs[:6]) + ".")
        cm = re.search(r"Confusion matrix:\s*(.+)", test)
        if cm:
            facts.append(f"- {cm.group(1).strip()}")
    return facts


EXTRACT = {
    "EDA": eda_facts,
    "Preprocessing": preprocessing_facts,
    "Feature engineering": feature_facts,
    "Model comparison": model_facts,
}


def build():
    lines = ["LOAN DEFAULT PROJECT SUMMARY", f"Folder: {ROOT}", ""]

    # Data
    data = ROOT / "bankloans.csv"
    if data.is_file():
        with data.open(errors="replace") as f:
            header = f.readline().strip()
            n = sum(1 for _ in f)
        lines += [f"Data: bankloans.csv, {n} rows; columns: {header}", ""]
    else:
        lines += ["Data: bankloans.csv not found", ""]

    # Pipeline stages
    lines.append("Pipeline progress:")
    next_step = None
    for name, skill, report, outdir in STAGES:
        has_skill = (ROOT / ".claude/skills" / skill / "SKILL.md").is_file()
        md = read(report)
        if md:
            lines.append(f"  [done] {name}  (report {report}, updated {modified(report)})")
            lines += [f"      {b}" for b in EXTRACT[name](md)]
        else:
            status = "skill ready, not run yet" if has_skill else "no skill yet"
            lines.append(f"  [todo] {name}  ({status})")
            next_step = next_step or name
    lines.append("")

    # Git
    branch = git("rev-parse", "--abbrev-ref", "HEAD")
    if branch:
        lines.append(f"Git: branch {branch}")
        log = git("log", "--oneline", "-5")
        if log:
            lines.append("  Recent commits:")
            lines += [f"    {l}" for l in log.splitlines()]
        status = git("status", "--porcelain")
        if status:
            changed = status.splitlines()
            lines.append(f"  Uncommitted changes: {len(changed)}")
            lines += [f"    {l}" for l in changed[:10]]
            if len(changed) > 10:
                lines.append(f"    ... and {len(changed) - 10} more")
        else:
            lines.append("  Working tree clean")
        lines.append("")

    skills = sorted(p.parent.name for p in (ROOT / ".claude/skills").glob("*/SKILL.md"))
    if skills:
        lines.append("Skills: " + ", ".join(skills))

    if next_step:
        lines.append(f"Suggested next step: run the {next_step} stage.")
    else:
        lines.append("All pipeline stages have reports. Next: review results, commit, or iterate.")
    return "\n".join(lines)


def main():
    try:
        summary = build()
    except Exception as e:  # never block session start
        summary = f"Project summary failed: {e}"
    print(
        json.dumps(
            {
                "systemMessage": summary,
                "hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": summary},
            }
        )
    )


if __name__ == "__main__":
    main()
