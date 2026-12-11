# Term Rewriting IR, Burstall-Darlington Fold/Unfold & Online PE

> **Back to Skill:** [SKILL.md](../SKILL.md)  
> **Source Attribution:** Neil D. Jones, Carsten K. Gomard, and Peter Sestoft (with chapters by Lars Ole Andersen and Torben Mogensen), *Partial Evaluation and Automatic Program Generation*, Prentice Hall International, 1993 (ISBN 0-13-020249-5; electronic edition Copyright © 1999 by the authors). Chapter 17 (§17.1–§17.3) authored by Neil D. Jones, Carsten K. Gomard, and Peter Sestoft.  
> **Covered Items:** `pe-037` (Rank #37, A-Tier), `pe-067` (Rank #67, A-Tier), `pe-093` (Rank #93, B-Tier)

---

## `pe-037` — Rank #37 | Tier A | Score 83.0: Burstall-Darlington Fold/Unfold: Superlinear Speedups vs. Fold-Induced Divergence

- **Citations:** Ch 17, §17.2 (*The Fold/Unfold Program Transformation Framework*), pp. 350–355 — Neil D. Jones, Carsten K. Gomard & Peter Sestoft (1993).

### Rule
When applying Burstall-Darlington fold/unfold transformations (tupling, fusion, accumulation) to achieve superlinear asymptotic speedups beyond standard partial evaluation, drive rewrites through a deterministic `Pending`/`Out` worklist and restrict `Fold` strictly to configurations that have made **productive progress** (e.g., after an unfolding or constructor instantiation step) so termination is never destroyed. Never allow unrestricted backward folding, never assume automatic "eureka" discovery is complete, and always finish with a reachability/minimization pass.

### Mechanics / Algorithms / Formalisms

#### 1. The Four Burstall-Darlington Transformation Rules
Starting from a program rule set `P_0` (a constructor term-rewriting system), each transformation step produces `P_{i+1}` from `P_i` via one of four primitives:

1. **Define:** Introduce a brand-new function symbol `g` (not appearing in `P_0 ... P_i`) with a defining equation:
   ```text
   g(v_1, ..., v_n) -> t     (where Vars(t) ⊆ {v_1, ..., v_n})
   ```
   *(The "eureka" step: captures a compound expression such as a tuple of sibling calls or a composed pipeline.)*
2. **Instantiate:** Replace a rule `L -> R` by one or more substitution instances `θ(L) -> θ(R)` (typically partitioning a pattern variable over every constructor of its algebraic data type to keep definitions exhaustive).
3. **Unfold:** Replace an occurrence of an instance `θ(L)` inside a rule's RHS by `θ(R)`, where `L -> R` is an equation in `P_0` (or an earlier stage `P_j`).
4. **Fold:** Replace an occurrence of an instance `θ(R)` inside a rule's RHS by `θ(L)`, where `L -> R` is a previously introduced equation (runs a rule *backwards* to create recursion/memoization).

#### 2. Superlinear Speedup Example: Tupling Fibonacci (`O(2^n)` -> `O(n)`)
Standard partial evaluation only folds static inputs, yielding at best linear constant-factor speedups. Burstall-Darlington fold/unfold breaks this barrier by changing the asymptotic complexity class:

```text
Original O(2^n) rules (P_0):
  fib(0)     -> 1
  fib(1)     -> 1
  fib(n + 2) -> fib(n + 1) + fib(n)

Step 1 — Define (Eureka tupling definition):
  g(n) -> (fib(n + 1), fib(n))

Step 2 — Instantiate on n = 0 and n = k + 1:
  g(0)     -> (fib(1), fib(0))
  g(k + 1) -> (fib(k + 2), fib(k + 1))

Step 3 — Unfold fib rules:
  g(0)     -> (1, 1)
  g(k + 1) -> (fib(k + 1) + fib(k), fib(k + 1))

Step 4 — Introduce local let-binding & Fold against g(k) -> (fib(k + 1), fib(k)):
  g(k + 1) -> let (u, v) = g(k) in (u + v, u)

Step 5 — Rewrite entry point using g:
  fib(n)   -> snd(g(n))      -- O(n) time, O(1) extra space per step!
```

The same mechanism fuses **double append** `da(xs, ys, zs) -> append(append(xs, ys), zs)` into a single-pass recursion that never allocates `append(xs, ys)`:
```text
da(Nil, ys, zs)        -> append(ys, zs)
da(Cons(x, xs), ys, zs) -> Cons(x, da(xs, ys, zs))
```

#### 3. Total-Correctness Asymmetry: Why `Fold` Can Destroy Termination
Let `P` be the original program and `P'` the transformed program.
- **Partial correctness holds:** Every answer computed by `P'` is a valid answer of `P` (under appropriate confluence/semantics conditions).
- **Total correctness FAILS asymmetrically:**
  - **`Fold` can LOSE termination:** Starting from `f(x) -> x + 1`, folding the RHS against the rule itself (`R = x + 1`, `L = f(x)`) yields `f(x) -> f(x)` — an infinite loop! Even subtler cross-rule folds can introduce unproductive cycles where no constructor is consumed or produced.
  - **`Unfold` under CBV can GAIN termination:** Given `f(x) -> g(x, h(x))` and `g(u, v) -> u`, where `h(x)` diverges: under strict call-by-value, `f(0)` diverges because `h(0)` is evaluated before calling `g`. Unfolding `g(x, h(x))` produces `f(x) -> x`, which terminates on `f(0)`! (Strictness semantics changed.)

#### 4. Deterministic `Pending`/`Out` Worklist Steering & Productive-Progress Fold Safety
To automate fold/unfold without fold-induced divergence:
1. Maintain `Pending` (definitions waiting to be processed) and `Out` (emitted residual rules).
2. For each pending definition `f_new(args) -> rhs`:
   - **Never fold `rhs` immediately before making productive progress.** First apply at least one *productive step*: either instantiate a pattern variable to constructors (shrinking structural size) or unfold a source rule that consumes/produces a constructor or reduces a redex.
   - Only check the memo table ("**deja vu** folding") on *subterms* resulting from that productive step.
3. After the worklist empties, run a **reachability and rule-minimization pass** over `Out` to eliminate dead original definitions, unreachable helper functions, and duplicate/subsumed rules.

### Failure Modes & Traps
1. **Unrestricted backward folding (instant divergence):** Folding a rule RHS against itself or an unprogressed equivalent collapses terminating code (`f(x) -> x + 1`) into `f(x) -> f(x)`. *Guard:* Enforce a structural/productive-progress token: a fold is legal only after consuming input constructors or emitting output constructors on the path since the corresponding `Define`/`Unfold`.
2. **CBV strictness / termination change during unfolding:** Dropping an unused diverging argument (`g(x, h(x)) -> x`) silently alters CBV observable termination. *Guard:* Under CBV, only drop/reorder arguments proven pure and terminating, or keep explicit sequencing (`let _ = h(x) in x`) when strict semantics must be preserved identically.
3. **Human-in-the-loop "ugly intermediate code" bottleneck:** Semi-automatic fold/unfold engines require engineers to inspect massive intermediate rewrite states to guess eureka definitions and judge whether speed improved. *Guard:* Restrict automated fold/unfold to bounded structural tactics (tupling of sibling recursive calls over shared parameters, single-pass fusion) paired with cost-model heuristics.
4. **Dead or overlapping leftover rules:** Naive fold/unfold leaves original un-fused rules alongside newly defined helpers in `P_n`. *Guard:* Always follow transformation with reachability pruning from the entry point and overlap verification.

### Modern Engineering Mapping
- **GHC Worker-Wrapper & Stream/Loop Fusion:** Systematic `Define`/`Unfold`/`Fold` derivations turned into compiler-verified rewrite patterns.
- **Tupling & Loop Fusion in Functional / Array / Tensor Compilers:** Combining two traversals over the same array/list (e.g., computing `(sum(xs), len(xs))` for `mean(xs)` in a single pass rather than two passes, or fusing mean+variance in LayerNorm/BatchNorm kernels).
- **Dynamic Programming Synthesis & AI Code-Optimization Agents:** Automated discovery of tupled state transitions (`O(2^n) -> O(n)`) driven by worklist-based symbolic rewriting and checked for productive progress via termination checkers / e-graphs.

---

## `pe-067` — Rank #67 | Tier A | Score 76.0: Left-Linear Non-Overlapping Term Rewriting and Evaluation Contexts (CBV vs. Lazy)

- **Citations:** Ch 17, §17.1 (*A Term Rewriting Language*), pp. 347–350 — Neil D. Jones, Carsten K. Gomard & Peter Sestoft (1993).

### Rule
When designing an intermediate representation (IR) for automated rewrite-based optimization, fusion, or symbolic evaluation, enforce disjoint namespaces (functions, constructors, variables), RHS variable containment, **left-linear** LHS patterns, and **non-overlapping** rules (compiling overlapping top-to-bottom pattern matches into disjoint decision trees/rules first), and explicitly parameterize the operational semantics via single-hole evaluation contexts (leftmost-innermost CBV vs. leftmost-outermost non-constructor lazy). Never apply symbolic rewrites directly to overlapping sequential pattern rules under partial data.

### Mechanics / Algorithms / Formalisms

#### 1. Disciplined Constructor Term-Rewriting System (TRS) IR
A clean transformation IR partitions symbols into three pairwise disjoint sets:
- `F`: defined function symbols (`f, g, h, ...`)
- `C`: data constructors (`Nil, Cons, Zero, Succ, Leaf, Node, ...`)
- `V`: pattern variables (`x, y, z, ...`)
with `F ∩ C = F ∩ V = C ∩ V = ∅`.

Every rewrite rule `L -> R` in a program `P` must obey four structural invariants:
1. **Constructor-based LHS:** `L = f(p_1, ..., p_n)` where `f ∈ F` and each `p_i` is a pattern built strictly from constructors `C` and variables `V` (no nested function calls in patterns).
2. **RHS variable containment:** `Vars(R) ⊆ Vars(L)` (no unbound free variables invented on the RHS).
3. **Left-linearity:** Every variable in `Vars(L)` occurs *at most once* in `L`. (Rules like `eq(x, x) -> True` are forbidden; equality checks must be explicit functions so pattern matching never hides arbitrary value comparisons under partial data.)
4. **Non-overlapping (orthogonality):** No two distinct rules `L_1 -> R_1` and `L_2 -> R_2` have a common instance (there is no substitution `θ` such that `θ(L_1) = θ(L_2)`).

Because every constructor TRS that is left-linear and non-overlapping is **orthogonal**, it satisfies the Church-Rosser (**confluence**) property: if a term reduces to a normal form, that normal form is unique regardless of reduction order.

#### 2. Eliminating Overlapping Sequential Rules Before Transformation
Source languages (ML, Haskell, Rust `match`) allow overlapping top-to-bottom patterns with catch-all wildcards:
```text
-- UNSAFE for symbolic rewriting (overlapping rules!):
isZero(0) -> True
isZero(x) -> False     -- overlaps with isZero(0) under substitution {x := 0}!
```
Under partial data `isZero(n)` where `n` is unknown, a naive rewriter might fire the second rule (`isZero(n) -> False`) before knowing whether `n = 0`, corrupting semantics.

**Fix:** Compile overlapping matches into disjoint constructor rules (via decision-tree compilation) before running any symbolic rewrite:
```text
-- SAFE orthogonal rules (non-overlapping):
isZero(Zero)    -> True
isZero(Succ(n)) -> False
```

#### 3. Parameterizing Evaluation Order via Single-Hole Evaluation Contexts
A **single-hole context** `E[·]` is a term with exactly one hole `[·]`. Writing `t = E[r]` pinpoints the unique redex `r` chosen as the next reduction step (*attention point*). Two context grammars cleanly separate strict and lazy semantics over the exact same rewrite rules:

```text
Values (constructor normal forms):
  v ::= c(v_1, ..., v_k)

1. Call-by-Value (CBV — leftmost-innermost):
   E_cbv ::= [·]
           | c(v_1, ..., v_{i-1}, E_cbv, t_{i+1}, ..., t_k)
           | f(v_1, ..., v_{i-1}, E_cbv, t_{i+1}, ..., t_n)
   Redex rule:  E_cbv[θ(L)]  ==>  E_cbv[θ(R)]   ONLY when every arg of θ(L) is a value v!

2. Lazy Evaluation (leftmost-outermost non-constructor, call-by-need in practice):
   E_lazy ::= [·]
            | f(t_1, ..., E_lazy, ..., t_n)   -- ONLY in argument positions demanded by f's patterns
   (Constructors NEVER contain a lazy top-level evaluation hole when computing WHNF;
    demand stops at the outermost constructor c(...).)
   Redex rule:  E_lazy[θ(L)]  ==>  E_lazy[θ(R)]  as soon as outermost constructors of θ(L) match L.
```

#### 4. Why Evaluation Context Choice Governs Termination on Infinite Pipelines
Consider the classic infinite producer-consumer pipeline:
```text
ones               -> Cons(1, ones)
take(Zero, xs)     -> Nil
take(Succ(n), Cons(x, xs)) -> Cons(x, take(n, xs))
```
- Under `E_cbv` (leftmost-innermost): `take(Succ(Zero), ones)` must first reduce `ones` to a finite value — **diverges forever**.
- Under `E_lazy` (outermost non-constructor): `take(Succ(Zero), ones)` demands only the head constructor of `ones`, yielding `Cons(1, ones)`, matches `take`, emits `Cons(1, take(Zero, ones))`, and then `take(Zero, ones) -> Nil` — **terminates with `Cons(1, Nil)`**.

Confluence guarantees that *if* CBV terminates, lazy evaluation produces the exact same value; conversely, lazy evaluation is strictly more normalizing, so a transformation sound under `E_lazy` can silently break termination (or vice versa) if applied to a `E_cbv` runtime.

### Failure Modes & Traps
1. **Transforming overlapping sequential patterns under partial data:** Firing a fallback/wildcard rule when an earlier pattern's argument is merely unknown (dynamic) instead of provably mismatched silently produces wrong answers. *Guard:* Run pattern-overlap compilation (disjoint decision trees) as a mandatory pre-pass before any symbolic evaluator, deforester, or e-graph rewriter.
2. **Evaluation-order mismatch (lazy rewrites applied to CBV languages or vice versa):** Unfolding/fusing under lazy assumptions in a strict language can discard diverging or side-effecting subterms; applying CBV argument reduction to lazy pipelines causes infinite loops on codata/streams. *Guard:* Encode the target language's exact evaluation context (`E_cbv` vs `E_lazy`) into the rewrite engine's redex-selection and side-effect/strictness guards.
3. **Non-linear LHS patterns (`f(x, x) -> ...`):** Repeated pattern variables implicitly require full deep structural equality, which cannot be decided on partially known terms and breaks confluence/matching modularity. *Guard:* Reject non-linear LHS rules in the IR; desugar them into explicit `eq(x, y)` boolean tests in the RHS.

### Modern Engineering Mapping
- **Equality Saturation & E-Graph Optimizers (`egg`, `egglog`, Cranelift ISLE):** Require clean, orthogonal/confluent constructor rewrite systems with explicit legality guards so rewrite order cannot corrupt semantics; ISLE compiles overlapping instruction-selection rules into disjoint deterministic decision trees.
- **MLIR Pattern Rewriting (PDL / DRR):** Expresses algebraic and fusion rewrites over typed SSA constructor/op terms with explicit operand constraints.
- **Haskell / OCaml / Rust Pattern-Match Compilers:** Compile nested, overlapping `match`/`case` expressions into minimal non-overlapping decision trees (`h`/`g` style) prior to optimization.
- **Lazy vs. Strict Pipeline Frameworks:** Rust `Iterator` / Java `Stream` / Rx observables explicitly encode outermost pull-driven (`E_lazy`) demand so `.take(10)` over infinite generators terminates, contrasting with eager array chains (`E_cbv`).

---

## `pe-093` — Rank #93 | Tier B | Score 66.0: Online Partial Evaluation Realized as Automated Fold/Unfold

- **Citations:** Ch 17, §17.3 (*Partial Evaluation as Fold/Unfold*), pp. 355–358 — Neil D. Jones, Carsten K. Gomard & Peter Sestoft (1993).

### Rule
When building a compact rewrite-based online partial evaluator over an AST or term-rewriting IR, implement it as a `Pending`/`Out` memoizing fold/unfold loop where `Make_new` specializes functions on all ground (static) arguments whenever dynamic arguments block rule matching, and add explicit termination guards (whistle/depth bound/generalization) plus `let`-binding/sharing for non-linear residual arguments to avoid code explosion and work duplication. Never substitute non-ground residual terms blindly into multi-use RHS occurrences.

### Mechanics / Algorithms / Formalisms

#### 1. Compact Online PE as Automated Fold/Unfold (`Pending`, `Out`, `T[[ ]]`, `Make_new`)
Ch 17 §17.3 demonstrates that an entire online partial evaluator for a CBV left-linear non-overlapping constructor TRS fits in ~30 lines of deterministic fold/unfold logic:

```python
# Input:  Pgm = list of left-linear non-overlapping rules (L -> R)
#         goal = initial call f(t_1, ..., t_n) with mix of ground & dynamic args
# State:
#   Pending : map[CallPattern -> NewFuncName]   # memoized specialized functions
#   Done    : set[CallPattern]                  # already expanded in Out
#   Out     : list[Rule]                        # residual specialized program

def online_pe(Pgm, goal):
    Pending = {}
    Done = set()
    Out = []
    entry_rhs = T(goal, Pgm, Pending)

    while exists (L_new -> R_pat) in Pending_entries(Pending) not in Done:
        Done.add(L_new)
        # Instantiation completeness loop:
        # For every source rule (L -> R) in Pgm that unifies with R_pat
        # (i.e., exists mgu (theta, theta') such that theta(L) == theta'(R_pat)):
        for (L -> R) in Pgm:
            mgu = unify(L, R_pat)
            if mgu is not None:
                theta, theta_prime = mgu
                # Instantiate LHS with theta' and transform unfolded RHS theta(R)
                res_lhs = apply_subst(theta_prime, L_new)
                res_rhs = T(apply_subst(theta, R), Pgm, Pending)
                Out.append(Rule(res_lhs, res_rhs))
    return entry_rhs, Out

def T(term, Pgm, Pending):
    if is_var(term):
        return term
    if is_constructor(term):
        # CBV: reduce all constructor arguments first
        return Constructor(term.tag, [T(a, Pgm, Pending) for a in term.args])
    if is_call(term):
        # CBV leftmost-innermost: reduce all arguments before dispatching f
        red_args = [T(a, Pgm, Pending) for a in term.args]
        call = Call(term.fn, red_args)

        # Case 1 (Unfold): a rule L -> R in Pgm directly matches `call`
        for (L -> R) in Pgm:
            theta = match_pattern(L, call)
            if theta is not None:
                return T(apply_subst(theta, R), Pgm, Pending)

        # Case 2 (Fold / Residualize): dynamic data blocks static rule match
        return Make_new(call, Pending)

def Make_new(call, Pending):
    # Ground-argument projection:
    # Keep ground (fully static) arguments fixed inside the specialized key;
    # replace every non-ground (dynamic) argument with a fresh residual variable w_i.
    pattern_args = []
    residual_actuals = []
    fresh_vars = []
    for a in call.args:
        if is_ground(a):
            pattern_args.append(a)                 # baked into specialization key
        else:
            w = fresh_var()
            pattern_args.append(w)                 # abstracted in pattern
            fresh_vars.append(w)
            residual_actuals.append(a)             # passed at runtime

    R_pat = Call(call.fn, pattern_args)            # e.g., f(GroundVal, w1, w2)
    canon_pat = alpha_canonicalize(R_pat)
    if canon_pat not in Pending:
        f_new = fresh_func_name(call.fn)
        Pending[canon_pat] = (Call(f_new, fresh_vars), canon_pat)
    f_new = Pending[canon_pat][0].fn
    return Call(f_new, residual_actuals)           # folds immediately if seen before!
```

#### 2. Key Properties of This Realization
- **Automatic Productive-Progress Folding:** Because `Pending` only gets queried on calls whose static arguments did not match a rule (and `Out` expands each `R_pat` by unifying with `L -> R in Pgm` and unfolding `theta(R)`), `Fold` never creates the trivial `f(x) -> f(x)` backward-fold loop of unconstrained Burstall-Darlington.
- **Instantiation Completeness (`∀ L -> R ∈ Pgm` with `θ(L) = θ'(R')`):** Unifying the partially ground pattern `R_pat` against every rule of `call.fn` in `Pgm` automatically prunes unreachable branches (rules whose static patterns conflict with ground args fail unification and are omitted!) while preserving every dynamically reachable clause.
- **Ground-Argument Projection:** Ground arguments are absorbed into `f_new`'s identity (arity reduction), while non-ground subterms remain runtime arguments passed to `f_new(...)`.

#### 3. Hardening the 30-Line Core for Production Use
Because this compact core omits offline BTA and let-insertion, production implementations must wrap it with two mandatory guards:
1. **Termination guard in `Make_new` and `T`:** Bound ground-argument growth (e.g., whistle / homeomorphic embedding / max static term depth) and generalize growing ground arguments into fresh residual variables (`w_i`), plus limit static unfolding steps to prevent divergence on non-terminating ground subterms.
2. **Sharing (`let`-insertion) in `T`:** Before substituting a non-ground `theta(x)` into an RHS `R` where `x` occurs more than once, emit `let v = theta(x) in ...` (or restrict unfolding to right-linear rules / atomic `theta(x)`).

### Failure Modes & Traps
1. **CBV termination increase on unused dynamic arguments:** If rule `g(x, y) -> x` matches `g(StaticVal, diverging_call(d))` after `T` fails to preserve strict evaluation of `y` (or if unfolding skips evaluating non-ground arguments), the residual program terminates where the CBV original diverged. *Guard:* Either evaluate/residualize all CBV arguments via `let`-bindings before discarding unused ones, or document strictness relaxation explicitly.
2. **Infinite `Pending` growth / ground-term divergence:** Accumulating static parameters (e.g., an incrementing counter `f(n + 1, d)` or growing list `f(Cons(x, acc), d)`) produce infinitely many distinct ground keys in `Pending`, or a diverging ground subexpression hangs `T` at specialization time. *Guard:* Add online generalization/whistle guards on `Make_new` keys (see [unfolding-and-termination-safety](../../unfolding-and-termination-safety/SKILL.md)).
3. **Dynamic work duplication via non-linear RHS substitution:** Substituting a dynamic call `expensive(d)` into `sq(x) -> mul(x, x)` duplicates `expensive(d)` into `mul(expensive(d), expensive(d))`, potentially causing exponential slowdown. *Guard:* Check RHS variable occurrence count before unfolding; if `count(x, R) > 1` and `theta(x)` is non-atomic (not a variable or small constant), bind `let tmp = theta(x)` instead of substituting.

### Modern Engineering Mapping
- **Domain-Specific AST Specializers:** Clean blueprint for 30–100 line online specializers in template compilers, JSON/YAML policy evaluators, regex/glob matchers, and symbolic SQL/filter predicate compilers where building a full offline BTA is overkill.
- **Partial Evaluation in Rule Engines & Policy Engines (OPA/Rego partial eval):** Directly mirrors instantiating rule clauses against known context data (`theta(L) = theta'(R')`), pruning conflicting clauses, and emitting residual rules over unknown request attributes.
- **Query/Expression Constant Folders with Memoized Specialization:** Symbolic evaluators in query planners and shader/DSL compilers that memoize specialized helper functions per static argument signature.
