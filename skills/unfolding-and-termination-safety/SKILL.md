---
name: unfolding-and-termination-safety
description: >-
  Enforce call-unfolding safety, work preservation, strictness/purity invariants, and provable
  termination when building or debugging partial evaluators, compiler inliners, macro expanders,
  or JIT unrollers. Use when specialization hangs in infinite loops, explodes runtime complexity
  via expression duplication, alters side effects or call-by-value divergence, or needs
  generalization, let-insertion, sp-functions, call-history guards, or size-change BTA. Do not
  use for binding-time improvements (use binding-time-engineering), specializer IR/worklist
  design from scratch (use specializer-architecture), general BTA/0-CFA/points-to analysis (use
  program-analysis-for-staging), or superlinear pipeline fusion (use
  program-transformation-and-fusion).
---

# Unfolding Control, Work Preservation & Termination Guarantees

> **Attribution & Rank:** Distilled from Jones, Neil D., Carsten K. Gomard, and Peter Sestoft, *Partial Evaluation and Automatic Program Generation* (Prentice Hall International, 1993; ISBN 0-13-020249-5), with Chapter 10 Similix techniques crediting **Anders Bondorf** (and Olivier Danvy).
> **Skill Rank:** `83.8` (`A-Tier` · Top-5 avg `93.6` · All-12 avg `81.2`) · **Covered Chapters:** `Ch 2, Ch 3, Ch 4, Ch 5, Ch 10, Ch 14, Appendix A`

## When to Use (and When Not to Use)

**Use this skill when:**
- A partial evaluator, macro expander, template instantiator, or JIT hangs in infinite unfolding or infinite polyvariant specialization (`poly` grows without bound).
- Inlining or unfolding turns linear code into exponential `O(2^n)` work, or duplicates, reorders, or drops side effects and diverging call-by-value arguments.
- You need provable offline termination (generalization, finite downwards closure, 3-state pairwise size-change BTA) or bounded online call-history guards.
- You are designing annotation cutoffs (`unf`, `maxoccs`, `getleast`), Similix `let`-insertion + `sp-functions`, or single-caller post-unfolding cleanup.

**Do NOT use this skill for (hand off instead):**
- Deciding whether partial evaluation is economically worthwhile or auditing Jones Optimality → [`partial-eval-triage`](../partial-eval-triage/SKILL.md)
- Rewriting programs to eliminate dynamic taint ("The Trick", CPS, split environments, arity raising) → [`binding-time-engineering`](../binding-time-engineering/SKILL.md)
- Eliminating intermediate data structures or superlinear fold/unfold fusion → [`program-transformation-and-fusion`](../program-transformation-and-fusion/SKILL.md)
- Specializing interpreters, Futamura projections, or building `cogen` / `gex` → [`futamura-staged-compilation`](../futamura-staged-compilation/SKILL.md)
- Designing two-level IRs, `lift`, worklists, or fresh-name hygiene from scratch → [`specializer-architecture`](../specializer-architecture/SKILL.md)
- Building abstract interpretation, Henglein BTA, 0-CFA, points-to, or domain projections → [`program-analysis-for-staging`](../program-analysis-for-staging/SKILL.md)
- Handling escaping closures, C pointers/aliasing, or Prolog unification/backtracking → [`higher-order-and-imperative-pe`](../higher-order-and-imperative-pe/SKILL.md)

## Decision & Execution Workflow

### Fast Failure-Symptom Triage
| Observed Failure | Primary Root Cause | Jump To |
|---|---|---|
| Specializer hangs emitting **zero** residual code | Infinite unfolding under `if_d` / `lambda_d` or unbounded online speculation | Steps 2, 4, 6 (`pe-003`, `pe-054`, `pe-057`, `pe-022`) |
| Residual program grows forever (`(pp, 0), (pp, 1), ...`) | Unbounded static accumulator/counter under dynamic control (infinite `poly`) | Step 5 (`pe-005`, `pe-053`, `pe-082`) |
| Residual code runs in `O(2^n)` instead of `O(n)` | Non-atomic dynamic call substituted into multi-use parameter (`occ >= 2`) | Steps 2–3 (`pe-003`, `pe-015`, `pe-059`) |
| Side effects fire twice, reorder, or vanish; CBV `⊥` becomes a value | Stateful procedure treated as pure, or unused dynamic arg discarded | Steps 1, 3 (`pe-062`, `pe-083`, `pe-015`) |
| Strict interpreter/specializer loops before base case | Using CBN fixed-point combinator `Y_n` in a CBV language | Step 1 (`pe-083`) |
| Self-application (`cogen`) explodes in size | Host utilities (`diff`/`successors`/`nodup`) unfolded instead of opaque | Step 7 (`pe-059`) |

### Step-by-Step Safety Procedure

1. **Lock down purity, partiality (`⊥`), and evaluation-order invariants first.**
   - Verify single-valuedness (purity) before folding, memoizing, or applying CSE to any call; if a procedure reads or mutates state, model the heap explicitly via finite store updates `σ[x ↦ v]` and thread `Store` through cache keys and execution order `[pe-062, Ch 2 §§2.1 & 2.4, pp. 23–26, 36–37]`.
   - Enforce strong partial-function equality `[[p]](s, d) = [[p_s]](d)` on `B ∪ {⊥}`: verify transformations preserve divergence as well as terminating outputs `[pe-062, Ch 2 §2.1, pp. 23–26]`.
   - Match recursion and argument strategy to target evaluation order: under **CBV**, use eta-protected `Y_v = λh.(λx.h(λa.(x x)a))(λx.h(λa.(x x)a))` (never `Y_n`) and never discard unused dynamic arguments without proving totality/purity; under **CBN**, bind arguments to closure thunks (memoized for call-by-need) and never pre-evaluate arguments eagerly `[pe-083, Ch 3 §§3.2.5–3.2.6, 3.3.2 & 3.6, pp. 48–50, 53–54, 61]`.

2. **Audit every dynamic-argument call site against the four unfolding hazards.**
   - Before unfolding `f(e_1, ..., e_n)` with any dynamic argument, verify all four gates `[pe-003, Ch 5 §§5.5.1–5.5.3, pp. 118–120]`:
     1. *Termination:* call is outside dynamic control OR strictly decreases a well-founded static parameter (Sestoft's criterion).
     2. *Linearity:* no non-trivial dynamic expression is substituted into a parameter with `occ(x, body) >= 2`.
     3. *Purity:* side-effecting arguments are never duplicated, reordered, or erased.
     4. *Strictness:* in CBV, an unused dynamic argument (`occ == 0`) is never dropped unless proved terminating and pure.
   - Count dynamic-parameter occurrences using `max` across static conditionals (`if_s`, only one arm survives) and `sum` across dynamic conditionals (`if_d`, both arms survive) `[pe-003, Ch 5 §5.5.2, p. 119; pe-054, Appendix A §A.3, p. 385]`.

3. **Decouple duplication safety from call-unfolding control.**
   - **Preferred (Similix / ANF architecture):** Pre-process every function and lambda body with strict identity `let`-bindings `(let ((x x)) body)` so every formal parameter is single-use at call interfaces. Assign direct-style `let` binding time via `B_e[[(let (x e1) e2)]] = B_e[[e1]] ⊔ B_e[[e2]]` (preserving CBV divergence/effects in `e1`). Then run **post-BTA** occurrence counting: mark static or safe single-use bindings unfoldable (`let_s`) and keep multi-use, effectful, or unproved-unused dynamic bindings residual (`let_d`) `[pe-015, Ch 5 §5.5.4, pp. 120–121; Ch 10 §§10.1.4 & 10.3, pp. 208, 215–216]`.
   - **Fallback without `let`-insertion (two-stage hybrid):** Offline syntactic `nodup` checks are **unsound** under chained unfolding (where variable `w` binds to `(cons v v)`). Always re-verify `nodup` **online** inside `docalls` *after* reducing dynamic arguments: unfold only when every duplicable parameter received an atomic variable/constant; otherwise emit residual `calld` `[pe-059, Ch 5 §§5.5.5–5.5.6, pp. 121–123; Appendix A §A.3, pp. 386–388]`.

4. **Enforce unfolding termination in offline & higher-order annotators.**
   - **First-order annotation (`annotate.ss`):** Validate every call against the sorted polyvariant division via `getleast` (aborting on incongruence), insert explicit `lift` at every `S -> D` boundary (including asymmetric `if_s` arms), and thread `unf := unf && static(cond)` into branches so dynamic-argument `calls` are automatically forced to `calld` inside any `if_d` `[pe-054, Appendix A §A.3, pp. 384–386]`.
   - **Higher-order specialization (Similix):** Lift **both** every dynamic conditional (`if_d`) **and** every dynamic lambda (`lambda_d`) into fresh top-level `sp-functions` parameterized by their free variables—cutting at `if_d` alone diverges on Church-encoded conditionals and `Y`-combinator recursion. Residualize (`call_d`) calls to `goal` and `sp-functions`; unfold all other user calls unconditionally on the fly `[pe-057, Ch 10 §10.4, p. 217; Ch 5 §5.5.4, pp. 120–121]`.

5. **Prevent infinite polyvariant specialization (`|poly| = ∞`) via generalization & size-change BTA.**
   - Never assume a congruent division terminates: whenever a static variable is modified across a cycle governed by a dynamic branch (e.g., `X := X + 1` inside `while Y != 0`), **generalize** it (`S -> D`) `[pe-005, Ch 4 §4.4.5, pp. 82–83]`.
   - Confirm bounding static variables satisfy **bounded static variation (BSV)** over a **finitely downwards closed** domain (`∀x: {y | y < x}` is finite—true for `ℕ` and finite AST/list subterms, **false** for unbounded signed integers `ℤ`), and classify dead variables as `D` so they never clone identical residual blocks `[pe-082, Ch 14 §14.2, pp. 298–301]`.
   - Beware non-monotonicity: generalizing a bounding static counter `x` while leaving an accumulator `y` static can turn a *finite* division into an *infinite* one `[pe-082, Ch 14 §14.2, pp. 298–301]`.
   - For provably terminating offline BTA on CFG/flowchart IRs, compute the finite transitive closure `FD` of pairwise program-point size-change tuples over `{D, E, I}` (collapsing any mixed increase/decrease to `I`, following both arms of conditionals). Partition variables into `dynamic` (depends on dynamic input) and `dubious` (rest), and promote mutually dependent `dubious` clusters `W` simultaneously to `static` iff every increasing self-loop `(pp_q, pp_q)` for any `x_j ∈ W` simultaneously strictly decreases an already-`static` witness `x_g`; leftover `dubious` variables become `dynamic` `[pe-053, Ch 14 §14.3, pp. 301–305]`.
   - Accept conservative over-generalization as mathematically unavoidable (Halting Problem bound), and recover precision safely by allowing per-cycle witnesses `x_g` rather than one global witness `[pe-108, Ch 14 §14.4, pp. 305–308]`.

6. **Bound speculative eagerness in online specializers and JITs.**
   - Because partial evaluators speculatively reduce both branches of unresolved dynamic guards, they diverge on programs that terminate at runtime—turning specializer hangs into opaque compile-time hangs when generating compilers `[pe-022, Ch 14 §14.1, pp. 297–298]`.
   - Maintain a **call-ancestor history** comparing current arguments against active ancestor calls for the same function: **fold** on memo hit, **generalize + memoize** when arguments fail to strictly decrease (blocking both silent infinite unfolding and infinite residual memo caches), and **unfold** only when safely descending `[pe-022, Ch 14 §14.1, pp. 297–298]`.

7. **Close the worklist safely and run guaranteed-terminating post-unfolding.**
   - In functional worklist specializers (`spec.ss`), insert the currently generating key `fvs` into `newmarked` *before* filtering `diff(successors(evs), newmarked)` so self-recursive residual functions cannot re-enqueue infinitely, and keep host set/AST utilities (`diff`, `successors`, `nodup`, `evalbase`) as opaque base primitives for compact self-application `[pe-059, Appendix A §A.3, pp. 386–388]`.
   - Eliminate `sp-function` wrapper bloat with a post-pass that inlines **only** non-`goal` residual functions called at exactly one site (`total_call_sites == 1`). Termination is guaranteed because every residual call-graph cycle either includes `goal` or has an entry node with `>= 2` callers `[pe-057, Ch 10 §10.4, p. 217]`.

### Core Safety Predicates (Quick Reference)

```text
1. Occurrence counting (pe-003, pe-054):
     occ(x, if_s e1 e2 e3) = occ(x, e1) + max(occ(x, e2), occ(x, e3))
     occ(x, if_d e1 e2 e3) = occ(x, e1) + occ(x, e2) + occ(x, e3)

2. Direct-style CBV let BTA + Similix split (pe-015):
     B_e[(let (x e1) e2)]  = B_e[e1] ⊔ B_e[e2]
     let_s iff static(e1) OR (occ(x, e2) == 1 && effect_safe) OR (occ == 0 && pure_total(e1))
     let_d otherwise

3. Annotation cutoff + online hybrid nodup guard (pe-054, pe-059):
     unf'                  = unf && static(cond)
     unfold_calls_online?  = forall (arg, dup): dup => (is_var(arg) || is_const(arg))

4. Higher-order sp-functions + post-unfolding (pe-057):
     wrap EVERY if_d AND EVERY lambda_d in fresh (call_d sp_k free_vars...)
     post_unfold(f) iff f != goal && total_call_sites(f) == 1

5. 3-state pairwise size-change promotion (pe-053, pe-082):
     D ∘ D = D | D ∘ E = E ∘ D = D | E ∘ E = E | anything ∘ I = I ∘ anything = I
     promote cluster W ⊆ dubious -> static iff W depends only on (static ∪ W) AND
       ∀ increasing (pp_q, pp_q) ∈ FD for x_j ∈ W: ∃ x_g ∈ static with d_g = D({x_g})
       over a finitely downwards closed domain (ℕ / AST subterms, never unbounded ℤ)
```

## Ranked Rules & Guardrails

| Rank | ID | Tier | Rule | Primary Failure Trap | Citation |
|---:|---|:---:|---|---|---|
| #3 | `pe-003` | S | Verify termination, linearity (`max` on `if_s`, `sum` on `if_d`), purity, and CBV strictness before unfolding any dynamic-argument call. | Tiny `g(m)=m+m` turns `O(n)` into `O(2^n)`; dropping unused dynamic args changes CBV `⊥`. | Ch 5 §§5.5.1–5.5.3, pp. 118–120 |
| #5 | `pe-005` | S | Generalize (`S -> D`) any static variable updated across a loop controlled by a dynamic branch. | Assuming congruent BTA implies finite `poly` hangs on static counters under dynamic guards. | Ch 4 §4.4.5, pp. 82–83 |
| #15 | `pe-015` | S | Decouple duplication from unfolding via pre-spec identity `let`-insertion + post-BTA occurrence counting (`let_s` vs. `let_d`) with `B_e[let] = B_e[e1] ⊔ B_e[e2]`. | Pre-BTA counting over-estimates dead branches; omitting `B_e[e1]` drops diverging dynamic `e1`. | Ch 5 §5.5.4; Ch 10 §§10.1.4, 10.3 |
| #22 | `pe-022` | S | Track call-ancestor history in online specializers to balance fold, unfold, and generalize under speculative two-branch reduction. | Unbounded unfolding hangs compilers; unchecked memo keys emit infinite code; panic generalization kills speedup. | Ch 14 §14.1, pp. 297–298 |
| #53 | `pe-053` | A | Compute transitive pairwise `{D, E, I}` size-change closure `FD` and promote `dubious` clusters `W` jointly only when every increasing `(pp_q, pp_q)` cycle decreases an already-`static` witness `x_g`. | Single-block checks miss compound `a->b->a` cycles; mixing `I` and `D` into `E` breaks soundness. | Ch 14 §14.3, pp. 301–305 |
| #54 | `pe-054` | A | Enforce `getleast` congruence + `lift` insertion, propagate `unf := unf && static(cond)`, and use `maxoccs` on `if_s` vs. sum on `if_d`. | Summing across `if_s` falsely blocks unfolding; leaving `unf=#t` inside `if_d` loops forever. | Appendix A §A.3 (`annotate.ss`), pp. 384–386 |
| #57 | `pe-057` | A | Insert `sp-functions` around **both** `if_d` and `lambda_d`; unfold other user calls; post-unfold only non-`goal` single-caller residual functions. | Cutting only at `if_d` diverges on Church/Y-combinator loops; post-unfolding `goal` or `>=2` callers loops/bloats. | Ch 10 §10.4, p. 217; Ch 5 §5.5.4 |
| #59 | `pe-059` | A | Drive worklist closure filtering `successors` against `newmarked`, keep host utilities opaque, and re-check `nodup` online after reducing dynamic args. | Offline syntax `nodup` misses chained unfolding (`w -> (cons v v)`); self-specializing `diff`/`successors` bloats `cogen`. | Ch 5 §§5.5.5–5.5.6; App. A §A.3 (`spec.ss`) |
| #62 | `pe-062` | A | Verify purity (single-valuedness) and `⊥` equivalence before transforming; model mutable state explicitly via store updates `σ[x ↦ v]`. | Memoizing/folding stateful calls corrupts results; testing only terminating inputs misses `⊥` flips. | Ch 2 §§2.1 & 2.4, pp. 23–26, 36–37 |
| #82 | `pe-082` | B | Require bounding static variables to inhabit finitely downwards closed domains (`ℕ`/AST subterms, never unbounded `ℤ`) and mark dead vars `D`. | Treating signed `int` decrement as well-founded permits infinite descent; generalizing a bounding counter can make `poly` infinite. | Ch 14 §14.2, pp. 298–301 |
| #83 | `pe-083` | B | Match fixed-point encodings and unfolding to target evaluation order: `Y_v` + strict argument preservation for CBV; memoized thunks for CBN. | Using `Y_n` under CBV loops immediately; CBN-style unfolding on CBV code silently alters `⊥`. | Ch 3 §§3.2.5–3.2.6, 3.3.2, 3.6 |

*Theoretical soundness proof & undecidability limit (`pe-108`: König's Lemma termination proof, Halting-Problem reduction, per-cycle witness relaxation) are covered in [Termination & Size-Change BTA](./references/termination-and-size-change-bta.md).*

## Modern Engineering Equivalents

- **Compilers & JITs (LLVM, GHC Core, HotSpot, V8 TurboFan, Graal/Truffle):** GHC's `Dead/Once/Many` occurrence analyzer + ANF `let`-insertion (`pe-015`), LLVM/Rust SSA temporary binding before inlining (`pe-003`, `pe-059`), Graal/Truffle PE explosion guards and `@TruffleBoundary` cutoffs (`pe-005`, `pe-022`, `pe-057`), and single-call-site guaranteed-terminating inliners (`pe-057`).
- **Staged DSLs & Metaprogramming (MetaOCaml, LMS, Scala 3 Quotes, Rust `const eval`/`rustc`):** Explicit `lift` / cross-stage persistence checks (`pe-054`), `rustc` monomorphization worklists (`pe-059`), C++/Rust template and `const eval` recursion limits (`pe-022`), and macro single-evaluation `let` wrappers (`pe-003`).
- **SQL & Query Compilers:** CTE (`WITH`) inlining vs. materialization decisions preventing exponential subplan duplication or repeated volatile calls (`pe-003`, `pe-015`), and query-optimizer rewrite fuel (`pe-022`).
- **Config, Schema & Build/Codegen Compilers (Nix, Bazel, Protobuf/JSON-Schema):** Strict vs. lazy evaluation discipline with memoized thunks (`pe-083`), hermetic store-keyed caching (`pe-062`), and finite-state unrolling caps (`pe-005`, `pe-082`).
- **Static Analyzers & Verifiers (AProVE, T2, Lean/Coq/Agda, eBPF, WCET):** Size-Change Termination (`pe-053`), structural well-foundedness over `ℕ`/AST subterms instead of signed `ℤ` (`pe-082`), and per-loop ranking functions with manual annotations respecting Halting undecidability (`pe-108`).
- **Staged AI & Agent Pipelines:** Separating pure memoizable transforms from stateful side-effecting tool calls via explicit state tokens (`pe-062`), and bounding speculative branch/tool-loop unrolling via ancestor history guards (`pe-022`).

## Verification Checklist

- [ ] **No unbounded static state under dynamic control:** Every static variable modified inside a dynamically guarded cycle is generalized (`S -> D`) or backed by a strictly decreasing witness over a finitely downwards closed domain (`ℕ`/AST subterms, never unbounded signed `ℤ`) (`pe-005`, `pe-053`, `pe-082`).
- [ ] **Compound CFG cycles checked:** Termination analysis computes transitive pairwise paths `FD` (catching multi-block cycles `a -> b -> a`), collapses mixed increase/decrease to `I`, and promotes mutually dependent `dubious` clusters together (`pe-053`).
- [ ] **Work duplication eliminated:** Either pre-specialization identity `let`-insertion + post-BTA occurrence counting (`let_s`/`let_d`) is active, OR `docalls` re-checks `nodup` online after reducing dynamic arguments (`pe-003`, `pe-015`, `pe-059`).
- [ ] **Occurrence counting respects binding times:** Static conditionals combine branch counts with `max` (`maxoccs`); dynamic conditionals combine with `sum` (`pe-003`, `pe-054`).
- [ ] **Higher-order & dynamic-branch cutoffs intact:** First-order annotators propagate `unf := unf && static(cond)` with `getleast` + `lift`; higher-order specializers insert `sp-functions` around **both** `if_d` and `lambda_d` and post-unfold only non-`goal` single-caller functions (`pe-054`, `pe-057`).
- [ ] **Purity, `⊥`, and evaluation order preserved:** No stateful call is folded/memoized without threading store `σ[x ↦ v]`; no unused dynamic argument is dropped in CBV without proving totality and purity (`B_e[let] = B_e[e1] ⊔ B_e[e2]`); CBV recursion uses `Y_v`, not `Y_n` (`pe-015`, `pe-062`, `pe-083`).
- [ ] **Worklist & online history bounded:** Worklist filters `successors` against `newmarked` (including current `fvs`), keeps host utilities opaque, and online specializers compare call-ancestor history before unfolding (`pe-022`, `pe-059`).

## Deep References

- [Unfolding & Duplication Guards](./references/unfolding-and-duplication-guards.md) — Covers `pe-003`, `pe-015`, `pe-054`, `pe-057`, `pe-059`: the four call-unfolding hazards, Similix identity `let`-insertion + post-BTA occurrence counting, `annotate.ss` (`getleast`, `lift`, `unf`, `maxoccs`), `if_d`/`lambda_d` `sp-functions` + single-caller post-unfolding proof, and `spec.ss` worklist closure + online `nodup` test.
- [Termination & Size-Change BTA](./references/termination-and-size-change-bta.md) — Covers `pe-005`, `pe-022`, `pe-053`, `pe-082`, `pe-108`: generalization under dynamic control, speculative eagerness & online fold/unfold/generalize call-history loops, bounded static variation & finite downwards closure (`ℕ`/trees vs. `ℤ`), 3-state pairwise `{D, E, I}` size-change BTA, and König's Lemma soundness + Halting-Problem bounds.
- [Strictness, Evaluation Order & Purity Invariants](./references/strictness-and-purity-invariants.md) — Covers `pe-062`, `pe-083`: syntax vs. extensional partial functions (`⊥`), explicit store updates `σ[x ↦ v]`, Church–Rosser vs. CBN termination completeness, `Y_n` vs. eta-protected `Y_v`, and CBN closure thunks.
