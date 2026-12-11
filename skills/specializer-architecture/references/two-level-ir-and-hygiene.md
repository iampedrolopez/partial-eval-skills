# Two-Level IRs, Staging Coercions & Fresh-Name Hygiene

> **Parent Skill:** [SKILL.md](../SKILL.md) (`specializer-architecture`)  
> **Primary Source:** Jones, Neil D., Carsten K. Gomard, and Peter Sestoft (with chapters by Lars Ole Andersen and Torben Mogensen). *Partial Evaluation and Automatic Program Generation*. Prentice Hall International, 1993. ISBN 0-13-020249-5.  
> **Covered Items (`5`):** `pe-017` (S), `pe-020` (S), `pe-029` (S), `pe-061` (A), `pe-065` (A)

This reference covers the core architectural decisions for representing staged code and values inside a specializer: offline two-level vs. online tagged-sum execution, explicit stage coercions (`lift`), precomputed IR metadata and macro desugaring for self-application, and capture-avoiding alpha-renaming (`newname`) when reducing under binders.

---

## `pe-017` — Offline Two-Level Specialization vs. Online Tagged-Value Reducer Architecture

- **Rank:** `#17` | **Tier:** `S` | **Weighted Score:** `96.0`
- **Citations:** Ch 1 §1.7 (pp. 17–19); Ch 4 §4.4.7, §4.8.1 (pp. 84, 91); Ch 7 §7.1–7.2 (pp. 144–148, 150–151) — Jones, Gomard & Sestoft (1993)

### Rule
Choose a two-phase **offline** architecture (`BTA -> annotated two-level IR -> untagged kernel`) whenever specialization throughput, modular pass separation, predictable staging costs, or self-application (`cogen`) matters. When maximum per-value dynamic precision warrants a single-phase **online** reducer, wrap every runtime object in an explicit discriminated tagged sum (`ConcreteVal | ResidualExpr`) so static data can never be confused with residual syntax.

### Mechanics / Algorithms / Formalisms

Every partial evaluator resolves three orthogonal decision axes:
1. **Operator action:** evaluate statically (`eval`) vs. construct residual code (`build`).
2. **Variable binding time:** look up concrete static value vs. emit residual variable/expression.
3. **Call action:** unfold inline vs. residualize/memoize a specialized function call.

**Online Value Domain (Tagged Sum — Mandatory):**
```text
OnVal = Concrete(v : Value) | Residual(e : Expr)
```
In an online reducer `spec_on(expr, env) -> OnVal`, every primitive operator inspects runtime tags:
```python
def spec_on(expr, env):
    match expr:
        case Const(v):
            return Concrete(v)
        case Var(x):
            return env[x]  # already tagged Concrete or Residual
        case Op(op, args):
            vals = [spec_on(a, env) for a in args]
            if all(isinstance(v, Concrete) for v in vals):
                return Concrete(apply_op(op, [v.val for v in vals]))
            # Coerce any Concrete operand into a quoted Residual constant
            res_args = [Const(v.val) if isinstance(v, Concrete) else v.expr for v in vals]
            return Residual(Op(op, res_args))
```
Because `OnVal` is a disjoint sum, a static S-expression value `Concrete(['+', 'x', 'y'])` is never misread as `Residual(Op('+', [Var('x'), Var('y')]))`.

**Offline Pipeline (Untagged Union — Pre-Resolved Decisions):**
```text
Phase 1 (PRE / BTA):  p_ann = annotate(p, BTA(p, bt_in1))
Phase 2 (SPEC-OFF):   p_res = spec_off(p_ann, in1)
```
In `spec_off`, the value domain is an *untagged* union `OffVal = Value ∪ Expr` because every syntax node already declares its stage (`ops` vs. `opd`, `ifs` vs. `ifd`, `calls` vs. `calld`). The kernel obeys tags blindly with zero runtime tag dispatch:
```python
def spec_off(ann_expr, s_env, d_env):
    match ann_expr:
        case OpS(op, args):
            return apply_op(op, [spec_off(a, s_env, d_env) for a in args])  # -> Value
        case OpD(op, args):
            return Op(op, [spec_off(a, s_env, d_env) for a in args])        # -> Expr
        case Lift(e):
            return Const(spec_off(e, s_env, d_env))                         # Value -> Expr
```
This separation makes `spec_off` itself trivial to analyze statically during self-application (`mix(mix, interp)`), because specialization control flow depends solely on the static annotated AST `p_ann` rather than dynamic concrete values.

### Failure Modes & Traps
- **Self-applying an online reducer:** Online branch tests inspect concrete values that become dynamic during `mix(mix, interp)`. The resulting compiler retains large chunks of the online reducer and tag-checking interpreter. *Guard:* Always use offline BTA + annotated IR when generating compilers or generating extensions.
- **Untagged online reduction in homoiconic languages:** Representing `OnVal` as raw Python lists, JSON objects, or Lisp S-expressions causes static AST data (e.g., `'(+ x y)`) to collide with residual AST code. *Guard:* Enforce distinct wrapper types or tagged records (`Concrete`/`Residual`) across the entire online evaluator.
- **Division-table lookup inside the hot loop:** Keeping BTA results in an external lookup table instead of pre-annotating the IR forces repeated hash lookups and pollutes specialization binding times. *Guard:* Lower divisions into a two-level annotated AST before running the kernel.
- **Monolithic coupling:** Blending binding-time heuristics directly into code generation prevents independent testing of staging safety vs. code emission. *Guard:* Treat BTA/annotation and specialization as strictly separate passes with a serialized IR boundary.

### Modern Engineering Mapping
- **Offline two-level staging:** MetaOCaml (`.<e>.`, `.~e`), Scala 3 Quotes/Splices, Zig `comptime`, C++ `consteval`/`constexpr`, Terra, and AOT graph-capture passes in ML compilers (shape inference -> lowered kernel codegen).
- **Online tagged reducers:** PyPy meta-tracing, Graal/Truffle partial evaluation with online speculation, and JAX/TorchDynamo tracing proxies that box dynamic values in `Tracer`/`Proxy` wrappers to distinguish them from concrete Python values.

---

## `pe-020` — Two-Level Lambda Calculus Evaluator and Fresh-Name Hygiene under Unfolding

- **Rank:** `#20` | **Tier:** `S` | **Weighted Score:** `96.0`
- **Citations:** Ch 8 §8.2 (pp. 166–169) — Jones, Gomard & Sestoft (1993)

### Rule
Whenever a specializer, macro expander, or AST stager emits a residual binder (`lambda`, `let`, loop index, or residual parameter), immediately alpha-rename the binder with a fresh unique identifier (`newname`) and bind the source variable to that fresh name in the specialization environment; seed all free dynamic variables with distinct fresh names up front. Never reuse source identifier strings verbatim across unfolded scopes.

### Mechanics / Algorithms / Formalisms

The two-level lambda calculus (`2Lam`, used in *Lambdamix*) partitions syntax into static constructs (`λ`, `@`, `fix`, `if`, `op`) and underlined dynamic constructs (`λ̲`, `@̲`, `fix̲`, `if̲`, `op̲`) bridged by `lift`. Its two-level semantic domain is:
```text
2Val = Const + 2Funval + Code
2Env = Var -> 2Val
```

**Denotational Two-Level Evaluator `T : 2Expr -> 2Env -> 2Val`:**
```text
T[[ c ]] ρ                     = inConst(c)
T[[ x ]] ρ                     = ρ(x)
T[[ lift e ]] ρ                = inCode(build-const(projConst(T[[ e ]] ρ)))

-- Static constructs execute directly at specialization time:
T[[ λx. e ]] ρ                 = inFun(λv. T[[ e ]] ρ[x ↦ v])
T[[ e1 @ e2 ]] ρ               = projFun(T[[ e1 ]] ρ) (T[[ e2 ]] ρ)
T[[ if e1 e2 e3 ]] ρ           = if projConst(T[[ e1 ]] ρ) then T[[ e2 ]] ρ else T[[ e3 ]] ρ

-- Dynamic constructs emit residual ASTs via strict builders:
T[[ λ̲x. e ]] ρ                 = let nx = newname(x) in
                                 inCode(build-lambda(nx, projCode(T[[ e ]] ρ[x ↦ inCode(build-var(nx))])))
T[[ e1 @̲ e2 ]] ρ               = inCode(build-app(projCode(T[[ e1 ]] ρ), projCode(T[[ e2 ]] ρ)))
T[[ fix̲ e ]] ρ                 = inCode(build-fix(projCode(T[[ e ]] ρ)))
T[[ if̲ e1 e2 e3 ]] ρ           = inCode(build-if(projCode(T[[ e1 ]] ρ),
                                                  projCode(T[[ e2 ]] ρ),
                                                  projCode(T[[ e3 ]] ρ)))
```

**Initial Environment Seeding:**
For a residualized entry expression with free dynamic parameters `d1, ..., dk`:
```python
counter = 0
def newname(base: str) -> str:
    nonlocal counter
    counter += 1
    return f"{base}_{counter}"

rho_init = {d: Code(Var(newname(d))) for d in free_dynamic_vars}
```
When static application `(λf. f @̲ (f @̲ z)) (λ̲x. x +̲ 1)` unfolds `λ̲x` twice, each occurrence receives its own fresh binder (`x_1`, `x_2`), guaranteeing zero shadowing or accidental capture even if nested binders appear inside `e`.

### Failure Modes & Traps
- **Verbatim binder emission:** Emitting `build-lambda(x, ...)` using source name `x` causes inner residual lambdas to capture outer references to `x` whenever static unfolding duplicates a dynamic abstraction into nested scopes. *Guard:* Route every residual binder creation through a monotonic `newname` generator and shadow `rho[x -> Code(Var(nx))]`.
- **Unseeded free dynamic variables:** Omitting free dynamic parameters from `rho_init` produces unbound lookups or accidental collisions with freshly emitted inner binders sharing the same base name. *Guard:* Allocate fresh names for all free dynamic inputs before calling `T`.
- **Non-deterministic gensym in reproducible builds:** Using pointer addresses or random UUIDs in `newname` breaks deterministic compilation and test snapshots. *Guard:* Use a scoped deterministic counter (`f"{base}_{id}"`).

### Modern Engineering Mapping
- **Hygienic macro systems:** Racket/Scheme `syntax-case` marks, Rust `proc_macro` hygiene spans, Elixir `Macro.unique_var`.
- **Normalization by Evaluation (NbE):** Quote/reify freshness counters generating unique binders during type-checking and partial evaluation in proof assistants (Agda, Idris, Lean).
- **Staged DSLs & JITs:** MetaOCaml/LMS fresh symbol generation for residual `let` and `lambda` bindings; LLVM SSA value naming.

---

## `pe-029` — Two-Level Annotated Syntax and Explicit `lift` Stage Coercions

- **Rank:** `#29` | **Tier:** `S` | **Weighted Score:** `92.0`
- **Citations:** Ch 5 §5.3 (pp. 110–112) — Jones, Gomard & Sestoft (1993)

### Rule
Lower binding-time analysis divisions into an explicit two-level IR before specialization: split every function's signature and call sites into separate static and dynamic parameter/argument lists, tag every construct with its stage (`ifs`/`ifd`, `calls`/`calld`, `ops`/`opd`), and insert an explicit `(lift e)` coercion at every site where a static expression enters a dynamic context. Never mix raw values and residual ASTs implicitly inside `reduce`.

### Mechanics / Algorithms / Formalisms

**Two-Level Annotated Grammar (First-Order Functional Core):**
```text
Def  ::= (define (f (sv1 ... svm) (dv1 ... dvn)) Body)
Expr ::= (quote c) | svar | dvar
       | (lift Expr_S)
       | (ops  op Expr_S ...) | (opd  op Expr_D ...)
       | (ifs  Expr_S Expr Expr) | (ifd Expr_D Expr_D Expr_D)
       | (calls f (Expr_S ...) (Expr_D ...))
       | (calld f (Expr_S ...) (Expr_D ...))
```

**Exact `lift` Insertion Contexts (Well-Formedness Rules):**
Let `bt(e) ∈ {S, D}` be the expression's binding time under the function's division, and `ctx ∈ {S, D}` be the required context binding time. Define `wrap(e, ctx)`:
```python
def wrap(e_ann, e_bt, ctx):
    if ctx == 'D' and e_bt == 'S':
        return ('lift', e_ann)
    assert not (ctx == 'S' and e_bt == 'D'), "Binding-time congruence violation!"
    return e_ann
```
A dynamic context (`ctx = 'D'`) is required at **five** exact boundaries:
1. Every argument in the dynamic argument list of `calls` or `calld`.
2. Every operand of a dynamic primitive operator `opd`.
3. The condition and both branches of a dynamic conditional `ifd`.
4. **Both branches** of a static conditional `ifs` that itself sits in a dynamic context (`ctx = 'D'`).
5. The body of any function whose return binding time is `D` (including residualized `calld` targets).

During specialization, `spec(lift e)` evaluates `e` to a static host value `v` and wraps it as a residual constant AST node `(quote v)` — guaranteeing an invariant that every `S`-context expression evaluates to a host `Value` and every `D`-context expression evaluates to a residual `Expr`.

### Failure Modes & Traps
- **Missing `lift` at monovariant callee boundaries:** A caller passes a static expression `e` to a parameter that the callee's division classifies as `D`. Without `(lift e)`, the raw value `v` leaks into residual AST construction and crashes emission or produces malformed syntax. *Guard:* Apply `wrap(e, bt(e), param_bt)` systematically at every call site.
- **Unpropagated dynamic context through `ifs`:** Treating `ifs` branches as static just because the test is static leaves raw values emitted when `ifs` sits inside an `opd` or dynamic function body. *Guard:* Pass `ctx` unchanged into both branches of `ifs`: `annot(e_then, ctx)` and `annot(e_else, ctx)`.
- **Double-lifting dynamic expressions:** Wrapping a `D`-classified expression in `lift` turns a residual AST node `(+ x 1)` into a quoted literal `(quote (+ x 1))`, corrupting runtime semantics. *Guard:* Assert `e_bt == 'S'` before creating any `lift` node.

### Modern Engineering Mapping
- **Multi-stage type systems:** MetaOCaml `lift : 'a -> 'a code`, Scala 3 `Expr.apply` / `ToExpr[T]`, LMS `unit : T => Rep[T]`.
- **Template & query compilers:** Explicit parameter-literal escaping vs. SQL AST fragments; Rust `quote!` interpolation (`#var`) enforcing `ToTokens` serialization at compile-time/runtime boundaries.

---

## `pe-061` — Two-Level IR with Precomputed Occurrence Metadata and Macro Desugaring for Self-Application

- **Rank:** `#61` | **Tier:** `A` | **Weighted Score:** `79.0`
- **Citations:** Appendix A §A.2.1–A.2.2 & §A.3 (`scheme0.ss`, pp. 378–382) — Jones, Gomard & Sestoft (1993)

### Rule
For a self-applicable specializer or compiler-generator IR, keep the core language tiny and pure with explicit two-level tags and `lift`, precompute static unfolding metadata (such as `{0, 1, >=2}` dynamic parameter occurrence counts) into function headers during the annotation pass rather than scanning ASTs during specialization, desugar ergonomic surface syntax (`slet`, accessors) in a prepass, and mangle structured specialized names into flat valid target identifiers in a postpass.

### Mechanics / Algorithms / Formalisms

**1. Precomputed 3-Point Occurrence Abstract Domain:**
To avoid work duplication during call unfolding without repeatedly traversing ASTs inside the specializer loop, the annotator computes dynamic parameter use counts over the 3-point semiring `Occ = {0, 1, 2}` (where `2` represents `>= 2`):
```text
Sequential/both-executed combination (⊕):  a ⊕ b = min(2, a + b)
Exclusive-branch combination (⊔):          a ⊔ b = max(a, b)
```
These counts are embedded directly into each annotated function's header tuple:
```text
AnnotatedName ::= ((base_fun_name . dyn_var_occs) . sd_pattern)
Example:          ((eval . (1 2)) . (S D D))
```
At specialization time, deciding whether an argument expression can be safely substituted inline is an `O(1)` lookup on `dyn_var_occs` (`occ <= 1` or trivial residual expression).

**2. Table-Driven Macro Desugaring (`desugar` / `slet`):**
Rather than bloating the core BTA and specializer with `let`, `cond`, `case`, or record selectors, the source pipeline runs a lightweight prepass (`scheme0.ss`):
```python
def desugar(expr, sugar_table):
    match expr:
        case ('slet', bindings, body):
            # Textual macro substitution into core Scheme0 before BTA
            return substitute_all(desugar(body, sugar_table),
                                  {k: desugar(v, sugar_table) for k, v in bindings})
        case (head, *args) if head in sugar_table:
            return desugar(sugar_table[head](*args), sugar_table)
        case (head, *args):
            return (head, *[desugar(a, sugar_table) for a in args])
        case atom:
            return atom
```
This lets authors write readable specializers (including `mix` itself) while keeping the core IR minimal enough to self-apply cleanly.

**3. Deterministic Post-Pass Symbol Mangling (`rename`):**
During specialization, polyvariant functions are naturally keyed by structured tuples `(annotated_name . static_values)`. A linear post-pass maps every unique structured key deterministically onto a flat host identifier (`f*SDD-1`, `f*SDD-2`, ...) across definitions and call sites.

### Failure Modes & Traps
- **Rescanning ASTs for use counts inside the specializer:** Causes quadratic specialization overhead and forces the occurrence-counting traversal itself to execute dynamically during self-application. *Guard:* Compute `{0, 1, 2}` occurrence vectors once during `annotate` and attach them to function headers.
- **Putting surface syntax into the core specializer IR:** Adding `let`, pattern matching, or macros directly to `BTA` and `spec` multiplies rule cases and breaks self-application cleanliness. *Guard:* Desugar everything to a minimal core IR before BTA.
- **Emitting unmangled composite keys:** Target languages (C, Wasm, Scheme, LLVM IR) reject nested lists/tuples as symbol names. *Guard:* Run a deterministic bijective renaming pass before target emission.

### Modern Engineering Mapping
- **Minimal Core IR + Surface Desugaring:** GHC Core (Haskell surface -> small Core), Rust HIR -> MIR, MLIR dialect lowering.
- **Precomputed SSA Use-Counts:** LLVM `Value::hasOneUse()` / `getNumUses()` maintained in IR metadata to gate O(1) inlining and folding decisions.
- **Deterministic Name Mangling:** Rust v0 / Itanium C++ symbol mangling for monomorphized generics and specialized clones.

---

## `pe-065` — Capture-Avoiding Substitution, WHNF, and Why Standard Evaluators Avoid Renaming (While Specializers Cannot)

- **Rank:** `#65` | **Tier:** `A` | **Weighted Score:** `76.0`
- **Citations:** Ch 3 §3.2 (§3.2.1–3.2.4, pp. 43–48) — Jones, Gomard & Sestoft (1993)

### Rule
Standard runtime evaluators can skip alpha-renaming only because they restrict reduction to closed top-level expressions and stop at Weak Head Normal Form (WHNF). The moment you build a partial evaluator, compiler inliner, or macro expander that reduces **open terms under binders**, you must enforce capture-avoiding substitution (alpha-renaming, fresh gensym environments, or De Bruijn indices) or risk silent variable capture.

### Mechanics / Algorithms / Formalisms

**Lambda Calculus Reduction Axioms:**
- **Alpha-conversion (renaming):** `λx. M  =α  λy. [y/x]M` provided `y ∉ FV(M)`.
- **Beta-reduction:** `(λx. M) N  →β  [N/x]M` (valid only when substitution is capture-avoiding).
- **Delta-reduction:** Primitive operations on closed constants (`+ 2 3 →δ 5`) and conditionals (`if true e1 e2 → e1`).

**Capture-Avoiding Substitution `[N/x]M`:**
```text
[N/x] x           = N
[N/x] y           = y                                (if y ≠ x)
[N/x] (M1 M2)     = ([N/x]M1) ([N/x]M2)
[N/x] (λx. M)     = λx. M                            (x is shadowed)
[N/x] (λy. M)     = λy. ([N/x]M)                     (if y ≠ x and y ∉ FV(N))
[N/x] (λy. M)     = λz. ([N/x]([z/y]M))              (if y ≠ x and y ∈ FV(N),
                                                      with fresh z ∉ FV(M) ∪ FV(N))
```

**Why Runtime Evaluators Skip Renaming vs. Why Specializers Cannot:**
| Property | Standard Runtime Evaluator | Partial Evaluator / Compiler Inliner |
|---|---|---|
| Input terms | Closed (`FV(N) = ∅`) | Open (residual dynamic variables are free: `FV(N) ≠ ∅`) |
| Reduction under `λ`? | Never — stops at **WHNF** (constants or `λx.M`) | Always — specializes residual function bodies |
| Can `y ∈ FV(N)` occur under `λy`? | Impossible when `FV(N) = ∅` | Frequent — causes silent capture without renaming |

*Concrete capture bug:* Specializing `(λx. λy. x + y) (y + 1)` with naive textual substitution yields `λy. (y + 1) + y`, silently binding the free outer `y` to the inner parameter `y`. Capture-avoiding substitution alpha-renames the inner binder to `y_1`, yielding `λy_1. (y + 1) + y_1`.

### Failure Modes & Traps
- **Naive textual substitution of open expressions:** Substituting dynamic argument `N` containing free variable `y` under an inner binder `λy` silently redirects `y` to the wrong scope. *Guard:* Enforce fresh-name alpha-renaming (`pe-020`), explicit capture-avoiding substitution, or nameless De Bruijn indices.
- **Importing interpreter shortcuts into an optimizer:** Assuming that because a language's runtime evaluator never needed alpha-conversion, a partial evaluator or inliner over the same AST does not need it either. *Guard:* Audit every pass that transforms under binders (`lambda`, `let`, `for`, block scopes).
- **Confusing WHNF with full normal form:** Even starting from a closed program, reducing under lambdas toward full normal form exposes locally free parameters from outer lambdas, re-introducing capture hazards. *Guard:* Treat any transformation under binders as open-term reduction.

### Modern Engineering Mapping
- **Compiler IRs & Inliners:** GHC Core inliner (in-scope set tracking + `uniqAway`), SSA unique-variable renaming in LLVM/V8, ANF normalization before beta-inlining.
- **Macros & Proof Assistants:** Scheme `syntax-rules` hygiene, Rust macro spans, De Bruijn indices/levels in Coq, Lean 4, and Agda kernels.
- **AST Refactoring Tools:** Scope-aware codemods and automated refactoring engines preventing name-shadowing regressions.
