---
name: program-transformation-and-fusion
description: >-
  Guides beyond-partial-evaluation program transformations—lazy deforestation,
  Turchin supercompilation, Burstall-Darlington fold/unfold (tupling and
  accumulation), left-linear non-overlapping term-rewriting IRs, and amortized
  symbolic composition—to eliminate intermediate allocations across multi-pass
  pipelines and achieve superlinear speedups. Use when standard partial
  evaluation hits its linear-speedup barrier, when fusing stream/iterator/tensor
  pipelines, or when building rewrite-based online optimizers. Do NOT use for
  cost/ROI triage of standard PE (partial-eval-triage), offline BTA/static
  analyses (program-analysis-for-staging), binding-time refactors
  (binding-time-engineering), Futamura interpreter compilation
  (futamura-staged-compilation), two-level offline specializer engineering
  (specializer-architecture), termination/work-preservation fixes in standard
  PE (unfolding-and-termination-safety), or C/Prolog/closure specialization
  (higher-order-and-imperative-pe).
---

# Program Transformation, Supercompilation & Pipeline Fusion

> **Attribution & Rank:** Distilled from Neil D. Jones, Carsten K. Gomard, and Peter Sestoft (with chapters by Lars Ole Andersen and Torben Mogensen), *Partial Evaluation and Automatic Program Generation* (Prentice Hall International, 1993; ISBN 0-13-020249-5; electronic edition © 1999). Chapters 16–17 authored by Jones, Gomard & Sestoft.  
> **Skill Rank Score:** `82.2` | **Tier:** `A-Tier` | **Chapters:** `Ch 16, Ch 17` | **Items:** `5` (2 S, 2 A, 1 B)

## When to Use (and When Not to Use)

**Use this skill when:**
- Standard partial evaluation plateaus at linear constant-factor speedups and you need **asymptotic superlinear drops** (e.g., `O(2^n) -> O(n)` via tupling or accumulator introduction).
- Multi-pass producer-consumer pipelines allocate intermediate lists, trees, streams, or tensors (`append (append xs ys) zs`, `map f . filter p`, `matmul -> bias -> relu`) and require **deforestation / symbolic composition**.
- You are designing a **rewrite-based optimizer or compact online specializer** over a constructor term-rewriting IR and must enforce confluence, strict/lazy evaluation-order soundness, and termination.
- You need to calculate **amortization break-even thresholds** for fusing or compiling a pipeline, or define **observational equivalence** criteria for differential compiler testing.

**Do NOT use this skill — hand off to sibling skills instead:**
- Deciding whether standard PE/JIT is worth building or auditing Jones Optimality → [`partial-eval-triage`](../partial-eval-triage/SKILL.md)
- Fixing infinite unfolding, let-insertion, or call-history/size-change termination in a standard specializer → [`unfolding-and-termination-safety`](../unfolding-and-termination-safety/SKILL.md)
- Refactoring a program so static inputs fold cleanly ("The Trick", split environments, CPS, arity raising) → [`binding-time-engineering`](../binding-time-engineering/SKILL.md)
- Compiling DSLs via Futamura projections, `cogen`, or binding-time-clean interpreters → [`futamura-staged-compilation`](../futamura-staged-compilation/SKILL.md)
- Building an offline two-level specializer, worklist architecture, or hygienic codegen → [`specializer-architecture`](../specializer-architecture/SKILL.md)
- Designing static analyses (BTA, Henglein constraints, 0-CFA, Andersen points-to, Launchbury projections) → [`program-analysis-for-staging`](../program-analysis-for-staging/SKILL.md)
- Specializing higher-order closures (Similix), imperative C pointers/heaps (C-mix), or Prolog (Logimix) → [`higher-order-and-imperative-pe`](../higher-order-and-imperative-pe/SKILL.md)

## Decision & Execution Workflow

### Step 1 — Gate on Amortization & Pin Observational Equivalence `[pe-024, Ch 16 §16.2, pp. 337–342]`
1. **Check the break-even threshold before transforming:** Both specialization (`peval`) and pipeline fusion (symbolic composition `;`) convert mathematical function operations into program-text transformations. Pay `T_transform` only when expected reuse `k` satisfies:
   ```text
   T_transform + k * T_fast < k * T_orig   <==>   k > T_transform / (T_orig - T_fast)
   ```
   - *Sanity benchmark:* Pre-multiplying two `n × n` matrices (`O(n^3)` + `k * O(n^2)`) beats sequential vector application (`k * 2n^2`) only when `k > n`. Never fuse or JIT-compile single-shot workloads.
2. **Use first-order observational equivalence (`[[p]] ~ [[q]]`):** Verify transformed programs on observable ground inputs, outputs, and termination—not strict denotational equality (`[[p]] = [[q]]`), which falsely rejects sound optimizations whenever the semantics is not fully abstract.
3. **Avoid typed multi-level AST towers:** In strongly typed hosts, curried `peval : (sigma -> tau)_L -> sigma -> tau_L` creates `(...((tau_L)_L)...)_L` under repeated self-application, triggering exponential representation-of-representation blowup. Use a uniform untyped/tagged IR or direct `cogen` instead.

### Step 2 — Normalize the Rewrite IR & Pin Evaluation Semantics `[pe-067, Ch 17 §17.1, pp. 347–350]`
Before running any symbolic rewrite, enforce an **orthogonal constructor term-rewriting system (TRS)**:
1. **Disjoint namespaces:** Separate defined functions `F`, constructors `C`, and variables `V` (`F ∩ C = F ∩ V = C ∩ V = ∅`), with `Vars(R) ⊆ Vars(L)` for every rule `L -> R`.
2. **Left-linear, non-overlapping patterns:** Reject repeated LHS variables (desugar `eq(x, x)` into explicit RHS tests) and compile overlapping top-to-bottom matches/wildcards into disjoint constructor rules first. Rewriting overlapping rules under partial data silently fires fallback clauses prematurely:
   ```text
   -- UNSAFE (overlapping):         -- SAFE (orthogonal):
   isZero(0) -> True                isZero(Zero)    -> True
   isZero(x) -> False               isZero(Succ(n)) -> False
   ```
3. **Explicit single-hole evaluation context `E[·]`:**
   - **Call-by-Value (`E_cbv`):** Leftmost-innermost; every argument must reach a constructor value before firing a rule.
   - **Lazy / Call-by-Need (`E_lazy`):** Leftmost-outermost non-constructor; stops at WHNF constructors `c(...)`, enabling finite results over infinite pipelines (`take n ones`) that diverge under `E_cbv`.
   - Never apply lazy-only rewrites to a strict `CBV` language (or vice versa) without auditing termination and side-effect order.

### Step 3 — Choose the Transformation Strategy

| Goal | Strategy | Speedup Ceiling | Primary Control Mechanism | Primary Citation |
|---|---|---|---|---|
| Fuse producer-consumer pipelines (eliminate intermediate allocations) | **Path A:** Lazy Deforestation / Supercompilation | Eliminates intermediate passes & heap buffers | `h`/`g` normal form + treeless/blazing OR `gen(t)` whistle | `[pe-023, Ch 17 §17.4]` |
| Drop asymptotic complexity class (e.g., `O(2^n) -> O(n)`) | **Path B:** Burstall-Darlington Fold/Unfold | **Superlinear** (tupling, accumulation) | `Pending`/`Out` worklist + productive-progress fold safety | `[pe-037, Ch 17 §17.2]` |
| Specialize a rewrite-based DSL/rule engine online (~30 lines) | **Path C:** Automated Fold/Unfold Online PE | Linear (static dispatch & constant folding) | Ground-arg projection in `Make_new` + whistle + `let`-sharing | `[pe-093, Ch 17 §17.3]` |

#### Path A — Lazy Deforestation & Supercompilation `[pe-023, Ch 17 §17.4, pp. 358–364]`
1. **Compile patterns to `h`/`g` normal form** (Augustsson pattern compilation):
   - `h(v_1, ..., v_n) -> t` (no pattern matching)
   - `g(c_i(w_1, ..., w_k), v_2, ..., v_n) -> t_i` (single shallow constructor match on argument 1)
2. **Drive via unique lazy attention contexts** in a `Pending`/`Out`/`T[[ ]]`/`Make_new` worklist:
   - `c(t_1, ..., t_n)` → WHNF reached; transform each `t_i` independently (preserves laziness on infinite streams).
   - `e[h(args)]` → memoize/unfold `h`.
   - `e[g(c(u...), rest)]` → producer meets consumer; reduce `g`'s `c`-clause directly (fusion step).
   - `e[g(v, rest)]` → blocked on unknown `v`; create/reuse a residual `g`-function via `Make_new` and case-split `v` over all constructors.
3. **Guarantee finiteness and non-slowdown** using one of two regimes:
   - *Syntactic safety:* Restrict to Wadler's **treeless + right-linear** rules (function arguments are variables; each variable used at most once on RHS), relaxing base types via **blazing** or **Chin's treeless-annotation type system**.
   - *Generalization:* Insert explicit **`gen(t)`** barriers to extract accumulating nested contexts—preventing tree `flatten` (`append(flatten(l), flatten(r))`) from spawning infinite functions `g0, g1, g2, ...` of growing arity—guided online by **Turchin's whistle** or offline by **configuration-grammar analysis**.
   - *Self-application note:* Full online supercompilers resist automatic Futamura self-application without manual annotations; use offline two-level specializers for `cogen` (see [`futamura-staged-compilation`](../futamura-staged-compilation/SKILL.md)).

#### Path B — Burstall-Darlington Fold/Unfold `[pe-037, Ch 17 §17.2, pp. 350–355]`
1. **Introduce a "eureka" `Define`:** Name a compound target expression (e.g., tupling `g(n) -> (fib(n+1), fib(n))` or fused `da(xs, ys, zs) -> append(append(xs, ys), zs)`).
2. **Drive `Instantiate`, `Unfold`, and "deja vu" `Fold` through `Pending`/`Out`:** Case-split input variables exhaustively (`Instantiate`), expand definitions (`Unfold`), and fold matching subexpressions back to previously defined heads (`Fold`).
3. **Enforce productive-progress fold safety:** Because `Fold` runs equations backwards, it can destroy termination (`f(x) -> x + 1` folds into `f(x) -> f(x)`). Permit `Fold` **only** after at least one productive unfold or constructor-consuming instantiation step along the derivation path:
   ```text
   -- Tupling eureka: g(n) -> (fib(n+1), fib(n))
   g(0)     -> (1, 1)
   g(k + 1) -> let (u, v) = g(k) in (u + v, u)   -- safe fold after unfolding fib(k+2)
   ```

#### Path C — Compact Online PE as Automated Fold/Unfold `[pe-093, Ch 17 §17.3, pp. 355–358]`
1. Under CBV leftmost-innermost reduction, run `T[[ ]]` over `Pending`/`Out`: reduce arguments first, unfold directly when static arguments match a rule `L -> R`, and otherwise call `Make_new`.
2. In `Make_new`, **project ground arguments** into the specialized function key and replace every non-ground argument with a fresh residual variable `w_i`; expand `Pending` via instantiation completeness (`forall L -> R in Pgm` with unifier `theta(L) = theta'(R')`), automatically pruning conflicting branches.
3. Harden with explicit termination guards on `Make_new` keys (preventing unbounded ground-term accumulation) and `let`-binding/sharing whenever a non-ground argument substitutes into multiple RHS occurrences.

### Step 4 — Audit Soundness, Work Preservation & Clean Up `[pe-023, Ch 17 §17.4, pp. 358–364]`, `[pe-024, Ch 16 §16.2, pp. 337–342]`, `[pe-037, Ch 17 §17.2, pp. 350–355]`, `[pe-093, Ch 17 §17.3, pp. 355–358]`
1. **Guard non-right-linear rules:** Never substitute a non-atomic dynamic producer into multiple RHS uses (e.g., `dup(x) -> pair(x, x)`); insert explicit `let`-sharing (`gen(t)`) to prevent exponential recomputation.
2. **Audit CBV strictness changes:** Under CBV, unfolding `g(x, h(x)) -> x` can turn a diverging program into a terminating one if `h(x)` diverges; preserve strict evaluation (`let _ = h(x) in x`) or document strictness relaxation explicitly.
3. **Avoid ugly un-pruned residuals:** Never leave dead original definitions or overlapping helper rules in `Out`; run reachability pruning and rule minimization from the entry point.
4. **Verify observational equivalence:** Run property-based differential tests verifying identical first-order outputs and termination (`[[p]] ~ [[q]]`) across edge cases, empty/large inputs, and boundary shapes.

## Ranked Rules & Guardrails

| Rank | ID | Tier | Actionable Rule | Primary Failure Trap | Citation |
|---:|---|:---:|---|---|---|
| #23 | `pe-023` | **S** | Normalize to `h`/`g` rules and run lazy deforestation guarded by treeless+right-linear/blazing checks or explicit `gen(t)` generalization. | Unbounded nested calls (`flatten` → `g0, g1, g2...`) or work duplication on non-right-linear rules. | Ch 17 §17.4, pp. 358–364 |
| #24 | `pe-024` | **S** | Gate fusion/specialization on `T_transform + k*T_fast < k*T_orig` and verify via first-order observational equivalence `[[p]] ~ [[q]]`. | Paying upfront compile/fusion cost on single-shot runs, or typed meta-level AST blowup. | Ch 16 §16.2, pp. 337–342 |
| #37 | `pe-037` | **A** | Drive Burstall-Darlington `Define`/`Instantiate`/`Unfold`/`Fold` via `Pending`/`Out` and restrict `Fold` to productive-progress steps. | Unrestricted backward `Fold` turns terminating code (`f x -> x+1`) into loops (`f x -> f x`). | Ch 17 §17.2, pp. 350–355 |
| #67 | `pe-067` | **A** | Enforce left-linear, non-overlapping TRS rules (compile overlaps first) and explicitly pin `CBV` vs. `lazy` single-hole contexts. | Rewriting overlapping sequential patterns under partial data fires fallback rules prematurely. | Ch 17 §17.1, pp. 347–350 |
| #93 | `pe-093` | **B** | Realize compact online PE as `Pending`/`Out`/`Make_new` projecting ground args, guarded by termination checks and `let`-sharing. | Infinite distinct ground keys in `Pending`, CBV termination increase, or duplicated dynamic args. | Ch 17 §17.3, pp. 355–358 |

## Modern Engineering Equivalents

- **Compilers & Tiered JITs (GHC, LLVM, V8, HotSpot):** GHC `build`/`foldr` shortcut fusion and worker-wrapper (`pe-023`, `pe-037`); tiered JIT hotness thresholds operationalizing `k > T_transform / (T_orig - T_fast)` (`pe-024`).
- **ML / Tensor & GPU Compilers (XLA, TVM, TorchInductor, MLIR Linalg):** Fusing producer-consumer tensor operators into single GPU kernels to eliminate intermediate HBM buffers, using materialization barriers as `gen(t)` on broadcast fan-out (`pe-023`) and shape-keyed kernel caches (`pe-024`).
- **E-Graphs & Rewrite Engines (`egg`, `egglog`, Cranelift ISLE, MLIR PDL/DRR):** Left-linear non-overlapping constructor rewrites and decision-tree match compilation (`pe-067`) plus worklist-driven symbolic rewriting (`pe-037`).
- **Stream / Iterator DSLs & Query Compilers (Rust `Iterator`, Java `Stream`, DuckDB, Velox, Polars):** Lazy pull-based `h`/`g` state-machine fusion over infinite or streaming inputs (`pe-023`, `pe-067`) and amortized prepared-plan caching (`pe-024`).
- **Config, Policy & Schema Compilers (OPA/Rego partial eval, JSON/YAML rule compilers):** Compact `Pending`/`Out`/`Make_new` online specializers instantiating rule clauses against static environment facts (`pe-093`).
- **Static Analyzers & Differential Verification (Alive2, Csmith):** Checking optimizer soundness via first-order observational equivalence rather than internal IR identity (`pe-024`).
- **Build/Codegen & Staged AI/Agent Pipelines:** Fusing multi-step deterministic retrieval/ETL transforms into single-pass pipelines when amortized across batch queries (`pe-024`), and guarding LLM-driven code-optimization agents with productive-progress fold checks and differential equivalence harnesses (`pe-037`, `pe-024`).

## Verification Checklist

- [ ] **Amortization proven:** Expected reuse `k` exceeds `T_transform / (T_orig - T_fast)` (never paying compile/fusion overhead for single-shot workloads) `[pe-024]`.
- [ ] **IR orthogonality verified:** All rewrite rules have disjoint `F`/`C`/`V` namespaces, `Vars(R) ⊆ Vars(L)`, left-linear LHS patterns, and zero rule overlaps (sequential patterns compiled to disjoint rules first) `[pe-067]`.
- [ ] **Evaluation order matched:** Rewrite rules and attention contexts strictly match target `CBV` vs. `lazy` semantics, with no unapproved changes to termination on infinite streams or unused diverging arguments `[pe-067, pe-037, pe-093]`.
- [ ] **Termination guaranteed:** Deforestation enforces treeless+blazing or `gen(t)` generalization (no `flatten`-style unbounded arity growth), online `Make_new` bounds static ground-term growth, and every `Fold` follows productive progress `[pe-023, pe-037, pe-093]`.
- [ ] **No work duplication:** Non-right-linear RHS variables either receive atomic arguments or are wrapped in explicit `let`-bindings/sharing before unfolding `[pe-023, pe-093]`.
- [ ] **Residual program minimized:** Reachability and dead-rule pruning removed unreachable source definitions, unused helpers, and duplicate rules `[pe-037]`.
- [ ] **Observational equivalence tested:** Differential tests confirm identical first-order outputs and termination behavior (`[[p]] ~ [[q]]`) across edge cases, empty/large inputs, and boundary shapes `[pe-024]`.

## Deep References

- [Deforestation, Supercompilation & Symbolic Composition](./references/deforestation-and-supercompilation.md) — Covers **`pe-023`** (Wadler's lazy deforestation over `h`/`g` normal forms, Augustsson pattern compilation, lazy attention contexts `e[...]`, `Pending`/`Out`/`T[[ ]]`/`Make_new`, treeless + right-linear + blazing + Chin's treeless-annotation type system, `gen(t)` generalization, Turchin's driving/whistle and offline configuration grammars) and **`pe-024`** (commutative diagrams for symbolic composition & specialization, matrix-multiplication amortization threshold, first-order observational equivalence vs. denotational full abstraction, and typed meta-level representation blowup).
- [Term Rewriting IR, Burstall-Darlington Fold/Unfold & Online PE](./references/fold-unfold-and-term-rewriting.md) — Covers **`pe-037`** (Burstall-Darlington `Define`/`Instantiate`/`Unfold`/`Fold`, exponential-to-linear Fibonacci tupling & double-append fusion derivations, `Pending`/`Out` worklist steering, "deja vu" folding, and productive-progress fold safety), **`pe-067`** (left-linear non-overlapping constructor TRS IR, compiling overlapping sequential matches, single-hole `E_cbv` vs. `E_lazy` contexts, and confluence), and **`pe-093`** (complete ~30-line `Pending`/`Out`/`T[[ ]]`/`Make_new` online PE algorithm as automated fold/unfold, ground-argument projection, instantiation completeness, and production hardening guards).
