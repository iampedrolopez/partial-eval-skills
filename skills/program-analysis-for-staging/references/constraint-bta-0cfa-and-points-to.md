# Constraint BTA, 0-CFA Closure Analysis & Birthplace Points-To

> **Parent Skill:** [SKILL.md](../SKILL.md) (`program-analysis-for-staging`)
> **Primary Source:** Neil D. Jones, Carsten K. Gomard, and Peter Sestoft, *Partial Evaluation and Automatic Program Generation* (Prentice Hall International, 1993; ISBN 0-13-020249-5) — Chapters 5, 8, 11, and 15, with **Chapter 11** authored by **Lars Ole Andersen** (C-mix), near-linear constraint BTA credited to **Fritz Henglein** (Ch 8 §8.7), and **Similix** type-decoupling credited to **Anders Bondorf** (Ch 15 §15.3.3).
> **Covered Items (8):** `pe-025` (S), `pe-030` (S), `pe-034` (S), `pe-035` (S), `pe-060` (A), `pe-084` (B), `pe-106` (C), `pe-109` (C).

---

## pe-025 — Three-Stage Offline C Analysis: Call-Graph, Birthplace Points-To & Constraint-Based BTA (Rank #25 | S-Tier | Score 93.0)

- **Citations:** Ch 11 §11.4.5, §11.6 (11.6.1–11.6.3), pp. 244, 253–256 — Lars Ole Andersen (in Jones, Gomard & Sestoft, 1993).
- **Rule:** When building binding-time or staging analysis for a pointer-based imperative language, run fixed-point call-graph analysis (`rcall`) and allocation-site ("birthplace") points-to analysis `P(p)` first, feed alias-refined congruence and recursion-side-effect constraints into a five-relation constraint BTA solver, and introduce lifted proxy variables `T_bar_ei` at operator/call boundaries to prevent backward dynamic taint.

### Mechanics / Algorithms / Formalisms

Andersen's C-mix offline pipeline runs three strictly ordered stages:

1. **Stage 1 — Fixed-Point Call-Graph Analysis (`rcall` Detection):**
   - Compute transitive call relation `Calls+(f)` via fixed-point iteration over direct calls and indirect function-pointer targets.
   - Mark any call to a function `f` with `f in Calls+(f)` as recursive (`rcall`).
   - For every non-local variable `v` reachable through pointer dereferences/writes inside a recursive function, emit `T_v = D` so recursive specialization never performs unsound static side effects on shared mutable state.

2. **Stage 2 — Allocation-Site ("Birthplace") Points-To Analysis `P(p)`:**
   - Assign every heap allocation site `alloc_l(S)` a unique birthplace label `l`, and every static/local variable a unique location name.
   - Compute least fixed point of subset-inclusion points-to sets `P : Var -> P(Loc)`:
     ```text
     p = &x          ==>  {x} subseteq P(p)
     p = alloc_l(S)  ==>  {l} subseteq P(p)
     p = q           ==>  P(q) subseteq P(p)
     p = *q          ==>  forall r in P(q): P(r) subseteq P(p)
     *p = q          ==>  forall r in P(p): P(q) subseteq P(r)
     ```
   - Instead of conflating all structs/arrays of the same C type, BTA congruence binds only locations actually in `P(p)`.

3. **Stage 3 — Five-Relation Constraint-Based BTA Solver:**
   Generate and normalize constraints over binding-time type variables using five relations:
   ```text
   (1)  T_1 = T_2              -- structural equality (pointer targets, shared aliases in P(p))
   (2)  T_1 <= T_2             -- lifting coercion (S <= D)
   (3)  T_1 sqsubseteq T_2     -- aggregate collapse (dynamic index/field forces array/struct dynamic)
   (4)  T_1 triangleleft T_2   -- operator polymorphism (output dynamic iff any lifted operand dynamic)
   (5)  T_1 triangleright T_2  -- control/pointer dependency (dynamic guard or dynamic pointer forces D)
   ```
   **Lifted Proxy Trick at Operator / External-Call Boundaries:**
   For `op(e_1, ..., e_n)` or `ext_call(e_1, ..., e_n)`, introduce fresh proxy variables `T_bar_ei` with `T_ei <= T_bar_ei` and bind the operator to `T_bar_e1, ..., T_bar_en`. If `e_2` is `D`, `T_bar_e1` lifts to `D` while `T_e1` remains `S`, allowing `e_1` to evaluate statically and be lifted cleanly.

### Failure Modes & Traps
- **Skipping points-to analysis:** Forces conservative type-based aliasing where one dynamic struct field taints that field across every instance of the struct type program-wide.
- **Omitting lifted proxy variables `T_bar_ei`:** Equating operand types directly propagates dynamicity backward from a dynamic sibling argument into an otherwise static argument expression.
- **Missing `T_v = D` for non-local pointed-to variables inside recursive functions:** Permits unsound static heap mutations during `rcall` specialization.

### Modern Engineering Mapping
Direct historical origin of **Andersen's inclusion-based points-to analysis** used across LLVM/SVF alias analysis, Clang Static Analyzer, Rust/Go pointer-escape pipelines, and constraint-based security taint analyzers.

---

## pe-030 — Two-Level Binding-Time Type Systems for Stage Safety ('Well-Annotated Programs Do Not Go Wrong') (Rank #30 | S-Tier | Score 92.0)

- **Citations:** Ch 5 §5.7, pp. 123–125; Ch 8 §8.3, pp. 169–172 — Neil D. Jones, Carsten K. Gomard & Peter Sestoft (1993).
- **Rule:** Insert a formal two-level binding-time type checker (`Gamma |- te : t` with explicit `lift : S -> D`) as an invariant gate between BTA/annotation and specialization; once verified, strip runtime value-vs-code tags from the specializer kernel, and verify termination and code-size finiteness with separate dedicated passes.

### Mechanics / Algorithms / Formalisms

1. **First-Order Two-Level Type System (`tau |- e : t`, Ch 5 Fig. 5.10):**
   Types range over `{S, D}` with `S < D`:
   - Static operators require `S` operands and yield `S`.
   - Dynamic (underlined) operators require `D` operands and yield `D`.
   - `lift e` requires `tau |- e : S` and yields `D`.
   - Assignment/binding congruence holds iff `bt(rhs) <= bt(lhs)`.

2. **Higher-Order Two-Level Simple Types (`Gamma |- te : t`, Ch 8 Fig. 8.4):**
   ```text
   Two-level types:  t ::= alpha | S | D | t_1 -> t_2

   [Const-S]   Gamma |- c : S                 [Lift]    Gamma |- te : S
                                                        --------------------
                                                        Gamma |- lift te : D

   [Lam-S]     Gamma[x |-> t_1] |- te : t_2   [Lam-D]   Gamma[x |-> D] |- te : D
               ----------------------------             ----------------------------
               Gamma |- (lambda x. te) : t_1 -> t_2     Gamma |- (lambda_d x. te) : D

   [App-S]     Gamma |- te_1 : t_1 -> t_2     [App-D]   Gamma |- te_1 : D   Gamma |- te_2 : D
               Gamma |- te_2 : t_1                      -------------------------------------
               ---------------------------              Gamma |- (te_1 @_d te_2) : D
               Gamma |- (te_1 te_2) : t_2

   [If-S]      Gamma |- te_1 : S   Gamma |- te_2 : t   Gamma |- te_3 : t
               ---------------------------------------------------------
               Gamma |- (if te_1 te_2 te_3) : t

   [If-D]      Gamma |- te_1 : D   Gamma |- te_2 : D   Gamma |- te_3 : D
               ---------------------------------------------------------
               Gamma |- (if_d te_1 te_2 te_3) : D
   ```

3. **Semantic Suitability & Proposition 8.1 (Stage Safety):**
   Define "`t` suits `v`" (Def. 8.3):
   - `S` suits static base values; `D` suits residual syntax expressions; `t_1 -> t_2` suits specialization-time functions mapping any `v` suited by `t_1` to a result suited by `t_2`.
   - **Proposition 8.1:** If `Gamma |- te : t` and environment `rho` is suited by `Gamma`, evaluating the specializer `T[[te]]rho` **never yields a projection/stage error** (e.g., never attempts `1 + <AST>` or applies a syntax tree as a host closure).
   - **Consequence:** Runtime value-vs-code tags inside `T` are dead code and can be completely erased.
   - **Safety vs. Finiteness Separation:** Well-annotatedness guarantees **zero stage crashes**, NOT termination or bounded residual code size.

### Failure Modes & Traps
- **Skipping the type gate before specialization:** Unchecked annotations trigger cryptic host crashes deep inside the specializer.
- **Conflating stage safety with termination or work preservation:** A well-annotated two-level program can still infinitely unfold or exponentially duplicate residual expressions (see `unfolding-and-termination-safety`).
- **Silencing errors by marking everything `D`:** Passes the type checker trivially while collapsing partial evaluation to the identity transformation.
- **Keeping runtime tag checks in `T` post-verification:** Pays unnecessary dispatch overhead after type safety has already proved projection freedom.

### Modern Engineering Mapping
Direct foundation of typed multi-stage programming—MetaOCaml `'a code`, Scala 3 `Expr[T]`, Typed Template Haskell, LMS `Rep[T]`, Zig `comptime` stage checking, and Davies & Pfenning modal staging—enabling tag-free staged code generators.

---

## pe-034 — Almost-Linear Constraint-Solving BTA with Cycle-to-Dynamic Occurs Check (Rank #34 | S-Tier | Score 86.0)

- **Citations:** Ch 8 §8.7.4–8.7.5, pp. 179–183, 191 — Neil D. Jones, Carsten K. Gomard & Peter Sestoft (1993), presenting Fritz Henglein (1991).
- **Rule:** Implement higher-order BTA as a 4-step pipeline: (1) generate constraint multiset `C_Gamma(e)`, (2) normalize inequalities/equations/dependencies while collapsing any cycle in the arrow-dependency graph `G(C)` to `D` via the occurs-check rule (never aborting on untypable self-application), (3) solve the acyclic normal form equationally via MGU `U`, and (4) default all remaining free type variables to `S` (`B_S o U o V`) in `O(n alpha(n,n))` union-find time.

### Mechanics / Algorithms / Formalisms

1. **Four Normalization Rule Groups (Ch 8 Fig. 8.5, Proposition 8.4):**
   Reduce `C` while preserving `Sol(C)`:
   - **Group 1 — Inequality Reduction (1a–1k):**
     - `S <=_b S`, `D <=_b D`, `S <=_b D`, `t <=_f t` -> drop (trivially satisfied).
     - `D <=_b t` -> `t = D`.
     - `(t_1 -> t_2) <=_f D` -> `t_1 = D, t_2 = D` (a dynamic function has dynamic domain and codomain).
     - `(t_1 -> t_2) <=_f (t_3 -> t_4)` -> `t_1 = t_3, t_2 = t_4`.
     - `S <=_b (t_1 -> t_2)` or `(t_1 -> t_2) <=_b t` (base/arrow conflict) -> force both sides to `D` (since `D` is the only common upper bound of `S` and `D -> D`).
     - Duplicate arrow bounds `(t_1 -> t_2) <=_f alpha` and `(t_3 -> t_4) <=_f alpha` -> unify `t_1 = t_3, t_2 = t_4`.
   - **Group 2 — Equational Elimination (2a–2c):**
     - `t = t` -> drop.
     - `(t_1 -> t_2) = (t_3 -> t_4)` -> `t_1 = t_3, t_2 = t_4`.
     - `alpha = t` (with `alpha` not occurring in `t`) -> record substitution `[alpha |-> t]` in `V` and substitute across `C` (union-find merge).
     - Incompatible head constructors (`S = D`, `S = t_1 -> t_2`, `D = t_1 -> t_2`) -> resolve to `D` where permitted by `<=_f`/`<=_b` or propagate `D` along arrow constituents.
   - **Group 3 — Dependency Propagation (3a–3c):**
     - `D |> alpha` -> `alpha = D`.
     - `S |> alpha` -> drop (static guard imposes no dynamic constraint).
     - `alpha |> D` -> drop.
   - **Group 4 — Cycle-to-`D` Occurs Check (4a):**
     - Build directed arrow-dependency graph `G(C)` with edges `alpha -> beta` whenever `(... -> beta ...) <=_f alpha` or `(beta -> ...) <=_f alpha` (or via `alpha = ... beta ...`).
     - **If any variable `alpha` lies on a directed cycle in `G(C)`**, emit `alpha = D`!
     - Example: self-application `lambda x. (x x)` generates `alpha_x -> alpha_r <=_f alpha_x`, creating a self-loop on `alpha_x`. Standard Hindley-Milner rejects it as an infinite type; Rule 4a sets `alpha_x = D`, forcing `alpha_r = D` and producing valid dynamic residual code `lambda_d x. (x @_d x)`.

2. **Termination & Minimal Completion Extraction:**
   - **Termination (Proposition 8.5):** Each megastep (one reduction + exhaustive equational substitution) strictly decreases the non-negative measure `c + n + 2v` (number of arrow constructors `c`, non-equation constraints `n`, and distinct variables `v`).
   - **Extraction:** In normal form, `C_nf` is acyclic, equation-free, and every forced `D` is unavoidable in *every* completion. Treat remaining inequalities (`t_1 <= t_2`) as equations (`t_1 = t_2`), compute their most general unifier `U`, and apply `B_S` (mapping every remaining free variable to `S`).
   - Result `B_S o U o V` is a guaranteed **minimal completion**, computed with union-find + dependency lists in **almost-linear time `O(n alpha(n,n))`**.

### Failure Modes & Traps
- **Aborting with Hindley-Milner "infinite type" error on cyclic arrows:** Breaks analysis of untyped lambda calculus terms (Y-combinator, self-application, dynamic object dispatch) where `D` is completely valid.
- **Skipping exhaustive equational elimination or `D |> alpha` propagation:** Leaves latent dynamic constraints undetected, yielding ill-typed annotations.
- **Defaulting unconstrained variables to `D` instead of `S`:** Produces a valid but non-minimal completion that needlessly suppresses static evaluation.

### Modern Engineering Mapping
Blueprint for union-find-backed almost-linear analyses: Steensgaard points-to analysis, gradual typing with dynamic fallback (`any`/`unknown`), fast IDE incremental staging/type inference, and flow-insensitive taint/escape solvers.

---

## pe-035 — Higher-Order Closure Analysis (0-CFA) via Subset-Inclusion Flow Equations (Rank #35 | S-Tier | Score 86.0)

- **Citations:** Ch 15 §15.2, pp. 314–319 — Neil D. Jones, Carsten K. Gomard & Peter Sestoft (1993).
- **Rule:** When analyzing or specializing higher-order code with first-class functions, uniquely label every lambda creation site `lambda x^l. e` and solve monovariant 0-CFA `(Pe, Pv)` over the finite powerset lattice `P(Label)` to obtain conservative call-target sets before running BTA or specialization; never abandon analysis at indirect calls or treat a label `l` as a single runtime environment.

### Mechanics / Algorithms / Formalisms

1. **Abstract Domain:**
   Every lambda abstraction gets a unique syntactic label `l in Label`. All runtime closures `(closure l vv)` created at site `l` collapse into `l`. The abstract domain is the finite powerset lattice `LabelSet = P(Label)` ordered by subset inclusion `subseteq` (bottom `{}`, join `U`).

2. **Mutually Recursive Maps `(rho, mu)` and Transfer Functions `(Pe, Pv)`:**
   - `rho : (FunName U Label) -> LabelSet` — closure labels that a named function or lambda body may return.
   - `mu : Var -> LabelSet` — closure labels that a formal parameter or `let`-bound variable may hold.
   ```text
   -- Expression result labels Pe[[e]](rho, mu):
   Pe[[ c ]]            = {}
   Pe[[ x ]]            = mu(x)
   Pe[[ lambda x^l. e ]]= { l }
   Pe[[ if e1 e2 e3 ]]  = Pe[[e2]] U Pe[[e3]]
   Pe[[ let x=e1 in e2]]= Pe[[e2]]
   Pe[[ call f e ]]     = rho(f)
   Pe[[ e1 e2 ]]        = Union_{l in Pe[[e1]]} rho(l)

   -- Variable binding propagation Pv[[e]](rho, mu, v):
   Pv[[ let x=e1 in e2 ]] v = (Pe[[e1]] if v == x else {}) U Pv[[e1]] v U Pv[[e2]] v
   Pv[[ call f e ]]       v = (Pe[[e]]  if v == param(f) else {}) U Pv[[e]] v
   Pv[[ e1 e2 ]]          v = (Union_{l in Pe[[e1]] and v == x^l} Pe[[e2]])
                              U Pv[[e1]] v U Pv[[e2]] v
   -- (All compound forms recurse into ALL subexpressions!)
   ```
   Compute least fixed point starting from `rho = lambda _. {}`, `mu = lambda _. {}` until stabilization (guaranteed finite in `O(|Expr| * |Label|)` updates, or `O(n^3)` cubic worst-case).

### Failure Modes & Traps
- **Monovariant cross-site merging (Exercise 15.3):** Calling a shared higher-order helper like `map` from two call sites merges both callback labels into `map`'s parameter `mu(f)`, polluting downstream precision across unrelated callers (mitigate with pre-cloning `pe-043` or `k`-CFA).
- **Omitting nested subexpression recursion in `Pv`:** Misses indirect applications occurring inside argument expressions `e2` or guards `e1`, producing an unsound call graph.
- **Confusing syntactic label `l` with a unique runtime closure environment:** Label `l` abstracts the *set* of all closures created at `l` (potentially with different captured free variables); assuming uniqueness causes unsound specialization.

### Modern Engineering Mapping
Canonical 0-CFA call-graph construction in MLton whole-program defunctionalization, Chez Scheme, Closure Compiler, V8/Graal devirtualization, Rust/Go trait-object/interface call-graph analysis, and JS/TS static call-graph extractors.

---

## pe-060 — Two-Level Constraint Generation with Flat Subtyping and Dual-Variable Lift Insertion (Rank #60 | A-Tier | Score 79.0)

- **Citations:** Ch 8 §8.7.1–8.7.3, pp. 175–179 — Neil D. Jones, Carsten K. Gomard & Peter Sestoft (1993), presenting Fritz Henglein.
- **Rule:** When designing binding-time, staging, or coercion inference over an AST, merge dual static/dynamic typing rules using flat subtyping orders (`S <_b D`, `D -> D <_f D`) plus guard-dependency constraints (`|>`), and attach pre-/post-lift variable pairs (`alpha_e <=_b bar{alpha}_e`, omitted on lambdas) to every subexpression so lift insertion is solved declaratively in a single AST pass without backtracking.

### Mechanics / Algorithms / Formalisms

1. **Combined Type System `TypeComb` via Flat Partial Orders:**
   ```text
   Base order (<=_b):   S <_b D
   Arrow order (<=_f):  (D -> D) <_f D
   ```
   This single relation collapses the disjunction `(t_2 -> t_1 = t) OR (t = t_1 = t_2 = D)` into `t_2 -> t_1 <=_f t`, eliminating exponential backtracking over static vs. dynamic operator variants.

2. **Four Constraint Shapes in `C_Gamma(e)`:**
   - Arrow inequality: `alpha_1 -> alpha_2 <=_f alpha`
   - Base inequality: `b <=_b alpha` (where `b in {S, D, alpha'}`)
   - Equality: `alpha_1 = alpha_2`
   - Conditional dependency: `alpha_1 |> alpha_2` (semantics: `alpha_1 = D ==> alpha_2 = D`)

3. **Dual-Variable Lift Encoding & AST Constraint Rules:**
   Every non-lambda subexpression `e` receives an immediate type variable `alpha_e` and a post-lift variable `bar{alpha}_e` linked by `alpha_e <=_b bar{alpha}_e`:
   - If the final solution has `alpha_e = S` and `bar{alpha}_e = D` (strict `<_b`), insert `lift` around `e`.
   - Lambdas omit the lift constraint (`bar{alpha}_e = alpha_e`) because a lambda can never have base type `S`.
   ```text
   Const c:          S <=_b alpha_c,  alpha_c <=_b bar{alpha}_c
   Var x:            Gamma(x) = alpha_x,  alpha_x <=_b bar{alpha}_x
   Lam (lambda x.e): (alpha_x -> bar{alpha}_e) <=_f alpha_lam   [no lift on lam]
   App (e1 e2):      (bar{alpha}_e2 -> alpha_app) <=_f bar{alpha}_e1,  alpha_app <=_b bar{alpha}_app
   If (e1 e2 e3):    S <=_b bar{alpha}_e1,  bar{alpha}_e1 |> alpha_if,
                     bar{alpha}_e2 = alpha_if,  bar{alpha}_e3 = alpha_if,
                     alpha_if <=_b bar{alpha}_if
   ```
   **Proposition 8.3 (Bijection):** Solutions `Sol(C_Gamma(e))` stand in exact 1-to-1 correspondence with well-annotated completions of `e`.

### Failure Modes & Traps
- **Omitting `bar{alpha}_e1 |> alpha_if` on conditionals:** Allows a dynamic guard (`bar{alpha}_e1 = D`) to return a static base value or static function type unsoundly.
- **Using only one type variable per subexpression:** Forces ad-hoc post-hoc lift insertion passes that miss valid completions or over-taint sibling expressions.
- **Emitting lift constraints on lambda abstractions:** Creates spurious base-vs-arrow conflicts because closures cannot be lifted via base-value `lift : S -> D`.

### Modern Engineering Mapping
Declarative coercion/boxing inference in compilers (unboxed vs. boxed representations, CPU vs. GPU tensor transfer insertion, taint/information-flow endorsement, automatic `quote`/`lift` placement in staged DSLs).

---

## pe-084 — Higher-Order Binding-Time Analysis with Dynamic-Context Lifting and Type Separation (Rank #84 | B-Tier | Score 70.0)

- **Citations:** Ch 15 §15.3, pp. 319–323 — Neil D. Jones, Carsten K. Gomard & Peter Sestoft (1993), with Similix design insights credited to Anders Bondorf (§15.3.3).
- **Rule:** When extending abstract-interpretation BTA to higher-order languages, couple 0-CFA with both a result-binding-time map `beta` (tracking free dynamic variables captured inside static closures) and a dynamic-context map `delta` (forcing escaping lambdas and their formal parameters `x^l` to `D`), and keep value-type classification decoupled from pure `{S, D}` binding times.

### Mechanics / Algorithms / Formalisms

1. **Higher-Order BTA Triple `(beta, mu, delta)` (Scheme1):**
   Given 0-CFA results `Pe` (`pe-035`), solve the least fixed point over `{S < D}` of:
   - `beta : (FunName U Label) -> {S, D}` — binding time of a function/lambda's **result** (essential because a static closure may capture a free `D` variable and thus return `D` even when applied to an `S` argument).
   - `mu : Var -> {S, D}` — binding time of each variable.
   - `delta : Label -> {S, D}` — whether lambda `l` escapes into a dynamic context (e.g., returned from a residual function, stored in a dynamic expression, or passed to a dynamic operator/branch).

2. **Key Transfer Equations (`Be`, `Bv`, `Bd`/`Bdd`):**
   ```text
   -- Application (e1 e2):
   Be[[ e1 e2 ]] = Be[[e1]] lub (lub_{l in Pe[[e1]]} beta(l))

   -- Dynamic-context propagation (Bd marks lambdas escaping into dynamic contexts):
   If e occurs inside a dynamic context (e.g., arg of dynamic op, dynamic if branch, body of residual fn):
     for every l in Pe[[e]]:  delta(l) := D

   -- Escaping lambda parameter forcing:
   mu(x^l) = delta(l)  lub  (lub_{call sites (e1 e2) where l in Pe[[e1]]} Be[[e2]])
   ```
   When `delta(l) = D`, lambda `l` must be lifted to residual code (`lambda_d x^l. ...`), so its parameter `x^l` **must** be `D`.

3. **Similix Architectural Lesson (Type vs. Binding-Time Separation, §15.3.3):**
   Early Similix used a 4-point lattice `{bottom, S, Cl, D}` mixing static-base (`S`) and closure (`Cl`) tags into BTA. Separating value-type analysis (base vs. closure) from pure two-point `{S, D}` BTA eliminates `bottom` clutter and keeps both compiler passes modular and simpler to prove sound.

### Failure Modes & Traps
- **Deriving `(call f e)` result binding time solely from argument `e`:** Unsound in higher-order code because a static closure can capture free dynamic variables.
- **Not forcing `mu(x^l) = D` when `delta(l) = D`:** Crashes the specializer when emitting a residual lambda whose parameter was assumed static.
- **Overly conservative `let` rule (`Be[[let x=e1 in e2]] = Be[[e1]] lub Be[[e2]]`):** Unnecessarily taints static results unless the specializer supports continuation-based let-reduction.
- **Baking type tags (`Cl` vs. `S`) into the BTA lattice:** Tangles orthogonal passes and complicates fixpoint monotonicity.
- **Monovariant 0-CFA leakage on `map` (Exercise 15.3):** One dynamic callback passed to `map` taints all static `map` callers unless `map` is pre-cloned (`pe-043`).

### Modern Engineering Mapping
Closure conversion and escape analysis in JIT/AOT compilers (V8, Graal, Go escape analysis), staged higher-order languages (MetaOCaml, Scala 3 staging, Terra), and partial evaluation of middleware/combinator pipelines.

---

## pe-106 — Minimal Completions and Lift-Placement Equivalence (Rank #106 | C-Tier | Score 53.0)

- **Citations:** Ch 8 §8.4, pp. 172–173 — Neil D. Jones, Carsten K. Gomard & Peter Sestoft (1993).
- **Rule:** Specify higher-order BTA as computing a minimal well-annotated completion under the underline preorder `te <= te_1`; never over-engineer tie-breaking among mutually equivalent minimal completions that differ only in `lift` placement, because they always generate identical residual programs.

### Mechanics / Algorithms / Formalisms

1. **Annotation Erasure & Underline Preorder:**
   - Erasure `phi : 2Exp -> Exp` strips all dynamic underlines and `lift` coercions.
   - Preorder `te <= te_1` holds iff `phi(te) = phi(te_1)` and every construct underlined (dynamic) in `te` is also underlined in `te_1` (ignoring `lift` positions).
   - Given expression `e` and first-order assumption `Gamma : FV(e) -> {S, D}`, a **completion** is any well-annotated `te` with `phi(te) = e` and `Gamma |- te : t`.

2. **Existence & Lift-Placement Invariance (Proposition 8.2):**
   - For any `e` and first-order `Gamma`, at least one **minimal completion** exists (maximizing static operations).
   - Minimal completions are not unique syntactically, e.g.:
     ```text
     te_1 = (lambda x. x +_d y) (lift 4)       -- lift early at argument
     te_2 = (lambda x. (lift x) +_d y) 4       -- lift late inside body
     ```
     Both satisfy `te_1 <= te_2` and `te_2 <= te_1` (same underlined `+`, same static `lambda`/application), and both specialize to the **exact same residual expression** `4 + y`.

### Failure Modes & Traps
- **Allowing higher-order free variables in initial `Gamma` without checking existence:** Proposition 8.2's existence guarantee assumes first-order `{S, D}` free variables; arbitrary higher-order initial types can lack a completion.
- **Over-engineering canonical lift placement hoping for better residual output:** Equivalent minimal completions yield identical residual code (pushing lifts late only affects minor specialization-time ergonomics, not residual performance).

### Modern Engineering Mapping
Guides automatic constant-lifting and hoisting passes in DSL compilers (SQL/shader/IR generators deciding where to materialize compile-time constants into emitted code without chasing phantom residual gains).

---

## pe-109 — Iterative Type-Inference BTA (Algorithm W with Conflict Underlining) (Rank #109 | C-Tier | Score 43.0)

- **Citations:** Ch 8 §8.6, p. 175 — Neil D. Jones, Carsten K. Gomard & Peter Sestoft (1993).
- **Rule:** Use iterative Algorithm-W conflict underlining only for tiny pedagogical prototypes or hand-tracing small two-level examples; for any production or self-application higher-order BTA, replace it with single-pass constraint generation and near-linear normalization (`pe-060` + `pe-034`).

### Mechanics / Algorithms / Formalisms

```text
function iterative_algW_bta(Expr e, Env Gamma):
  te := annotate_all_static(e)
  loop:
    result := algorithm_W_two_level(Gamma, te)
    if result == OK(type):
      return te
    -- Conflict detected during unification:
    if conflict is (S vs D at base subexpression sub):
      te := wrap_with_lift(te, sub)
    else if conflict is (static operator op applied to D operand):
      te := underline_operator(te, op)
    -- Restart full Algorithm W inference from scratch!
```
While conceptually transparent on 5-line lambda terms, each conflict triggers a full re-inference pass, yielding quadratic-or-worse asymptotic cost on real programs.

### Failure Modes & Traps
- **Deploying iterative re-typing on production codebases or self-application workloads:** Suffers `O(n^2)` or worse analysis latency as conflicts cascade across nested expressions.
- **Underlining an entire expression when `lift` suffices:** Unnecessarily destroys static subcomputations that could have evaluated statically and been lifted at the boundary.

### Modern Engineering Mapping
Contrasts naive retry-on-type-error staging heuristics with modern single-pass constraint-based type and effect solvers (GHC OutsideIn, Rust Chalk/Polonius, OCaml constraint-based inference).
