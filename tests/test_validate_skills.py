import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import validate_skills as vs  # noqa: E402


def _make_valid_skill(base: Path, slug: str = "demo-skill", item_id: str = "pe-001") -> Path:
    sdir = base / "skills" / slug
    rdir = sdir / "references"
    rdir.mkdir(parents=True, exist_ok=True)
    body_lines = [
        "---",
        f"name: {slug}",
        "description: >-",
        "  Use when validating a minimal partial-evaluation skill fixture for automated testing and quality checks.",
        "---",
        "",
        "# Demo Skill",
        "",
        "> Citing Jones, Gomard & Sestoft (1993), Ch 1 §1.1, pp. 1–5.",
        "",
        "## When to Use",
        f"- Apply `{item_id}` when triaging specialization opportunities.",
        "",
        "## Workflow",
    ] + [f"{i}. Step {i} check." for i in range(1, 25)] + [
        "",
        "## Verification Checklist",
        "- Confirm specialization preserves semantics.",
        "",
        "## Deep References",
        "- [Core Guide](./references/core.md)",
        "",
    ]
    (sdir / "SKILL.md").write_text("\n".join(body_lines), encoding="utf-8")
    (rdir / "core.md").write_text(
        f"# Core Reference\n\nCiting Jones, Gomard & Sestoft (1993).\n\n"
        f"## {item_id}: Demo Learning\n\n" + ("Technical guidance and formal heuristics. " * 10),
        encoding="utf-8",
    )
    return sdir


class TestValidateSkills(unittest.TestCase):
    def test_live_repository_passes_all_checks(self):
        errors, stats = vs.validate_repo(REPO_ROOT, expected_item_count=110)
        self.assertEqual(errors, [], f"Live repo failed validation: {errors}")
        self.assertEqual(stats["skills"], 8)
        self.assertEqual(stats["references"], 23)
        self.assertEqual(stats["unique_item_ids"], 110)

    def test_minimal_valid_fixture_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _make_valid_skill(root, "demo-skill", "pe-001")
            errors, stats = vs.validate_repo(root, expected_item_count=1)
            self.assertEqual(errors, [])
            self.assertEqual(stats["unique_item_ids"], 1)

    def test_missing_frontmatter_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sdir = _make_valid_skill(root)
            (sdir / "SKILL.md").write_text("# No Frontmatter\n" + "line\n" * 45, encoding="utf-8")
            errors, _ = vs.validate_repo(root, expected_item_count=None)
            self.assertTrue(any("frontmatter" in e.lower() for e in errors), errors)

    def test_name_folder_mismatch_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sdir = _make_valid_skill(root, "demo-skill")
            txt = (sdir / "SKILL.md").read_text(encoding="utf-8").replace("name: demo-skill", "name: wrong-name")
            (sdir / "SKILL.md").write_text(txt, encoding="utf-8")
            errors, _ = vs.validate_repo(root, expected_item_count=1)
            self.assertTrue(any("does not match folder" in e for e in errors), errors)

    def test_broken_relative_link_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sdir = _make_valid_skill(root)
            txt = (sdir / "SKILL.md").read_text(encoding="utf-8") + "\n- [Missing](./references/does-not-exist.md)\n"
            (sdir / "SKILL.md").write_text(txt, encoding="utf-8")
            errors, _ = vs.validate_repo(root, expected_item_count=1)
            self.assertTrue(any("broken relative link" in e for e in errors), errors)

    def test_oversized_skill_md_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sdir = _make_valid_skill(root)
            txt = (sdir / "SKILL.md").read_text(encoding="utf-8") + ("\nextra line" * 310)
            (sdir / "SKILL.md").write_text(txt, encoding="utf-8")
            errors, _ = vs.validate_repo(root, expected_item_count=1)
            self.assertTrue(any("exceeds progressive-disclosure cap" in e for e in errors), errors)

    def test_missing_citation_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sdir = _make_valid_skill(root)
            txt = (sdir / "SKILL.md").read_text(encoding="utf-8").replace("Jones, Gomard & Sestoft (1993)", "Anonymous")
            (sdir / "SKILL.md").write_text(txt, encoding="utf-8")
            errors, _ = vs.validate_repo(root, expected_item_count=1)
            self.assertTrue(any("missing book citation" in e for e in errors), errors)

    def test_incomplete_item_coverage_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _make_valid_skill(root, "demo-skill", "pe-001")
            errors, _ = vs.validate_repo(root, expected_item_count=2)
            self.assertTrue(any("missing 1 item(s): pe-002" in e for e in errors), errors)

    def test_oversized_description_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sdir = _make_valid_skill(root)
            long_desc = "Use this skill for testing catalog budget limits. " * 8
            txt = (sdir / "SKILL.md").read_text(encoding="utf-8").replace(
                "  Use when validating a minimal partial-evaluation skill fixture for automated testing and quality checks.",
                f"  {long_desc}",
            )
            (sdir / "SKILL.md").write_text(txt, encoding="utf-8")
            errors, _ = vs.validate_repo(root, expected_item_count=1)
            self.assertTrue(any("description too long for catalog budget" in e for e in errors), errors)

    def test_pdf_outside_sources_fails_copyright_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _make_valid_skill(root)
            (root / "leaked.pdf").write_bytes(b"%PDF-1.4")
            errors, _ = vs.validate_repo(root, expected_item_count=1)
            self.assertTrue(any("Copyright hygiene violation" in e for e in errors), errors)


if __name__ == "__main__":
    unittest.main()
