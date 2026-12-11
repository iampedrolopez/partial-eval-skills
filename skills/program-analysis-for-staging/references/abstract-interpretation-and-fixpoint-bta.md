# Abstract Interpretation & Fixpoint Binding-Time Analysis

> **Parent Skill:** [SKILL.md](../SKILL.md) (`program-analysis-for-staging`)
> **Primary Source:** Neil D. Jones, Carsten K. Gomard, and Peter Sestoft, *Partial Evaluation and Automatic Program Generation* (Prentice Hall International, 1993; ISBN 0-13-020249-5) — Chapters 2, 4, 5, 15, and Appendix A (`analyse.ss`).
> **Covered Items (5):** `pe-013` (S), `pe-043` (A), `pe-055` (A), `pe-056` (A), `pe-087` (B).

---

## pe-013 — Abstract Interpretation, Complete Lattices, and Galois Connection Soundness (Rank #13 | S-Tier | Score 96.0)

- **Citations:** Ch 15 §15.1, pp. 309–314, 333 — Neil D. Jones, Carsten K. Gomard & Peter Sestoft (1993).
- **Rule:** When designing any static program analysis or BTA, construct a finite-height complete lattice `(L, <=, lub, glb, bottom, top)` with monotonic transfer functions, prove Galois soundness `(alpha, gamma)` against the actual target concrete semantics (runtime or specialization-time `PEValue`), and solve via least fixed point; never use infinite-height domains without widening or non-monotonic transfer rules.

### Mechanics / Algorithms / Formalisms

1. **Finite-Height Complete Lattice:**
   A complete lattice `(L, <=, lub, glb, bottom, top)` provides:
   - `bottom` (least element): initializes recursive analysis equations so Kleene iteration converges to the **least** (most informative) fixed point.
   - `top` (greatest element): guarantees existence of least upper bounds (`lub`) when joining unknown control-flow branches.
   - **Finite height `h`:** every strictly ascending chain `x_0 < x_1 < ... < x_k` satisfies `k <= h`. Combined with monotonicity (`x <= y ==> f#(x) <= f#(y)`), Kleene iteration:
     ```text
     X_0     = bottom
     X_{k+1} = F#(X_k)
     ```
     terminates in at most `h` steps at Tarski's least fixed point `lfp(F#)`.

2. **Galois Insertion `(alpha, gamma)` Soundness:**
   Given concrete powerset lattice `(P(V), subseteq)` and abstract lattice `(L, <=)` with monotonic maps `alpha : P(V) -> L` (abstraction) and `gamma : L -> P(V)` (concretization):
   ```text
   (G1)  alpha(gamma(s)) = s                  -- no redundant abstract elements (insertion)
   (G2)  V subseteq gamma(alpha(V))           -- abstraction never drops concrete values
   (G3)  f(v) in gamma(f#(alpha({v})))        -- local operator soundness (safe over-approximation)
   ```
   By structural induction, local soundness (G3) lifts to global soundness of the entire fixed-point solution.

3. **Concrete Domain for Scheme0 BTA (Crucial Distinction):**
   Binding times `{S, D}` do **not** abstract runtime values; they abstract *specialization-time* values:
   ```text
   PEValue0 = Scheme0Val U SchemeExpr

   Lattice L_bt = { bottom < S < D }
   gamma(bottom) = {}
   gamma(S)      = Scheme0Val                 -- known static values available during PE
   gamma(D)      = Scheme0Val U SchemeExpr    -- either static value or residual syntax tree
   ```
   Because `Scheme0Val subseteq PEValue0`, `S < D` cleanly reflects `gamma(S) subseteq gamma(D)`.

### Failure Modes & Traps
- **Omitting `top`:** Conditional joins over incompatible branches become undefined, forcing ad-hoc crashes or unsound fallbacks.
- **Omitting `bottom`:** Breaks existence of least fixed points for mutually recursive functions.
- **Infinite-height abstract domains without widening:** Static analysis itself diverges (e.g., unbounded intervals or uncollapsed recursive shapes).
- **Non-monotonic transfer functions:** Violates Kleene/Tarski convergence; fixed-point iteration can oscillate indefinitely or stabilize at an unsound state.
- **Defining `(alpha, gamma)` over runtime values instead of `PEValue`:** Fails to formalize what `S` vs. `D` actually approximate, hiding bugs around residual expressions.

### Modern Engineering Mapping
Foundational blueprint for LLVM Sparse Conditional Constant Propagation (SCCP), range/nullability dataflow passes, TypeScript/Flow/Pyright control-flow type narrowing, Rust MIR dataflow, CodeQL/Semgrep taint propagation, and formal static verifiers (Astrée, Frama-C, Meta Infer).

---

## pe-043 — Pointwise and Polyvariant Divisions via Binding-Time Pre-Cloning (Rank #43 | A-Tier | Score 83.0)

- **Citations:** Ch 4 §4.9.1, §4.9.3; Ch 5 §5.1, §5.3.2, pp. 94–97, 103, 112 — Neil D. Jones, Carsten K. Gomard & Peter Sestoft (1993).
- **Rule:** When variables switch binding time across program phases or shared helpers are called with distinct static/dynamic argument signatures, upgrade from uniform divisions to pointwise/polyvariant divisions realized via **binding-time pre-cloning** (`f_SS`, `f_SD`) before annotation and specialization—never bloat the core specializer loop with runtime division-set tracking.

### Mechanics / Algorithms / Formalisms

1. **Hierarchy of Division Precision:**
   ```text
   Uniform division:     div : Var -> {S, D}
   Pointwise division:   div : PP -> (Var -> {S, D})
   Polyvariant division: div : PP -> P(Var -> {S, D})
   ```
   - **Pointwise divisions** eliminate false taint when a dynamic variable is later overwritten with a static constant (`x := dyn; ...; x := 0;`). Implemented via a static division-table indexed by program point `pp`.
   - **Polyvariant divisions** eliminate cross-call-site pollution when a shared block or utility function `f(a, b)` is invoked at one site as `(S, S)` and another site as `(S, D)`.

2. **Binding-Time Pre-Cloning Transformation:**
   Instead of carrying division sets inside the specializer `mix`:
   ```text
   Input:  Program P + polyvariant division div : Fun -> Set(BT_Signature)
   Output: Monovariant-ready program P'

   For each function f(x_1, ..., x_n) = body in P:
     For each signature sig in div(f):        -- e.g., sig in { SS, SD }
       Emit clone f_sig(x_1, ..., x_n) = rewrite_calls(body, sig, div)
   where rewrite_calls maps each call (g e_1 ... e_m) under caller signature sig
   to (g_tau e_1 ... e_m), with tau = least signature in div(g) >= bt(e_1..e_m | sig).
   ```
   This effectively specializes the subject program to its binding-time patterns up front. Residual code size does **not** inflate because each call site would have generated distinct residual variants anyway, while the specializer kernel stays simple and monovariant.

### Failure Modes & Traps
- **Monovariant shared helpers:** A single dynamic call to a standard library helper (e.g., `lookup`, `append`, `map`) forces every static call to that helper dynamic across the entire program.
- **Dynamic `pp` in pointwise division-table lookups:** If program point `pp` is not kept static (e.g., via "The Trick" over bounded `pp` values), table lookup `div[pp]` becomes dynamic, ruining self-application quality.
- **Unbounded division sets:** Failing to bound signatures to finite `{S, D}^arity` (or pruning unreachable clones) causes unnecessary pre-cloning blowup.

### Modern Engineering Mapping
Rust/C++/Julia monomorphization and const-generic specialization, compiler call-site cloning passes (GCC/LLVM function specialization), and staging DSL compilers that clone shared utility combinators per static/dynamic argument signature.

---

## pe-055 — Congruent Divisions and Fixed-Point Uniform Binding-Time Analysis (Rank #55 | A-Tier | Score 79.0)

- **Citations:** Ch 4 §4.4.1, §4.4.6, pp. 77–78, 83–84 — Neil D. Jones, Carsten K. Gomard & Peter Sestoft (1993).
- **Rule:** For offline imperative specializers, compute a congruent division via monotone `S`-to-`D` fixed-point propagation over all assignments before specialization; never rely on unchecked manual static annotations that violate congruence and crash specialization on unbound dynamic values.

### Mechanics / Algorithms / Formalisms

1. **Congruence Invariant:**
   A division `div : Var -> {S, D}` is **congruent** iff in every state transition, the next value of every static variable depends solely on static variables:
   ```text
   For every assignment (X_k := exp) in program P:
     (exists Y in vars(exp) such that div(Y) = D)  ==>  div(X_k) = D
   ```
   (Equivalently, `div(X_k) >= lub_{Y in vars(exp)} div(Y)` under `S < D`.)

2. **Uniform BTA Fixed-Point Algorithm (with Worklist Optimization):**
   ```text
   function uniform_bta(Program P, InputSpec init_D):
     -- 1. Initialize: user-specified dynamic inputs = D, everything else = S
     D_set := copy(init_D)
     -- 2. Build reverse dependency edges: Y -> { X_k | (X_k := exp) in P and Y in vars(exp) }
     deps  := build_assignment_dependency_graph(P)
     work  := queue(D_set)

     -- 3. Monotone S -> D propagation (O(|V| + |E|) time)
     while work is not empty:
       Y := pop(work)
       for X_k in deps[Y]:
         if X_k not in D_set:
           D_set.add(X_k)
           push(work, X_k)

     return { X -> (D if X in D_set else S) for X in vars(P) }
   ```
   Because `D_set` grows monotonically inside the finite set `vars(P)`, termination takes at most `|vars(P)|` flips and computes the **least** (most static) congruent uniform division.

### Failure Modes & Traps
- **Congruence violation:** Classifying `X` as `S` when any reachable assignment reads a `D` variable causes specialization-time failure (attempting to statically evaluate an unavailable runtime value).
- **Phase-switching over-approximation:** Uniform divisions force a variable to `D` everywhere if it is dynamic anywhere (e.g., swapping a static and dynamic variable taints both globally—upgrade to pointwise `pe-043`).
- **Naive repeated full-program scans:** Iterating over all statements per flip is `O(|V| * |P|)`; use the dependency-graph worklist (Exercise 4.11) for linear `O(|V| + |E|)` scaling.

### Modern Engineering Mapping
Taint-style static/dynamic dependency propagation in GPU shader/kernel compilers (uniform vs. thread-varying analysis in SPIR-V/LLVM), build-time vs. runtime configuration analyzers, and staging analyzers for imperative DSLs.

---

## pe-056 — Monovariant & Polyvariant Functional Fixpoint Binding-Time Analysis (Rank #56 | A-Tier | Score 79.0)

- **Citations:** Ch 5 §5.2, pp. 106–110; Appendix A §A.3 (`analyse.ss`), pp. 382–384 — Neil D. Jones, Carsten K. Gomard & Peter Sestoft (1993).
- **Rule:** Implement first-order functional BTA as a single monotone fixpoint traversal (`be`/`bv`) over `{S < D}` parameterized by an update policy (`monoupdate` with pointwise `lub*` widening vs. `polyupdate` accumulating variant sets followed by `sdpattern-leq` sorting), initializing non-goal parameters to `S` and guarding re-traversal with division equality; never classify a dynamic-guard conditional as `S`.

### Mechanics / Algorithms / Formalisms

1. **Two-Point Lattice & Expression Abstract Semantics `Be[[e]]tau`:**
   Over lattice `{S < D}` with `lub(S, S) = S` and `lub(S, D) = lub(D, S) = lub(D, D) = D`:
   ```text
   Be[[ const ]] tau          = S
   Be[[ var x ]] tau          = tau(x)
   Be[[ op(e_1..e_n) ]] tau   = lub_i (Be[[ e_i ]] tau)
   Be[[ if e_1 e_2 e_3 ]] tau = Be[[ e_1 ]] tau  lub  Be[[ e_2 ]] tau  lub  Be[[ e_3 ]] tau
   Be[[ call f(e_1..e_n) ]] tau = lub_i (Be[[ e_i ]] tau)   -- first-order Scheme0 congruence
   ```
   Notice that `(if dynamic_cond static_e1 static_e2)` **must** evaluate to `D` because the branch cannot be selected at specialization time.

2. **Unified Parameterized Fixpoint Driver (`analyse.ss` Pattern):**
   ```text
   function finddivision(Program P, GoalFn f0, GoalBT bt0, update_policy):
     -- Initialize goal function with user bt0; all other functions to empty / all-S
     div := init_division(P, f0, bt0)
     worklist := [(f0, bt0)]

     while worklist is not empty:
       (f, tau) := pop(worklist)
       div0 := div
       -- Traverse body of f under parameter binding-times tau, collecting call-site arg BTs
       for each call (g e_1 ... e_n) reachable in body(f):
         arg_bt := [ Be[[e_1]]tau, ..., Be[[e_n]]tau ]
         (div, changed_sig) := update_policy(div, g, arg_bt)
         if changed_sig is not None:
           push(worklist, (g, changed_sig))
       -- Note: in pure recursive form, guard re-entry with: if not equal?(div0, div)

     if update_policy == polyupdate:
       div := sortdivision(div, sdpattern_leq)  -- ensures annotation's getleast picks minimal variant
     return div
   ```
   - **`monoupdate(div, g, arg_bt)`:** computes `new_bt = lub*(div[g], arg_bt)` pointwise; returns `(div[g := new_bt], new_bt)` iff `new_bt != div[g]`, else `(div, None)`.
   - **`polyupdate(div, g, arg_bt)`:** adds `arg_bt` to the set `div[g]`; returns `(div[g := div[g] U {arg_bt}], arg_bt)` iff `arg_bt not in div[g]`, else `(div, None)`.
   - **`sortdivision` (`sdpattern-leq`):** sorts each function's variant list topologically by componentwise `S <= D` so downstream annotation (`getleast`) deterministically selects the most static compatible variant.

### Failure Modes & Traps
- **Marking `(if dynamic_cond static_e1 static_e2)` as `S`:** Violates congruence—specialization cannot know which static value will be chosen at runtime.
- **Initializing non-goal parameters to `D` instead of `S`:** Fixpoint immediately stabilizes at the trivial all-dynamic division.
- **Omitting `sortdivision` (`sdpattern-leq`) after polyvariant BTA:** Breaks `getleast` lookup during annotation, causing calls to bind to overly dynamic or non-minimal clones.
- **Missing equality guard (`equal? div0 div1`):** Causes infinite recursion on cyclic call graphs even after reaching the fixed point.

### Modern Engineering Mapping
Unified monomorphic vs. context-sensitive/polyvariant interprocedural dataflow frameworks (LLVM IPSCCP, Soot/WALA context-sensitivity policies, Pyright/TypeScript generic/union widening vs. specialization passes, and functional DSL staging analyzers).

---

## pe-087 — Algebraic Types & Environment-Based Natural-Deduction Type Inference (Rank #87 | B-Tier | Score 69.0)

- **Citations:** Ch 2 §2.2 (2.2.1–2.2.3), §2.4, pp. 26–32, 36–37 — Neil D. Jones, Carsten K. Gomard & Peter Sestoft (1993).
- **Rule:** When specifying a static analysis, type checker, or binding-time analyzer for a language with structured and higher-order values, model values using explicit base types, Cartesian products, disjoint tagged sums, and right-associative curried arrows, and formulate the analysis via syntax-directed natural-deduction judgements `Gamma |- e : t`.

### Mechanics / Algorithms / Formalisms

1. **Algebraic Type Universe:**
   ```text
   Base types:      B ::= Nat | Int | Bool | ID | ...
   Product types:   t_1 x ... x t_n            (tuples / records)
   Disjoint sums:   C_1 t_11..t_1k | ... | C_m t_m1..t_mk   (distinct constructor tags C_i)
   Function types:  t_1 -> t_2                 (right-associative: A -> B -> C == A -> (B -> C))
   ```
   **Currying isomorphism:** `(A x B) -> C  ~=  A -> (B -> C)`. Distinct from `(A -> B) -> C` (a higher-order function accepting a function argument).

2. **Syntax-Directed Natural-Deduction Judgements (`Gamma |- e : t`):**
   With environment update `Gamma[x |-> t]`:
   ```text
   [Var]    Gamma(x) = t
            -------------------
            Gamma |- x : t

   [Lam]    Gamma[x |-> t_1] |- e : t_2
            ---------------------------------
            Gamma |- (lambda x. e) : t_1 -> t_2

   [App]    Gamma |- e_1 : t_1 -> t_2    Gamma |- e_2 : t_1
            -----------------------------------------------
            Gamma |- (e_1 e_2) : t_2

   [Pair]   Gamma |- e_1 : t_1    Gamma |- e_2 : t_2
            ----------------------------------------
            Gamma |- (e_1, e_2) : t_1 x t_2

   [Case]   Gamma |- e : (C_1 t_1 | ... | C_m t_m)
            forall i: Gamma[x_i |-> t_i] |- e_i : t
            --------------------------------------------
            Gamma |- case e of { C_i x_i => e_i } : t
   ```
   This exact rule schema lifts directly into two-level binding-time type inference (`pe-030`) and constraint generation (`pe-060`).

### Failure Modes & Traps
- **Assuming host-language value uniformity:** Imperative languages like classic Pascal forbid returning pairs or functions from functions, breaking direct currying and algebraic encodings without explicit closure/struct lowering.
- **Arrow associativity bugs:** Confusing `A -> (B -> C)` (curried two-argument function) with `(A -> B) -> C` (higher-order callback consumer) corrupts type and BTA rules.
- **Non-exhaustive or non-disjoint sum constructors:** Missing constructor distinctness or omitting a branch in `case` breaks soundness of both type checking and projection analysis (`pe-081`).

### Modern Engineering Mapping
TypeScript discriminated unions, Rust `enum`s, Swift/Kotlin sealed classes, Hindley-Milner and bidirectional type checkers, and type-based static analyses (effect systems, taint typing, and multi-stage type systems).
