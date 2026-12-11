# Unfolding & Duplication Guards

> Back to [SKILL.md](../SKILL.md)
>
> **Primary Source:** Jones, Neil D., Carsten K. Gomard, and Peter Sestoft. *Partial Evaluation and Automatic Program Generation*. Prentice Hall International, 1993 (ISBN 0-13-020249-5). Chapter 10 mechanisms are based on **Similix** by **Anders Bondorf** and **Olivier Danvy**.
>
> **Covered Items:** `pe-003` (S), `pe-015` (S), `pe-054` (A), `pe-057` (A), `pe-059` (A)

This reference provides the exact formalisms, algorithms, and soundness guards for unfolding function calls without triggering infinite unfolding, exponential work blowup, or side-effect/strictness corruption.

---

## `pe-003` — Rank #3 | Tier S | Score 100.0 | Call Unfolding Hazards: Infinite Unfolding, Exponential Computation Duplication, and Side Effects

- **Citations:** Ch 5, §§5.5.1–5.5.3, pp. 118–120 — Jones, Gomard & Sestoft (1993)

### Rule
Before unfolding any call `f(e_1, ..., e_n)` that carries dynamic arguments, verify both **unfolding termination** (either outside dynamic control or via a strictly decreasing well-founded static argument) and **linearity/purity** (count dynamic-parameter occurrences using `max` across static conditionals and `sum` across dynamic conditionals; never duplicate, reorder, or discard non-trivial, potentially diverging, or effectful arguments).

### Mechanics / Algorithms / Formalisms

Unfolding a function call substitutes actual argument expressions for formal parameters, which is strictly more hazardous than flowchart jump compression (where control jumps carry no unevaluated expression trees). Four independent hazards must be neutralized:

1. **Hazard 1 — Infinite Unfolding (Termination under Dynamic Control)**
   Unfolding a recursive call governed by a dynamic condition never terminates because specialization speculatively explores both arms:
   ```text
   -- Dynamic condition x = 0: unfolding f(x - 1) loops forever
   f(x) = if_d (x = 0) then 1 else x * f(x - 1)
   ```
   *Guard options:*
   - **Dynamic-conditional cut-point rule:** Refuse to unfold calls inside `if_d` branches (or lift `if_d` into a residual specialization point).
   - **Sestoft's well-founded static-decrease criterion:** Allow unfolding a call even under dynamic control only if at least one static parameter strictly decreases in a well-founded order (e.g., structural subterm of a static AST/list, or natural number `n - 1` bounded below by `0`).

2. **Hazard 2 — Exponential Computation Duplication (`O(n) -> O(2^n)`)**
   Substituting a non-trivial dynamic call into a parameter referenced more than once multiplies runtime work at every recursion level:
   ```text
   -- Original: O(n) calls to f
   f(n) = if_d (n = 0) then 1 else g(f(n - 1))
   g(m) = m + m

   -- Unfolding g(f(n - 1)) without binding m:
   f(n) = if_d (n = 0) then 1 else f(n - 1) + f(n - 1)   -- Now O(2^n)!
   ```
   *Binding-time-aware occurrence counting (`occ(x, e)`):*
   ```text
   occ(x, y)                     = 1  if x == y else 0
   occ(x, c)                     = 0
   occ(x, if_s e1 e2 e3)         = occ(x, e1) + max(occ(x, e2), occ(x, e3))
   occ(x, if_d e1 e2 e3)         = occ(x, e1) + occ(x, e2) + occ(x, e3)
   occ(x, op_d(e1, ..., ek))     = sum_{i=1..k} occ(x, ei)
   occ(x, cons_d(e1, e2))        = occ(x, e1) + occ(x, e2)
   occ(x, call_d(f, e1..ek))     = sum_{i=1..k} occ(x, ei)
   ```
   A parameter `x` is **non-duplicable** (safe for direct substitution of pure expressions) only if `occ(x, body) <= 1`.

3. **Hazard 3 — Effect Duplication, Reordering, or Erasure (Impure Languages)**
   In a language with I/O, exceptions, or mutable state, substituting `e_i` into `body` changes observable behavior if:
   - `occ(x_i, body) > 1` (executes side effects multiple times),
   - `occ(x_i, body) == 0` (drops side effects), or
   - `body` evaluates `x_2` before `x_1`, or moves `e_i` across an effectful barrier (reorders effects).

4. **Hazard 4 — Call-by-Value Divergence Alteration**
   In a strict (CBV) language, discarding an unused dynamic argument `e_i` (`occ(x_i, body) == 0`) where `[[e_i]] = ⊥` transforms a diverging call `f(loop())` into a terminating residual value—violating exact semantic equivalence (`pe-062`, `pe-083`).

### Failure Modes & Traps
- **Micro-helper blowup:** Unfolding a tiny 1-line function `g(m) = m + m` at a recursive site silently converts `O(n)` runtime into `O(2^n)` without looking dangerous locally.
- **Wrong conditional combiner:** Summing occurrences across `if_s` over-counts (blocking safe specialization because only one branch survives), while taking `max` across `if_d` under-counts (emitting duplicated residual code across both surviving arms).
- **Silent strictness violation:** Dropping an unused dynamic argument in a CBV language changes termination or hides runtime exceptions/side effects.

### Modern Engineering Mapping
- **Compilers & JITs:** LLVM/V8/HotSpot/GHC inliner safety checks (work duplication, effect barriers, cold/hot duplication budgets).
- **Macro systems:** Hygiene and single-evaluation traps in C preprocessor macros and Rust/Lisp macros (`let` binding macro arguments before expansion).
- **SQL query engines:** CTE (`WITH`) inlining vs. materialization heuristics—inlining a non-deterministic, volatile, or expensive multi-referenced CTE repeats work or mutates state multiple times.

---

## `pe-015` — Rank #15 | Tier S | Score 96.0 | Decoupling Work Duplication from Call Unfolding via Pre-Specialization Let-Insertion & Occurrence Counting

- **Citations:**
  - Ch 5, §5.5.4, pp. 120–121 — Jones, Gomard & Sestoft (1993)
  - Ch 10, §§10.1.4 & 10.3, pp. 208, 215–216 — Jones, Gomard & Sestoft (1993; based on Similix by Anders Bondorf & Olivier Danvy)

### Rule
Decouple work-duplication and side-effect safety from call-unfolding control by inserting strict identity `let`-bindings around callee bodies before specialization and running **post-BTA** occurrence counting that marks static or single-use pure bindings unfoldable (`let_s`) while keeping multi-use, unused-diverging, or effectful dynamic bindings residual (`let_d`); never drop an unused dynamic binding unless purity and termination are proved.

### Mechanics / Algorithms / Formalisms

Coupling duplication checks directly to call unfolding creates a false dilemma: if `f(s, d)` uses `d` twice, refusing to unfold `f` also forfeits folding all static computations depending on `s`. Similix resolves this by splitting the problem into two orthogonal passes:

#### Pass 1: Pre-Specialization Identity Let-Insertion (ANF Boundary)
Before BTA and specialization, rewrite every user function and lambda definition so every formal parameter is rebound once at entry:
```scheme
;; Original
(define (f x1 x2) body)

;; After identity let-insertion (each parameter is syntactically single-use at the call interface)
(define (f x1 x2)
  (let ((x1' x1)
        (x2' x2))
    body[x1 := x1', x2 := x2']))
```
Because `x1` and `x2` now appear **exactly once** in the outer `let` headers (and in argument-evaluation order), unfolding `(call_s f e1 e2)` can NEVER duplicate, reorder, or drop `e1` or `e2`: it simply produces `(let ((x1' e1) (x2' e2)) body')`.

#### Pass 2: Termination-Preserving Direct-Style `let` BTA
In direct style under call-by-value, a `let`-expression's binding time must account for possible non-termination or side effects in the bound expression `e1`:
```text
B_e[[ (let (x e1) e2) ]] = B_e[[ e1 ]] ⊔ B_e[[ e2 ]]
```
If `e1` is dynamic (`D`) and `e2` is static (`S`) with `x` unused in `e2`, `B_e[[e1]] ⊔ B_e[[e2]] = D ⊔ S = D`. Keeping the `let` residual guarantees `e1` is still evaluated for its termination/effects. (If `e1` is statically proved pure and terminating—e.g., an atom or pure primitive on atoms—an optimization pass may drop an unused binding.)

#### Pass 3: Post-BTA Occurrence Counting (`let_s` vs. `let_d`)
Run occurrence counting **after** BTA (so dead static branches are pruned and `if_s` vs. `if_d` are distinguished):
```text
Classify (let (x e1) e2):
  if B_e[[e1]] == S:
      mark let_s  (evaluate e1 statically; bind x in static env)
  else (B_e[[e1]] == D):
      let k = post_bta_occ(x, e2)
      if k == 1 and safe_to_move_across_effects(e1, x, e2):
          mark let_s  (beta-reduce / substitute reduced residual e1 directly into single use)
      else if k == 0 and pure_and_terminating(e1):
          mark let_s  (safely eliminate dead pure binding)
      else:
          mark let_d  (emit residual (let (x_fresh <reduced e1>) <reduced e2>))
```

*Previewed counterpart in Ch 5 §5.5.4:* Dynamic conditionals can similarly be lifted out to specialization points `(if_d e1 e2 e3) -> (call_d h free_vars)` so specialization cut-points live outside the test rather than duplicating the test inside branches (developed fully in `pe-057`).

### Failure Modes & Traps
- **Pre-BTA occurrence counting:** Counting occurrences before BTA sees dead static branches as live, inflating counts and leaving unnecessary `let_d` wrappers.
- **Naive `B_e[[(let (x e1) e2)]] = B_e[[e2]]`:** Silently discards dynamic `e1` when `x` is unused and `e2` is static, turning diverging/effectful programs into terminating pure ones.
- **Coupling unfolding to parameter-use counts:** Refusing to unfold `f(s, d)` when `d` is used twice throws away static specialization of `s` even though a single residual `let` would have preserved both work and specialization.
- **Unconditional residual `let` bloat:** Emitting `let_d` for every dynamic variable even when `e1` is a trivial variable/constant clutters residual code unless `let_s` cleanup or triviality checks are applied.
- **Branch-interior cut-points:** Placing specialization points inside `if_d` arms instead of wrapping the `if_d` itself duplicates the conditional test across static contexts.

### Modern Engineering Mapping
- **GHC Core Inliner:** Runs a dedicated occurrence analyzer classifying binders as `Dead`, `Once`, `OnceInLam`, or `Many` before deciding beta-reduction vs. residual `let`.
- **Multi-stage programming (LMS, MetaOCaml, AnyDSL):** Uses ANF conversion and explicit `let`-insertion to guarantee code generation never duplicates dynamic computations or reorders effects.
- **LLVM / Rust MIR inliners:** Bind effectful or multi-use call arguments into SSA temporaries prior to body substitution.

---

## `pe-054` — Rank #54 | Tier A | Score 79.0 | Congruence-Checked Annotation, Dynamic-Branch Unfolding Cutoff & Static-If Max-Occurrence Counting

- **Citations:** Appendix A, §A.3 (`annotate.ss`), pp. 384–386 — Jones, Gomard & Sestoft (1993)

### Rule
When lowering a plain program and a BTA division into a two-level annotated program, enforce three invariants simultaneously: (1) propagate an unfolding flag `unf := unf && static(cond)` into conditional arms to block unfolding under dynamic control, (2) count dynamic-parameter occurrences using branchwise `max` across `if_s` and additive `sum` across `if_d`, and (3) validate division congruence at every call site via `getleast` while inserting explicit `lift` at every `S -> D` value boundary.

### Mechanics / Algorithms / Formalisms

The reference Scheme0 annotator (`annotate.ss`) translates `(program, polyvariant-division)` into two-level ASTs (`ifs`/`ifd`, `calls`/`calld`, `ops`/`opd`, `lift`). Three concrete rules make it sound and precise:

#### 1. Congruence Verification (`getleast`) & Explicit `lift` Insertion
Suppose a polyvariant division maps each function `f` to a set of binding-time patterns (`sdpatterns`) ordered by `sdpattern-leq` (`S <= D` pointwise). At every call site `(call f e1 ... en)`:
```scheme
;; Determine actual argument binding times: bt_args = [be(e1), ..., be(en)]
;; Find least pattern p in division(f) such that bt_args <= p (pointwise S <= D).
pattern = getleast(bt_args, division(f))
if pattern == NOT_FOUND:
    abort("Incongruent division at call to " + f)

;; For every argument i where bt_args[i] == S and pattern[i] == D:
;; wrap annotated argument in (lift ae_i)
```
Similarly, for a static conditional `(if e1 e2 e3)` with `be(e1) == S`:
- If `be(e2) == S` and `be(e3) == D`, wrap `e2` as `(lift ae2)` so the whole `ifs` uniformly yields `D`.
- If `be(e2) == D` and `be(e3) == S`, wrap `e3` as `(lift ae3)`.

#### 2. Dynamic-Branch Unfolding Cutoff (`unf`)
Thread a boolean flag `unf` top-down through annotation (starting `#t` at each function body):
```scheme
annotate_if(e1, e2, e3, env, unf):
  ae1 = annotate(e1, env, unf)
  if static?(ae1):
      ;; Static test: preserve current unf permission into both branches
      ae2 = annotate(e2, env, unf)
      ae3 = annotate(e3, env, unf)
      return make_ifs_with_lifts(ae1, ae2, ae3)
  else:
      ;; Dynamic test: shut off unfolding in both branches!
      ae2 = annotate(e2, env, #f)
      ae3 = annotate(e3, env, #f)
      return (ifd ae1 ae2 ae3)
```
At a call `(call f e1 ... en)`:
- If all parameters in `pattern` are `S` (zero dynamic arguments), the call is pure static evaluation (`calls`), unaffected by dynamic control-flow specialization cycles (assuming static termination).
- If `pattern` has dynamic arguments, annotate as `calls` **only if** `unf == #t` (and duplication/safety criteria hold); otherwise annotate as residual `calld`.

#### 3. Binding-Time-Aware Occurrence Counting (`maxoccs` vs. Sum)
Compute an occurrence vector over dynamic formal parameters:
```scheme
count(e, dyn_params, be):
  case e of
    var(v)          -> unit_vec(v) if v in dyn_params else zero_vec
    const(_)        -> zero_vec
    if(e1, e2, e3)  ->
      c1 = count(e1, dyn_params, be)
      c2 = count(e2, dyn_params, be)
      c3 = count(e3, dyn_params, be)
      if be(e1) == S:
          return vec_add(c1, vec_max(c2, c3))   ;; maxoccs: only 1 branch survives
      else:
          return vec_add(c1, vec_add(c2, c3))   ;; sum: both branches survive
    op(_, args)     -> fold(vec_add, zero_vec, map(count, args))
    call(_, args)   -> fold(vec_add, zero_vec, map(count, args))
```
A dynamic parameter `x` is marked duplicable iff `count(body)[x] >= 2`.

### Failure Modes & Traps
- **Summing across `if_s`:** Marks `x` as duplicated (`1 + 1 = 2`) in `(ifs s (f x) (g x))`, unnecessarily blocking safe unfolding even though only one branch will exist in residual code.
- **Forgetting `unf := #f` inside `ifd`:** Allows recursive `calls` inside dynamic conditionals to unfold infinitely during specialization.
- **Missing `lift` on asymmetric `ifs` arms:** Produces a stage/type mismatch when specialization takes the static branch of an `ifs` whose sibling branch is dynamic and the enclosing context expects residual syntax (`Code`).
- **Skipping `getleast` validation:** Silently accepts an incongruent division, causing the specializer to crash at specialization time when a dynamic value arrives where a static value was expected.

### Modern Engineering Mapping
- **Compiler inliners (LLVM, GHC):** Branch-aware occurrence analysis distinguishing mutually exclusive branches and enforcing loop/branch-depth inlining cutoffs.
- **Staged metaprogramming typecheckers (MetaOCaml, Scala 3 Quotes):** Automatic cross-stage persistence (`lift`) insertion and stage-consistency verification at `S -> D` boundaries.

---

## `pe-057` — Rank #57 | Tier A | Score 79.0 | On-the-Fly Call Unfolding via Specialization Points at Dynamic Conditionals & Lambdas + Safe Post-Unfolding

- **Citations:**
  - Ch 10, §10.4, p. 217 — Jones, Gomard & Sestoft (1993; based on Similix by Anders Bondorf & Olivier Danvy)
  - Ch 5, §5.5.4 (preview of dynamic-conditional lifting), pp. 120–121 — Jones, Gomard & Sestoft (1993)

### Rule
When automating call unfolding in a higher-order partial evaluator, insert mandatory specialization-point functions (`sp-functions`) around **both** every dynamic conditional (`if_d`) **and** every dynamic lambda (`lambda_d`), unfold all other user function calls unconditionally on the fly, and eliminate wrapper bloat via a post-pass that unfolds only single-caller non-goal residual functions.

### Mechanics / Algorithms / Formalisms

#### Step 1: Mandatory `sp-function` Insertion (`if_d` AND `lambda_d`)
After BTA, rewrite every dynamic conditional and every dynamic lambda expression into a call to a fresh top-level specialization-point function parameterized by the expression's free variables `(v_1, ..., v_k)`:
```scheme
;; Dynamic conditional -> sp-function
(if_d e1 e2 e3)
  ==>  (call_d sp_if_17 v1 ... vk)
;; where:
(define (sp_if_17 v1 ... vk) (if_d e1 e2 e3))

;; Dynamic lambda -> sp-function (ESSENTIAL in higher-order languages!)
(lambda_d (x) body)
  ==>  (call_d sp_lam_23 v1 ... vk)
;; where:
(define (sp_lam_23 v1 ... vk) (lambda_d (x) body))
```
**Why `lambda_d` is mandatory (Exercise 10.4):** In higher-order functional languages, both branching and recursion can be encoded without a single `if` expression using Church booleans (`true = λt.λf.t`, `false = λt.λf.f`) and the `Y` combinator (`pe-083`). Without specialization points at `lambda_d`, a specializer that only cuts at `if_d` unfolds dynamic higher-order recursion infinitely.

#### Step 2: Uniform On-the-Fly Unfolding Policy
Once `sp-functions` are inserted (and identity `let`-insertion from `pe-015` protects against duplication):
- **Residualize (`call_d`):** Calls to the `goal` function and calls to all `sp-functions`.
- **Unfold unconditionally (`call_s`):** All calls to original user-defined functions.

Every dynamically controlled loop must pass through either a dynamic conditional or a dynamic lambda, so it hits a `call_d` specialization point and enters the memoization cache instead of unfolding forever.

#### Step 3: Guaranteed-Terminating Post-Unfolding Pass
Inserting `sp-functions` everywhere introduces trivial single-use wrapper functions in the residual program. A post-processing pass cleans them up safely:
```text
Post-Unfolding Rule:
  Repeat until fixpoint:
    Pick any residual function f != goal such that
      total_call_sites(f) == 1   (and f does not call itself directly)
    Inline f at its unique call site and delete f.
```
**Graph-Theoretic Termination Proof:**
Consider any directed cycle `C` in the residual call graph. Because every reachable function is reachable from `goal`, either:
1. `goal ∈ C` — then `goal` is never unfolded, so `C` cannot shrink to a self-loop via post-unfolding; or
2. `goal ∉ C` — then some entry node `h ∈ C` must have at least one incoming edge from outside `C` (on a path from `goal`) AND at least one incoming edge from inside `C`, giving `in_degree(h) >= 2`. Thus `h` has at least two call sites and is never post-unfolded!

Therefore, no cycle can ever be collapsed completely, and every post-unfolding step strictly reduces the number of residual functions—guaranteeing termination and preventing code blowup (since inlining a single-call-site function never duplicates its body).

### Failure Modes & Traps
- **Cutting only at `if_d` in a higher-order language:** Diverges on Church-encoded conditionals or `Y`-combinator/continuation-based recursion that loops through `lambda_d` without an explicit `if_d`.
- **Post-unfolding `goal` or functions with `>= 2` callers:** Breaks the cycle-entry invariant—either looping forever on mutually recursive residual functions or causing exponential residual code blowup.
- **Confusing dynamic-loop safety with static-loop safety:** `sp-functions` prevent infinite unfolding under *dynamic* control; a purely *static* infinite loop (`f(n) = f(n)` with no dynamic guard) will still diverge during specialization.

### Modern Engineering Mapping
- **Tracing & partial-evaluating JITs (Graal/Truffle, PyPy):** Loop-header and closure-boundary safepoints/compilation boundaries paired with single-use inline cleanup.
- **Optimizing compiler inliners (LLVM, GHC, MLton):** Guaranteed-terminating "inline-once" passes that inline all private functions with exactly one static call site without needing heuristic fuel.

---

## `pe-059` — Rank #59 | Tier A | Score 79.0 | Self-Applicable Functional Worklist Specializer & Two-Stage Hybrid Online-Variable-Test Unfolding

- **Citations:**
  - Ch 5, §§5.5.5–5.5.6, pp. 121–123 — Jones, Gomard & Sestoft (1993)
  - Appendix A, §A.3 (`spec.ss`), pp. 386–388 — Jones, Gomard & Sestoft (1993)

### Rule
Drive polyvariant functional specialization with a `pending`/`marked` worklist over `(annotated-func-name, static-values)` while keeping host set/AST utilities (`diff`, `successors`, `nodup`, `evalbase`) opaque for compact self-application; when unfolding without `let`-insertion, re-verify `nodup` **online** after reducing dynamic arguments so multi-use parameters only unfold when their reduced residual expression is an atomic variable/constant.

### Mechanics / Algorithms / Formalisms

#### 1. Polyvariant Functional Worklist Closure (`spec.ss`)
The Scheme0 specializer maintains two lists of specialized function keys `fvs = (f_ann . vs)` where `f_ann` identifies a function + `sdpattern` and `vs` is its tuple of static argument values:
```scheme
;; Top-level worklist loop
complete(pending, marked, prog):
  if null?(pending):
      return []
  fvs       = car(pending)
  rest_pend = cdr(pending)
  newmarked = cons(fvs, marked)         ;; Mark BEFORE collecting successors!

  ;; Specialize body of fvs -> residual expression evs
  evs = reduce(body(fvs), static_env(fvs), dyn_params(fvs), prog)

  ;; Extract all residual (calld f_ann' vs') targets referenced in evs
  succs      = successors(evs)
  newpending = append(diff(succs, newmarked), rest_pend)

  return cons(make_residual_def(fvs, dyn_params(fvs), evs),
              complete(newpending, newmarked, prog))
```
Crucial self-application detail: `diff`, `successors`, `nodup`, and `evalbase` are treated as **opaque host base primitives** (`ops`), NOT unfolded as Scheme0 user functions. Inlining them during the 2nd/3rd Futamura projection (`mix(mix, int)` / `mix(mix, mix)`) massively bloats the generated compiler/cogen with specialized list-set manipulation code.

#### 2. Two-Stage Hybrid Offline/Online Unfolding Guard (`docalls` + `nodup`)
When a specializer does not use Similix's `let`-insertion (`pe-015`), an offline occurrence check alone is **unsound** against chained unfolding:
```scheme
;; Suppose g(m) = m + m (m is duplicable: occ >= 2)
;; And h(w) calls g(w)  -- syntactically w looks like a harmless variable!
;; But if caller calls h((cons v v)) and h is unfolded first:
;;   w is now bound to the compound residual expression (cons v v)!
;;   Unfolding g(w) blindly produces (cons v v) + (cons v v) -> DUPLICATION!
```
**Solution (Fig. 5.9 & `spec.ss` `docalls`):** Combine offline `calls` annotation with an **online** post-reduction triviality test:
```scheme
docalls(f_ann, s_args, d_args, env, prog):
  vs   = reduce*(s_args, env, prog)     ;; static values
  ed's = reduce*(d_args, env, prog)     ;; reduced residual dynamic expressions

  ;; Online nodup check on REDUCED dynamic arguments!
  ;; duplicable_flags come from offline count/maxoccs analysis (pe-054)
  if nodup(ed's, duplicable_flags(f_ann)):
      ;; Safe to unfold: every duplicable param received an atom/variable
      return reduce(body(f_ann), bind(params(f_ann), vs, ed's), prog)
  else:
      ;; Fallback to residual call without duplicating work!
      return (calld (f_ann . vs) ed's)

nodup(reduced_args, dup_flags):
  forall (arg, is_dup) in zip(reduced_args, dup_flags):
      if is_dup and not (is_var(arg) or is_const(arg)):
          return #f
  return #t
```

### Failure Modes & Traps
- **Purely offline `nodup` check:** Checks whether the *source* argument is a syntactic variable `w`, missing chained unfoldings where `w` resolves to a compound expression like `(cons v v)` or `(f x)`.
- **Unconditional `calls` unfolding in the two-stage strategy:** Ignores the online fallback to `calld`, causing exponential work/code duplication whenever a duplicable parameter receives a non-atomic residual expression.
- **Filtering `successors` against `marked` instead of `newmarked`:** Omits the currently generating key `fvs`, causing self-recursive residual functions to re-enqueue themselves infinitely.
- **Self-specializing host utilities:** Exposing `diff`/`successors`/`nodup` as unfoldable user code during self-application bloats generated compilers and `cogen` without improving target code speed.

### Modern Engineering Mapping
- **Rust (`rustc` monomorphization collector) & Graal/Truffle worklists:** Worklist-driven specialization over `(symbol, static-type/value-key)` with visited sets preventing infinite recursive monomorphization.
- **Work-preserving beta-reduction in compilers (GHC, Scala, LLVM):** Checking post-simplification argument triviality (`exprIsTrivial` / SSA value vs. compound expression) immediately before substituting into a multi-use parameter.
