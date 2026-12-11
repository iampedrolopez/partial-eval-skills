#!/usr/bin/env python3
"""Validate all Agent Skills, internal links, citations, and item coverage.

Uses Python 3.9+ standard library only so anyone cloning the repo can run it
without installing dependencies.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
LINK_RE = re.compile(r"\[[^\]]*\]\(([^)]+)\)")
ITEM_ID_RE = re.compile(r"\bpe-\d{3}\b")

REQUIRED_SKILL_HEADINGS = [
    "when to use",
    "verification",
    "reference",
]

MAX_SKILL_MD_LINES = 300
MIN_SKILL_MD_LINES = 40
MIN_DESCRIPTION_CHARS = 60
MAX_DESCRIPTION_CHARS = 300
EXPECTED_TOTAL_ITEMS = 110


def parse_frontmatter(text: str) -> Tuple[Optional[Dict[str, str]], str, List[str]]:
    """Parse minimal YAML frontmatter (supports scalar and folded/literal blocks)."""
    errors: List[str] = []
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None, text, ["Missing opening YAML frontmatter delimiter '---' on line 1."]

    end_idx = None
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            end_idx = i
            break

    if end_idx is None:
        return None, text, ["Missing closing YAML frontmatter delimiter '---'."]

    fm_lines = lines[1:end_idx]
    data: Dict[str, str] = {}
    i = 0
    while i < len(fm_lines):
        raw = fm_lines[i]
        if not raw.strip() or raw.lstrip().startswith("#"):
            i += 1
            continue
        if raw[0].isspace():
            errors.append(f"Unexpected indented line in frontmatter: {raw!r}")
            i += 1
            continue
        if ":" not in raw:
            errors.append(f"Malformed frontmatter line (missing ':'): {raw!r}")
            i += 1
            continue
        key, val = raw.split(":", 1)
        key = key.strip()
        val = val.strip()
        if not key:
            errors.append(f"Empty frontmatter key on line: {raw!r}")
            i += 1
            continue
        if val in (">-", ">", "|-", "|"):
            block: List[str] = []
            i += 1
            while i < len(fm_lines) and (fm_lines[i].startswith(" ") or fm_lines[i].startswith("\t") or not fm_lines[i].strip()):
                block.append(fm_lines[i].strip())
                i += 1
            data[key] = " ".join(p for p in block if p).strip()
            continue
        else:
            # Strip optional matching single/double quotes
            if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
                val = val[1:-1]
            data[key] = val
            i += 1

    body = "\n".join(lines[end_idx + 1 :])
    return data, body, errors


def check_markdown_links(md_path: Path, repo_root: Path) -> List[str]:
    """Verify every relative markdown link in md_path points to an existing file."""
    errors: List[str] = []
    text = md_path.read_text(encoding="utf-8")
    # Strip fenced code blocks so code examples are not mistaken for links
    cleaned = re.sub(r"```.*?```", "", text, flags=re.S)
    for match in LINK_RE.finditer(cleaned):
        raw_target = match.group(1).strip()
        if not raw_target or raw_target.startswith(("http://", "https://", "mailto:", "#")):
            continue
        target_path_str = raw_target.split("#", 1)[0].strip()
        if not target_path_str:
            continue
        resolved = (md_path.parent / target_path_str).resolve()
        if not resolved.exists():
            rel = md_path.relative_to(repo_root)
            errors.append(f"{rel}: broken relative link '{raw_target}'")
    return errors


def validate_skill_dir(skill_dir: Path, repo_root: Path) -> Tuple[List[str], Set[str]]:
    """Validate a single skills/<slug>/ directory. Returns (errors, found_item_ids)."""
    errors: List[str] = []
    found_ids: Set[str] = set()
    slug = skill_dir.name
    skill_md = skill_dir / "SKILL.md"

    if not SLUG_RE.match(slug):
        errors.append(f"{slug}: directory name must be lowercase hyphenated slug.")

    if not skill_md.exists():
        errors.append(f"{slug}: missing SKILL.md")
        return errors, found_ids

    text = skill_md.read_text(encoding="utf-8")
    lines = text.splitlines()
    line_count = len(lines)
    if line_count > MAX_SKILL_MD_LINES:
        errors.append(
            f"{slug}/SKILL.md: {line_count} lines exceeds progressive-disclosure cap of {MAX_SKILL_MD_LINES}."
        )
    if line_count < MIN_SKILL_MD_LINES:
        errors.append(f"{slug}/SKILL.md: {line_count} lines is unexpectedly short (< {MIN_SKILL_MD_LINES}).")

    fm, body, fm_errors = parse_frontmatter(text)
    for e in fm_errors:
        errors.append(f"{slug}/SKILL.md: {e}")

    if fm is not None:
        name = fm.get("name", "").strip()
        desc = fm.get("description", "").strip()
        if not name:
            errors.append(f"{slug}/SKILL.md: frontmatter missing 'name'.")
        elif name != slug:
            errors.append(f"{slug}/SKILL.md: frontmatter name '{name}' does not match folder '{slug}'.")
        if not desc:
            errors.append(f"{slug}/SKILL.md: frontmatter missing 'description'.")
        elif len(desc) < MIN_DESCRIPTION_CHARS:
            errors.append(
                f"{slug}/SKILL.md: description too short ({len(desc)} chars < {MIN_DESCRIPTION_CHARS})."
            )
        elif len(desc) > MAX_DESCRIPTION_CHARS:
            errors.append(
                f"{slug}/SKILL.md: description too long for catalog budget ({len(desc)} chars > {MAX_DESCRIPTION_CHARS})."
            )

    # Check required headings (case-insensitive substring match on markdown headings)
    headings = [ln.lstrip("#").strip().lower() for ln in body.splitlines() if ln.lstrip().startswith("#")]
    for req in REQUIRED_SKILL_HEADINGS:
        if not any(req in h for h in headings):
            errors.append(f"{slug}/SKILL.md: missing expected section heading matching '{req}'.")

    # Check textbook citation presence
    lower_body = body.lower()
    if "jones" not in lower_body or "1993" not in lower_body:
        errors.append(f"{slug}/SKILL.md: missing book citation (expected Jones et al., 1993).")

    # Check internal links in SKILL.md
    errors.extend(check_markdown_links(skill_md, repo_root))
    found_ids.update(ITEM_ID_RE.findall(text))

    # Validate references directory
    ref_dir = skill_dir / "references"
    if not ref_dir.is_dir():
        errors.append(f"{slug}: missing references/ directory.")
    else:
        ref_files = sorted(ref_dir.glob("*.md"))
        if not ref_files:
            errors.append(f"{slug}/references: no .md reference files found.")
        for rf in ref_files:
            rtext = rf.read_text(encoding="utf-8")
            if len(rtext.strip()) < 200:
                errors.append(f"{slug}/references/{rf.name}: unexpectedly sparse (< 200 chars).")
            if "jones" not in rtext.lower():
                errors.append(f"{slug}/references/{rf.name}: missing textbook attribution.")
            if rf.name not in text:
                errors.append(f"{slug}/SKILL.md: unlinked reference file './references/{rf.name}'.")
            errors.extend(check_markdown_links(rf, repo_root))
            found_ids.update(ITEM_ID_RE.findall(rtext))

    return errors, found_ids


def validate_repo(repo_root: Path, expected_item_count: Optional[int] = EXPECTED_TOTAL_ITEMS) -> Tuple[List[str], Dict[str, object]]:
    """Validate the entire repository. Returns (errors, summary_stats)."""
    errors: List[str] = []
    skills_dir = repo_root / "skills"
    if not skills_dir.is_dir():
        return [f"Missing skills/ directory in {repo_root}"], {}

    skill_dirs = sorted(p for p in skills_dir.iterdir() if p.is_dir() and not p.name.startswith("."))
    if not skill_dirs:
        return [f"No skill directories found in {skills_dir}"], {}

    all_ids: Set[str] = set()
    ref_count = 0
    for sdir in skill_dirs:
        s_errs, s_ids = validate_skill_dir(sdir, repo_root)
        errors.extend(s_errs)
        all_ids.update(s_ids)
        rdir = sdir / "references"
        if rdir.is_dir():
            ref_count += len(list(rdir.glob("*.md")))

    # Validate top-level docs & links if present
    for top_md in ["README.md", "CITATION.md", "docs/RANKED_LEARNINGS.md", "docs/COVERAGE_AUDIT.md"]:
        p = repo_root / top_md
        if p.exists():
            errors.extend(check_markdown_links(p, repo_root))

    # Guard against accidentally committing copyrighted PDF outside sources/
    for pdf in repo_root.rglob("*.pdf"):
        rel = pdf.relative_to(repo_root)
        if not rel.parts or rel.parts[0] != "sources":
            errors.append(f"Copyright hygiene violation: PDF found outside gitignored sources/: {rel}")

    if expected_item_count is not None:
        expected_ids = {f"pe-{i:03d}" for i in range(1, expected_item_count + 1)}
        missing = sorted(expected_ids - all_ids)
        if missing:
            errors.append(
                f"Incomplete learning coverage across skills: missing {len(missing)} item(s): {', '.join(missing[:15])}"
            )

    stats = {
        "skills": len(skill_dirs),
        "references": ref_count,
        "unique_item_ids": len(all_ids),
    }
    return errors, stats


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate partial-eval-skills repository.")
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument("--expected-items", type=int, default=EXPECTED_TOTAL_ITEMS)
    args = parser.parse_args()

    errors, stats = validate_repo(args.repo.resolve(), expected_item_count=args.expected_items)
    if errors:
        print(f"VALIDATION FAILED ({len(errors)} error(s)):", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    print(
        f"VALIDATION PASSED: {stats['skills']} skills, {stats['references']} reference guides, "
        f"{stats['unique_item_ids']}/{args.expected_items} ranked learning IDs covered, 0 broken links."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
