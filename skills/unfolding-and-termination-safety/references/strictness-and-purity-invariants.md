# Strictness, Evaluation Order & Purity Invariants

> Back to [SKILL.md](../SKILL.md)
>
> **Primary Source:** Jones, Neil D., Carsten K. Gomard, and Peter Sestoft. *Partial Evaluation and Automatic Program Generation*. Prentice Hall International, 1993 (ISBN 0-13-020249-5).
>
> **Covered Items:** `pe-062` (A), `pe-083` (B)

This reference defines the semantic foundation that every unfolding, constant-folding, memoization, and dead-argument-elimination pass must preserve: the distinction between program syntax and partial mathematical functions (`⊥`), explicit store threading for impure state, and strict adherence to target evaluation order (CBV vs. CBN, `Y_v` vs. `Y_n`).

---

## `pe-062` — Rank #62 | Tier A | Score 77.0 | Separating Program Syntax from Mathematical Partial Functions & State Side Effects

- **Citations:** Ch 2, §§2.1 & 2.4, pp. 23–26, 36–37 — Jones, Gomard & Sestoft (1993)

### Rule
Before applying constant folding, common-subexpression elimination, memoization, or unfolding to any procedure, verify **purity (single-valuedness)** and preserve **partiality (`⊥` equivalence)**; model mutable state explicitly as a finite store map updated via `σ[x ↦ v]` rather than treating stateful procedures as pure mathematical functions.

### Mechanics / Algorithms / Formalisms

#### 1. Syntax vs. Extensional Meaning (Partial Functions with `⊥`)
Program texts (`p ∈ L-programs`) and mathematical functions (`f : A ⇀ B`) live in separate worlds:
- Many syntactically distinct programs compute the exact same mathematical function (which is what makes optimization and partial evaluation possible).
- Some mathematical functions have no algorithm at all (uncomputable functions).
- Because programs may loop forever or abort, a program's denotation is a **partial function** `[[p]] : A ⇀ B`, represented as a total function into a lifted domain `A → B_⊥` where `B_⊥ = B ∪ {⊥}` and `⊥` denotes non-termination/undefinedness.

#### 2. Extensional Partial-Function Equivalence
A transformation `p ⇝ p'` (including specialization `p_s = mix(p, s)`) is semantically faithful iff for all inputs `d`:
```text
[[p]](s, d)  =  [[p_s]](d)
```
where `=` is **strong equality on `B_⊥`**:
- If `[[p]](s, d) = v ∈ B`, then `[[p_s]](d) = v`.
- If `[[p]](s, d) = ⊥` (diverges), then `[[p_s]](d) = ⊥` (must also diverge, unless the language/spec explicitly adopts a weaker partial-correctness contract allowing improved termination).

#### 3. Impure Procedures & Explicit Store Threading (`σ[x ↦ v]`)
An imperative procedure that reads or mutates global state (e.g., `counter++` returning `1`, then `2`, then `3` on identical argument `()`) is **not** a mathematical function `A ⇀ B` because a mathematical function is single-valued (`f(1)` cannot equal both `1` and `2`).

To reason soundly about imperative code during transformation or specialization, model the mutable heap/store explicitly as a finite partial map `σ : Loc ⇀ Val`, updated by functional override:
```text
σ[x_1 ↦ v_1, ..., x_n ↦ v_n](y) =
    v_i    if y = x_i (taking the rightmost matching binding if repeated)
    σ(y)   otherwise
```
An imperative command or procedure then denotes a pure state-transforming partial function:
```text
[[cmd]] : (Input × Store) ⇀ (Output × Store)
```
Memoization, folding, or unfolding of `cmd(x)` is valid **only** when the relevant slice of `Store` is statically known, immutable, or explicitly included in the cache key and threaded in execution order.

### Failure Modes & Traps
- **Memoizing/folding stateful calls:** Caching `f(1)` or folding `f(1) + f(1)` into `2 * f(1)` when `f` mutates a global counter, writes I/O, or allocates fresh identities silently corrupts program behavior.
- **Testing only terminating cases:** Validating a transformation solely on inputs where `[[p]]` terminates misses bugs that convert `⊥` into a concrete value (or vice versa), breaking CBV semantics.
- **Confusing syntax with fixed semantics:** Assuming a syntactic operator like `+` or `==` has universal algebraic laws (e.g., commutativity, associativity, totality) independent of the language's semantic mapping (floating-point NaN/rounding, overflow traps, overloaded operators).

### Modern Engineering Mapping
- **Compiler IR effect modeling:** SSA memory tokens / MemorySSA in LLVM, monadic `IO`/`ST` separation in Haskell, alias/mutability discipline in Rust.
- **Caching & build systems:** Hermetic build rules (Bazel/Nix) and memoization layers requiring explicit dependency/state inputs in cache keys.
- **Staged AI & agent pipelines:** Deterministic replay and memoization of tool calls—pure read-only transforms may be cached/reordered, while stateful/external side-effecting tool calls must thread explicit state tokens and preserve execution order.

---

## `pe-083` — Rank #83 | Tier B | Score 70.0 | Evaluation-Order Tradeoffs: Call-by-Name Completeness vs. Call-by-Value & Fixed-Point Combinators (`Y_n` vs. `Y_v`)

- **Citations:** Ch 3, §§3.2 (3.2.5–3.2.6), 3.3.2, 3.6, pp. 48–50, 53–54, 61 — Jones, Gomard & Sestoft (1993)

### Rule
Match fixed-point encodings, argument representations, and unfolding rules strictly to the target language's evaluation order: use the eta-protected fixed-point combinator `Y_v` (or explicit recursive environments) and strict argument preservation under **call-by-value (CBV)**, and delayed closure thunks/suspensions under **call-by-name (CBN)**; never unfold by dropping potentially diverging arguments in CBV or use `Y_n` in a strict evaluator.

### Mechanics / Algorithms / Formalisms

#### 1. Church–Rosser Confluence vs. Termination Completeness
- **Church–Rosser Theorem:** If an expression `e` reduces to a constant `c_1` via one reduction sequence and to `c_2` via another, then `c_1 = c_2`. Evaluation order never changes the *value* of a terminating pure lambda expression.
- **Normal-Order (CBN) Completeness:** Evaluation order *does* govern **termination**. Call-by-name (reducing the leftmost-outermost redex first) is **complete**: if *any* reduction sequence reaches a constant, CBN will reach it. Call-by-value (applicative order: evaluating arguments before substitution) is **incomplete**: it diverges on unused non-terminating arguments.

*Classic divergence witness:*
```text
Let Ω = (λy. y y)(λy. y y)     -- loops forever
Consider: (λx. 1 + 2) Ω

- Under CBN (normal order):  (λx. 1 + 2) Ω  -->  1 + 2  -->  3   (terminates!)
- Under CBV (applicative):   (λx. 1 + 2) Ω  -->  (λx. 1 + 2) Ω  -->  ...  (⊥!)
```
Similarly, in recursion equations `h(x, y) = if x = 0 then 0 else h(x - 1, h(x, y))`, `h(1, 2)` terminates under CBN (never forcing the second argument once `x = 0`) but diverges under CBV.

#### 2. Fixed-Point Combinators: `Y_n` (CBN) vs. `Y_v` (CBV)
Because CBV evaluates operands before applying operators, the textbook Curry combinator `Y_n` diverges immediately in any strict language:
```text
-- CBN Fixed-Point Combinator (LOOPS IMMEDIATELY UNDER CBV!)
Y_n = λh. (λx. h (x x)) (λx. h (x x))

-- Why Y_n diverges under CBV:
-- Y_n F  -->  (λx. F (x x)) (λx. F (x x))
--        -->  F ((λx. F (x x)) (λx. F (x x)))
--        -- CBV must evaluate argument ((λx. F (x x)) (λx. F (x x))) BEFORE calling F!
--        -->  F (F ((λx. F (x x)) (λx. F (x x))))  -->  ⊥

-- CBV Fixed-Point Combinator (eta-protected / Z combinator)
Y_v = λh. (λx. h (λa. (x x) a)) (λx. h (λa. (x x) a))

-- Why Y_v terminates under CBV:
-- (λa. (x x) a) is a lambda abstraction -> ALREADY A VALUE under CBV!
-- Self-application (x x) is delayed until the recursive function actually receives argument a.
```

#### 3. Representing Arguments in CBN Interpreters (Thunks / Suspensions)
A CBN interpreter cannot pass evaluated values in its environment `ρ`; it must bind each formal parameter to a **thunk (suspension)**—a zero-argument closure pairing the unevaluated argument expression with its defining environment `(e_arg, ρ_call)`:
```text
eval_CBN(e1 e2, ρ) =
  let Closure(x, body, ρ_fn) = eval_CBN(e1, ρ)
  let thunk = Thunk(e2, ρ)                      // Do NOT evaluate e2 here!
  return eval_CBN(body, ρ_fn[x ↦ thunk])

eval_CBN(var x, ρ) =
  let Thunk(e_arg, ρ_arg) = ρ(x)
  return eval_CBN(e_arg, ρ_arg)                 // Force on demand (memoize for Call-by-Need!)
```

#### 4. Impact on Unfolding & Partial Evaluation
- **Unfolding CBV with CBN rules (unsafe):** Beta-reducing `(λx. 1 + 2) e_dyn` to `1 + 2` drops `e_dyn`. If `e_dyn` diverges at runtime, specialization silently changed `⊥` into `3`.
- **Pre-evaluating CBN arguments eagerly (unsafe):** Evaluating a static or dynamic argument before substituting into a CBN callee can introduce non-termination (`⊥`) where the original CBN program ignored the argument and terminated.

### Failure Modes & Traps
- **Using `Y_n` in a strict interpreter or specializer:** Causes immediate stack overflow / infinite recursion before the recursive body even inspects its base case.
- **CBN-style dead-argument elimination on CBV code:** Silently alters termination (`⊥ -> v`) and drops exceptions/side effects; always keep unused dynamic arguments evaluated via `let_d` (`pe-015`) unless termination and purity are proved.
- **Unmemoized CBN thunks (Exercise 3.3):** Implementing CBN without updating thunks on first force (call-by-need) causes repeated re-evaluation—reintroducing exponential work blowup (`pe-003`) whenever a parameter is used more than once.

### Modern Engineering Mapping
- **Strict vs. lazy runtimes:** ML, Scheme, Rust, TypeScript/JS, Python (CBV—require `let` preservation and `Y_v`/eta-thunking to delay computation) vs. Haskell and Nix (lazy / call-by-need with memoized thunks).
- **Compiler dead-argument elimination & inlining:** Proving totality/purity (`willreturn` + `nounwind` + `readonly` in LLVM) before deleting an unused argument or hoisting an expression out of a branch.
