---
name: specializer-architecture
description: >-
  Architect and implement polyvariant partial evaluators, staged compilers, macro
  expanders, and code generators using offline two-level IRs, online tagged-sum
  reducers, explicit `lift` coercions, `pending`/`marked` worklists, liveness-pruned
  cache keys, on-the-fly transition compression, and fresh-name hygiene. Use when
  building the core IR, data structures, and execution loop of a specializer or
  staged AST engine. Do not use for ROI/optimality triage (`partial-eval-triage`),
  termination/unfolding safety (`unfolding-and-termination-safety`), binding-time
  refactors (`binding-time-engineering`), BTA/0-CFA/points-to analysis
  (`program-analysis-for-staging`), Futamura/cogen towers (`futamura-staged-compilation`),
  deforestation/fusion (`program-transformation-and-fusion`), or C/Prolog/closure
  extensions (`higher-order-and-imperative-pe`).
---

# Polyvariant Specializer Architecture, Two-Level IRs & Hygiene

> **Attribution & Rank:** Distilled from Neil D. Jones, Carsten K. Gomard, and Peter Sestoft, *Partial Evaluation and Automatic Program Generation* (Prentice Hall International, 1993, ISBN 0-13-020249-5).  
> **Skill Rank Score:** `81.3` | **Tier:** `A-Tier` (`5 S`, `7 A`, `3 B`, `1 C`) | **Covered Chapters:** Ch 1–5, Ch 7–8, Appendix A

## When to Use (and When Not to Use)

**Use this skill when:**
- Designing or implementing a partial evaluator, staged DSL compiler, hygienic macro expander, or polyvariant code generator.
- Choosing between an **offline two-level** pipeline (`BTA -> annotated IR -> untagged kernel`) and an **online tagged-value** reducer (`ConcreteVal | ResidualExpr`).
- Designing a minimal core IR with explicit two-level stage tags, `lift` coercions, precomputed `{0,1,2}` occurrence metadata, macro desugaring, and flat symbol mangling.
- Implementing polyvariant `pending`/`marked` worklists, backward live-static cache-key pruning, on-the-fly transition compression, or capture-avoiding fresh-name hygiene (`newname`).

**Do NOT use this skill for (hand off to sibling skills):**
- **ROI, speedup diagnosis, or Jones Optimality:** use [`partial-eval-triage`](../partial-eval-triage/SKILL.md).
- **Infinite specialization loops, work duplication, let-insertion, or size-change termination:** use [`unfolding-and-termination-safety`](../unfolding-and-termination-safety/SKILL.md).
- **Binding-time improvements ("The Trick", split environments, CPS, eta, arity raising):** use [`binding-time-engineering`](../binding-time-engineering/SKILL.md).
- **Deforestation, stream/tensor fusion, or superlinear fold/unfold:** use [`program-transformation-and-fusion`](../program-transformation-and-fusion/SKILL.md).
- **Futamura projections, `cogen`, generating extensions, or interpreter towers:** use [`futamura-staged-compilation`](../futamura-staged-compilation/SKILL.md).
- **Designing BTA, abstract interpretation, 0-CFA, Andersen points-to, or domain projections:** use [`program-analysis-for-staging`](../program-analysis-for-staging/SKILL.md).
- **Higher-order closures (Similix), C pointers/heaps (C-mix), or Prolog/unification (Logimix):** use [`higher-order-and-imperative-pe`](../higher-order-and-imperative-pe/SKILL.md).

## Decision & Execution Workflow

### 1. Validate the Static Control Dimension
- Confirm that static inputs actually govern branch predicates, loop bounds, or structural dispatch so all three specialization mechanics—**symbolic folding**, **call unfolding**, and **polyvariant program-point memoization**—can fire `[pe-012, Ch 1 §1.1, pp. 2–3]`.
- Do not specialize on passive leaf data (e.g., fixing base `x` while leaving exponent `n` dynamic in `power(n, x)`); pair unfolding with algebraic simplification (`x * 1 -> x`) and memoization.

### 2. Choose Offline Two-Level vs. Online Tagged-Sum Architecture
Resolve the three core specialization decisions (operator reduce vs. emit, variable binding time, call unfold vs. residualize) using the right staging split `[pe-017, Ch 1 §1.7, pp. 17–19; Ch 4 §4.4.7, §4.8.1, pp. 84, 91; Ch 7 §7.1–7.2, pp. 144–148, 150–151]`:

| Dimension | Offline Two-Level (`PRE -> SPEC-OFF`) | Online Reducer (`SPEC-ON`) |
|---|---|---|
| **Value domain** | Untagged union `OffVal = Value ∪ Expr` | Disjoint tagged sum `OnVal = Concrete(v) \| Residual(e)` |
| **Decision point** | Static pre-pass (`BTA -> annotate`) | Runtime tag inspection per operator/call |
| **Strengths** | Fast kernel, predictable staging, clean self-application (`cogen`) | Higher per-value precision on mixed dynamic paths |
| **Primary hazard** | Over-conservative static division (fix via BTI) | Data/code confusion if untagged; blocks clean self-application |

- Default to **offline** whenever throughput, modular testing, or compiler generation matters.
- If building **online**, never leave values untagged in homoiconic/AST languages—a static list `'(+ x y)` will collide with residual code `(+ x y)`.

### 3. Build on a Minimal Core IR & Lossless State Division
- Prototype the language-independent **three-step architecture**—(1) reachable state approximation, (2) polyvariant point specialization (0, 1, or N variants per point), and (3) transition compression—on a minimal canonical core IR before supporting surface syntax `[pe-080, Ch 4 §4.1, pp. 68–69]`.
- Represent programs as constructor-labeled recursive ASTs (least fixed points, tagged tuples/enums) or labeled basic blocks with pure assignments (`w_l`, `c_l`) rather than raw concrete syntax or side-effecting expressions (see `pe-088`, `pe-097`, `pe-105` in [IR Foundations](./references/ir-foundations-and-algebra.md)).
- Desugar ergonomic surface constructs (`let`/`slet`, `cond`, record accessors) into the minimal core via a table-driven prepass so BTA and specialization stay compact and self-applicable `[pe-061, App A §A.3, pp. 381–382]`.

### 4. Lower BTA Divisions into Two-Level Syntax with Explicit `lift` & Precomputed Metadata
- Compile BTA output directly into an explicit two-level IR instead of querying an external division table inside the hot loop `[pe-029, Ch 5 §5.3, pp. 110–112]`:
  - Split every function signature and call site into separate static and dynamic lists: `(define (f (sv...) (dv...)) body)`.
  - Tag every operation with its stage (`ops`/`opd`, `ifs`/`ifd`, `calls`/`calld`).
  - Insert explicit `(lift e)` coercions (`Value -> (quote v)`) at **all five S→D boundaries**:
    1. Dynamic argument lists of `calls` / `calld`.
    2. Operands of dynamic primitive operators `opd`.
    3. Condition and branches of dynamic conditionals `ifd`.
    4. **Both branches** of a static conditional `ifs` residing in a dynamic context.
    5. Bodies of dynamic-returning functions (never `lift` an already-dynamic expression).
- Precompute `{0, 1, 2}` (`2` = `>= 2`) dynamic-parameter occurrence counts during annotation (`a ⊕ b = min(2, a+b)`, `a ⊔ b = max(a, b)`) and embed them in function headers `((f . dynvaroccs) . sdpattern)` so unfolding safety checks run in `O(1)` without AST rescans `[pe-061, App A §A.2.1–A.2.2, pp. 378–381]`.

### 5. Decouple the Offline Pipeline & Guard the Goal Entry Point
- Flowchart specialization maps directly onto first-order functional specializers (`Scheme0`) via one shared algebraic core `[pe-068, Ch 5 §5.1, §5.6, pp. 101–106, 122–123; App A §A.1, §A.2.3, pp. 376–379]` (generalized via lossless `(stat, dyn, pair)` divisions in `pe-105`):

| Concept | Imperative Flowchart (`mix`) | Functional (`Scheme0`) |
|---|---|---|
| Control point (`pp`) | Basic-block label | Named function |
| State (`v`) | Mutable store (`vs`, `vd`) | Immutable params `(sv...) (dv...)` |
| Control transfer | `goto` / conditional branch | Function call (`calls` / `calld`) |
| Transition optimization | Basic-block jump compression | Call unfolding (gated by `{0,1,2}` occs) |

- Structure functional specializers as four composable passes sharing a single partial-order-sorted division (`S < D`) supporting dead (`[]`), monovariant (`[pat]`), and polyvariant (`[pat1, ...]`) functions uniformly:
  ```text
  finddivision (BTA) -> annotate (2-level IR + occs) -> spec (polyvariant kernel) -> emit/make (mangle + ABI)
  ```
- **Goal-function wrapper rule:** Isolate the entry point behind a non-recursive wrapper stub. Direct recursive calls to the goal function either widen its static entry parameters to `D` (mono) or, if strictly more static (`pat < goal_bt`), sort ahead of the entry variant and corrupt `(head res_prog)` (poly). Emit a thin `make` ABI wrapper if normalized residual functions expect list-packed dynamic arguments.

### 6. Prune Imperative Cache Keys with Backward Live-Static Analysis
- Before hashing or inserting `(pp, vs)` into `pending`/`marked`, run backward liveness analysis over static variables (`LIVE_IN(pp) = USE_S(pp) ∪ (LIVE_OUT(pp) \ DEF_S(pp))`, counting static reads inside dynamic expressions) and project `vs` strictly onto `LIVE_IN(pp)` `[pe-016, Ch 4 §4.9.2, pp. 95–96]`.
- Without liveness projection, dead temporaries diverging across dynamic branches cause exponential residual block duplication—and dead loop counters cause non-termination.

### 7. Execute an Interleaved `pending`/`marked` Worklist with Cut-Point Compression
- Explore only the reachable closure `poly` from `(pp_0, vs_0)` using dual handlers: `eval(e, vs)` for static expressions and `reduce(e, vs)` for dynamic constant folding `[pe-058, Ch 4 §4.4.2–4.4.3, §4.4.8, pp. 78–81, 85]`.
- Interleave reachability, code emission, and compression in one worklist loop rather than materializing an uncompressed full-state graph first `[pe-042, Ch 4 §4.5, pp. 85–87]`:
  1. Pop `(pp, vs)` from `pending` and add it to `marked` **before** processing its body (prevents self-loop re-enqueueing).
  2. Maintain a local mutable copy of `vs` across an inner straight-line loop that evaluates static assignments, follows unconditional `goto`, and resolves static `if` on the fly into one basic block.
  3. Stop compression at `return` or **dynamic conditionals** (cut-points), snapshot `vs` via live projection for both branches, and enqueue each successor only if not already in `marked` `[pe-070, Ch 4 §4.4.4, pp. 81–82]`.
  4. Track visited `(cur_pp, vs)` inside the inner compression loop to catch unconditional static infinite loops ("bombs"), and when pairing with "The Trick", restrict label dispatch strictly to `find-blocks-in-pending` (entry + dynamic-branch targets; `pe-092`).

### 8. Enforce Capture-Avoiding Hygiene & Deterministic Name Mangling
- Standard runtime evaluators skip alpha-renaming only because they reduce closed top-level terms to **WHNF**; specializers, inliners, and macro expanders reduce **open terms under binders**, making naive textual substitution unsound `[pe-065, Ch 3 §3.2, pp. 43–48]`.
- Whenever emitting any residual binder (`λ̲`, `let`, loop variable), allocate a deterministic fresh identifier `nx = newname(x)` and evaluate the body under `rho[x ↦ Code(Var(nx))]`; pre-seed all free dynamic variables with fresh names in `rho_init` `[pe-020, Ch 8 §8.2, pp. 166–169]`:
  ```text
  T[[ λ̲x. e ]] ρ = let nx = newname(x) in build-lambda(nx, T[[ e ]] ρ[x ↦ Code(Var(nx))])
  ```
- Run a final deterministic renaming pass (`rename`) flattening composite keys `(annotated_name . static_vals)` or `(pp, vs)` into valid flat target identifiers (`f*SD-1`, `L0`) `[pe-061, App A §A.3, pp. 381–382]`.

## Ranked Rules & Guardrails

| Rank | ID | Tier | Rule | Primary Failure Trap | Citation |
|---:|---|:---:|---|---|---|
| 12 | `pe-012` | S | Verify static inputs govern control/dispatch so folding, unfolding & memoization fire | Specializing passive leaf data yields zero control collapse | Ch 1 §1.1, pp. 2–3 |
| 16 | `pe-016` | S | Project imperative cache keys `(pp, vs)` strictly onto `LIVE_IN` static variables | Dead temporaries cause exponential bloat or dead-counter divergence | Ch 4 §4.9.2, pp. 95–96 |
| 17 | `pe-017` | S | Default to offline two-level IR; if online, box all values in `Concrete \| Residual` | Untagged online values confuse AST data with code; online blocks `cogen` | Ch 1 §1.7; Ch 4 §4.4.7, §4.8.1; Ch 7 §7.1–7.2 |
| 20 | `pe-020` | S | Alpha-rename every emitted residual binder via `newname` in `rho`; seed free dynamic vars | Reusing source names causes silent variable capture under unfolding | Ch 8 §8.2, pp. 166–169 |
| 29 | `pe-029` | S | Lower BTA to split `(S)(D)` lists, stage-tagged ops, and explicit `(lift e)` at all 5 S→D sites | Missing `lift` (esp. inside `ifs` in D context) leaks raw values into ASTs | Ch 5 §5.3, pp. 110–112 |
| 42 | `pe-042` | A | Interleave reachability, emission & compression in one `pending`/`marked` worklist loop | Late `marked` insert re-enqueues self-loops; stale `vs` corrupts folding | Ch 4 §4.5, pp. 85–87 |
| 58 | `pe-058` | A | Compute only reachable closure `poly` via dual `eval`/`reduce` and snapshotted `vs` | Mutating shared `vs` across dynamic branches corrupts alternate paths | Ch 4 §4.4.2–4.4.3, §4.4.8, pp. 78–81, 85 |
| 61 | `pe-061` | A | Keep core IR tiny; precompute `{0,1,2}` use-counts in headers; desugar & flat-mangle | Rescanning ASTs in `spec` ruins perf & self-app; composite keys break syntax | App A §A.2.1–A.2.2, A.3, pp. 378–382 |
| 65 | `pe-065` | A | Enforce capture-avoiding substitution whenever reducing open terms under binders | Importing closed-WHNF evaluator shortcuts causes silent capture under `λ` | Ch 3 §3.2, pp. 43–48 |
| 68 | `pe-068` | A | Decouple `BTA -> Annotate -> Spec -> Emit` via sorted divisions + non-recursive goal stub | Recursive calls to goal widen mono entry or displace poly `(head res_prog)` | Ch 5 §5.1, §5.6; App A §A.1, §A.2.3 |
| 70 | `pe-070` | A | Compress gotos & static branches on the fly; keep dynamic-conditional targets as cut-points | Compressing dynamic loops diverges; static "bomb" loops hang without checks | Ch 4 §4.4.4, pp. 81–82 |
| 80 | `pe-080` | A | Prototype the 3-step polyvariant architecture on a minimal core IR before surface syntax | Surface syntax hides BT bugs; skipping compression leaves jump shells | Ch 4 §4.1, pp. 68–69 |

## Modern Engineering Equivalents

- **Compilers & JITs:** LLVM/MLIR core-dialect lowering, `SimplifyCFG` block coalescing, `Value::hasOneUse()` metadata (`pe-061`), Rust `rustc` demand-driven monomorphization worklists (`pe-042`), Graal/Truffle & PyPy OSR liveness-pruned cache keys (`pe-016`, `pe-092`), and LuaJIT trace cut-points (`pe-070`).
- **Staged DSLs & Macro Systems:** MetaOCaml (`.<e>.`, `lift`), Scala 3 Quotes/Splices, Zig `comptime`, LMS `Rep[T]`, Racket `syntax-case`, and Rust `proc_macro` span hygiene (`pe-017`, `pe-020`, `pe-029`, `pe-065`).
- **SQL & Query Compilers:** Compiling static SQL query plans and catalog schemas into specialized native/LLVM basic-block pipelines while keeping tuple streams dynamic (`pe-012`, `pe-058`, `pe-097`).
- **Config, Schema & Build Compilers:** Nix/Cue/Dhall staged evaluators and JSON-Schema/Protobuf validator code generators lowering static schema ASTs into flat mangled target modules (`pe-061`, `pe-068`, `pe-088`).
- **Static Analyzers & Binary Translators:** QEMU/Rosetta dead-register cache projection (`pe-016`), path-sensitive SCCP over `(pc, abstract_store)` (`pe-058`, `pe-097`), and lazy DFA subset construction (`pe-042`).
- **Staged AI / Agent Pipelines:** Offline compilation of static tool schemas, routing graphs, and policy rules into minimal specialized execution graphs, with explicit `lift` serialization for static constants and fresh-name scoping for dynamically instantiated sub-workflows (`pe-017`, `pe-020`, `pe-029`, `pe-105`).

## Verification Checklist

1. **Stage Separation Verified:** Offline IR nodes carry explicit stage tags and `(lift e)` wraps all five S→D boundaries (including `ifs` branches in dynamic context); online reducers box every value in a disjoint `Concrete | Residual` sum type (`pe-017`, `pe-029`).
2. **Goal Wrapper & ABI Guarded:** Entry point is isolated behind a non-recursive wrapper so recursive calls cannot widen or displace `(head res_prog)`, and emission wraps calling conventions cleanly (`pe-068`).
3. **Liveness-Pruned Cache Keys:** Backward `LIVE_IN` analysis (counting static reads inside dynamic expressions) projects every imperative `(pp, vs)` key before `pending`/`marked` lookup (`pe-016`).
4. **Worklist & Snapshot Invariants:** Every popped `(pp, vs)` enters `marked` *before* body traversal, `pending ∩ marked == ∅` holds on enqueue, `vs` is snapshotted immutably across dynamic branches, and inner compression detects static "bomb" cycles (`pe-042`, `pe-058`, `pe-070`).
5. **Precomputed Metadata & Flat Mangling:** Dynamic parameter occurrence counts (`{0,1,2}`) are precomputed during `annotate` (never rescanned during `spec`), and composite keys are deterministically mangled into valid flat identifiers (`pe-061`).
6. **Binder Hygiene Tested:** Unfolding a dynamic abstraction twice into nested scopes emits distinct `newname` binders with zero capture, and free dynamic variables are pre-seeded in `rho_init` (`pe-020`, `pe-065`).
7. **Lossless Division & Pending Pruning:** State factorization satisfies `pair(stat(v), dyn(v)) == v` (`pe-105`), and any bounded-static-variation label dispatch enumerates strictly `find-blocks-in-pending` (`pe-092`).

## Deep References

- [Two-Level IRs, Staging Coercions & Fresh-Name Hygiene](./references/two-level-ir-and-hygiene.md) — Algorithms, semantics, and traps for `pe-017` (offline vs. online tagged sum), `pe-020` (2Lam evaluator & `newname` hygiene), `pe-029` (two-level syntax & five `lift` contexts), `pe-061` (precomputed `{0,1,2}` use-counts, `desugar`/`slet`, `rename`), and `pe-065` (capture-avoiding substitution & WHNF vs. open reduction).
- [Polyvariant Worklist Specialization, Liveness Pruning & Transition Compression](./references/polyvariant-worklist-and-compression.md) — Concrete pseudocode and failure modes for `pe-012` (three core mechanics), `pe-016` (`LIVE_IN` static key projection), `pe-042` (interleaved `pending`/`marked` loop), `pe-058` (`poly` reachability & dual `eval`/`reduce`), `pe-068` (4-stage offline pipeline, sorted divisions, goal preconditions), `pe-070` (cut-point transition compression & static "bomb" guard), `pe-080` (3-step architecture), and `pe-092` (Romanenko's `find-blocks-in-pending` pruning).
- [IR Foundations, Flowchart Store Semantics & Algebraic Data Divisions](./references/ir-foundations-and-algebra.md) — Mathematical foundations for `pe-088` (least-fixed-point recursive ASTs & tagged S-expressions), `pe-097` (imperative basic-block store transformers `w_l` & control functions `c_l`), and `pe-105` (lossless `(stat, dyn, pair)` algebraic data-division model).
