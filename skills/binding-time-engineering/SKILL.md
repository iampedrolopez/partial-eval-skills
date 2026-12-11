---
name: binding-time-engineering
description: >-
  Guides semantics-preserving Binding-Time Improvements (BTIs) for subject programs—such as
  The Trick, split name/value environments, partially static arity raising, selective CPS,
  continuation-based reduction (redcps), dual eta-conversion, and mixline {S,M,D} diagnostics—when
  a partial evaluator, Graal/Truffle interpreter, JAX/PyTorch compiler, or staged DSL fails to
  fold static inputs or leaks dynamic taint. Use when refactoring subject code or prepasses to
  separate static from dynamic computation; do NOT use for ROI triage (use partial-eval-triage),
  infinite-unfolding fixes (use unfolding-and-termination-safety), superlinear pipeline fusion
  (use program-transformation-and-fusion), interpreter/cogen architecture (use
  futamura-staged-compilation or specializer-architecture), BTA/0-CFA analyzer internals (use
  program-analysis-for-staging), or C-pointer/Prolog engine support (use higher-order-and-imperative-pe).
---

# Binding-Time Engineering & Semantics-Preserving Refactors (BTIs)

> **Attribution & Rank:** Distilled from Neil D. Jones, Carsten K. Gomard & Peter Sestoft, *Partial Evaluation and Automatic Program Generation* (Prentice Hall, 1993; electronic ed. © 1999), explicitly crediting **Anders Bondorf** for Similix (`redcps`, `letd` safety, dual eta-conversion, binding-time debugger) alongside foundational BTI contributions by Consel & Danvy, Mogensen, Launchbury, Holst, Hughes, Wadler, Romanenko, Steensgaard & Marquard, Jørgensen, and Ruf & Weise.
> **Skill Rank Score:** `82.8` (Top-5 Avg `95.2`) | **Tier:** `A-Tier` | **Chapters:** `Ch 3, Ch 4, Ch 5, Ch 7, Ch 10, Ch 12` | **Items:** `13` (`4 S, 7 A, 2 B`)

---

## When to Use (and When Not to Use)

### Use This Skill When
- Static configuration, schemas, ASTs, regexes, or lookup tables refuse to fold away in a partial evaluator, Graal/Truffle interpreter, JAX/PyTorch/TorchDynamo compiler, or staged DSL.
- Dynamic values taint static environments, conditionals, mixed `(static, dynamic)` return tuples, or higher-order closures (`S ⊔ D -> D`).
- Residual code retains runtime symbol-table lookups, redundant mismatch comparisons, boxed mixed-stage structs, dead dynamic loads, or uneliminated runtime type tags.
- You want a modular, semantics-preserving BTI prepass on subject code rather than complicating the specializer core.

### When NOT to Use (Sibling Handoffs)
- **ROI triage, diagnosing zero speedup/code bloat, or validating Jones Optimality:** hand off to [partial-eval-triage](../partial-eval-triage/SKILL.md) (`partial-eval-triage`).
- **Fixing infinite unfolding, expression duplication, or strictness/termination bugs inside a specializer/inliner:** hand off to [unfolding-and-termination-safety](../unfolding-and-termination-safety/SKILL.md) (`unfolding-and-termination-safety`).
- **Breaking partial evaluation's linear-speedup barrier via deforestation, stream/tensor fusion, or Burstall–Darlington tupling:** hand off to [program-transformation-and-fusion](../program-transformation-and-fusion/SKILL.md) (`program-transformation-and-fusion`).
- **Compiling a DSL via Futamura projections, writing a `cogen`/`gex`, or collapsing interpreter towers:** hand off to [futamura-staged-compilation](../futamura-staged-compilation/SKILL.md) (`futamura-staged-compilation`).
- **Designing two-level IRs, explicit `lift`, `pending`/`marked` worklists, or fresh-name hygiene inside a specializer:** hand off to [specializer-architecture](../specializer-architecture/SKILL.md) (`specializer-architecture`).
- **Implementing abstract interpretation, Henglein BTA, 0-CFA, Andersen points-to, or projection analyses:** hand off to [program-analysis-for-staging](../program-analysis-for-staging/SKILL.md) (`program-analysis-for-staging`).
- **Specializing real-language features in engine internals (C pointers/mutable heaps, escaping closures, Prolog unification):** hand off to [higher-order-and-imperative-pe](../higher-order-and-imperative-pe/SKILL.md) (`higher-order-and-imperative-pe`).

---

## Decision & Execution Workflow

Execute this ordered diagnose-and-refactor loop whenever static inputs fail to specialize away:

1. **Inspect Offline BTA Annotations (`p_ann`) Before Editing Code.**
   - Run offline BTA and read the annotated subject program—not raw residual output—to pinpoint the earliest expression where `S` collapses to `D` `[pe-001, Ch 12 §12, pp. 263–264]`, `[pe-046, Ch 7 §7.1 & 7.2.2, pp. 145, 150–152]`.
   - Even when deploying an online specializer, use offline BTA as an X-ray diagnostic and run liveness + **Holst's poor man's generalization** to generalize static variables that steer zero control decisions (preventing useless polyvariant bloat) `[pe-046, Ch 7 §7.2.3, pp. 152–153]`.

2. **Isolate Static Subexpressions via a Modular, Semantics-Preserving Prepass.**
   - Apply algebraic reassociation (e.g., `(x + y) + 1 ==> (x + 1) + y`) and structural BTIs in source or a dedicated preprocessing pass rather than complicating the specializer core `[pe-001, Ch 12 §12, pp. 263–264]`.
   - Enforce call-by-value soundness: never drop a potentially diverging or effectful dynamic subexpression (e.g., `car(cons E1 E2) ==> E1` is unsound unless `E2` is preserved via `letd`), and do not reassociate non-associative IEEE-754 floats `[pe-001, Ch 12 §12, pp. 263–264]`.

3. **Separate Static Keys from Dynamic Values in Environments & Records.**
   - In interpreters/evaluators, use delayed-substitution closures instead of eager syntactic substitution, and replace interleaved `(name . value)` association lists with parallel `(ns, vs)` structures so variable lookups fold completely `[pe-009, Ch 3 §3.3, pp. 50–54]`, `[pe-077, Ch 5 §5.4, pp. 113–118]`.
   - For recursive partially static data structures in strict languages, model their binding-time shapes (Mogensen grammars, Consel cons-points, or Launchbury projections) to enable **arity raising** (scalarizing struct parameters), and wrap every dynamic constructor argument in a non-unfoldable `letd` paired with `redcps` (`(cons s d) ==> (letd (y d) (cons s y))`) so `d` is neither discarded nor duplicated `[pe-019, Ch 10 §10.6, pp. 223–225]`.

4. **Eliminate Dynamic-Key Table Lookups & Redundant Runtime Re-Checks.**
   - **Bounded Static Variation ("The Trick"):** When a dynamic value `d` ranges over a small, statically enumerable domain `F` (program labels, opcodes, AST tags, regex `first(r)`, enum variants) and feeds into a static table or dispatch, rewrite `C[d]` into a static loop over `a ∈ F` branching on `d == a -> C[a]` `[pe-002, Ch 4 §4.8.2–4.8.3, pp. 92–93; Ch 12 §12.2, pp. 266–270]`.
   - **Self-applicable functional lookup (`generate`):** Move the post-lookup specialization continuation inside the static recursion over `defs` rather than returning a dynamic-tainted AST node from `lookup(f, pgm)` `[pe-077, Ch 5 §5.4, pp. 113–118]`.
   - **Static short-circuit guards:** Always test static emptiness/eligibility before reading dynamic inputs (e.g., check `(null? (first r))` before `(car s)`) so dead runtime loads and null checks disappear `[pe-002, Ch 12 §12.2, pp. 268–270]`.
   - **Free-theorem table precomputation:** When a pure, total static `f` wraps a polymorphic lookup on static `xs` with dynamic index `i`, rewrite `f (select i xs) ==> select i (map f xs)` to materialize the transformed lookup table statically `[pe-098, Ch 12 §12.5, p. 274]`.
   - **Positive & negative static knowledge propagation:** When residual code repeatedly re-checks dynamic input after mismatches, thread bounded static accumulators for confirmed matches (`ff`) and refuted symbols (`neg`) to synthesize KMP-grade DFAs `[pe-051, Ch 12 §12.1, pp. 264–267]`.

5. **Unblock Mixed Conditionals, Trapped `letd` Values & Mixed Return Tuples.**
   - **Mixed conditionals (`(f (if e1 e2 e3))` with `e1, e2: S`, `e3: D`):** Do not expect polyvariant BTA on `f` to rescue this—`if` already joined `S ⊔ D -> D` before reaching `f`. Apply **branch pushing** `(if e1 (f e2) (f e3))` or selective CPS `[pe-048, Ch 7 §7.2.1, pp. 147–150]`.
   - **Static values trapped inside `letd`:** Prefer converting the *specializer reducer* to CPS (`redcps`) using **well-behaved continuations** (strict hole, no variable capture)—resetting `K` to `id` at `ifd`, `lambdad`, and `letd` RHS boundaries—which sharpens BTA to `Be[[let x=e1 in e2]] = Be[[e2]]` without CPS-converting user programs `[pe-039, Ch 10 §10.5, pp. 218–223]`.
   - **Static consumers over `ifd`, lookups, or mixed returns:** Apply **selective CPS** with static continuations `S -> S` or multi-argument unboxed continuations `S × D -> D` (`(k s_tag d_val)`) `[pe-064, Ch 12 §12.3, pp. 270–272]`.
   - **Hard Guardrail (Accumulating-Continuation Divergence):** NEVER CPS-convert a recursive function looping under a dynamic condition where each call wraps `k` in a larger closure (`λt. k(cons(car xs, t))`); that creates an unbounded static parameter under dynamic control and hangs specialization `[pe-072, Ch 12 §12.3.1, p. 272]`.

6. **Repair Higher-Order Closure Taint with Dual Eta-Conversion.**
   - **Shield escaping static closures:** If a static closure `f` escapes into a dynamic call `(g f)` and taints all uses of `f`, rewrite only the escaping site to `(g (λz. (f z)))` so the wrapper absorbs `D` while `f` remains beta-reducible `[pe-086, Ch 12 §12.4, pp. 273–274]`.
   - **Hide dynamic functions in static closure branches:** If a static conditional merges static closure `x` and dynamic function `y`, eta-wrap `y` as `(λz. (y z))` (`D ==> S -> D`) so the conditional retains static-closure binding time; apply both forms to continuations in CPS interpreters `[pe-086, Ch 12 §12.4 & Ex 12.5, pp. 273–276]`.

7. **Escalate to Mixline `{S, M, D}` Only for Residual Offline Blind Spots.**
   - When shared runtime type tags across dynamic joins or source-dependent constant folding in generated Futamura-2 compilers cannot be solved purely by offline BTIs, confine online value-tagging overhead strictly to `M`-annotated sites in a `{S, M, D}` mixline domain (or add a post-specialization constant-folding pass) `[pe-046, Ch 7 §7.2.3, pp. 152–153]`, `[pe-048, Ch 7 §7.2.1, pp. 147–150]`.
   - Every added online check increases divergence risk; pair `M` sites with history-based termination guards `[pe-048, Ch 7 §7.2.1, p. 150]`.

### High-Leverage BTI Rewrite Patterns (Before -> After)

```text
1. Algebraic Separation [pe-001] (associative/pure only):
   (+ (+ x_S y_D) 1_S)                  ==>  (+ (+ x_S 1_S) y_D)

2. Bounded Static Variation ("The Trick") [pe-002] (finite small F):
   C[d_D]  where d_D ∈ F_S              ==>  loop a ∈ F_S: if d_D == a then C[a_S]
   (Hoist static emptiness guards BEFORE reading dynamic car/head!)

3. Split Environment [pe-009, pe-077]:
   env = [(x1_S . v1_D), ...]           ==>  (ns_S, vs_D) = ([x1_S, ...], [v1_D, ...])

4. Safe Partially Static Constructor [pe-019, pe-039]:
   (cons e1_S e2_D)                     ==>  (letd (y e2_D) (cons e1_S y))   [with redcps]

5. Mixed Branch Pushing & Selective CPS [pe-048, pe-064]:
   (f (if e1_S e2_S e3_D))              ==>  (if e1_S (f e2_S) (f e3_D))
   (return (cons s_tag d_val))          ==>  (k s_tag d_val)                 [k : S × D -> D]

6. Dual Eta-Conversion [pe-086]:
   Escaping static f in (g_D f_S)       ==>  (g_D (λz. (f_S z)))
   Mixed closure if (if e_S x_S y_D)    ==>  (if e_S x_S (λz. (y_D z)))

7. Parametricity Free Theorem [pe-098] (pure, total f_S; small xs_S):
   (f_S (select i_D xs_S))              ==>  (select i_D (map f_S xs_S))
```

### Taint Triage Decision Guide

- **Static input turns `D` at an arithmetic/primitive op?** -> Reassociate via prepass (`pe-001`).
- **Static table/AST turns `D` on lookup?** -> Apply The Trick (`pe-002`) or CPS `generate` (`pe-077`); if pure post-map, apply free theorem (`pe-098`).
- **Interpreter variable lookup survives in residual code?** -> Split `(ns, vs)` environment (`pe-009`, `pe-077`) or use partially static shape BTA + arity raising (`pe-019`).
- **Residual code re-checks already-tested dynamic input?** -> Thread bounded `ff` (positive) + `neg` (negative) static state (`pe-051`).
- **Static outer consumer blocked by `letd` vs. `ifd`?** -> Use `redcps` for `letd` (`pe-039`); use branch pushing (`pe-048`) or selective CPS (`pe-064`) for `ifd`, checking against growing continuations (`pe-072`).
- **Higher-order closure/continuation tainted `D`?** -> Apply dual eta-expansion (`pe-086`).
- **Residual shared tags or source-level constant folding remain?** -> Confine online tags to `M` in `{S, M, D}` (`pe-046`, `pe-048`).

---

## Ranked Rules & Guardrails

| Rank | ID | Tier | Rule | Primary Failure Trap | Citation |
|---:|---:|:---:|---|---|---|
| #1 | `pe-001` | S | Inspect offline BTA `p_ann` first; isolate static ops via modular semantics-preserving prepasses. | Dropping diverging dynamic subexpressions under CBV (`car(cons s d) => s`). | Ch 12 §12, pp. 263–264 |
| #2 | `pe-002` | S | Apply **The Trick** over small finite static domain `F`; hoist static emptiness/short-circuit guards first. | Enumerating huge/unbounded `F`, or reading dynamic input before static guards. | Ch 4 §4.8.2–4.8.3; Ch 12 §12.2 |
| #9 | `pe-009` | S | Use closures + split parallel `(names, values)` environments instead of substitution or single alists. | Storing `(name . val)` pairs in one list taints all names dynamic under flat BTA. | Ch 3 §3.3, pp. 50–54 |
| #19 | `pe-019` | S | Model partially static shapes for arity raising; wrap dynamic `cons` args in `letd` + `redcps`. | Discarding or duplicating dynamic args, or inserting `letd` without `redcps`. | Ch 10 §10.6, pp. 223–225 |
| #39 | `pe-039` | A | Use `redcps` with well-behaved continuations (strict hole, no capture); reset `K` to `id` at `ifd`/`lambdad`. | Hoisting `letd` out of non-strict branches or variable-binding scopes. | Ch 10 §10.5, pp. 218–223 |
| #46 | `pe-046` | A | Expose BTA annotations as UX; run liveness + poor man's generalization; confine online checks to `{S,M,D}`. | Specializing on non-steering static vars (code bloat, zero speedup). | Ch 7 §7.1, 7.2.2–7.2.3 |
| #48 | `pe-048` | A | Fix offline blind spots (mixed branches, shared tags, source folding) via branch pushing, CPS, or mixline. | Assuming polyvariant BTA fixes `(f (if e1 e2 e3))` or offline Futamura-2 folds source constants. | Ch 7 §7.2.1, pp. 147–150 |
| #51 | `pe-051` | A | Thread bounded positive (`ff`) and negative (`neg`) branch facts as static state to synthesize KMP DFAs. | Omitting `neg` (redundant checks) or letting static history grow unbounded (divergence). | Ch 12 §12.1, pp. 264–267 |
| #64 | `pe-064` | A | Use selective CPS (`S -> S`, `S × D -> D`) to push contexts into `ifd`, automate lookups, and unbox returns. | Boxing `(s, d)` in a struct/pair, or manual CPS where `redcps` already suffices. | Ch 12 §12.3, pp. 270–272 |
| #72 | `pe-072` | A | Restrict CPS to binding-time boundaries; never CPS-convert dynamic-control loops that grow `k`. | Accumulating continuation `λt. k(frame(t))` under dynamic test causes infinite PE. | Ch 12 §12.3.1, p. 272 |
| #77 | `pe-077` | A | For self-applicable functional engines, combine CPS lookup (`generate`) with split `(vn, vv)` envs. | Returning AST body out of `lookup(dyn_f, pgm)` taints body `D`. | Ch 5 §5.4, pp. 113–118 |
| #86 | `pe-086` | B | Dual eta-expansion: wrap escaping static closures `(g (λz.(f z)))` and dynamic arms in static closure `if`s. | Omitting eta in CPS interpreters taints `k` to `D`, collapsing compilation. | Ch 12 §12.4, pp. 273–274 |
| #98 | `pe-098` | B | Push pure static `f` through polymorphic selectors (`f (select i xs) => select i (map f xs)`) for static tables. | Applying to impure/diverging `f` or huge `xs` causing table explosion. | Ch 12 §12.5, p. 274 |

---

## Modern Engineering Equivalents

- **Compilers & JITs (Graal/Truffle, V8, HotSpot, LLVM, GHC, Flambda):** `FrameDescriptor` vs. `VirtualFrame` and V8 hidden classes (`pe-009`, `pe-077`); PIC devirtualization over closed class tags (`pe-002`); SROA & partial escape analysis (`pe-019`); let-floating & shift/reset let-insertion (`pe-039`); LLVM CVP path-sensitive branch propagation (`pe-051`); worker/wrapper closure adapters (`pe-086`).
- **ML Compilers & Staged DSLs (JAX, PyTorch TorchDynamo, Scala LMS, MetaOCaml):** PyTree static `treedef` vs. dynamic tensor leaves (`pe-019`); `static_argnums` tracing diagnostics and guard-based hybrid graph capture (`pe-046`, `pe-048`); CPS/callback staging without allocating intermediate AST/tuple wrappers (`pe-064`).
- **SQL & Query Compilers (DuckDB, Velox, Postgres JIT):** Algebraic predicate/arithmetic reassociation before plan compilation (`pe-001`); dictionary-encoded column projection pushdown (`pe-098`); propagating satisfied and refuted filter predicates across query branches (`pe-051`).
- **Config, Schema & Route Compilers (Regex DFAs, OpenAPI/Protobuf, Web Routers):** Brzozowski derivative DFA synthesis and static dispatch over closed route/enum registries (`pe-002`); `constexpr` / `const fn` / Zig `comptime` lookup-table materialization (`pe-098`).
- **Static Analyzers & Build/Codegen Systems:** First-class BTA/comptime diagnostic views (`pe-001`, `pe-046`), dead/non-steering key pruning in build and query caches (`pe-046`), and guarding against recursive template/const-generic closure-depth explosions (`pe-072`).
- **Staged AI & Agent Pipelines:** Separating static system prompts, tool schemas, and route enums from dynamic user turns for KV/prompt caching (`pe-001`, `pe-009`), specializing dynamic dispatch over finite tool registries (`pe-002`), and precomputing static tool-schema embeddings before runtime selection (`pe-098`).

---

## Verification Checklist

1. **BTA Cleanliness:** Re-run offline BTA after refactoring and verify every intended static input, AST node, environment key, and dispatch tag is annotated `S` (or `S_cl`), with no unexpected `D` taint.
2. **Strictness & Effect Preservation:** Confirm no BTI drops or duplicates potentially diverging or side-effecting dynamic expressions under call-by-value (partially static constructors wrapped in `letd` + `redcps`, pure/total `f` for free-theorem pushes, associative arithmetic only).
3. **Finite Domain Bound on The Trick:** Verify every enumerated set `F` is finite, tight (e.g., reachable labels or `first(r)`), and guarded by static emptiness/short-circuit checks ahead of dynamic loads.
4. **No Accumulating Continuations:** Audit every CPS-converted function to ensure recursive calls under dynamic conditions never wrap `k` in a growing closure.
5. **Well-Behaved Continuation Resets:** Verify `redcps` (or delimited `shift`/`reset`) resets `K` to `id` at every `ifd` branch, `lambdad` body, and `letd` RHS boundary.
6. **Non-Steering Static Key Pruning:** Confirm dead or non-branch-steering static variables are generalized/pruned from memoization keys (liveness + poor man's generalization) to prevent residual code bloat.
7. **Differential Equivalence & Residual Inspection:** Run differential tests comparing original vs. BTI-refactored + specialized outputs across edge cases (empty inputs, mismatches, error/divergence paths) and confirm residual code eliminates the targeted lookups, tags, or boxed structs.

---

## Deep References

- [The Trick, State Splitting & Partially Static Data Structures](./references/the-trick-and-state-splitting.md) — Covers `pe-002`, `pe-009`, `pe-019`, `pe-051`, `pe-077`: Bounded Static Variation ("The Trick"), Brzozowski regex DFA derivation, static short-circuit guards, delayed-substitution closures & split `(ns, vs)` environments, Mogensen/Consel/Launchbury partially static shapes, arity raising, safe `letd`-wrapped construction, KMP positive/negative static state, and functional self-application CPS `generate`.
- [CPS Conversion, Continuation-Based Reduction (`redcps`) & Higher-Order BTIs](./references/cps-redcps-and-higher-order-btis.md) — Covers `pe-039`, `pe-064`, `pe-072`, `pe-086`, `pe-098`: `redcps` with well-behaved continuations & reset boundaries, selective CPS for context pushing / lookup automation / unboxed `S × D -> D` returns, accumulating-continuation divergence anti-pattern, dual eta-conversion for escaping closures & CPS interpreters, and Holst–Hughes/Wadler parametricity free-theorem table precomputation.
- [BTA Diagnostics, Online-vs-Offline Blind Spots & Mixline `{S, M, D}` Hybridization](./references/bta-diagnostics-and-mixline.md) — Covers `pe-001`, `pe-046`, `pe-048`: modular semantics-preserving BTI prepasses, call-by-value soundness guards, the 4-stage offline pipeline, BTA annotations as diagnostic UX, Holst's poor man's generalization, `{S, M, D}` mixline hybridization, and the three exact regimes where online specialization beats offline BTA.
