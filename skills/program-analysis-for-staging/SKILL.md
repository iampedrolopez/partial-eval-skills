---
name: program-analysis-for-staging
description: >-
  Designs and implements sound static program analyses that drive staging,
  partial evaluation, and type-safe code generation: finite-height abstract
  interpretation, uniform/pointwise/polyvariant BTA, Henglein's near-linear
  constraint BTA, 0-CFA closure analysis, Andersen birthplace points-to
  analysis, and Launchbury domain projections with fibre unboxing. Use when
  building or verifying static staging/taint/alias analyzers or binding-time
  type checkers. Do not use for cost/ROI triage (use partial-eval-triage),
  semantics-preserving source rewrites (use binding-time-engineering),
  unfolding/termination guards (use unfolding-and-termination-safety), or
  specializer kernel construction (use specializer-architecture).
---

# Program Analysis for Staging: Abstract Interpretation, BTA, 0-CFA, Points-To & Projections

> **Attribution & Rank:** Distilled from Neil D. Jones, Carsten K. Gomard, and Peter Sestoft, *Partial Evaluation and Automatic Program Generation* (Prentice Hall International, 1993; ISBN 0-13-020249-5), with **Chapter 11** authored by **Lars Ole Andersen** (C-mix / points-to & constraint BTA), **Similix** type-decoupling insights credited to **Anders Bondorf** (Ch 15 §15.3.3), near-linear constraint BTA credited to **Fritz Henglein** (Ch 8 §8.7), and projection/fibre BTA credited to **John Launchbury** (Ch 15 §15.4–15.6).
> **Skill Tier:** `A-Tier` | **Rank Score:** `80.6` (Top-5 avg `90.6`, 16 items: 5 S, 6 A, 3 B, 2 C) | **Chapters:** `Ch 2, Ch 4, Ch 5, Ch 8, Ch 11, Ch 15, Appendix A`

## When to Use (and When Not to Use)

**Use this skill when you need to:**
- Design a sound static analyzer (binding-time, staging, taint, nullability, escape, or alias) over a finite-height complete lattice with verified Galois soundness.
- Implement offline BTA for an imperative, first-order functional, higher-order, pointer-based (C-like), or algebraic-datatype language.
- Construct a two-level binding-time type checker that proves stage safety (`Well-annotated programs do not go wrong`) and unlocks runtime value/code tag erasure.
- Resolve indirect higher-order calls (0-CFA) or heap/pointer aliasing (birthplace points-to) so dynamic taint stays localized rather than spreading program-wide.
- Analyze partially static structured data via uniform domain projections and lower dynamic payloads via fibres for tag elimination, variable splitting, and arity raising.

**Do NOT use this skill for (hand off instead):**
- Deciding whether staging/PE is economically worthwhile or auditing Jones Optimality → [`partial-eval-triage`](../partial-eval-triage/SKILL.md).
- Rewriting source code (`The Trick`, split environments, CPS, eta, arity-raising refactors) to stop dynamic taint → [`binding-time-engineering`](../binding-time-engineering/SKILL.md).
- Designing two-level IRs, `pending`/`marked` worklists, online vs. offline kernels, or fresh-name hygiene → [`specializer-architecture`](../specializer-architecture/SKILL.md).
- Guaranteeing specialization termination, call-history generalization, or let-insertion work preservation → [`unfolding-and-termination-safety`](../unfolding-and-termination-safety/SKILL.md).
- Implementing full specializers for escaping closures, mutable C heaps, or Prolog backtracking → [`higher-order-and-imperative-pe`](../higher-order-and-imperative-pe/SKILL.md).
- Building compilers/generating extensions via Futamura projections → [`futamura-staged-compilation`](../futamura-staged-compilation/SKILL.md).
- Eliminating intermediate structures across multi-pass pipelines (deforestation/supercompilation) → [`program-transformation-and-fusion`](../program-transformation-and-fusion/SKILL.md).

## Decision & Execution Workflow

First select the analysis engine matching your target language and precision needs:

| Target Language / Feature | Primary Analysis | Lattice & Direction | Complexity / Key Guard |
|---|---|---|---|
| Imperative (no pointers) | Congruent uniform / pointwise BTA (`pe-055`, `pe-043`) | `{S < D}`, `lub`, **lfp** | `O(|V|+|E|)` worklist; keep `pp` static for pointwise |
| First-order functional | `analyse.ss` mono/poly fixpoint (`pe-056`, `pe-043`) | `{S < D}`, `lub*`, **lfp** | Pre-clone (`f_SS`, `f_SD`) or sort via `sdpattern-leq` |
| Higher-order (production) | Henglein constraint BTA (`pe-060`, `pe-034`) | `S <_b D`, `D->D <_f D` | `O(n alpha(n,n))` union-find; cycle-to-`D` occurs check |
| Higher-order (abstract interp) | 0-CFA + `(beta, mu, delta)` BTA (`pe-035`, `pe-084`) | `P(Label)` + `{S < D}`, **lfp** | Force escaping `delta_l = D ==> mu(x^l) = D`; decouple types |
| Pointer-based imperative (C) | Andersen 3-stage pipeline (`pe-025`) | `P(Loc)` + 5-rel constraints | Call-graph `rcall` + birthplace `P(p)` + lifted proxies `T_bar_ei` |
| Strongly typed ADTs / ASTs | Launchbury uniform projections + fibres (`pe-081`, `pe-094`, `pe-052`) | **`ABS < ID`**, `glb`, **gfp** | Reversed order! Uniform `mu` only; lower via fibres `pi^-1(s)` |

Then execute these six steps in order:

1. **Formalize Value Domains & Galois Soundness `[pe-013, Ch 15 §15.1, pp. 309–314, 333]` `[pe-087, Ch 2 §2.2, §2.4, pp. 26–32, 36–37]`**
   - Model source values with explicit base types, Cartesian products, disjoint tagged sums, and right-associative curried arrows (`Gamma |- e : t`).
   - Define a **finite-height complete lattice** `(L, <=, lub, glb, bottom, top)` with monotonic transfer functions.
   - Verify Galois insertion conditions (`alpha(gamma(s)) = s`, `V subseteq gamma(alpha(V))`, `f(v) in gamma(f#(alpha({v})))`) against the *actual* concrete domain—for BTA, specialization-time values `PEValue = StaticVal U ResidualExpr`, not runtime values.
   - Never omit `top` (needed for conditional joins) or `bottom` (needed for least fixed points of recursive equations).

2. **Run First-Order Fixpoint BTA & Polyvariant Pre-Cloning `[pe-055, Ch 4 §4.4.1, §4.4.6, pp. 77–78, 83–84]` `[pe-056, Ch 5 §5.2, pp. 106–110; App A §A.3, pp. 382–384]` `[pe-043, Ch 4 §4.9.1, §4.9.3; Ch 5 §5.1, §5.3.2, pp. 94–97, 103, 112]`**
   - *Imperative:* Initialize dynamic inputs to `D` and internal variables to `S`; propagate `S -> D` via a def-use worklist enforcing assignment congruence (`dynamic(exp)` in `X := exp` forces `X = D`).
   - *Functional:* Build one parameterized fixpoint driver (`finddivision` + `be`/`bv`) over `{S < D}` supporting `monoupdate` (`lub*` widening) and `polyupdate` (variant accumulation + `sortdivision` via `sdpattern-leq` for `getleast`). Always force `(if dynamic_cond e1 e2)` to `D`, initialize non-goal params to `S`, and guard re-traversal with division equality (`equal? div0 div1`).
   - *Shared helpers & multi-phase vars:* Realize pointwise/polyvariant divisions by **pre-cloning** multi-division blocks or functions (`f_SS`, `f_SD`) prior to annotation so the specializer kernel stays monovariant with zero extra residual duplication.

3. **Run Higher-Order BTA: Near-Linear Constraints or 0-CFA + `(beta, mu, delta)` `[pe-060, Ch 8 §8.7.1–8.7.3, pp. 175–179]` `[pe-034, Ch 8 §8.7.4–8.7.5, pp. 179–183, 191]` `[pe-035, Ch 15 §15.2, pp. 314–319]` `[pe-084, Ch 15 §15.3, pp. 319–323]`**
   - *Constraint BTA (preferred in production; skip iterative Algorithm W `[pe-109]` except for tiny hand traces):*
     1. Walk the AST once emitting four constraint shapes over flat orders `S <_b D` and `D -> D <_f D`: arrow inequalities (`a'->a'' <=_f a`), base inequalities (`b <=_b a`), equations (`a = a'`), and guard dependencies (`bar{alpha}_cond |> alpha_if`). Attach dual pre-/post-lift variables (`alpha_e <=_b bar{alpha}_e`) to every non-lambda subexpression (strict `<` inserts `lift`).
     2. Normalize with union-find using the 4 rule groups, collapsing any directed cycle in the arrow-dependency graph `G(C)` to `D` via Rule 4a (safely handling self-application without HM infinite-type errors).
     3. Treat remaining acyclic normal-form inequalities as equations, compute MGU `U`, and default all remaining free variables to `S` (`B_S o U o V`) in `O(n alpha(n,n))` time. Do not waste effort canonicalizing lift positions across equivalent minimal completions (`pe-106`, identical residual output).
   - *0-CFA + Abstract Interpretation:* Label every lambda `lambda x^l.e` and compute least fixed point `(rho, mu)` over `P(Label)` via `(Pe, Pv)` (recursing into all nested subexpressions). Couple with `(beta, mu, delta)` BTA so static closures capturing free dynamic variables propagate `D` results via `beta`, and any escaping lambda (`delta_l = D`) forces `mu(x^l) = D`. Decouple value types (`Cl` vs `S`) from `{S, D}` (Similix lesson).

4. **Run Andersen's Three-Stage Pipeline for Pointer-Based Imperative Languages `[pe-025, Ch 11 §11.4.5, §11.6.1–11.6.3, pp. 244, 253–256]`**
   - *Stage 1 (Call-Graph):* Compute transitive callers/callees by fixed point; tag possibly recursive calls `rcall` and force `T_v = D` for every non-local variable reachable via pointers inside recursive functions.
   - *Stage 2 (Birthplace Points-To):* Assign every `alloc_l(S)` a unique birthplace label `l` and solve inclusion constraints for `P(p) subseteq Loc`, narrowing BTA alias congruence from whole C types to exact sets `P(p)`.
   - *Stage 3 (5-Relation Constraint BTA):* Solve constraints over `=`, `<=`, `sqsubseteq` (aggregate collapse), `triangleleft` (operator polymorphism), and `triangleright` (dependency), inserting fresh lifted proxy variables `T_bar_ei` (`T_ei <= T_bar_ei`) at operator and external-call boundaries so dynamic siblings never taint static arguments backward.

5. **Analyze Partially Static ADTs with Uniform Projections & Fibre Unboxing `[pe-081, Ch 15 §15.4, pp. 323–328]` `[pe-094, Ch 15 §15.5, pp. 328–331]` `[pe-052, Ch 15 §15.6, p. 332]`**
   - Build type-indexed finite admissible projections: `{ABS, ID}` on atoms, `pi_1 x pi_2` on products, `ABS` or all-tag-static `sum C_i pi_i` on sums, and **uniform** recursive `mu`-projections (`STRUCT`, `STRUCT(LEFT)`).
   - **Honor the reversed order (`ABS < ID`, larger = more static):** compute function projection transformers `phi` and divisions `delta` via `glb` and **greatest fixed point** (initializing to `ID`), binding pattern vars to `ABS` in `Bpv` when a `case` scrutinee is `ABS`. Verify safety via uniform-congruence commutation `(delta g)(E[[e]][x |-> (delta f)v]) = (delta g)(E[[e]][x |-> v])`.
   - Lower dynamic payloads using **fibres** (`Fibre_pi(s) = pi^-1(s)`), NOT least projection complements, to erase static sum tags (`TAG`) and known list spines (`STRUCT(LEFT)`) into flat unboxed parameters (arity raising / variable splitting).

6. **Enforce Stage Safety via Two-Level Type Checking & Erase Runtime Tags `[pe-030, Ch 5 §5.7, pp. 123–125; Ch 8 §8.3, pp. 169–172]`**
   - Gate the specializer behind a formal two-level binding-time type checker (`Gamma |- te : t`, `t ::= alpha | S | D | t -> t`, `lift : S -> D`).
   - By Proposition 8.1 ("well-annotated programs do not go wrong"), verified programs cannot suffer projection/stage crashes—strip all value-vs-code runtime tag checks from the specializer kernel `T`.
   - Keep termination and code-size finiteness in separate dedicated passes (`unfolding-and-termination-safety`); two-level type safety does not guarantee termination.

### Diagnostic Failure Patterns (Symptom → Root Cause → Fix)

- **Analyzer loops forever:** Infinite-height domain (e.g., non-uniform recursive projections `pe-081`), non-monotonic transfer function (`pe-013`), or missing `equal? div0 div1` fixpoint guard on cyclic call graphs (`pe-056`).
- **All variables collapse to `D` / `ABS`:** Initialized `{S < D}` from all-`D` (`pe-056`), inverted `lub`/`lfp` on `{ABS < ID}` projections (`pe-094`), skipped birthplace points-to causing type-wide alias taint (`pe-025`), or let one dynamic caller taint a monovariant shared helper (`pe-043`, `pe-035`).
- **Dynamic sibling taints static argument backward:** Missing fresh lifted proxy variables `T_bar_ei` at C operator/call boundaries (`pe-025`) or missing dual `alpha_e <=_b bar{alpha}_e` variables (`pe-060`).
- **Higher-order BTA aborts on self-application / Y-combinator:** Using strict Hindley-Milner occurs check instead of Henglein's cycle-to-`D` Rule 4a (`pe-034`).
- **Specializer crashes on stage/projection error:** Unchecked annotations bypassed the two-level type gate (`pe-030`), missing conditional guard dependency `bar{alpha}_cond |> alpha_if` (`pe-060`), or escaping lambda parameter `mu(x^l)` not forced `D` (`pe-084`).
- **Residual code keeps useless tags or linked-list spines:** Lowered partially static ADTs via projection complements (`TAG -> ID`, `STRUCT(LEFT) -> STRUCT(RIGHT)`) instead of Launchbury fibres `pi^-1(s)` (`pe-052`).

## Ranked Rules & Guardrails

| Rank | ID | Tier | Rule | Primary Failure Trap | Citation |
|---:|---|:---:|---|---|---|
| #13 | `pe-013` | S | Build finite-height complete lattices `(bottom, top)`, monotonic transfers, and Galois `(alpha, gamma)` over `PEValue`. | Infinite-height domain loops forever; non-monotonic transfers oscillate or go unsound. | Ch 15 §15.1, pp. 309–314, 333 |
| #25 | `pe-025` | S | Run call-graph (`rcall`) + birthplace points-to `P(p)` before 5-relation constraint BTA with lifted proxies `T_bar_ei`. | Skipping points-to causes global type-based taint; missing `T_bar_ei` leaks dynamicity backward. | Ch 11 §11.4.5, §11.6, pp. 244, 253–256 (Andersen) |
| #30 | `pe-030` | S | Gate specialization on a two-level binding-time type checker (`Gamma |- te : t`); erase runtime tags afterward. | Conflating stage safety with termination/code-size safety; keeping redundant runtime tag checks. | Ch 5 §5.7, pp. 123–125; Ch 8 §8.3, pp. 169–172 |
| #34 | `pe-034` | S | Solve higher-order BTA constraints in `O(n alpha(n,n))` with cycle-to-`D` occurs check, MGU `U`, and free-var `S` default. | Aborting with HM "infinite type" error on self-application instead of collapsing cycle to `D`. | Ch 8 §8.7.4–8.7.5, pp. 179–183, 191 |
| #35 | `pe-035` | S | Label every lambda and run 0-CFA `(Pe, Pv)` over `P(Label)` before higher-order downstream passes. | Treating label `l` as a single runtime environment; losing precision by merging `map` callbacks. | Ch 15 §15.2, pp. 314–319 |
| #43 | `pe-043` | A | Realize polyvariant/pointwise divisions by pre-cloning multi-division blocks/functions (`f_SS`, `f_SD`) pre-annotation. | One dynamic call site taints every static call of a shared helper under monovariant BTA. | Ch 4 §4.9.1, §4.9.3; Ch 5 §5.1, §5.3.2 |
| #52 | `pe-052` | A | Lower partially static data via projection fibres (`pi^-1(s)`) instead of projection complements for unboxing/arity raising. | Least complements retain runtime tags (`TAG -> ID`) and linked spines (`STRUCT(LEFT) -> STRUCT(RIGHT)`). | Ch 15 §15.6, p. 332 |
| #55 | `pe-055` | A | Compute congruent uniform divisions via monotone `S -> D` fixed-point propagation over all assignments. | Manual static annotations breaking congruence crash specialization on unbound dynamic values. | Ch 4 §4.4.1, §4.4.6, pp. 77–78, 83–84 |
| #56 | `pe-056` | A | Parameterize one `{S < D}` fixpoint driver (`be`/`bv`) by `monoupdate` (`lub*`) vs. `polyupdate` (+ `sdpattern-leq` sort). | Marking dynamic-guard `if` as `S`; initializing from all-`D`; omitting equality guard on cycles. | Ch 5 §5.2, pp. 106–110; App A §A.3, pp. 382–384 |
| #60 | `pe-060` | A | Emit flat-subtyping (`<_b`, `<_f`), guard-dependency (`|>`), and dual lift-variable (`alpha_e <=_b bar{alpha}_e`) constraints. | Missing `bar{alpha}_cond |> alpha_if` lets dynamic branches return static results; lifting lambdas wastes constraints. | Ch 8 §8.7.1–8.7.3, pp. 175–179 |
| #81 | `pe-081` | A | Use inductively finite uniform projections (`ABS`, `ID`, products, all-tag sums, `mu`) for typed partially static ADTs. | Non-uniform recursive projections create infinite height; partial-tag sums block static branching. | Ch 15 §15.4, pp. 323–328 |

**Supporting B/C-Tier Extensions (full formalisms in `./references/`):**
- `pe-084` (B, Ch 15 §15.3): Higher-order `(beta, mu, delta)` BTA coupling 0-CFA with captured dynamic vars, escaping-lambda lifting, and Similix type/BTA decoupling.
- `pe-087` (B, Ch 2 §2.2/2.4): Algebraic products, disjoint tagged sums, curried arrows, and natural-deduction `Gamma |- e : t` notation.
- `pe-094` (B, Ch 15 §15.5): PEL greatest-fixed-point projection BTA over `glb` with uniform-congruence commutation safety.
- `pe-106` (C, Ch 8 §8.4): Minimal completions under underline preorder and lift-placement invariance (identical residual code).
- `pe-109` (C, Ch 8 §8.6): Iterative Algorithm-W conflict underlining—pedagogical prototype only; superseded by `pe-060` + `pe-034`.

## Modern Engineering Equivalents

| Domain | Direct 2026 Equivalent | Anchoring Analysis |
|---|---|---|
| **Compilers & JITs** | LLVM SCCP, SVF/Andersen alias analysis, SROA, Graal Partial Escape Analysis, GHC demand/worker-wrapper unboxing, MLton defunctionalization | `pe-013`, `pe-025`, `pe-035`, `pe-052`, `pe-094` |
| **Staged Languages & DSLs** | MetaOCaml `'a code`, Scala 3 `Expr[T]`, LMS `Rep[T]`, Zig `comptime`, Terra, JAX/PyTorch static-vs-traced value separation | `pe-030`, `pe-060`, `pe-081`, `pe-084` |
| **SQL & Query Compilers** | Schema-specialized row/columnar execution (DuckDB, Velox, Spark Catalyst) treating schema/column names as `STRUCT(LEFT)` static and tuple payloads as fibre-unboxed scalars | `pe-052`, `pe-081`, `pe-094` |
| **Config & Schema Compilers** | Compile-time JSON/Protobuf/OpenAPI/GraphQL codegen separating static schemas from dynamic payloads, with polyvariant helper monomorphization | `pe-043`, `pe-055`, `pe-081` |
| **Static Analyzers & Linters** | CodeQL/Semgrep taint propagation, TypeScript/Pyright control-flow narrowing, Rust MIR/Polonius, union-find Steensgaard/Andersen pointer pipelines | `pe-013`, `pe-025`, `pe-034`, `pe-056` |
| **Build & Codegen Systems** | Declarative coercion/boxing/CPU-vs-GPU placement inference and fast IDE incremental staging checkers | `pe-034`, `pe-060`, `pe-106` |
| **Staged AI & Agent Pipelines** | Static vs. dynamic prompt/tool-schema binding analysis: pre-resolving static tool definitions, fixed graph topology, and constant policy guards while keeping runtime user payloads cleanly typed as dynamic | `pe-013`, `pe-030`, `pe-043`, `pe-055` |

## Verification Checklist

Before declaring any staging analyzer or BTA implementation complete, verify:

1. **Finite Lattice & Monotonicity:** Abstract domain height is provably finite (or has explicit widening); every transfer function is monotonic; fixpoint loops guard re-traversal with state equality (`pe-013`, `pe-056`).
2. **Correct Order Direction:** Standard `{S < D}` BTA initializes non-goal vars to `S`, joins with `lub`, and computes **least** fixed point; projection BTA (`ABS < ID`) initializes to `ID`, meets with `glb`, and computes **greatest** fixed point (`pe-056`, `pe-081`, `pe-094`).
3. **Control-Flow & Alias Congruence:** Dynamic `if`-guards emit dependency constraints (`bar{alpha}_cond |> alpha_if`) or force `D`; pointer pipelines run birthplace points-to + `rcall` non-local `D` constraints and lifted proxies `T_bar_ei` before BTA (`pe-025`, `pe-055`, `pe-060`).
4. **Cycle & Escape Resilience:** Constraint solvers collapse arrow-graph cycles to `D` rather than aborting on untypable self-application; 0-CFA-based BTA forces escaping lambdas' parameters to `D` (`pe-034`, `pe-035`, `pe-084`).
5. **Two-Level Type Gate Passed:** Every annotated output passes the formal two-level type checker (`Gamma |- te : t`) before entering specialization, proving zero stage-confusion crashes and allowing tag erasure (`pe-030`).
6. **Polyvariant Precision Preserved:** Shared helpers called with mixed `S`/`D` signatures are pre-cloned (`f_SS`, `f_SD`) or sorted via `sdpattern-leq` so one dynamic call site does not taint static callers (`pe-043`, `pe-056`).
7. **Fibre Unboxing Verified:** Partially static tagged unions and fixed-shape containers lower to tag-free, flat residual arguments rather than retaining projection-complement tags or spines (`pe-052`).

## Deep References

- [Abstract Interpretation & Fixpoint BTA](./references/abstract-interpretation-and-fixpoint-bta.md) — Covers `pe-013`, `pe-043`, `pe-055`, `pe-056`, `pe-087`: complete lattices & Galois `(alpha, gamma)` soundness over `PEValue`, uniform congruent imperative BTA, mono/polyvariant functional fixpoint BTA (`analyse.ss`), pointwise/polyvariant pre-cloning, and algebraic type inference (`Gamma |- e : t`).
- [Constraint BTA, 0-CFA & Birthplace Points-To](./references/constraint-bta-0cfa-and-points-to.md) — Covers `pe-025`, `pe-030`, `pe-034`, `pe-035`, `pe-060`, `pe-084`, `pe-106`, `pe-109`: two-level binding-time type safety, Henglein's flat-subtyping + dual-variable lift constraints and `O(n alpha(n,n))` cycle-to-`D` solver, 0-CFA closure analysis, higher-order `(beta, mu, delta)` BTA + Similix type decoupling, Andersen's three-stage C-mix birthplace points-to pipeline, minimal completions, and the Algorithm-W baseline.
- [Uniform Projections & Fibre Unboxing](./references/projections-and-fibre-unboxing.md) — Covers `pe-052`, `pe-081`, `pe-094`: Launchbury's inductively finite uniform domain projections for partially static ADTs, PEL greatest-fixed-point projection BTA with uniform-congruence safety, and fibre (inverse-image) factorization vs. projection complements for tag elimination and arity raising.
