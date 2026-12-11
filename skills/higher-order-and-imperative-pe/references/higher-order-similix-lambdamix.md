# Higher-Order Partial Evaluation: Similix & Lambdamix

> **Back to skill**: [SKILL.md](../SKILL.md)
> **Source**: Jones, Neil D., Carsten K. Gomard, and Peter Sestoft (1993), *Partial Evaluation and Automatic Program Generation* (Prentice Hall International, ISBN 0-13-020249-5), Chapters 8 & 10. Chapter 10 is based on **Similix** by **Anders Bondorf** and **Olivier Danvy**.
> **Covered items**: `pe-014` (S), `pe-028` (S), `pe-036` (S), `pe-069` (A), `pe-075` (A), `pe-104` (C).

---

## `pe-014` — Rank #14 | Tier S | Score 96.0 — Closure Equality as a Decidable Approximation to Extensional Function Equality

- **Citations**: Ch 10 §10.1.6, pp. 209–210 — Neil D. Jones, Carsten K. Gomard & Peter Sestoft (1993; based on Similix by Anders Bondorf & Olivier Danvy).

### Rule
When memoizing or caching specializations keyed on higher-order function arguments, represent static functions as explicit closure records pairing a source-location label with **strictly their live free-variable values** (never opaque host-language function pointers and never full ambient environments), and key memoization tables on structural closure equality.

### Mechanics / Algorithms / Formalisms
Polyvariant program-point specialization must determine whether a call `(f v_s1 ... v_sk)` matches a previously specialized entry in the `pending`/`marked` worklist (for example, specializing `map` on `(lambda (x) (+ 1 x))` so recursive calls reuse `map_1+`). Because extensional equality of arbitrary functions is undecidable, opaque host-language closures (as used in non-memoizing Lambdamix) cannot be compared.

Similix replaces host closures with explicit tagged values:

```scheme
;; Tagged closure representation restricted to live free variables
;; label: unique syntactic identifier of the lambda expression
;; FreeVars(label) = [fv_1, ..., fv_j] in deterministic canonical order
(closure label (v_1 ... v_j))

;; Decidable intensional equality check for memoization worklists
(define (closure-equal? c1 c2)
  (and (eq? (closure-label c1) (closure-label c2))
       (equal-values? (closure-env c1) (closure-env c2))))
```

**Soundness property (one-way implication)**:
$$\text{closure-equal?}(c_1, c_2) \implies \llbracket c_1 \rrbracket =_{\text{ext}} \llbracket c_2 \rrbracket$$
The converse does not hold: two distinct syntactic labels `(lambda_1 (x) (+ x 1))` and `(lambda_2 (x) (+ 1 x))` compute the same mathematical function yet compare unequal, causing benign duplicate specializations rather than unsoundness.

### Failure Modes & Traps
- **Opaque host closures in memo tables**: Representing static subject functions as native meta-level closures blocks structural key comparison in `pending`/`marked`, either preventing sharing on recursive higher-order functions (`map`, `fold`) or causing infinite respecialization.
- **Full ambient environment capture**: Storing all lexically visible bindings instead of strictly `FreeVars(label)` lets irrelevant dead variables differ across recursive calls, making identical closures compare unequal—producing code bloat or non-termination.
- **Assuming completeness**: Treating structural inequality as semantic inequality breaks deduplication expectations when semantically equivalent lambdas originate from distinct source sites; deduplication requires label reuse or canonicalization.

### Modern Engineering Mapping
- **JAX `jit` (`static_argnums` / PyTree keys)**: Function-object identity plus captured static attributes determine cache hits; unhashable or changing ambient captures trigger silent recompilation storms.
- **PyTorch Dynamo / TorchCompile**: Guard generation inspects code object identity (`__code__`) and live closure cell contents (`__closure__`) rather than full module globals.
- **JIT polymorphic inline caches & UI memoization**: React `useCallback` / compiler closure-conversion tables rely on strict live-freevar dependency sets to avoid spurious invalidation.

---

## `pe-028` — Rank #28 | Tier S | Score 92.0 — Recursive Skeleton Splitting for Partially Static Closures (`get-static` / `get-dynamic` / `new-names`)

- **Citations**: Ch 10 §10.2 (10.2.1–10.2.5), pp. 210–216 — Neil D. Jones, Carsten K. Gomard & Peter Sestoft (1993; based on Similix by Anders Bondorf & Olivier Danvy).

### Rule
When specializing functions on higher-order closures that capture dynamic free variables (including nested static closures that transitively capture dynamic values), recursively split each closure at every dynamic call site (`calld`) into:
1. a **static skeleton** (dynamic slots replaced by deterministic, path-encoded fresh variable names) used as the specialization key,
2. a **flat ordered list of extracted dynamic argument expressions** emitted at the residual call site, and
3. a **matching list of fresh formal parameters** emitted on the specialized residual definition.

### Mechanics / Algorithms / Formalisms
Suppose `g` is called dynamically with a static closure `(closure L_1 (w_dyn))` where `w_dyn` is the residual expression `(* x x)`, or with a nested closure `(closure L_2 ((closure L_1 (w_dyn))))`. Putting `(* x x)` directly inside the memoization key prevents reuse across call sites and risks non-termination.

Similix coordinates three structurally identical recursive traversals over value trees `v` (where `v` is a static base constant, a dynamic residual expression `(dyn e)`, or a closure `(closure label (v_1 ... v_k))`), guided by an initial root name `z_0` and path constructors:

```scheme
;; Path-encoded fresh naming guarantees zero collision across sibling/nested
;; closures originating from the exact same lambda label:
;;   slot i inside closure path p  -->  (cons i p)  or  (z_h . ... (z_1 . z_0))

(define (get-static v path)
  (cond
    [(static-const? v) v]
    [(dynamic-expr? v) (make-fresh-var path)]          ; placeholder var in skeleton
    [(closure? v)
     `(closure ,(closure-label v)
               ,(map (lambda (slot idx)
                       (get-static slot (cons idx path)))
                     (closure-env v)
                     (iota (length (closure-env v)))))]))

(define (get-dynamic v)
  (cond
    [(static-const? v) '()]
    [(dynamic-expr? v) (list (dynamic-expr-code v))]   ; residual arg expression
    [(closure? v)
     (append-map get-dynamic (closure-env v))]))

(define (new-names v path)
  (cond
    [(static-const? v) '()]
    [(dynamic-expr? v) (list (make-fresh-var path))]   ; residual formal param
    [(closure? v)
     (append-map (lambda (slot idx)
                   (new-names slot (cons idx path)))
                 (closure-env v)
                 (iota (length (closure-env v))))]))
```

At a dynamic call `(calld f e_1 ... e_m)` with evaluated arguments `vs = [v_1 ... v_m]`:
1. Compute `skel = (map get-static vs root-paths)` and `dyn-args = (append-map get-dynamic vs)`.
2. Look up or enqueue key `(f . skel)` in the `pending`/`marked` specialization worklist to obtain residual function name `f_skel`.
3. Emit residual call `(f_skel ,@dyn-args)`.
4. When specializing `(f . skel)` from `pending`, emit formal parameters `formals = (append-map new-names skel root-paths)` (which match `get-static`'s embedded placeholders one-to-one) and specialize `f`'s body under `skel`.

### Failure Modes & Traps
- **Raw dynamic expressions in memo keys**: Leaving `(* x x)` inside `(f . vs)` breaks sharing between `(g (lambda (z) (+ z (* x x))))` and `(g (lambda (z) (+ z (+ x 1))))`, and diverges if dynamic expressions grow across recursive calls.
- **Reusing original free-variable names as residual formals**: If `g` receives two closures from the same lambda label—or a closure capturing another closure from the same label—original free-variable names collide, causing silent variable capture. Deterministic path-encoded fresh names eliminate this class of bugs.
- **Shallow (non-recursive) splitting**: Scanning only top-level closure slots misses dynamic expressions nested inside static closures captured by outer static closures.

### Modern Engineering Mapping
- **JAX PyTrees (`jax.tree_util.tree_flatten` / `tree_unflatten`)**: Direct modern descendant—splits arbitrary nested Python objects/closures into a static hashable `treedef` (skeleton) and a flat ordered list of dynamic array leaves, guaranteeing cache reuse across differing runtime tensor expressions.
- **Lambda lifting & closure conversion (MLton, GHC, Rust/C++ lambda lowering)**: Flattens captured runtime fields into explicit parameter tuples while specializing code on the static closure shape.

---

## `pe-036` — Rank #36 | Tier S | Score 86.0 — Unfolding-Only Higher-Order Specialization: Compositional Optimality vs. Static-Data-in-Dynamic-Recursion Trap

- **Citations**: Ch 8 §8.5, pp. 173–175 — Jones, Gomard & Sestoft (1993).

### Rule
Use pure unfolding-based two-level specialization (Lambdamix style) for compositional, syntax-directed interpreters or non-recursive higher-order combinators where recursion structurally descends on static input. Whenever a recursive function is controlled by a dynamic input yet carries static parameters (or static higher-order arguments), switch to a polyvariant memoizing specializer (Similix style, Ch 10) or hoist the static parameter outside the dynamic recursion.

### Mechanics / Algorithms / Formalisms
Lambdamix has no named program-point specialization table (`pending`/`marked`): every static application `@` unfolds immediately, and every static `fix` unfolds recursively. The only mechanism to halt unfolding is underlining `fix` and its `lambda` as dynamic—which imposes the typing constraint:
$$\underline{\lambda} x.\, te : D \implies x : D \text{ and } te : D$$
forcing **all** parameters of the dynamic recursive function to become dynamic.

**Where unfolding-only wins (Sec 8.5.1)**: On compositional denotational interpreters (including Lambdamix's own self-interpreter), every recursive call descends strictly on a finite static AST. Unfolding terminates naturally and achieves near-Jones-optimality—removing all interpreter dispatch overhead (leaving only minor base-operator encodings like `(apply '+ e1 e2)` that vanish if base ops are bound in the initial environment or cleaned in a small post-pass).

**Where unfolding-only fails (the `append` counterexample)**:
```scheme
;; Goal: specialize (append xs '(c d)) where xs is Dynamic, ys = '(c d) is Static
(define append
  (fix (lambda (app)
         (lambda (xs)
           (lambda (ys)
             (if (null? xs) ys (cons (car xs) ((app (cdr xs)) ys))))))))
```
- **Minimal BTA (static `fix`)**: `if` is dynamic (`xs : D`), so both branches are specialized; the `else` branch statically unfolds `(app (cdr xs))` forever -> **infinite specialization**.
- **Forcing `fix` dynamic (`dyn-fix`)**: `app : D`, so both `xs` and `ys` are forced to `D`; the static value `'(c d)` is completely lost unless `ys` is hoisted outside the inner dynamic `fix`:
```scheme
;; Refactored: hoist static ys outside the dynamic recursion
(define (append-hoisted ys)
  (fix (lambda (loop)        ; underlined dynamic fix over xs only
         (lambda (xs)
           (if (null? xs) (lift ys) (cons (car xs) (loop (cdr xs))))))))
```

### Failure Modes & Traps
- **Dynamic-termination recursion under minimal BTA**: Running an unfolding-only specializer when recursion terminates on a dynamic value causes non-terminating compilation.
- **Blunt `fix`-underlining**: Stopping divergence by marking the whole recursive function dynamic silently destroys specialization of its loop-invariant static arguments.
- **Unfolded base-op residue**: Leaving encoded operator calls `(apply '+ e1 e2)` in residual code instead of pre-binding primitives or running a lightweight post-pass degrades residual performance.

### Modern Engineering Mapping
- **Zig `comptime`, C++ `constexpr`/templates, Rust const-generics, MetaOCaml**: Compile-time recursion handles static structural recursion cleanly (parsers, format specs, AST walkers), but dynamic loops carrying compile-time constants hit this exact wall unless static invariants are hoisted out of the loop or memoized via polyvariant codegen.
- **JAX `jit` / `lax.scan`**: Tracing unfolds Python loops; loops with dynamic trip counts must use `lax.scan`/`while_loop` with static config hoisted into closure/aux data.

---

## `pe-069` — Rank #69 | Tier A | Score 76.0 — Similix Three-Phase Pipeline & Pre-Specialization Dynamic Classification of Escaping Lambdas

- **Citations**: Ch 10 §10.1 (10.1.1–10.1.5, 10.1.7) & §10.7, pp. 204–211, 225 — Neil D. Jones, Carsten K. Gomard & Peter Sestoft (1993; based on Similix by Anders Bondorf & Olivier Danvy).

### Rule
In an offline higher-order specializer, **never attempt to lift static closures into residual syntax during specialization**. Instead, run closure analysis (0-CFA) during Binding-Time Analysis to detect every lambda that may escape into a dynamic context and reclassify its formal parameter and body as dynamic (`lambdad`) up front; structure the system as a three-phase pipeline with effect-classified base primitives and a binding-time debugger.

### Mechanics / Algorithms / Formalisms
**Similix Three-Phase Architecture**:
```text
Subject Scheme Program
   │
   ▼  Phase 1: Preprocessing (4 sub-passes)
      1. Identity let-insertion (normalize dynamic expressions to prevent duplication)
      2. Closure analysis (0-CFA) + Binding-Time Analysis (BTA) -> Two-level Scheme1
         Annotations: ifs/ifd, calls/calld, lambdas/lambdad, @s/@d, lets/letd, lift
      3. Specialization-point (sp-function) insertion (cut dynamic loops/conditionals)
      4. Occurrence counting (mark single-use residual bindings for safe post-unfolding)
   │
   ▼  Phase 2: Polyvariant Specialization
      Worklist loop over (fn-name . static-skeleton) with closure splitting
   │
   ▼  Phase 3: Post-Unfolding
      Inline linear / single-use residual calls and simplify trivial lets
```

**Why Escaping Lambdas Cannot Be Lifted**:
Base values `v : S` entering a dynamic context can be lifted via `(lift v) -> (quote v)` with zero effect on upstream static computations. By contrast, if a static lambda `(lambda (x) (f x))` escapes into a dynamic context (returned to dynamic caller, stored in dynamic data, passed to a dynamic application `@d`, or embedded in a `lambdad` body), emitting it as residual code `(lambda (x) ...)` **forces its formal parameter `x` to become dynamic**. That dynamic taint propagates into `(f x)`, invalidating any prior BTA assumption that `f`'s argument was static!

Therefore, BTA enforces the **Escaping-Lambda Constraint**:
$$\text{If } \lambda_\ell x.\, e \text{ flows to any } D\text{-context} \implies \text{annotate } \underline{\lambda}_\ell x.\, e \text{ with } x : D,\; e : D$$

**Extensible Primitives & Debugging UX**:
- Base primitives carry explicit effect classifications (pure vs. side-effecting/I/O); impure primitives are unconditionally classified dynamic so specialization never executes, drops, duplicates, or reorders them.
- Because higher-order closure flow causes non-local binding-time taint cascades, a **binding-time debugger** (tracing why expression `e` became `D`) is an architectural necessity, not a luxury.

### Failure Modes & Traps
- **Lazy closure lifting at specialization time**: Residualizing a static closure mid-specialization violates BTA invariants whenever the lambda body calls functions expecting static arguments.
- **Unclassified side-effecting primitives**: Allowing I/O, mutation, or error-raising primitives to be treated as static silently alters program behavior when branches fold or expressions dead-code-eliminate.
- **Opaque BTA failures**: Without a taint-origin debugger, users cannot tell which escaping lambda or dynamic call site polluted an entire higher-order pipeline.

### Modern Engineering Mapping
- **Escape analysis & closure conversion (V8 TurboFan, GraalVM, MLton, Rust)**: Non-escaping closures inline/scalarize; escaping closures must be heap-allocated with uniform runtime ABI.
- **Multi-stage programming (MetaOCaml, Scala 3 Quotes/Splices)**: Cross-stage persistence (CSP) lifts ground constants trivially but forbids serializing arbitrary local closures across stage boundaries without explicit code quotation.
- **Compiler/DSL diagnostics**: Modern staging compilers (JAX tracer errors, Rust borrow/const diagnostics) mirror Similix's BTA debugger to pinpoint dynamic taint origins.

---

## `pe-075` — Rank #75 | Tier A | Score 73.0 — Correctness of Higher-Order Partial Evaluation via Logical Relations and Strictness/Termination Caveats

- **Citations**: Ch 8 §8.8, pp. 183–190 — Jones, Gomard & Sestoft (1993).

### Rule
When deploying or verifying partial evaluation, macro expansion, or aggressive inlining for strict (call-by-value) or effectful languages, **never silently discard unused dynamic arguments during static beta-reduction** unless they are provably pure and terminating (otherwise preserve them in residual `let`-bindings to retain evaluation order, errors, and termination). When formally proving soundness of higher-order staging transformations, use type-indexed logical relations and fixpoint induction.

### Mechanics / Algorithms / Formalisms
**Mix Equation to Prove**:
$$\mathcal{E}\llbracket \mathcal{T}\llbracket te \rrbracket \rho_s \rrbracket \rho_d = \mathcal{E}\llbracket \phi(te) \rrbracket \rho$$
where $\phi(te)$ erases two-level annotations, $\mathcal{T}$ is the specializer, and $\rho$ agrees with $(\rho_s, \rho_d)$ on $\text{FreeVars}(te)$.

Naive structural induction fails at function types because knowing $\mathcal{T}$ preserves values at type $t_1 \to t_2$ requires reasoning about arbitrary future applications. Theorem 8.1 / Corollary 8.1 define a **type-indexed logical relation** $\mathcal{R}(te, \rho_s, \rho_d, \rho, t)$ (Definition 8.7):

- **Base Static (`t = S`)**: $\mathcal{T}\llbracket te \rrbracket \rho_s = \mathcal{E}\llbracket \phi(te) \rrbracket \rho$ (exact meta-level value equality).
- **Base Dynamic (`t = D`)**: $\mathcal{E}\llbracket \mathcal{T}\llbracket te \rrbracket \rho_s \rrbracket \rho_d = \mathcal{E}\llbracket \phi(te) \rrbracket \rho$ (evaluating the residual expression under $\rho_d$ equals standard evaluation).
- **Arrow (`t = t_1 -> t_2`)**: For all well-typed arguments `te_1` at `t_1` satisfying $\mathcal{R}(te_1, \rho_s, \rho_d, \rho, t_1)$, applying $\mathcal{T}\llbracket te \rrbracket \rho_s$ to $\mathcal{T}\llbracket te_1 \rrbracket \rho_s$ satisfies $\mathcal{R}(te @ te_1, \rho_s, \rho_d, \rho, t_2)$.

The proof proceeds by structural induction over two-level expressions, using a fresh-variable substitution lemma for dynamic lambdas and **fixpoint induction** (admissibility of $\mathcal{R}$ for continuous chains) for static `fix`.

**Two Critical Soundness Caveats (Sec 8.8.1)**:
1. **Call-by-Value (CBV) Beta-Discarding Counterexample**:
   ```scheme
   ;; Static lambda applied to a diverging/effectful dynamic argument
   ((lambda_s (x) (lift 2)) bomb_dyn)
   ;; Unfolding blindly yields:   2
   ;; Standard CBV execution:     diverges / throws / performs I/O!
   ```
   Total semantic equality holds only under non-strict (call-by-name/call-by-need) semantics. Under strict CBV semantics, specialization gives **partial correctness** ("if both original and residual terminate, they produce the same result") unless unused dynamic arguments are preserved via residual `let`:
   ```scheme
   ;; CBV-safe residualization preserving side effects & non-termination:
   (let ((x_fresh bomb_dyn)) 2)
   ```
2. **Specialization Termination Assumption**: Full semantic equivalence assumes BTA guarantees $\mathcal{T}$ terminates on every subexpression—an undecidable property in general for higher-order programs.

### Failure Modes & Traps
- **Silent effect/divergence erasure in CBV languages**: Reducing `((lambda (x) 2) bomb)` to `2` in Scheme, OCaml, JS, Python, or Rust drops exceptions, I/O, or infinite loops in `bomb`.
- **Overclaiming total equivalence**: Asserting that a higher-order specializer is totally semantics-preserving without proving BTA termination or effect-preserving `let`-insertion.
- **Failed naive induction proofs**: Attempting direct structural induction on higher-order compilers/specializers without strengthening the hypothesis to a logical relation gets stuck at lambda/application cases.

### Modern Engineering Mapping
- **Strict-language compiler inliners (OCaml, Rust MIR, V8, Scheme)**: Require A-normal form (ANF) or explicit `let`-insertion so dead-parameter inlining never drops impure or potentially non-terminating argument expressions.
- **Mechanized compiler verification (Coq, Lean, Iris)**: Type-indexed step-indexed logical relations remain the standard proof technique for higher-order compiler and staging soundness.

---

## `pe-104` — Rank #104 | Tier C | Score 53.0 — Higher-Order Self-Interpreter Design: Explicit `fix` and Meta-Level Functions

- **Citations**: Ch 8 §8.1, pp. 163–166 — Jones, Gomard & Sestoft (1993).

### Rule
When designing an applied functional IR or self-interpreter intended for staging or simply-typed binding-time analysis, include an **explicit recursion/fixpoint operator (`fix`)** rather than untyped Y-combinators, and represent environments and closures as host-language functions (`Env = Var -> Val`, `Funval = Val -> Val`) when targeting unfolding-based higher-order specialization.

### Mechanics / Algorithms / Formalisms
**Why Explicit `fix` Beats Y-Combinator in Typed BTA**:
In untyped lambda calculus, $Y = \lambda f.\, (\lambda x.\, f\,(x\,x))(\lambda x.\, f\,(x\,x))$ relies on self-application $(x\,x)$, which has no finite simple type. In a simply-typed binding-time analysis (such as Lambdamix's Ch 8 BTA), self-application forces recursive type equations that collapse `x` (and therefore the entire recursive function) to dynamic `D`. An explicit `fix : (t -> t) -> t` keeps BTA cleanly within simple types.

**Higher-Order Self-Interpreter Structure**:
```haskell
-- Semantic domains (separated sum with strict injection ^ and projection #)
type Env    = Var -> Val
type Funval = Val -> Val
data Val    = Const BaseVal | Fun Funval

eval :: Expr -> Env -> Val
eval (Cst c)     env = Const c
eval (Var x)     env = env x
eval (Lam x e)   env = Fun (\v -> eval e (extend env x v))
eval (App e1 e2) env = case eval e1 env of
                         Fun f -> f (eval e2 env)
eval (Fix e)     env = fix (\v -> case eval e env of Fun f -> f v)
```
Replacing first-order association lists `[(Var, Val)]` and tagged closure records with meta-level functions allows Lambdamix to reduce all environment lookups and closure applications completely at specialization time. (Ch 8 also notes Torben Mogensen's subsequent pure lambda-calculus self-interpreter and partial evaluator using **Higher-Order Abstract Syntax (HOAS)**, later proved correct by Mitchell Wand.)

### Failure Modes & Traps
- **Y-combinator recursion in typed BTA**: Forces self-application cycles that collapse binding times to `D` across recursive definitions.
- **Unnecessary first-order closure records in unfolding-only specializers**: Retaining association-list environments and explicit closure structs in an unfolding-only interpreter introduces avoidable interpretive dispatch overhead when meta-level host functions fold away completely. (Contrast with polyvariant memoizing specializers in `pe-014`, where explicit live-freevar closures are mandatory for equality checks!)

### Modern Engineering Mapping
- **Normalization by Evaluation (NbE)** and **tagless-final / HOAS embedded DSLs** in Haskell, OCaml, and Scala use host-language functions for environments and binders to achieve zero-overhead staging.
- **Functional compiler IRs (GHC Core, OCaml Lambda/Flambda, Lean IR)** universally include explicit `letrec` / `fix` nodes rather than Y-combinators to keep type inference, termination analysis, and binding-time/staging passes tractable.
