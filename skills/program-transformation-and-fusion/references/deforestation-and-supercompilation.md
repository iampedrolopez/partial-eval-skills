# Deforestation, Supercompilation & Symbolic Composition

> **Back to Skill:** [SKILL.md](../SKILL.md)  
> **Source Attribution:** Neil D. Jones, Carsten K. Gomard, and Peter Sestoft (with chapters by Lars Ole Andersen and Torben Mogensen), *Partial Evaluation and Automatic Program Generation*, Prentice Hall International, 1993 (ISBN 0-13-020249-5; electronic edition Copyright © 1999 by the authors). Chapter 16 (§16.2) and Chapter 17 (§17.4) authored by Neil D. Jones, Carsten K. Gomard, and Peter Sestoft.  
> **Covered Items:** `pe-023` (Rank #23, S-Tier), `pe-024` (Rank #24, S-Tier)

---

## `pe-023` — Rank #23 | Tier S | Score 93.0: Supercompilation, Lazy Deforestation, and Finiteness via Treelessness vs. Generalization

- **Citations:** Ch 17, §17.4 (*Deforestation and Supercompilation*), pp. 358–364 — Neil D. Jones, Carsten K. Gomard & Peter Sestoft (1993).

### Rule
When eliminating intermediate data structures across multi-pass producer-consumer pipelines, compile pattern dispatch into `h`/`g` normal forms and run lazy deforestation guarded by either syntactic linearity plus treeless/blazing checks (guaranteeing termination and zero slowdown) or explicit `gen(t)` generalization on accumulating nested contexts (via online whistle/history or offline configuration-grammar analysis). Never deforest non-right-linear rules without sharing, and never deforest unboundedly nested recursive consumer calls without generalization.

### Mechanics / Algorithms / Formalisms

#### 1. Why Standard Partial Evaluation Cannot Deforest
Standard partial evaluation specializes a function against *known static input values*, yielding at best linear constant-factor speedups by folding static control flow. When two dynamic stages are composed—for example, `append (append xs ys) zs` or `take n ones`—neither intermediate list is statically known. Eliminating the intermediate allocation requires *symbolic composition* of producer and consumer rules across unknown data, which is the domain of Wadler's **deforestation** and Turchin's **supercompilation** (note: Turchin also independently discovered the 3rd Futamura projection via self-application of a supercompiler).

#### 2. `h`/`g` Normal Form (Augustsson Pattern Compilation) and Lazy Attention Contexts
To make the next lazy reduction step (*attention point*) syntactically unambiguous, compile arbitrary constructor-pattern functions into two disjoint function classes:

- **`h`-functions (no pattern matching):** A single rule whose LHS has only distinct variables:
  ```text
  h(v_1, ..., v_n) -> t
  ```
- **`g`-functions (single-constructor dispatch on argument 1):** One rule per constructor `c_i` of the first argument's type, with shallow patterns (flat constructor + fresh variables) and variables in all remaining positions:
  ```text
  g(c_1(w_1, ..., w_k), v_2, ..., v_n) -> t_1
  ...
  g(c_m(w_1, ..., w_r), v_2, ..., v_n) -> t_m
  ```

Nested patterns and multi-argument matches are compiled into cascades of `g`-rules (Augustsson's pattern-match compilation). Once in `h`/`g` normal form, every non-constructor expression uniquely decomposes into a **lazy attention context** `e[·]` around one redex or blocked dispatch:

```text
Context grammar (lazy outermost demand):
  e ::= [·]
      | g(e, t_2, ..., t_n)    -- consumer demands WHNF of its 1st argument

Three exhaustive focus shapes for any non-value term:
  1. e[h(t_1, ..., t_n)]                    -- unconditionally unfold h
  2. e[g(c(u_1, ..., u_k), t_2, ..., t_n)]  -- constructor meets consumer: reduce g-rule (fusion!)
  3. e[g(v, t_2, ..., t_n)]                 -- blocked on unknown variable v: case-split v
```

Crucially, constructor roots `c(t_1, ..., t_n)` are already in weak head normal form (WHNF): deforestation steps *under* `c(...)` independently on each argument `t_i`, preserving lazy semantics even over infinite streams such as `take n ones`.

#### 3. Lazy Deforestation Worklist Algorithm (`Pending`, `Out`, `T[[ ]]`, `Make_new`)
The transformer drives expressions via a memoizing worklist while preserving two invariants:
- **Global invariant:** Every residual function name introduced into `Out` has a defining set of `h`/`g` rules scheduled in `Pending` whose semantics matches its source configuration.
- **Local invariant:** Every transformation step `T[[t]]` preserves outermost lazy demand order (never evaluates arguments that are not demanded by `e[·]`).

```python
# State:
#   Pending : map[ConfigTerm -> ResidualFuncName]   (memo table + worklist)
#   Visited : set[ConfigTerm]                       (processed configs)
#   Out     : list[Rule]                            (emitted residual rules)

def deforest(root_expr):
    Pending = {}
    Visited = set()
    Out = []
    start_rhs = T(root_expr)
    while exists cfg in Pending and cfg not in Visited:
        Visited.add(cfg)
        f_new = Pending[cfg]
        if cfg matches e[g(v, t2, ..., tn)]:
            # Case-split on the demanded variable v over all constructors c_i of its type
            for each constructor c_i(w1, ..., wk):
                lhs = f_new(c_i(w1, ..., wk), remaining_vars(cfg))
                rhs = T(cfg[v := c_i(w1, ..., wk)])
                Out.append(Rule(lhs, rhs))
        else:
            lhs = f_new(free_vars(cfg))
            rhs = T(cfg)
            Out.append(Rule(lhs, rhs))
    return Out

def T(term):
    if term is Var(v):
        return v
    if term is Constructor(c, args):
        # WHNF reached: lazily transform each subterm independently
        return Constructor(c, [T(a) for a in args])
    if term is Gen(subterm):
        # Explicit generalization barrier: split out subterm into fresh let/call
        return T_generalize(subterm)
    # Otherwise decompose into unique lazy attention context e[redex]
    match decompose_lazy_context(term):
        case e[h(args)]:
            # Memoize before unfolding to catch loops ("deja vu" folding)
            return Make_new_or_unfold(term, unfold_h(e, h, args))
        case e[g(Constructor(c, c_args), rest)]:
            # Producer-consumer collision: fuse by reducing g's matching c-clause
            return T(e[apply_g_rule(g, c, c_args, rest)])
        case e[g(Var(v), rest)]:
            # Blocked on dynamic variable v: create/reuse residual g-function
            return Make_new(term)

def Make_new(cfg):
    canon_cfg, subst = alpha_normalize(cfg)
    if canon_cfg not in Pending:
        Pending[canon_cfg] = fresh_name()
    f_new = Pending[canon_cfg]
    return Call(f_new, subst_args(subst))
```

In **double append** `append (append xs ys) zs`, `append` is a `g`-function. `Make_new` creates a single residual `g`-function `da(xs, ys, zs)`. Case-splitting `xs` on `Nil` reduces `append (append Nil ys) zs -> append ys zs`; case-splitting `xs` on `Cons(x, xs')` produces `append (Cons(x, append xs' ys)) zs -> Cons(x, append (append xs' ys) zs)`, which immediately folds back to `Cons(x, da(xs', ys, zs))` — eliminating the intermediate `append xs ys` list completely.

#### 4. Controlling Finiteness and Work Preservation: Syntactic Restrictions vs. Generalization

Unconstrained deforestation can diverge when a recursive call accumulates ever-deeper consumer contexts. Canonical example — tree `flatten`:
```text
flatten(Leaf(x))     -> Cons(x, Nil)
flatten(Node(l, r))  -> append(flatten(l), flatten(r))
```
Driving `flatten(Node(l, r))` demands `flatten(l)`, which splits `l` into `Node(l1, l2)`, generating `append(append(flatten(l1), flatten(l2)), flatten(r))`, then `append(append(append(...), ...), ...)` — infinitely many distinct configurations of unbounded arity (`g0`, `g1`, `g2`, ...).

Two primary families of defenses exist:

| Strategy | Mechanism | Termination & Speedup Guarantee | Trade-offs |
|---|---|---|---|
| **Wadler's Treeless + Right-Linear** | Restrict RHS of every rule to *treeless* form: no intermediate structures passed to functions (function arguments must be variables only), and every variable occurs at most once on the RHS (*linear*). | Provably finite `Pending` set (bounded term depth) AND zero work duplication (guaranteed non-slowdown). | Rejects valid accumulators, constants, and primitive arithmetic (`n + 1`). |
| **Blazing (Wadler) & Treeless-Annotation Type System (Chin)** | *Blazing* marks primitive/base-type expressions (e.g., `Int`, `Bool`) as atomic non-deforestable terms so they bypass treeless restrictions. *Chin's annotation system* uses static type inference to mark only unsafe subexpressions as non-deforestable, leaving safe subtrees treeless. | Preserves termination on mixed programs with base types and partial fusion opportunities. | Static annotations are conservative; they miss dynamic fusion opportunities that online driving discovers. |
| **Generalization `gen(t)` & Turchin's Supercompilation** | Insert `gen(t)` wrappers that extract accumulating subterms into fresh variables (`let v = t in ...`), keeping residual configurations bounded. Driven **online** by Turchin's *whistle* (homeomorphic embedding / call-history comparison on configuration stacks) or **offline** via *configuration-grammar analysis* (bounding the regular tree grammar of reachable driving states). | Strictly more expressive than treeless deforestation: handles accumulators, `flatten`, and cross-function fusion. | Hard to control automatically; online whistles risk over-generalization or missed termination, and self-application of full supercompilers typically requires manual annotations. |

### Failure Modes & Traps
1. **Unbounded nested consumer explosion (`flatten` trap):** Driving a recursive producer whose output feeds an associative consumer (`append(flatten(l), flatten(r))`) generates an infinite family of functions `g0, g1, g2, ...` with linearly growing arity. *Guard:* Enforce treeless/blazing checks or apply `gen(...)` generalization when a whistle detects growing consumer context depth.
2. **Work duplication via non-right-linear rules:** Deforesting a rule like `dup(x) -> pair(x, x)` or `square(x) -> mul(x, x)` substitutes an unevaluated producer `t` into multiple RHS positions, turning `O(n)` into `O(2^n)` or recomputing expensive pipelines. *Guard:* Require right-linearity for direct substitution; otherwise emit explicit `let`-bindings/sharing (blazing or `gen(t)`) before unfolding.
3. **Conservative static annotation blindness:** Relying purely on Chin-style static treeless annotations can suppress safe fusion when a higher-level invariant guarantees finiteness. *Guard:* Use static treeless/blazing passes as a fast guaranteed-safe baseline, and escalate to online driving with bounded whistles only on hot inner pipelines.
4. **Self-application fragility in full supercompilers:** Attempting Futamura 2nd/3rd projection self-application on an online supercompiler without binding-time/generalization annotations usually blows up or fails to terminate. *Guard:* Keep self-applicable compiler generators offline (see [futamura-staged-compilation](../../futamura-staged-compilation/SKILL.md) and [specializer-architecture](../../specializer-architecture/SKILL.md)); reserve supercompilation for direct program-to-program fusion.

### Modern Engineering Mapping
- **GHC Shortcut Fusion (`build`/`foldr`, `unfoldr`/`destroy`):** Practical production incarnation of deforestation using rewrite rules to fuse list/stream producers and consumers without general online driving.
- **Rust Iterators, Java Streams, Scala Collections:** Compile chained `.map().filter().fold()` pipelines into single fused state machines (effectively `h`/`g` dispatch elimination with zero intermediate heap allocations).
- **ML/Tensor Compilers (XLA, TVM, TorchInductor, MLIR Linalg Fusion):** Fuse producer-consumer tensor ops (`matmul -> bias_add -> relu -> layernorm`) into single GPU kernels to eliminate intermediate HBM materializations, with explicit tiling/materialization barriers acting as `gen(t)` when register pressure or broadcast fan-out (non-linearity) would duplicate work.
- **Streaming ETL / XML / JSON / Query Engines:** Single-pass transducer fusion over streaming parsers and vectorized columnar operators (DuckDB, Velox, Polars).

---

## `pe-024` — Rank #24 | Tier S | Score 93.0: Symbolic Program Operations, Amortized Composition, and Observational Equivalence

- **Citations:** Ch 16, §16.2 (*Symbolic Program Operations*), pp. 337–342 — Neil D. Jones, Carsten K. Gomard & Peter Sestoft (1993).

### Rule
When deciding whether to compile, fuse, or specialize a pipeline, compute the break-even amortization threshold (`T_transform + k * T_fast < k * T_orig`), verify correctness using first-order observational equivalence (`[[p]] ~ [[q]]` on observable inputs, outputs, and termination) rather than overly strict denotational equality, and guard against representation-of-representation size blowup in strongly typed multi-level staging. Never pay upfront specialization or composition costs for single-use computations.

### Mechanics / Algorithms / Formalisms

#### 1. Unifying Specialization and Fusion as Symbolic Program Operations
Both partial evaluation and pipeline fusion lift mathematical operations on *semantic functions* into syntactic transformers on *program texts* so that the following commutative diagrams hold:

```text
Symbolic Specialization (Partial Evaluation):
  Program space:   p : (sigma x tau) -> rho   ---[ peval(p, s) ]--->   p_s : tau -> rho
                        |                                                    |
                      [[·]]                                                [[·]]
                        v                                                    v
  Semantic space:  f : sigma x tau -> rho     ---[ currying f(s,·) ]---> f_s : tau -> rho

  Curried type signature in typed metalanguage L:
    peval : (sigma -> tau)_L -> sigma -> tau_L
    where X_L denotes the syntactic representation (AST/code) of a value of type X.

Symbolic Composition (Pipeline Fusion / Deforestation / Transducer Composition):
  Program space:   p : A -> B,  q : B -> C    ---[ comp(p, q) ]--->    r : A -> C
                        |           |                                        |
                      [[·]]       [[·]]                                    [[·]]
                        v           v                                        v
  Semantic space:  f : A -> B,  g : B -> C    ---[ (g o f) ]------>   (g o f) : A -> C
```

Trivial implementations exist (`comp_triv(p, q) = λx. q(p(x))` and `peval_triv(p, s) = λd. p(s, d)`), which satisfy the diagrams in `O(1)` transformation time but yield zero runtime speedup. The entire engineering challenge is producing an *efficient* residual program whose per-invocation runtime drops enough to pay back the transformation cost.

#### 2. Break-Even Amortization Model
Let:
- `T_transform` = upfront cost of symbolic composition, fusion, or specialization (compile/optimize time)
- `T_orig` = per-invocation cost of the untransformed/sequential pipeline
- `T_fast` = per-invocation cost of the fused/specialized residual program
- `k` = expected number of invocations over which the compiled/fused artifact is reused

Transformation is profitable if and only if:
```text
T_transform + k * T_fast < k * T_orig
  <==>  k > T_transform / (T_orig - T_fast)      (provided T_fast < T_orig)
```

**Canonical Matrix Multiplication Analogy (Ch 16 §16.2):**
Consider transforming `k` vectors `v_1, ..., v_k ∈ R^n` sequentially by two `n × n` matrices `A` and `B`:
- **Unfused (sequential application):** Compute `A * (B * v_i)` per vector. Cost = `k * (2n^2)`.
- **Symbolically composed (fused):** Pre-multiply `C = A * B` in `T_transform = O(n^3)`, then compute `C * v_i` per vector in `T_fast = O(n^2)`. Total cost = `n^3 + k * n^2`.
- **Break-even point:** `n^3 + k * n^2 < 2k * n^2  <==>  k > n`.
  - If `k = 1` (single-shot vector), fusing costs `O(n^3)` instead of `O(n^2)` — a catastrophic slowdown.
  - If `k >> n` (batch/stream workload), fusing cuts runtime in half asymptotically.

#### 3. Observational Equivalence vs. Denotational Semantic Equivalence
When specifying correctness of a transformer `Tr(p) = q`, two notions compete:

- **Denotational semantic equivalence (`[[p]] = [[q]]`):** Requires identical mathematical denotations in the semantic domain (including internal higher-order function spaces, store representations, or closure encodings).
  - *Problem:* Whenever a denotational semantics is **not fully abstract**, two programs that behave identically in every possible observable context still have `[[p]] ≠ [[q]]` (e.g., different internal state layouts, unboxed vs. boxed representations, fused vs. unfused intermediate streams). Demanding `[[p]] = [[q]]` falsely rejects valid optimizations.
- **First-order observational equivalence (`[[p]] ~ [[q]]`):** Two programs `p` and `q` are equivalent iff for every observable (first-order/ground) input `d`:
  1. `[[p]](d)` terminates iff `[[q]](d)` terminates (or under partial correctness, whenever both terminate), AND
  2. When they terminate, they produce identical observable first-order outputs.

Observational equivalence is the right specification for compiler passes, deforesters, and differential test suites.

#### 4. Representation-of-Representation Blowup in Strongly Typed Staging
Look closely at the curried typing of `peval`:
```text
Level 0 value:      tau
Level 1 code:       tau_L                 (AST encoding of tau)
Level 2 code:       (tau_L)_L             (AST encoding of ASTs)
Level n code:       (...((tau_L)_L)...)_L
```
In a strongly typed host language without universal untyped ASTs or staging reflection, self-applying a specializer (`peval(peval, p)`) forces values at meta-level `m` to be encoded as data representations of representations (`L` inside `L` inside `L`). Because each encoding layer multiplies syntax-tree node size by a constant factor `c > 1`, naive typed multi-level self-application causes **exponential `O(c^m)` code/data size blowup** across meta-levels.

### Failure Modes & Traps
1. **Single-shot fusion/JIT tax:** Paying `T_transform` (kernel compilation, regex DFA compilation, matrix pre-multiplication, query codegen) when `k < T_transform / (T_orig - T_fast)` produces net latency regression. *Guard:* Gate compilation behind invocation counters, batch-size thresholds, or offline build-time caching.
2. **Over-strict semantic equivalence tests:** Asserting structural equality of internal ASTs, closure environments, or intermediate memory snapshots rejects sound optimizations (such as deforestation or tupling). *Guard:* Verify transformations via black-box first-order observational equivalence (I/O + termination + side-effect trace), using property-based differential testing.
3. **Typed meta-level representation blowup:** Repeatedly encoding ASTs inside typed host ADTs across self-application levels causes exponential compile-time and memory explosion. *Guard:* Use a single uniform untyped/tagged IR for self-applicable specializers, or directly write a generating extension (`cogen`) instead of deep self-application towers (see [futamura-staged-compilation](../../futamura-staged-compilation/SKILL.md)).

### Modern Engineering Mapping
- **Tiered JIT Compilers (V8 Ignition/Sparkplug/Maglev/TurboFan, HotSpot C1/C2, PyPy/LuaJIT):** Directly operationalize the `k > T_transform / (T_orig - T_fast)` inequality by executing cold code in an interpreter and promoting hot loops through progressively heavier optimizing tiers only once invocation counts cross break-even thresholds.
- **Database Prepared Statements & Plan Caching (PostgreSQL, DuckDB, Snowflake):** Amortize query optimization and LLVM/vectorized pipeline compilation across repeated parameterized executions; skip JIT compilation for one-off point lookups.
- **GPU Kernel Compilation & Fusion Caching (CUDA/Triton/XLA/TorchInductor):** Cache compiled fused kernels keyed by tensor shapes/dtypes so `T_transform` (seconds of compiler time) is amortized over thousands of training/inference steps; guard against dynamic-shape recompilation storms (`k = 1` per shape).
- **Differential Compiler Testing (Csmith, Alive2, rustc/LLVM fuzzers):** Verify optimizer soundness via first-order observational equivalence on observable outputs and termination rather than internal IR identity.
