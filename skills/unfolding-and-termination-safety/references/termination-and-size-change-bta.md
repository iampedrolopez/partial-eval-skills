# Termination & Size-Change Binding-Time Analysis

> Back to [SKILL.md](../SKILL.md)
>
> **Primary Source:** Jones, Neil D., Carsten K. Gomard, and Peter Sestoft. *Partial Evaluation and Automatic Program Generation*. Prentice Hall International, 1993 (ISBN 0-13-020249-5).
>
> **Covered Items:** `pe-005` (S), `pe-022` (S), `pe-053` (A), `pe-082` (B), `pe-108` (C)

This reference covers why specialization diverges even on terminating programs, how online specializers bound speculative eagerness, how offline BTA guarantees termination via bounded static variation and 3-state pairwise size-change analysis, and the exact theoretical limits established by König's Lemma and the Halting Problem.

---

## `pe-005` — Rank #5 | Tier S | Score 100.0 | Generalization to Prevent Infinite Specialization Under Dynamic Control

- **Citations:** Ch 4, §4.4.5, pp. 82–83 — Jones, Gomard & Sestoft (1993)

### Rule
Whenever a static variable is modified across a control cycle governed by a dynamic branch (such as an accumulator or loop counter under dynamic control), **generalize** it from `S` to `D` before specialization; never assume division congruence alone guarantees finite specialization.

### Mechanics / Algorithms / Formalisms

A binding-time division is **congruent** if no static variable ever depends on a dynamic value. Congruence guarantees that static expressions *can* be evaluated at specialization time—it does **not** guarantee that specialization *terminates*.

**Canonical Counterexample (Unbounded Static Counter Under Dynamic Control):**
```text
-- Inputs: X is static (e.g., X = 0), Y is dynamic
read (X, Y);
iterate:
  if (Y == 0) goto done;     // Dynamic test! Both branches specialized.
  X := X + 1;                // Depends ONLY on static X and constant 1 -> Congruent!
  Y := Y - 1;
  goto iterate;
done:
  return X;
```
Under the congruent division `{X -> S, Y -> D}`:
- `poly` starts with `(iterate, X=0)`.
- Because `Y == 0` is dynamic, the specializer explores the false branch, updates `X := 1`, and generates `(iterate, X=1)`, then `(iterate, X=2)`, `(iterate, X=3)`, ... **ad infinitum**.
- `poly` is infinite even though the original program terminates for every `Y >= 0`!

**Generalization (`S -> D` Reclassification):**
To make the division **finite** (`|poly| < ∞`), deliberately reclassify `X` from `S` to `D`:
- Division becomes `{X -> D, Y -> D}`.
- `poly` collapses to the single residual point `(iterate, ())`, emitting the loop residually.
- Determining the *minimal* set of variables to generalize is undecidable in general (`pe-108`), requiring conservative static approximation (`pe-053`) or online history checks (`pe-022`).

### Failure Modes & Traps
- **Equating congruence with termination:** The #1 specializer hang—accepting a congruent BTA result when a static variable grows inside a dynamically controlled loop.
- **Indiscriminate over-generalization:** Reclassifying variables that *are* bounded under dynamic control (such as an interpreter's program counter `pc` ranging over a finite AST/bytecode array) turns the interpreter back into an unspecialized residual interpreter and destroys all speedup.

### Modern Engineering Mapping
- **JIT loop unrolling & Graal/Truffle PE:** Detecting growing virtual/static counters under dynamic branches and enforcing trip-count / node-budget generalization cutoffs.
- **Regex & query compilers:** Bounding specialization states (e.g., DFA state explosion caps, falling back to NFA/dynamic evaluation when state keys grow unboundedly).

---

## `pe-022` — Rank #22 | Tier S | Score 93.0 | Speculative Eagerness and the Online Folding/Unfolding Tradeoff

- **Citations:** Ch 14, §14.1, pp. 297–298 — Jones, Gomard & Sestoft (1993)

### Rule
In an online partial evaluator, tracing optimizer, or symbolic reducer, maintain an explicit **call-ancestor history** comparing current call arguments against ancestor calls before unfolding any recursive call; govern every call site through a bounded **fold / unfold / generalize** decision triangle so specialization cannot hang or emit infinitely many residual variants.

### Mechanics / Algorithms / Formalisms

#### Why Partial Evaluators Diverge on Terminating Programs (Speculative Eagerness)
A standard evaluator takes **one** branch of every conditional because all inputs are known. A partial evaluator must **speculatively reduce both branches** of every unresolved (dynamic) conditional. Therefore, a recursive branch that would never be reached at runtime (or would only execute finitely many times once the dynamic guard trips) is explored eagerly at specialization time—making partial evaluation strictly more prone to non-termination than ordinary execution.

When a specializer is used to generate a compiler (2nd Futamura projection), any specializer non-termination translates directly into an opaque **compile-time hang** for end users.

#### The Online Fold / Unfold / Generalize Decision Loop
Online specializers track the active call stack (ancestor history `H = [(f_1, args_1), ..., (f_k, args_k)]`) and decide at each call `(f, args)`:
```text
OnlineDecision(f, args, history, memo_cache):
  1. FOLD (Memo Hit):
       If (f, static_projection(args)) exists in memo_cache:
           return residual call to cached specialization point.

  2. TERMINATION / HISTORY CHECK:
       If exists ancestor (f, prev_args) in history such that
          args is NOT strictly smaller than prev_args (e.g., homeomorphic embedding
          prev_args <| args, or static component grew / changed non-decreasingly):
           -- Unfolding risks infinite loop; memoizing verbatim risks infinite cache!
           generalized_args = generalize(prev_args, args)   // lift growing static parts to D
           return memoize_and_residualize(f, generalized_args)

  3. UNFOLD:
       Push (f, args) onto history;
       reduce body of f with args;
       pop history.
```
The **three-way tension**:
- **Too much unfolding** -> silent infinite specialization loop emitting zero output.
- **Too much memoization without generalization** -> infinitely many residual variants in `memo_cache` (infinite code growth).
- **Too much generalization** -> safe termination, but static context is stripped away leaving zero speedup.

### Failure Modes & Traps
- **Unbounded speculative unfolding:** Unfolding recursive calls inside dynamic guards without checking ancestor history hangs the compiler before emitting a single line of code.
- **Unchecked residual cache keys:** Memoizing `(f, static_acc)` without generalizing growing accumulators (`0, 1, 2, ...`) fills memory forever with distinct specialized functions.
- **Panic over-generalization:** Generalizing all arguments on the first repeated call to `f` kills legitimate structural recursion over static ASTs/lists.
- **Shipping a non-terminating compiler generator:** Exposes downstream users to un-debuggable compile-time hangs.

### Modern Engineering Mapping
- **JIT inlining budgets:** HotSpot, V8 TurboFan, and Graal inline-depth limits, bytecode size budgets, and deoptimization fallbacks.
- **Compile-time evaluation:** C++ `constexpr` / template instantiation depth limits, Rust `const eval` step/recursion limits.
- **SQL & symbolic execution:** Query optimizer rewrite fuel and symbolic-execution path-merging / loop-widening heuristics.

---

## `pe-053` — Rank #53 | Tier A | Score 79.0 | Three-State Size-Change and Dependency BTA for Guaranteed Termination

- **Citations:** Ch 14, §14.3, pp. 301–305 — Jones, Gomard & Sestoft (1993)

### Rule
When implementing a guaranteed-terminating offline BTA over flowchart/CFG IRs, compute the finite transitive closure `FD` of pairwise program-point size-change descriptions over `{D, E, I}`, initialize variables to `dynamic` (if dependent on dynamic input) or `dubious` (otherwise), and promote mutually dependent `dubious` variable clusters `W` to `static` **simultaneously** only when every increasing self-loop `(pp_q, pp_q)` for any `x_j ∈ W` simultaneously strictly decreases an already-`static` witness variable `x_g`.

### Mechanics / Algorithms / Formalisms

#### Step 1: Variable Size-Change Descriptors (`VDesc`)
For a program with variables `x_1, ..., x_m` over finitely downwards closed domains (`pe-082`), describe how the value of `x_k` at exit relates to its input value(s) via three abstract descriptors (tracking which initial variables `V ⊆ {x_1, ..., x_m}` it depends on):
- **`D(V)` (Decreasing):** Strictly smaller than every variable in `V` (e.g., `x := x - 1` on `ℕ`, or `x := cdr(x)` on lists -> `D({x})`).
- **`E(V)` (Equal / Non-increasing):** At most equal to variables in `V` (e.g., `x := y` -> `E({y})`).
- **`I(V)` (Possibly Increasing):** May grow or combines incompatible changes (e.g., `x := x + 1`, `x := cons(a, x)`, or a sequence that both increases and decreases -> `I(V)`).

*Soundness of sequential composition (`∘`):*
```text
D ∘ D = D       D ∘ E = D       E ∘ D = D       E ∘ E = E
Any composition involving I collapses to I!
(Specifically: Increase followed by Decrease = I; Decrease followed by Increase = I.)
```
Crucially, transfer functions (`BlockDesc`, `AsgDesc`, `ExpDesc`) follow **both** arms of every conditional (`ac_i` ignores branch predicates), over-approximating control flow to guarantee soundness.

#### Step 2: Finite Pairwise Flow Description Closure (`FD`)
Compute the least fixpoint `FD ⊆ PPoint × PPoint × VDesc^m`:
```text
1. Base transitions:
   For every basic block pp_i with successor pp_j:
     add (pp_i, pp_j): BlockDesc(pp_i) to FD.
2. Transitive closure (compound paths!):
   Repeat until no new tuple is added:
     If (pp_i, pp_k): d_1 ∈ FD  and  (pp_k, pp_j): d_2 ∈ FD:
       add (pp_i, pp_j): compose(d_1, d_2) to FD.
```
Because `PPoint` and `VDesc^m` are finite, `FD` terminates in finite steps and captures **all** multi-block compound cycles `(pp_q, pp_q)`.

#### Step 3: Three-State Set-Wise Promotion Fixpoint (`dynamic` / `dubious` / `static`)
```text
Initialize:
  dynamic = { x | x depends (transitively) on any dynamic input }
  dubious = Vars \ dynamic
  static  = ∅

Repeat until no non-empty cluster W ⊆ dubious can be promoted:
  Find a non-empty subset W ⊆ dubious such that:
    (a) Closure: No variable in W depends on any variable in (dynamic ∪ (dubious \ W)).
        (i.e., W depends ONLY on static ∪ W.)
    (b) Boundedness on ALL self-loops:
        For every program point pp_q and every flow tuple (pp_q, pp_q): (d_1, ..., d_m) ∈ FD:
          If any x_j ∈ W has d_j == I(V) with V ∩ W != ∅  (or increases around the cycle):
            Then there MUST exist an ALREADY-STATIC witness x_g ∈ static
            such that d_g == D({x_g}) in that same (pp_q, pp_q) tuple!
            (Note: x_g must already be bounded in `static`, not inside W.)
  If such W exists:
    static  := static ∪ W
    dubious := dubious \ W

Finalize:
  dynamic := dynamic ∪ dubious    // Any remaining unprovable dubious vars become dynamic
  return (static, dynamic)
```
*Note on precision (Exercise 14.8, see `pe-108`):* The witness `x_g ∈ static` may differ from one cycle `(pp_q, pp_q)` to another—it does not have to be a single global witness for all loops.

### Failure Modes & Traps
- **Single-block loop blindness (Example 14.2):** Checking only single-block self-loops misses compound cycles `a -> b -> a` where `x` decreases on `a -> a` and `y` decreases on `b -> b`, yet *both* `x` and `y` increase around `a -> b -> a`. Transitive closure `FD` is mandatory.
- **One-variable-at-a-time promotion:** Fails on mutually dependent variables (`x` updated from `y`, `y` updated from `x`) where neither can be promoted alone, even when both are jointly bounded.
- **Misclassifying mixed increase/decrease as `E`:** Allowing `I ∘ D = E` destroys soundness because `+2` followed by `-1` nets `+1` (unbounded growth). Mixed changes MUST collapse to `I`.
- **Precision vs. soundness trade-off:** Ignoring branch predicates in `FD` can include infeasible paths, occasionally forcing conservative generalization—this is expected and required for guaranteed soundness (`pe-108`).

### Modern Engineering Mapping
- **Size-Change Termination (SCT):** Direct foundation of the Lee–Jones–Ben-Amram SCT principle powering modern termination provers (AProVE, T2, Microsoft Terminator).
- **WCET & static analyzers:** Automated loop-bound inference and ranking-function synthesis in safety-critical embedded compilers and supercompilers.

---

## `pe-082` — Rank #82 | Tier B | Score 70.0 | Bounded Static Variation and Finite Downwards Closure

- **Citations:** Ch 14, §14.2, pp. 298–301 — Jones, Gomard & Sestoft (1993)

### Rule
To prove offline specialization terminates, ensure every static variable satisfies **bounded static variation (BSV)** over a **finitely downwards closed** value domain (natural numbers `ℕ` or finite trees/ASTs/lists under structural subterm order, never unbounded signed integers `ℤ`), and classify dead variables as `dynamic` to avoid polluting `poly` with useless specialized states.

### Mechanics / Algorithms / Formalisms

#### 1. Four Ideal Properties of an Offline BTA Division
A division `(S, D)` for offline specialization should satisfy:
1. **Congruent:** Static values never depend on dynamic values.
2. **Finite:** The set of reachable specialized program points `poly` is finite for every static input `s`.
3. **Useful:** Dead variables (whose values are never read before overwrite/exit) are marked `D` so distinct dead static values do not clone identical residual blocks.
4. **Maximally static (as static as possible):** Retains as many static variables as finiteness allows so specialization yields real speedup.

#### 2. Bounded Static Variation (BSV)
Offline specialization terminates for static input `s` iff `|poly(s)| < ∞`, which holds iff every static variable takes only finitely many distinct values during specialization for each fixed `s`. Crucially, the bound may depend on `s` (e.g., `|AST(s)|`); no uniform global constant bound across all inputs is required.

#### 3. Finite Downwards Closure
A partially ordered value domain `(Val, <)` is **finitely downwards closed** iff:
```text
∀ x ∈ Val :  { y ∈ Val | y < x } is finite.
```
- **Holds for:**
  - Natural numbers `(ℕ, <)` bounded below by `0`: `{y ∈ ℕ | y < n} = {0, ..., n-1}` (finite).
  - Finite trees / lists / ASTs under strict subterm order (`subterm`): a finite AST has finitely many subtrees.
- **Fails for:**
  - Unbounded signed integers `(ℤ, <)`: `{y ∈ ℤ | y < 0} = {-1, -2, -3, ...}` is **infinite**! Decrementing a signed integer `x := x - 1` without a lower-bound guard `x > 0` does NOT prove termination.

#### 4. Holst's Poor Man's Generalization
Generalizing static variables that never influence any control-flow decision (never tested in any conditional or indexed dynamically) reduces `poly` bloat pragmatically—but **does not guarantee termination**, because a static variable *can* both grow unboundedly and appear in a conditional or feed another static variable.

### Failure Modes & Traps
- **Assuming `x := x - 1` terminates on signed `int` (`ℤ`):** Without a lower-bound proof (`x >= 0`), `ℤ` lacks finite downwards closure and permits infinite negative descent.
- **Non-monotonicity of finiteness (Exercise 14.5):** Paradoxically, generalizing a *bounding* static loop counter can turn a **finite** division into an **infinite** one! Example: in `while (x > 0) { y := y + 2; x := x - 1; }`, making `x` dynamic removes the static loop termination guard while leaving `y` static—so `y` now grows `0, 2, 4, ...` forever!
- **Keeping dead static variables static:** In imperative programs, a static temporary holding past loop values splits `poly` into redundant residual clones.
- **Mistaking poor man's generalization for a termination guarantee:** Helpful for code-size hygiene, insufficient for termination soundness.

### Modern Engineering Mapping
- **Totality & structural recursion checkers:** Lean, Coq, Agda, and Idris enforce well-founded / finitely downwards closed structural measures (AST subterms, `Nat`).
- **eBPF verifiers & smart contract static analyzers:** Require bounded loop counters over finite domains and reject unbounded signed decrement loops.
- **Compiler IR specialization (LLVM/MLIR):** Dead-state liveness elimination prior to loop/function specialization to keep specialization tables compact.

---

## `pe-108` — Rank #108 | Tier C | Score 53.0 | Termination Soundness via König's Lemma and Theoretical Limits of Exact BTA

- **Citations:** Ch 14, §14.4, pp. 305–308 — Jones, Gomard & Sestoft (1993)

### Rule
Treat conservative over-generalization in terminating BTA as mathematically unavoidable (Halting Problem / Rice bound), recover practical precision safely by permitting **per-cycle** decreasing static witnesses `x_g` (Exercise 14.8) rather than a single global witness, and verify any custom termination-BTA soundness proof against finite downwards closure and arbitrarily long finite dependency chains via König's Lemma.

### Mechanics / Algorithms / Formalisms

#### 1. Soundness Proof Architecture (König's Lemma by Contradiction)
To prove the 3-state size-change BTA (`pe-053`) always yields a finite `poly`:
1. **Assume contradiction:** Suppose for some static input `s`, the over-approximated reachable specialization state graph `G` has infinitely many distinct states (`|poly| = ∞`).
2. **Apply König's Lemma:** Because each program point has finitely many outgoing edges, `G` is finitely branching. By König's Lemma, an infinite connected finitely branching graph contains an **infinite simple path** of distinct states `σ_0 -> σ_1 -> σ_2 -> ...`.
3. **Extract arbitrarily long increasing dependency chains:** Under finite downwards closure (`pe-082`), if every value along the path were reachable by boundedly many increases from the initial input values, only finitely many states could exist. Therefore, there must exist **arbitrarily long finite increasing dependency chains** (note Exercise 14.6: not necessarily a single *infinite* chain, only finite chains of arbitrary length `L`!).
4. **Pigeonhole to a single program point & static variable:** Since the number of program points `|PPoint|` and static variables `m` is finite, sufficiently long increasing dependency chains must revisit some `(pp_i, x_j)` repeatedly, yielding arbitrarily long increasing self-dependency chains on `(pp_i, pp_i)` in `FD`.
5. **Contradiction via Step 4b witness:** Because `x_j` was promoted to `static` in `pe-053`, every increasing `(pp_i, pp_i)` cycle in `FD` strictly decreases some already-`static` witness `x_g` (`D({x_g})`). Chaining `L` such cycles forces an arbitrarily long strictly descending chain on `x_g`—contradicting finite downwards closure of `x_g`'s domain (and inductively `x_g`'s own boundedness). Hence `|poly| < ∞`.

#### 2. Undecidability of Exact Terminating BTA (Exercise 14.2)
No computable BTA can be simultaneously:
- **Always terminating** (outputs a finite congruent division for every program), AND
- **Never over-generalizing** (marks a variable dynamic only when keeping it static actually diverges).

*Proof sketch (Halting Problem reduction):* Given an arbitrary program `P` with no dynamic inputs, construct `P'` that simulates `P` while incrementing a static counter `c := c + 1` inside a trivially dynamic-guarded loop, returning `c`. Keeping `c` static yields finite specialization iff `P` halts. Hence exact minimal generalization is undecidable.

#### 3. Precision Recovery Without Losing Soundness (Exercise 14.8)
The König's Lemma contradiction holds even when **different** loops `(pp_q, pp_q)` use **different** already-`static` decreasing witnesses `x_g` (provided the witness belongs to a strictly earlier promotion stratum in `static`, preventing cyclic witness dependencies). Using per-cycle witnesses recovers substantial precision over a single global witness.

### Failure Modes & Traps
- **Chasing a "perfect" zero-false-positive BTA:** Impossible by reduction from the Halting Problem; engineers must pair conservative decidable BTA with targeted manual annotations or binding-time improvements (`binding-time-engineering`).
- **Proof flaw — assuming an *infinite* dependency chain (Exercise 14.6):** An infinite `poly` only guarantees *arbitrarily long finite* dependency chains, not necessarily one infinite chain; soundness proofs must work with arbitrary finite length `L`.
- **Unsafe division lattice operations (Exercise 14.7):** Combining two finite congruent divisions via naive meet/join can accidentally discard a static witness needed to bound another loop, producing a non-finite division (cf. Exercise 14.5 in `pe-082`).

### Modern Engineering Mapping
- **Static analyzers, borrow checkers & termination provers:** Accept undecidability up front; provide explicit programmer annotations/escape hatches (e.g., `#[inline]`, `termination_by` in Lean, `@CompilerDirectives.TruffleBoundary` in Graal) alongside disjunctive/lexicographic per-loop ranking functions to minimize over-generalization.
