---
name: higher-order-and-imperative-pe
description: >-
  Guides specialization, staged compilation, and symbolic execution of real-world language
  features beyond toy cores: higher-order closures and escaping lambdas (Similix/Lambdamix),
  imperative C pointers, mutable heaps, arrays, structs, and non-local side effects (C-mix),
  and logic unification/backtracking rules (Logimix/Prolog). Use when specializing or designing
  compilers for languages with first-class functions, mutable stores/pointers, or unification.
  Do not use for ROI/optimality triage (use partial-eval-triage), general termination or
  inlining loops (use unfolding-and-termination-safety), semantics-preserving BTI refactors
  (use binding-time-engineering), multi-pass fusion/supercompilation (use
  program-transformation-and-fusion), Futamura projections/cogen (use
  futamura-staged-compilation), generic worklist/two-level IR design (use
  specializer-architecture), or abstract-interpretation/0-CFA/points-to algorithm design
  (use program-analysis-for-staging).
---

# Specializing Real Languages: Higher-Order Closures, C Pointers & Prolog

> **Attribution & Rank**: Distilled from Neil D. Jones, Carsten K. Gomard & Peter Sestoft, *Partial Evaluation and Automatic Program Generation* (Prentice Hall International, 1993, ISBN 0-13-020249-5), explicitly crediting **Torben Mogensen** (Ch 9, Partial Evaluation for Prolog / Logimix), **Lars Ole Andersen** (Ch 11, Partial Evaluation for the C Language / C-mix), and **Anders Bondorf** & Olivier Danvy (Similix, Ch 10).
> **Skill Rank Score**: `77.7` (Top-5 Avg: `91.8`) | **Tier**: `A-Tier` | **Chapters**: `Ch 8, Ch 9, Ch 10, Ch 11` (17 items: 5 S, 5 A, 5 B, 2 C).

## When to Use (and When Not to Use)

**Use this skill when:**
- Specializing higher-order functions, partially static closures, or escaping lambdas in Scheme, ML, Rust/C++, or traced Python frameworks (JAX, PyTorch Dynamo).
- Building or debugging an imperative partial evaluator, JIT, or symbolic executor that handles C pointers, aliasing, mutable heaps, arrays, structs, or non-local side effects.
- Specializing unification, backtracking, or meta-logical rule engines (Prolog, Datalog, regex-to-DFA, constraint/policy compilers).
- Auditing call-by-value beta-reduction soundness or deciding between unfolding-only vs. polyvariant memoizing higher-order specialization.

**Do NOT use this skill — hand off instead to:**
- [partial-eval-triage](../partial-eval-triage/SKILL.md): deciding whether specialization is worth building, auditing hidden interpreters, or checking Jones Optimality.
- [unfolding-and-termination-safety](../unfolding-and-termination-safety/SKILL.md): fixing general infinite specialization loops, generalization, `sp`-function placement, or work duplication.
- [binding-time-engineering](../binding-time-engineering/SKILL.md): semantics-preserving BTIs ("The Trick", split environments, CPS/redcps, eta, arity raising) to eliminate dynamic taint.
- [program-transformation-and-fusion](../program-transformation-and-fusion/SKILL.md): breaking PE's linear-speedup barrier via deforestation, stream/tensor fusion, or superlinear fold/unfold.
- [futamura-staged-compilation](../futamura-staged-compilation/SKILL.md): Futamura projections, `cogen`/generating extensions, or collapsing stacked interpreter towers.
- [specializer-architecture](../specializer-architecture/SKILL.md): generic offline/online specializer design, `pending`/`marked` loops, transition compression, or fresh-name hygiene.
- [program-analysis-for-staging](../program-analysis-for-staging/SKILL.md): implementing finite-height abstract interpretation, Henglein BTA, 0-CFA, Andersen points-to analysis, or Launchbury projections.

## Decision & Execution Workflow

First select the paradigm branch matching your target language's semantic features:

| Target Language Feature | Paradigm Branch | Core Mechanism | Mandatory Soundness Gate |
| :--- | :--- | :--- | :--- |
| Closures, lambdas, HOFs | Branch A (Similix / Lambdamix) | Live-freevar closure keys + recursive skeleton splitting | Pre-PE `lambdad` escape rule + CBV `let`-preservation |
| Pointers, heaps, structs, arrays, globals | Branch B (C-mix) | Core C IR + symbolic addresses + depth-first store replay | 3-gate array SROA + stack-escape suspension + bounds-table equality |
| Unification, backtracking, `var/1` | Branch C (Logimix / Prolog) | Ground program + non-ground values + 4-part logic BTA | Forward-only unification + groundness gate + CPS continuations |

### Branch A — Higher-Order Languages (Closures & Escaping Lambdas)

1. **Choose unfolding-only vs. polyvariant memoizing specialization** `[pe-036, Ch 8 §8.5, pp. 173–175]`:
   - Use pure unfolding-based two-level specialization (Lambdamix style, with explicit `fix` instead of untyped Y-combinators `[pe-104, Ch 8 §8.1, pp. 163–166]`) **only** when recursion descends structurally on static inputs (e.g., compositional AST interpreters).
   - Whenever dynamic-controlled recursion carries static parameters (like `append(dyn_xs, static_ys)`), switch to polyvariant memoization (Similix) or hoist the static parameter outside the dynamic `fix`; never blindly underline `fix` and lose all static parameters.
2. **Run the 3-phase Similix pipeline and classify escaping lambdas dynamic in BTA** `[pe-069, Ch 10 §10.1 & §10.7, pp. 204–211, 225]`:
   - Pipeline: (1) 4-pass preprocessing (identity `let`-insertion, 0-CFA + BTA, `sp`-function insertion, occurrence counting) -> (2) polyvariant specialization -> (3) single-use post-unfolding.
   - **Never lift a static closure to residual code during specialization**: emitting `(lambda (x) e)` turns `x` dynamic, invalidating downstream static assumptions inside `e`. Use 0-CFA in BTA to mark any lambda flowing to a dynamic context `lambdad` (forcing parameter and body `D`), mark side-effecting primitives dynamic, and expose a binding-time taint debugger.
3. **Key memoization caches on live-freevar closure records** `[pe-014, Ch 10 §10.1.6, pp. 209–210]`:
   - Represent static functions as explicit tagged records `(closure label (v_1 ... v_j))` containing **strictly `FreeVars(label)`**—never opaque host function pointers (uncomparable in `pending`/`marked`) and never full ambient environments (dead bindings defeat reuse and cause divergence).
4. **Recursively split partially static closures at dynamic call sites** `[pe-028, Ch 10 §10.2, pp. 210–216]`:
   - Run three synchronized recursive traversals over nested closure trees:
     - `get-static`: replaces every dynamic slot with a deterministic path-encoded fresh name `(z_h . ... (z_1 . z_0))` to form the specialization key.
     - `get-dynamic`: collects the raw dynamic expressions in identical order as extra residual call arguments.
     - `new-names`: emits the matching fresh formal parameters on the specialized definition—preventing capture clashes when sibling or nested closures share the same lambda label.
5. **Guard call-by-value strictness and prove soundness with logical relations** `[pe-075, Ch 8 §8.8, pp. 183–190]`:
   - In strict (CBV) or effectful languages, never silently drop unused dynamic arguments during static beta-reduction: `((lambda (x) 2) bomb)` must residualize `(let ((x bomb)) 2)` unless `bomb` is provably pure and terminating. Prove higher-order staging soundness via type-indexed logical relations and fixpoint induction.

```scheme
;; Canonical Higher-Order Safety Pattern (pe-014, pe-028, pe-075):
;; Closure key uses ONLY live FreeVars; dynamic slots become path-encoded placeholders:
(closure L_add (z_0_1))          ; memo key (static skeleton via get-static)
;; Residual call extracts dynamic args in matching traversal order (get-dynamic):
(map_L_add (* x x) xs_dyn)       ; residual call; formals from new-names match z_0_1
;; Strict CBV dead-arg preservation: ((lambda_s (x) (lift 2)) bomb_dyn) -> (let ((x bomb_dyn)) 2)
```

### Branch B — Imperative Languages (C Pointers, Mutable Heaps & Side Effects)

6. **Desugar surface syntax into two-level Core C and type-check annotations** `[pe-050, Ch 11 §11.1 & §11.5, pp. 229–232, 245–248]` `[pe-095, Ch 11 §11.5.3, pp. 248–250]`:
   - Resolve `typedef`s, flatten nested block scopes, lower loops to labelled `if`/`goto`, hoist every user call to statement level (`call id = f(...)`), and reject or isolate `void*` type punning and live stream I/O.
   - Verify well-annotatedness over imperative binding-time types `T ::= S | D | T_1 x ... x T_n | T* | mu a. T`: allow `lift` **only** on ground `S` (never structs or pointers), type `&x` as `D*` (not `D`) for statically located dynamic `x`, and force all `return`s residual whenever a function contains any dynamic statement.
7. **Gate aggregate specialization on global alias and passing-semantics invariants** `[pe-018, Ch 11 §11.4, pp. 240–241]`:
   - Scalarize a dynamic-element array into scalar variables (`stack_13`, `stack_14`) **only** if global BTA proves: (a) every subscript is static, (b) no dynamic pointer can alias it, and (c) it is never passed to a residual function (prevents call-by-ref -> call-by-val corruption).
   - Specialize mixed static/dynamic structs **per field** by dropping static fields into a slimmed residual struct; never unpack a struct encapsulating an array (prevents call-by-val -> call-by-ref corruption).
8. **Tame pointers with symbolic runtime addresses and heap-to-static promotion** `[pe-032, Ch 11 §11.4.3–11.4.4, pp. 242–244]`:
   - Classify pointers by target-location staticness (independent of pointee content). Tag dynamic objects with symbolic runtime addresses (`loc-x`, `loc-s1`) so `*p = 2` folds to `x = 2`.
   - Lower static-topology `alloc(T)` structures (e.g., linked lists with static `next`/`key`, dynamic `data`) into static residual variables `alloc_0..alloc_n`. Suspend any `alloc` flowing to a dynamic pointer and any static pointer carrying a local stack variable's `loc-x` across a function boundary (prevents out-of-scope residual names).
9. **Enforce depth-first specialization, post-sharing store replay, and cycle-safe heap cloning** `[pe-044, Ch 11 §11.3.1–11.3.2, pp. 234–236]` `[pe-079, Ch 11 §11.2 & §11.5.4, pp. 232–235, 250–253]` `[pe-091, Ch 11 §11.3.3, pp. 236–239]`:
   - Specialize callees **strictly depth-first** before continuing the caller; whenever a cached residual callee is reused, **always replay its static post-state summary** onto the caller's store.
   - At every dynamic branch (`_IF_`), deep-copy `(pstore, lstore, gstore, heap)` with cycle-safe pointer relocation. Maintain an allocation-bounds table (`[start, end]`) so `seenB4`/`seen_call` compares full reachable object contents (distinguishing `foo(a)` from `foo(&x)`).
   - For non-recursive callees mutating static non-locals under dynamic branches, record per-return end-configurations, tag a residual `endconf` continuation variable, and emit a caller `switch (endconf)`; suspend non-local static side effects (`_RCALL_`) on recursive callees or huge mutated heaps.

```c
/* Canonical Imperative Pattern (pe-018, pe-032, pe-044, pe-091):
 * x : D  ==>  &x : D* (loc-x), so (*p = 2) folds to (x = 2) unless loc-x escapes to callee.
 * Non-recursive callee with dynamic-branch static global writes dispatches via endconf: */
f_0(d);
switch (endconf) { case 1: goto L_g10; case 2: goto L_g20; }
```

### Branch C — Logic & Unification Languages (Prolog / Logimix)

10. **Separate ground program from non-ground values and run 4-component forward-only logic BTA** `[pe-089, Ch 9 §9.2.1–9.2.2, pp. 194–197]` `[pe-090, Ch 9 §9.2.2–9.2.3, pp. 197–201]` `[pe-099, Ch 9 §9.3, pp. 200–202]` `[pe-102, Ch 9 §9.1, pp. 192–196]`:
    - Never substitute unbound variables and run standard Prolog as PE (`var/1`, `!`, and `\+` break soundness). Pass subject clauses explicitly as a **ground term** (avoiding global-DB self-application collisions) while keeping runtime values **non-ground** for native unification, splitting nondeterministic static evaluation from deterministic residual code emission.
    - Run 4-component BTA (dependency, groundness, determinacy `G^1` vs `G^*`, side-effects): enforce forward-only unification, keep `S` static in `S = D` only when `S` is provably ground, preserve `(G1 -> G2 ; G3)` vs. multi-solution `if(G1,G2,G3)`, and fold residual unification chains post-PE.
    - Break dynamic lookup taint with **static-proxy variables** (`first(R, S1), S = S1, next(R, S1, R1)`) plus polyvariant predicate renaming; avoid left-nested dynamic conjunctions `((s1, d), s2)` by threading continuation goals in the specializer.

```prolog
%% Canonical Logic Pattern (pe-090, pe-099, pe-102):
%% Ground proxy S1 keeps next/3 static; right-nested conjunction preserves binding flow:
generate(R, [S|Rest]) :- first(R, S1), (S = S1, (next(R, S1, R1), generate(R1, Rest))).
```

## Ranked Rules & Guardrails

| Rank | ID | Tier | Rule | Primary Failure Trap | Citation |
| ---: | :--- | :---: | :--- | :--- | :--- |
| #14 | `pe-014` | S | Key higher-order memo tables on `(closure label FreeVars(label))` structural equality. | Opaque host pointers break sharing; dead ambient vars cause bloat/divergence. | Ch 10 §10.1.6, pp. 209–210 |
| #18 | `pe-018` | S | Scalarize arrays only when all indices static, no dynamic alias, no residual-call escape; slim structs per-field. | Splitting arrays or array-structs flips call-by-ref/val or leaves `*p` unresolvable. | Ch 11 §11.4, pp. 240–241 |
| #28 | `pe-028` | S | Split partially static closures recursively via synchronized `get-static`/`get-dynamic`/`new-names`. | Raw dynamic exprs in keys kill reuse; reusing freevar names causes capture clashes. | Ch 10 §10.2, pp. 210–216 |
| #32 | `pe-032` | S | Classify pointers by target location (`loc-x`), promote static-topology `alloc` to static vars, suspend escaping stack addrs. | Conflating pointer/pointee blocks folding; escaping `loc-x` emits out-of-scope names. | Ch 11 §11.4.3–4, pp. 242–244 |
| #36 | `pe-036` | S | Use unfolding-only PE only on static structural recursion; use polyvariant PE or hoist static args for dynamic loops. | Minimal BTA diverges on `append(dyn, static)`; underlining `fix` drops all static args. | Ch 8 §8.5, pp. 173–175 |
| #44 | `pe-044` | A | Specialize impure callees depth-first and always replay cached static post-state summaries onto callers. | Breadth-first order or skipping replay on cache hit corrupts subsequent static globals. | Ch 11 §11.3.1–2, pp. 234–236 |
| #50 | `pe-050` | A | Desugar imperative syntax to scope-flattened, statement-level-call two-level Core C; isolate `void*` and I/O. | Nested expression calls entangle side effects; `void*` casts destroy alias precision. | Ch 11 §11.1 & §11.5, pp. 229–232, 245–248 |
| #69 | `pe-069` | A | Classify escaping lambdas `lambdad` up front in BTA (3-phase Similix); never lift closures during specialization. | Lazy closure lifting turns formal params dynamic, breaking downstream static calls. | Ch 10 §10.1 & §10.7, pp. 204–211, 225 |
| #75 | `pe-075` | A | In strict/effectful languages, preserve unused dynamic args via `let` unless provably pure/terminating; prove via logical relations. | Unfolding `((lambda (x) 2) bomb)` silently drops divergence, exceptions, or I/O. | Ch 8 §8.8, pp. 183–190 |
| #79 | `pe-079` | A | Deep-copy mutable stores with cycle-safe pointer relocation at dynamic branches; compare via allocation-bounds table. | Shallow copy leaks branch mutations; raw address checks mis-merge `foo(a)` and `foo(&x)`. | Ch 11 §11.2 & §11.5.4, pp. 232–235, 250–253 |
| #89 | `pe-089` | B | Pass logic subject programs as ground terms, keep runtime values non-ground, split static eval from deterministic PE. | Global clause DB breaks self-application; ground meta-unification bloats compilers. | Ch 9 §9.2.1–2, pp. 194–197 |
| #90 | `pe-090` | B | Use 4-part logic BTA (dependency, groundness, determinacy, side-effects), forward-only binding, and chain folding. | Backwards unification breaks `var/1`; conflating `-> ;` and `if/3` corrupts answers. | Ch 9 §9.2.2–3, pp. 197–201 |
| #91 | `pe-091` | B | Dispatch non-recursive callee static mutations under dynamic branches via `endconf` switch; suspend on `_RCALL_`. | Single-post-state assumption drops paths; end-configurations fail on dynamic recursion. | Ch 11 §11.3.3, pp. 236–239 |
| #95 | `pe-095` | B | Enforce imperative 2-level binding-time types (`S`, `D`, products, `T*`, `mu`); forbid aggregate/pointer `lift`. | Lifting structs/pointers crashes codegen; static returns in residual fns fail BTA. | Ch 11 §11.5.3, pp. 248–250 |
| #99 | `pe-099` | B | Thread continuation goals in logic PE to prevent `((s1, d), s2)` binding barriers; keep post-passes lean. | Left-nested dynamic conjunctions trap `s1` bindings; heavy dynamic post-passes cap `cogen`. | Ch 9 §9.3, pp. 200–202 |

*(C-tier foundations `pe-102` and `pe-104` live in `./references/logic-prolog-logimix.md` and `./references/higher-order-similix-lambdamix.md`.)*

## Modern Engineering Equivalents

- **Compilers & JITs (LLVM, GraalVM, V8, Rust MIR)**: LLVM SROA enforces `pe-018`'s 3-condition array gate; Graal Partial Escape Analysis and C++/Rust `constexpr` static promotion mirror `pe-032`; GIMPLE/MIR lowering mirrors Core C (`pe-050`); ANF `let`-insertion enforces CBV beta-safety (`pe-075`); Rust `async`/LLVM coroutine discriminants mirror `endconf` switches (`pe-091`).
- **Staged DSLs & ML Compilers (JAX, PyTorch Dynamo, Zig `comptime`, MetaOCaml, Scala 3)**: JAX `tree_flatten`/`tree_unflatten` is `pe-028` recursive closure splitting; TorchDynamo closure-cell guards are `pe-014`; Zig/JAX loop-invariant hoisting addresses `pe-036`; MetaOCaml/Scala 3 cross-stage typing enforces `pe-069` and `pe-095`; NbE/tagless-final mirrors `pe-104`.
- **SQL, Policy & Query Compilers (Datalog, OPA/Rego, Mercury, regex-to-DFA)**: Mode/groundness/determinacy analysis (`pe-090`), static-proxy key enumeration for state-machine compilation (`pe-102`), and ANF/CPS normalization to prevent nested-block constant-propagation barriers (`pe-099`).
- **Config & Schema Compilers**: Per-field struct specialization (`pe-018`) strips static schema/config fields into lean runtime structs; compile-time format-string compilation (`std::format`, `fmtlib`, Rust `format_args!`) applies `pe-050`'s `mini_printf` specialization.
- **Static Analyzers & Symbolic Executors (KLEE, angr, compositional verifiers)**: State-forking with copy-on-write/deep heap cloning, pointer relocation, and bounds-aware memory equivalence (`pe-079`) plus cached interprocedural post-state summary replay (`pe-044`).
- **Build, Codegen & Staged AI/Agent Pipelines**: Isolating immutable tool/prompt/workflow ASTs from host execution state (`pe-089`), caching compiled agent-tool closures strictly on live free-variable config skeletons (`pe-014`, `pe-028`), and preserving side-effecting tool calls during dead-branch folding (`pe-069`, `pe-075`).

## Verification Checklist

1. **Closure cache keys**: Memoized higher-order specialization keys store only `(label, FreeVars(label))` with dynamic slots replaced by path-encoded fresh placeholders—zero opaque host pointers, dead ambient bindings, or raw dynamic ASTs (`pe-014`, `pe-028`).
2. **Escaping lambdas & effects**: Every lambda reaching a dynamic context is reclassified `lambdad` in BTA (never lifted mid-specialization), and all impure base primitives are unconditionally dynamic (`pe-069`).
3. **Strictness & unfolding boundary**: In strict/effectful languages, unused dynamic arguments are preserved via `let` unless proved pure and terminating (`pe-075`); dynamic-controlled recursion carrying static arguments uses polyvariant memoization or static-arg hoisting, never pure unfolding (`pe-036`).
4. **Imperative kernel IR & typing**: User calls are hoisted to statement level, `void*` punning/stream I/O are isolated, `lift` applies strictly to ground `S`, `&x` for dynamic local `x` types as `D*`, and dynamic functions have exclusively dynamic returns (`pe-050`, `pe-095`).
5. **Aggregate soundness**: Every scalarized array passes all three global checks (static indices, no dynamic alias, no residual-call escape), and no struct wrapping an array is unpacked across a call boundary (`pe-018`).
6. **Pointer & mutable-heap safety**: Escaping local stack addresses (`loc-x`) are suspended, dynamic branches perform cycle-safe deep store copies with pointer relocation, and memoization compares pointer-bearing stores via an allocation-bounds table (`pe-032`, `pe-079`).
7. **Interprocedural side-effect order**: Imperative callees specialize depth-first, cached callee reuse replays static post-state summaries onto callers, and recursive callees suspend non-local static mutations (`pe-044`, `pe-091`).
8. **Logic/unification soundness**: Subject programs pass as ground terms (not global DB), static bindings flow forward-only with groundness checks on `S = D`, `-> ;` vs `if/3` semantics are preserved, static-proxy variables prevent dynamic lookup taint, and continuations eliminate `((s1, d), s2)` barriers (`pe-089`, `pe-090`, `pe-099`, `pe-102`).

## Deep References

- [Higher-Order Partial Evaluation: Similix & Lambdamix](./references/higher-order-similix-lambdamix.md) — Covers `pe-014` (S), `pe-028` (S), `pe-036` (S), `pe-069` (A), `pe-075` (A), and `pe-104` (C): live-freevar closure equality, `get-static`/`get-dynamic`/`new-names` skeleton splitting, Similix 3-phase pipeline & escaping-lambda BTA, unfolding-only recursion trap, logical-relations CBV soundness proof, and explicit `fix`/HOAS.
- [Imperative Partial Evaluation for C: C-mix](./references/imperative-c-mix.md) — Covers `pe-018` (S), `pe-032` (S), `pe-044` (A), `pe-050` (A), `pe-079` (A), `pe-091` (B), and `pe-095` (B): Core C desugaring, array SROA & per-field struct projection, symbolic runtime addresses & heap-to-static allocation, depth-first store replay, cycle-safe heap cloning + bounds-table comparison, `endconf` continuation switches, and imperative two-level types.
- [Logic Programming Partial Evaluation: Prolog & Logimix](./references/logic-prolog-logimix.md) — Covers `pe-089` (B), `pe-090` (B), `pe-099` (B), and `pe-102` (C): ground-program/non-ground-value dual engine, 4-component logic BTA, forward-only unification & chain folding, conjunction-parenthesization barriers, and static-proxy variable regex-to-DFA compilation.
