# partial-eval-skills

**An open-source pack of 8 Agent Skills (`SKILL.md` standard) and a 110-item ranked engineering ledger distilled from the classic textbook *Partial Evaluation and Automatic Program Generation* (Jones, Gomard & Sestoft, 1993).**

Every chapter (Preface, Chapters 1–18, and Appendix A — all **107 sections**, zero omissions) has been extracted, audited, ranked by practical engineering leverage, and turned into progressive-disclosure skills compatible with **Antigravity**, **Claude Code**, **OpenAI Codex**, **Cursor**, and any Agent Skills–compatible harness.

> **Primary Source & Citation**:
> Neil D. Jones, Carsten K. Gomard, and Peter Sestoft (with chapters by Lars Ole Andersen and Torben Mogensen), *Partial Evaluation and Automatic Program Generation*, Prentice Hall International, 1993 (ISBN `0-13-020249-5`).
> Copyright reverted to the authors in 1999, who made the electronic edition freely available at <https://www.itu.dk/people/sestoft/pebook/pebook.html>.
> This repository contains **original distilled skills and citations only** — no copyrighted PDF or verbatim textbook chapters are redistributed. See [CITATION.md](./CITATION.md) for BibTeX and full attribution.

---

## Ranked Skill Pack (8 Skills · 110 Ranked Learnings · 23 Reference Guides)

| Rank | Skill | Tier | Score | Items (S/A/B/C) | Chapters | When to Trigger |
|---:|---|---|---:|---|---|---|
| 1 | [`partial-eval-triage`](./skills/partial-eval-triage/SKILL.md) | **S-Tier** | 85.5 | 14 (6/6/1/1) | Pref, 1, 3, 6, 11, 13, 18 | Decide whether specialization/JIT/codegen pays off; diagnose bloat or zero speedup; check Jones Optimality |
| 2 | [`unfolding-and-termination-safety`](./skills/unfolding-and-termination-safety/SKILL.md) | **A-Tier** | 83.8 | 12 (4/5/2/1) | 2, 3, 4, 5, 10, 14, App A | Guard against infinite unfolding, exponential work duplication, side-effect loss, and non-terminating specialization |
| 3 | [`binding-time-engineering`](./skills/binding-time-engineering/SKILL.md) | **A-Tier** | 82.8 | 13 (4/7/2/0) | 3, 4, 5, 7, 10, 12 | Refactor subject code so static data folds away ("The Trick" / Bounded Static Variation, CPS, Eta, state splitting) |
| 4 | [`program-transformation-and-fusion`](./skills/program-transformation-and-fusion/SKILL.md) | **A-Tier** | 82.2 | 5 (2/2/1/0) | 16, 17 | Go beyond PE's linear speedup: deforestation, supercompilation, fold/unfold, and operator/stream fusion |
| 5 | [`futamura-staged-compilation`](./skills/futamura-staged-compilation/SKILL.md) | **A-Tier** | 82.1 | 17 (5/7/2/3) | Pref, 1, 3–7, 11, 13, 16, 18 | Turn interpreters into compilers and compiler generators (Futamura 1–3, cogen, Truffle/RPython patterns) |
| 6 | [`specializer-architecture`](./skills/specializer-architecture/SKILL.md) | **A-Tier** | 81.3 | 16 (5/7/3/1) | 1–5, 7, 8, App A | Build a specializer or staged IR engine: two-level IRs, polyvariant worklists, hygiene, transition compression |
| 7 | [`program-analysis-for-staging`](./skills/program-analysis-for-staging/SKILL.md) | **A-Tier** | 80.6 | 16 (5/6/3/2) | 2, 4, 5, 8, 11, 15, App A | Design static analyses for staging: abstract interpretation, fixpoint/constraint BTA, 0-CFA, points-to, projections |
| 8 | [`higher-order-and-imperative-pe`](./skills/higher-order-and-imperative-pe/SKILL.md) | **A-Tier** | 77.7 | 17 (5/5/5/2) | 8, 9, 10, 11 | Specialize real languages: Similix closures, C pointers/structs/side effects (C-mix), and Prolog unification (Logimix) |

---

## Master Index & 100% Coverage Guarantee

Nothing from the book is silently dropped:

- **[docs/RANKED_LEARNINGS.md](./docs/RANKED_LEARNINGS.md)** — All **110 unique learnings** ranked `#1` to `#110` across S/A/B/C tiers with transparent 4-factor scores, exact book citations, actionable rules, failure traps, modern equivalents, and direct links to the destination skill and reference file.
- **[docs/COVERAGE_AUDIT.md](./docs/COVERAGE_AUDIT.md)** — Complete section-by-section audit of all **107 sections** (`Preface`, `1.1`–`18.5`, `A.1`–`A.3`) verifying **100.0% coverage (0 missed sections)**.
- **[CITATION.md](./CITATION.md)** — Full book, chapter-contributor (Torben Mogensen, Lars Ole Andersen, Anders Bondorf), and BibTeX citations.

### Ranking Formula

Every extracted principle, algorithm, trap, and application is scored `1–5` across four weighted dimensions:

| Dimension | Weight | What It Measures |
|---|---:|---|
| **Impact** | 35% | Speedup, architectural leverage, or correctness payoff |
| **Modern Applicability** | 30% | Relevance to compilers, JITs, DSLs, query engines, build/codegen, static analysis, and staged AI pipelines |
| **Frequency** | 20% | How often engineers hit this pattern or failure mode |
| **Agent Actionability** | 15% | How reliably an AI coding agent can detect the trigger and execute the checklist |

`weighted_score = round(((impact × 0.35 + modern × 0.30 + frequency × 0.20 + agent × 0.15) / 5.0) × 100, 1)`

- **S-Tier (85.0–100.0)** — 36 items · Core default engineering playbooks
- **A-Tier (72.0–84.9)** — 45 items · High-leverage specialist patterns
- **B-Tier (58.0–71.9)** — 19 items · Structural, formal, and paradigm-specific depth
- **C-Tier (< 58.0)** — 10 items · Theoretical bounds, niche formalisms, and historical lineage (preserved in `references/`)

---

## Installation

All skills follow the standard `skills/<name>/SKILL.md` + `references/` layout with progressive disclosure (each `SKILL.md` stays compact at ~145–166 lines; deep proofs, algorithms, and B/C-tier items load on demand from `./references/*.md`).

### Copy or Symlink Into Your Agent Harness

```bash
# Antigravity (workspace-scoped)
mkdir -p .agents/skills
cp -R skills/* .agents/skills/

# Antigravity (global)
mkdir -p ~/.gemini/config/skills
cp -R skills/* ~/.gemini/config/skills/

# Claude Code (global)
mkdir -p ~/.claude/skills
cp -R skills/* ~/.claude/skills/

# Cross-agent default directory (Codex, Cursor, OpenCode, etc.)
mkdir -p ~/.agents/skills
cp -R skills/* ~/.agents/skills/
```

To install only the top triage + refactoring skills first:

```bash
cp -R skills/partial-eval-triage skills/binding-time-engineering skills/unfolding-and-termination-safety ~/.agents/skills/
```

---

## Routing Quick-Start

1. **Unsure if specialization / JIT / codegen is worth building?** Start with [`partial-eval-triage`](./skills/partial-eval-triage/SKILL.md).
2. **Static config refuses to fold away or gets tainted dynamic?** Use [`binding-time-engineering`](./skills/binding-time-engineering/SKILL.md).
3. **Inliner / unroller / specializer hangs, blows up code size, or duplicates side effects?** Use [`unfolding-and-termination-safety`](./skills/unfolding-and-termination-safety/SKILL.md).
4. **Turning a DSL interpreter into a compiler or code generator?** Use [`futamura-staged-compilation`](./skills/futamura-staged-compilation/SKILL.md) + [`specializer-architecture`](./skills/specializer-architecture/SKILL.md).
5. **Need superlinear speedup or operator/stream fusion?** Use [`program-transformation-and-fusion`](./skills/program-transformation-and-fusion/SKILL.md).
6. **Implementing BTA, 0-CFA, points-to, or projection analysis?** Use [`program-analysis-for-staging`](./skills/program-analysis-for-staging/SKILL.md).
7. **Target language has closures, C pointers/mutations, or Prolog backtracking?** Use [`higher-order-and-imperative-pe`](./skills/higher-order-and-imperative-pe/SKILL.md).

---

## Validation & Tests

Zero external dependencies (Python 3.9+ standard library only):

```bash
# Validate all skills, frontmatter, relative links, citations, and 110/110 item coverage
python3 scripts/validate_skills.py

# Run unit tests (including malformed frontmatter, broken link, and missing coverage failure tests)
python3 -m unittest discover -s tests -v
```

---

## Repository Structure

```text
partial-eval-skills/
├── README.md
├── LICENSE
├── CITATION.md
├── docs/
│   ├── RANKED_LEARNINGS.md         # 110-item weighted ranking + citations
│   └── COVERAGE_AUDIT.md           # 107/107 textbook sections verified
├── skills/
│   ├── partial-eval-triage/
│   ├── unfolding-and-termination-safety/
│   ├── binding-time-engineering/
│   ├── program-transformation-and-fusion/
│   ├── futamura-staged-compilation/
│   ├── specializer-architecture/
│   ├── program-analysis-for-staging/
│   └── higher-order-and-imperative-pe/
├── scripts/
│   └── validate_skills.py          # Repo & skill compliance validator
└── tests/
    └── test_validate_skills.py     # Positive & negative test suite
```

## License

MIT — see [LICENSE](./LICENSE). Original textbook copyright remains with Neil D. Jones, Carsten K. Gomard, and Peter Sestoft (1999).
