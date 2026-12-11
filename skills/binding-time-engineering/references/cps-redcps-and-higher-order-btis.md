# CPS Conversion, Continuation-Based Reduction (`redcps`) & Higher-Order BTIs

> **Parent Skill:** [Binding-Time Engineering & Semantics-Preserving Refactors (BTIs)](../SKILL.md)
> **Source:** Jones, Neil D., Carsten K. Gomard, and Peter Sestoft. *Partial Evaluation and Automatic Program Generation*. Prentice Hall International, 1993 (ISBN 0-13-020249-5). Electronic edition © 1999 by the authors.
> **Contributors & Credited Foundations:** Anders Bondorf (Similix `redcps`, well-behaved continuations, dual eta-conversion), Charles Consel & Olivier Danvy (global CPS BTI, direct-style back-translation), Carsten K. Holst & Carsten K. Gomard (CPS BTI analysis), Jesper Jørgensen (CPS-based compiler generation), Carsten K. Holst & John Hughes (free-theorem BTIs), Philip Wadler (parametricity / free theorems).
> **Covered Items:** `pe-039`, `pe-064`, `pe-072`, `pe-086`, `pe-098`

---

## pe-039 — Rank #39 | Tier A | Score 83.0 — Continuation-Based Reduction (`redcps`) & Well-Behaved Continuations for Interprocedural Context Propagation

- **Citations:** Ch 10 §10.5 (10.5.1–10.5.5), pp. 218–223, Jones, Gomard & Sestoft (1993), based on Anders Bondorf's Similix and Consel & Danvy.
- **Rule:** When static subexpressions are trapped inside dynamic `letd` bindings across unfolded function boundaries, convert the **specializer's reducer** (not the user program) to continuation-passing style (`redcps`) using **well-behaved continuations**—resetting `K` to `id` at every non-strict or variable-binding residual boundary (`ifd`, `lambdad`, `letd` body) before pushing `K` into `letd` bodies.

### Mechanics / Algorithms / Formalisms

#### 1. The Trapped-Static-Result Problem
Consider an expression where a dynamic side-effecting or non-terminating computation `dyn` is bound in a residual `letd`, yet the body produces a static constant—possibly across unfolded static function calls:
```scheme
;; Direct-style reduction fails to fold (+ 3 10):
(+ 3 (letd ((x dyn)) 10))
;; Direct-style result: (+ 3 (letd ((x dyn')) 10))

;; Desired residual code via commuting conversion:
(letd ((x dyn')) 13)
```
Global CPS conversion of the *subject program* (Consel & Danvy) solves this, but turns first-order user programs into higher-order CPS residual code unless paired with Danvy's direct-style back-translation. Bondorf's `redcps` keeps the subject and residual programs in direct style by converting **the specializer's own reducer** to CPS.

#### 2. Context-Hoisting Law & Well-Behaved Continuation Invariant
`redcps` threads a meta-level continuation `K` representing the surrounding evaluation context:
```text
Invariant:       redcps(e, vn, vv, K)  =  K(redcps(e, vn, vv, id))
Hoisting law:    K(letd (x = r1) r)    =  letd (x = r1) (K r)
```
The hoisting law is semantically sound **if and only if `K` is well-behaved**:
1. **Strictness:** `K` places its hole `[]` in a strict evaluation position (so `r1` will definitely execute exactly when it would have executed inside `K[...]`).
2. **Hygiene / No capture:** `K` introduces no residual variable bindings visible at its hole `[]` (so hoisting `r1` outside `K` cannot move free variables of `r1` out of scope or change bindings).

#### 3. `redcps` Reduction Rules & Reset Boundaries
```scheme
;; Propagating K safely into letd body (K is guaranteed well-behaved!):
(redcps '(letd (x e1) e2) vn vv K)
  => (let ((r1 (redcps e1 vn vv id))               ; evaluate e1 in empty context!
           (fresh-x (new-var)))
       `(let ((,fresh-x ,r1))
          ,(redcps e2 (cons x vn) (cons fresh-x vv) K)))  ; push K into e2!

;; Static primitive context: extends K while preserving well-behavedness
;; (for binary (+ e1 e2), evaluate e1 first, then pass well-behaved K' into e2)
(redcps '(+s e1 e2) vn vv K)
  => (redcps e1 vn vv
       (lambda (v1)
         (redcps e2 vn vv
           (lambda (v2) (K (+ v1 v2))))))

;; NON-STRICT or BINDING residual boundaries MUST reset K to id!
;; 1. Dynamic conditional ifd (branches are non-strict):
(redcps '(ifd e1 e2 e3) vn vv K)
  => (redcps e1 vn vv
       (lambda (r1)
         (K `(if ,r1
                 ,(redcps e2 vn vv id)            ; reset K -> id
                 ,(redcps e3 vn vv id)))))        ; reset K -> id

;; 2. Dynamic lambda lambdad (body is non-strict AND binds x):
(redcps '(lambdad (x) body) vn vv K)
  => (let ((fresh-x (new-var)))
       (K `(lambda (,fresh-x)
             ,(redcps body (cons x vn) (cons fresh-x vv) id))))  ; reset K -> id
```

#### 4. Sharpened BTA Equation for `let`
Because `letd` no longer forces its body's binding time to `D`, BTA sharpens from `Be[[(let (x e1) e2)]] = Be[[e1]] ⊔ Be[[e2]]` to:
```text
Be[[(let (x e1) e2)]] = Be[[e2]]
```
(This is also what unlocks safe `letd`-wrapped partially static `cons` in `pe-019`.)

**Known Boundary of Similix's `redcps`:** In Similix, dynamic conditionals `ifd` are encapsulated inside residual specialization-point functions (`sp-functions`, invoked via `calld`) to prevent code duplication. Because `calld` cannot push `K` across a residual function boundary, `redcps` does **not** push contexts into `ifd` branches—that requires selective source CPS (`pe-064`) or global CPS + direct-style back-translation.

### Failure Modes & Traps
- **Hoisting across non-strict contexts:** Pushing an un-reset continuation from an `ifd` branch or `lambdad` body past a `letd` hoists a potentially diverging or side-effecting `r1` out of the conditional/closure, breaking termination semantics.
- **Variable capture / unbound variables:** Pushing a continuation that binds a residual variable (`lambdad` or enclosing `letd`) past `letd (x = r1)` lifts `r1` outside the scope of variables it references.
- **Overestimating `redcps` on `ifd`:** Assuming Similix's `redcps` pushes static contexts into dynamic `if` branches overlooks `sp-function` `calld` encapsulation.

### Modern Engineering Mapping
- **Let-floating & commuting conversions:** GHC Core let-floating, OCaml Flambda2 commuting conversions, and ANF normalization passes that lift pure/strict bindings past consumers.
- **Delimited-continuation staging (`shift`/`reset`):** Danvy's let-insertion in MetaOCaml and Scala LMS uses `reset` delimiters at branch/lambda boundaries to implement exact well-behaved continuation boundaries.

---

## pe-064 — Rank #64 | Tier A | Score 76.0 — CPS Conversion for Context Pushing, Automated Lookup Tricks & Unboxed Partially Static Returns

- **Citations:** Ch 12 §12.3, pp. 270–272, Jones, Gomard & Sestoft (1993), citing Consel & Danvy, Holst & Gomard, and Jørgensen.
- **Rule:** When a static consumer wraps a dynamic conditional, a dynamic-key lookup into a static table, or a callee returning a mixed `(static, dynamic)` tuple, selectively rewrite the callee to accept a static continuation (with separate parameters for static and dynamic return values, `S × D -> D`) so static operations fold directly at each return site without boxing.

### Mechanics / Algorithms / Formalisms

#### 1. Pushing Static Contexts into Dynamic Conditionals
In direct style, a dynamic `if` whose branches both return static values collapses to `D`, blocking an enclosing static operator:
```scheme
;; Direct style: (if (= x 0) 9 13) is D -> (+ 7 ...) stays residual!
(+ 7 (if (= x 0) 9 13))

;; Selective CPS: pass static continuation k : S -> D
(define (branch-cps x k)
  (if (= x 0) (k 9) (k 13)))

(branch-cps x (lambda (v) (+ 7 v)))
;; Specializes to: (if (= x 0) 16 20)
```
Here `k` has binding-time type `S -> S` (or `S -> D` when embedded in residual branches), so `(+ 7 9)` and `(+ 7 13)` fold independently in each arm.

#### 2. Automating "The Trick" for Static-Table Lookups
Converting a lookup function over a static table `tbl` into CPS automatically realizes Bounded Static Variation (`pe-002`) without manually enumerating keys at every call site:
```scheme
;; Direct style: returns D because key is D
(define (lookup key tbl)
  (if (equal? key (caar tbl)) (cdar tbl) (lookup key (cdr tbl))))

;; CPS style: continuation k receives static (cdar tbl) inside the static traversal!
(define (lookup-cps key tbl k)
  (if (equal? key (caar tbl))
      (k (cdar tbl))                          ; (cdar tbl) is STATIC!
      (lookup-cps key (cdr tbl) k)))
```
Every caller `(lookup-cps d_key s_tbl (lambda (s_val) ...))` automatically specializes its continuation body against each static entry in `s_tbl`.

#### 3. Unboxed Partially Static Returns via Multi-Argument Continuations (`S × D -> D`)
Returning a mixed pair `(cons s_val d_val)` from a function causes monomorphic/flat BTA to taint the entire return value to `D`. Passing a multi-argument continuation avoids allocating or boxing the pair altogether:
```scheme
;; Before: returning (cons static_tag dyn_payload) taints static_tag -> D
(define (parse-node input)
  ... (cons 'ADD dyn_expr))

;; After: multi-argument continuation k : S x D -> D keeps tag purely static!
(define (parse-node-cps input k)
  ... (k 'ADD dyn_expr))

(parse-node-cps input
  (lambda (s_tag d_payload)
    (if (equal? s_tag 'ADD)                   ; STATIC branch! Completely folded!
        (emit-add d_payload)
        (emit-other d_payload))))
```
Historically, CPS-based specialization of interpreters has yielded pattern-matching and lazy functional language compilers matching or outperforming hand-written compilers (Jørgensen; Consel & Danvy).

### Failure Modes & Traps
- **Boxing mixed returns in `cons`/structs:** Packaging static metadata with dynamic values into a single returned record causes flat BTA to taint the static metadata dynamic.
- **Redundant manual CPS:** Hand-converting `let`-bound code to CPS when the target specializer (e.g., Similix with `redcps`) already handles `letd` context propagation adds unnecessary higher-order complexity—reserve manual CPS for `ifd` branches, table lookups, and multi-value returns.
- **Unbounded CPS recursion:** Always check `pe-072` before CPS-converting recursive loops controlled by dynamic tests.

### Modern Engineering Mapping
- **CPS compiler IRs:** MLton, Chez Scheme, and Scala LMS use CPS/callback staging to fold static operations across dynamic branches without heap-allocating intermediate tuples.
- **Virtual-object escape elimination:** Graal/Truffle partial escape analysis achieves a similar unboxing effect dynamically, while explicit visitor/callback code generators in TypeScript/Rust/Go achieve it statically at compile time.

---

## pe-072 — Rank #72 | Tier A | Score 75.0 — Indiscriminate CPS Conversion and Accumulating-Continuation Divergence

- **Citations:** Ch 12 §12.3.1, p. 272, Jones, Gomard & Sestoft (1993).
- **Rule:** Apply CPS conversion strictly selectively to functions that actually separate mixed static/dynamic contexts or unbox partially static returns; never CPS-convert recursive functions looping under dynamic control where each recursive step wraps the previous continuation in a larger closure.

### Mechanics / Algorithms / Formalisms

#### 1. The Accumulating-Continuation Divergence Pattern
Consider standard list `append` where `xs` is dynamic (`D`) and `ys` is static (`S`), naively converted to CPS:
```scheme
;; Direct style: terminates cleanly under specialization (xs is D, ys is S)
(define (append xs ys)
  (if (null? xs)
      ys
      (cons (car xs) (append (cdr xs) ys))))

;; Indiscriminate CPS: NON-TERMINATES during specialization!
(define (append-cps xs ys k)
  (if (null? xs)
      (k ys)
      (append-cps (cdr xs)
                  ys
                  (lambda (t) (k (cons (car xs) t))))))
```
Trace what happens during specialization with `xs = D`, `ys = '(1 2)`, initial `k_0 = id`:
```text
Call 0:  append-cps(xs,     '(1 2),  k_0)
Call 1:  append-cps(cdr xs, '(1 2),  k_1 = λt. k_0(cons(car xs, t)))
Call 2:  append-cps(cddr xs,'(1 2),  k_2 = λt. k_1(cons(car(cdr xs), t)))
...
Call n:  append-cps(...,    '(1 2),  k_n = λt. k_{n-1}(...))   [unbounded static closure!]
```
Because `(null? xs)` is dynamic (`D`), the specializer must specialize the `else` branch. Inside that branch, `k` is a **static higher-order parameter** whose syntactic/closure representation grows strictly larger on every recursive call (`k_0 -> k_1 -> k_2 -> ...`). Polyvariant memoization sees an infinite sequence of distinct static arguments and diverges, attempting to emit an infinite residual program.

#### 2. Secondary Cost: First-Order -> Higher-Order Degradation
Blind global CPS elevates simple first-order programs into closure-passing higher-order programs:
- First-order BTAs can no longer analyze the program without closure analysis (0-CFA).
- Dynamicized continuations materialize heap-allocated closures in residual code unless removed by a direct-style back-translation pass.

#### 3. Safe Selective-CPS Criterion
Before CPS-converting function `f`:
1. Confirm `f` either bridges a mixed `ifd`/lookup or returns a partially static tuple.
2. Verify every recursive call to `f` under a **dynamic** branch passes `k` unchanged (tail-recursive in `k`), or passes a continuation drawn from a **bounded finite set** of static continuations.
3. If `f` grows `k` under dynamic control, keep `f` in direct style (or generalize `k` to `D`—which usually negates the CPS benefit).

### Failure Modes & Traps
- **Unbounded closure accumulation under dynamic control:** Creating `λt. k(frame(t))` inside a dynamic-condition recursion guarantees specializer non-termination.
- **Unnecessary higher-order lifting:** Converting loops that do not separate static/dynamic stages hurts BTA precision and bloats residual closure allocations.

### Modern Engineering Mapping
- **C++ template / Rust const-generic recursion explosions:** Wrapping callback/iterator types inside a runtime-controlled recursive builder causes unbounded type-level instantiation depth.
- **JIT trace-compilation bailouts:** Recording dynamically bounded loops that allocate nested closures/continuations per iteration breaks trace stability and triggers deoptimization.
- **Staged pipeline / middleware builders:** Recursively wrapping dynamic request steps in nested higher-order callbacks during static pipeline compilation.

---

## pe-086 — Rank #86 | Tier B | Score 69.0 — Dual Eta Conversion to Shield Static Closures and Hide Dynamic Functions

- **Citations:** Ch 12 §12.4 & Ex 12.5, pp. 273–274, 276, Jones, Gomard & Sestoft (1993), citing Anders Bondorf (1991).
- **Rule:** Use eta-expansion (`M ==> λz. (M z)`, `z ∉ FV(M)`) in two dual binding-time repairs: (1) when a static closure `f` escapes into a dynamic/residual call `(g f)`, eta-expand the escaping occurrence `(g (λz. (f z)))` to shield `f` from being tainted dynamic; (2) when a static conditional merges a static closure `x` and a dynamic function `y`, eta-expand `y` to `(λz. (y z))` so both arms have static-closure binding time and the static arm still reduces.

### Mechanics / Algorithms / Formalisms

#### 1. Shielding an Escaping Static Closure (Preventing Backward Dynamic Taint)
Suppose `f` is a statically known lambda `(lambda (u) (+ u 1))`, used in two places: a static application `(f 10)` and a dynamic call `(g_dyn f)` where `g_dyn` is unknown at specialization time:
```scheme
;; Before: passing f into dynamic g_dyn forces f's binding time to D everywhere!
(let ((f (lambda (u) (+ u 1))))
  (pair (f 10) (g_dyn f)))
;; Result: f is D -> (f 10) cannot beta-reduce at specialization time!

;; After eta-shielding the escaping use:
(let ((f (lambda (u) (+ u 1))))
  (pair (f 10) (g_dyn (lambda (z) (f z)))))
;; Result:
;;   - Outer wrapper (lambda (z) (f z)) absorbs the D classification (becomes residual lambdad)
;;   - Inside the wrapper, (f z) beta-reduces statically to (+ z 1)!
;;   - Direct use (f 10) beta-reduces statically to 11!
;;   - Emitted residual code: (pair 11 (g_dyn (lambda (z) (+ z 1))))
```

#### 2. Hiding a Dynamic Function Inside a Static Closure Wrapper (`D ==> S -> D`)
Suppose a static conditional selects between a static closure `x` and a dynamic function `y`, and immediately applies the result:
```scheme
;; Before: static (if (= a 2) ...) merges x (static closure) with y (D) -> entire if becomes D!
((if (equal? a 2) x y) 3)
;; Even when a = 2 is statically known, (x 3) fails to beta-reduce because the if's type is D!

;; After eta-wrapping the dynamic arm y:
((if (equal? a 2) x (lambda (z) (y z))) 3)
;; Binding times:
;;   - x has binding time: Static Closure (S_cl)
;;   - (lambda (z) (y z)) has binding time: Static Closure (S_cl) containing dynamic y
;;   - Join: S_cl ⊔ S_cl = S_cl!
;; When a = 2: specializes to beta-reduced (x 3).
;; When a != 2: specializes to ((lambda (z) (y z)) 3) -> (y 3) with zero wrapper overhead!
```

#### 3. Critical Application: CPS Interpreters (Ex 12.5)
In CPS interpreters (`ev e env k`), two places require eta-expansion to avoid collapsing the whole interpreter to residual code:
- Passing a static continuation `k` into a dynamic residual function application `(w1 w2 k)` -> eta-shield `k`: `(w1 w2 (lambda (v) (k v)))`.
- Passing a dynamic residual continuation `c1` into recursive `(ev body env c1)` -> eta-wrap `c1`: `(ev body env (lambda (v) (c1 v)))` so `ev`'s continuation parameter stays a static closure!

### Failure Modes & Traps
- **Expecting eta to make `y` static:** Eta-expansion does *not* make the dynamic function `y` statically known—`y` remains dynamic inside the wrapper; it only lifts the *outer closure shell* to static-closure binding time (`D => S -> D`) so the enclosing conditional or parameter stays static.
- **Omitting eta in CPS interpreters:** Failing to eta-shield escaping continuations or eta-wrap incoming dynamic continuations causes monovariant closure BTA to taint `k` to `D` across the entire interpreter, destroying compilation.
- **Call-by-value divergence caveat:** Under call-by-value, eta-expanding an arbitrary expression `E` (rather than a value/variable `y`) into `(lambda (z) (E z))` delays evaluation of `E`—ensure `M` is a variable or already-evaluated pure value before eta-expanding.

### Modern Engineering Mapping
- **Higher-order compiler worker/wrapper & closure specialization:** OCaml Flambda, GHC worker/wrapper, and Scala LMS (`Rep[A => B]` vs `Rep[A] => Rep[B]` coercions).
- **Generic/inlined callback adapters in Rust/TypeScript/C++:** Wrapping a monomorphized generic closure in a thin adapter only at the dynamic `dyn Fn`/FFI boundary so internal call sites stay statically inlined.

---

## pe-098 — Rank #98 | Tier B | Score 65.0 — Parametricity ('Free Theorem') Transformations for Static Table Precomputation

- **Citations:** Ch 12 §12.5, p. 274, Jones, Gomard & Sestoft (1993), originating from Holst & Hughes (1990) and Wadler (1989).
- **Rule:** When a pure static function `f` is applied to the output of a polymorphic selector indexing a static container `xs` by a dynamic key `i`, push `f` inside the selector using its parametricity free theorem (`f (select i xs) ==> select i (map f xs)`) so partial evaluation precomputes the entire transformed table statically.

### Mechanics / Algorithms / Formalisms

#### 1. Wadler's Free Theorem for Polymorphic Indexing
For any parametrically polymorphic selector:
```haskell
select :: forall a. Nat -> List a -> a
```
Parametricity guarantees that `select` cannot inspect element values—it can only route them—which mechanically entails the algebraic law for any total/strict function `f : A -> B`:
```haskell
f (select i xs)  ==  select i (map f xs)
```
Under ordinary single-stage evaluation, the right-hand side is strictly *worse*: it computes `f` on every element of `xs` instead of just element `i`.

#### 2. Why It Wins Under Partial Evaluation (Holst & Hughes, 1990)
Assign binding times: `f : S`, `xs : S`, `i : D`.
- **Left-hand side `f (select i xs)`:**
  - `select i xs` has binding time `D ⊔ S = D`.
  - Therefore `f (select i xs)` is dynamic (`D`)—`f` executes at runtime on every lookup!
- **Right-hand side `select i (map f xs)`:**
  - `map f xs` has binding time `S ⊔ S = S`!
  - Partial evaluation precomputes `ys = map f xs` completely at specialization time.
  - Residual program executes only `select i ys`—a single `O(1)` lookup into a precomputed constant table!

#### 3. Generalizing to Other Polymorphic Containers
The same free-theorem pattern applies to any polymorphic functor/container `F` with `fmap`:
```text
f (lookup_map d_key s_map)   ==>   lookup_map d_key (map_values f s_map)
f (tree_find d_path s_tree)  ==>   tree_find d_path (map_tree f s_tree)
```

### Failure Modes & Traps
- **Impure or partially diverging `f`:** If `f` has side effects (I/O, mutation) or can crash/diverge on elements of `xs` that are never selected by runtime `i`, computing `map f xs` eagerly breaks strictness and effect equivalence.
- **Huge static containers `xs`:** If `xs` has millions of entries and `f` is expensive or expands element size dramatically, precomputing `map f xs` explodes specialization time and bloats residual constant tables / binary size.
- **Non-parametric selectors:** Overloaded/ad-hoc selectors that inspect element contents (e.g., `Eq`/`Ord`-constrained lookups on the *value* rather than key) do not obey the free theorem unless `f` commutes with the key comparator.

### Modern Engineering Mapping
- **Compile-time lookup-table generation:** C++ `constexpr` / Rust `const fn` / Zig `comptime` precomputing CRC tables, trig tables, serialization descriptors, or state-transition tables from static specs.
- **Query & tensor optimizer rewrites:** Pushing deterministic static projections through static dictionary-encoded columns (`f(dict[code]) -> (map f dict)[code]`) in Parquet/DuckDB/Velox.
- **AI / retrieval pipelines:** Precomputing static tool-schema embeddings or compiled prompt templates over a fixed static registry before dynamic runtime selection by query/intent ID.
