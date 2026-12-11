# BTA Diagnostics, Online-vs-Offline Blind Spots & Mixline `{S, M, D}` Hybridization

> **Parent Skill:** [Binding-Time Engineering & Semantics-Preserving Refactors (BTIs)](../SKILL.md)
> **Source:** Jones, Neil D., Carsten K. Gomard, and Peter Sestoft. *Partial Evaluation and Automatic Program Generation*. Prentice Hall International, 1993 (ISBN 0-13-020249-5). Electronic edition © 1999 by the authors.
> **Contributors & Credited Foundations:** Anders Bondorf (Similix binding-time debugger), Charles Consel (Schism), Carsten K. Holst (poor man's generalization), Erik Ruf & Daniel Weise (two-specializer online technique).
> **Covered Items:** `pe-001`, `pe-046`, `pe-048`

---

## pe-001 — Rank #1 | Tier S | Score 100.0 — Binding-Time Separation via Semantics-Preserving Prepasses and BTA Visibility

- **Citations:** Ch 12 §12 (intro), pp. 263–264, Jones, Gomard & Sestoft (1993).
- **Rule:** When static inputs fail to fold away during specialization, inspect offline BTA annotations first to locate the exact point of dynamic taint, then apply strictly semantics-preserving structural or algebraic rewrites (in source or in a dedicated BTI prepass) to separate static subexpressions from dynamic values; never apply call-by-value-unsound simplifications that drop potentially diverging or effectful subexpressions.

### Mechanics / Algorithms / Formalisms

#### 1. Why Equivalent Programs Specialize Differently
Two programs `p1` and `p2` with identical input-output semantics (`[[p1]] = [[p2]]`) can differ by orders of magnitude in residual speed, code size, and memory footprint after partial evaluation because their static (`S`) and dynamic (`D`) computations are interleaved differently.

**Canonical Algebraic Reassociation Example:**
```scheme
;; Suppose x is S (e.g., x = 5), y is D:
;; Entangled form:
(+ (+ x y) 1)
;; BTA: (+ x y) = S ⊔ D = D  =>  (+ D 1) = D
;; Residual code: (+ (+ 5 y) 1)   <-- static 5 and 1 never folded!

;; Semantics-preserving BTI rewrite (assuming associative/commutative +):
(+ (+ x 1) y)
;; BTA: (+ x 1) = S ⊔ S = S  =>  folds to 6 at PE time!
;; Residual code: (+ 6 y)
```

#### 2. The Modular BTI Prepass Architecture
Instead of bloating the specializer core with ad-hoc algebraic and structural rules, keep the specializer lean and insert a dedicated, composable **BTI Prepass**:
```text
source program p
   │
   ▼  [1] Offline BTA (fast, global, inspectable)
annotated program p_ann  ──► Engineer inspects where S turned into D
   │
   ▼  [2] Semantics-preserving BTI prepass (reassociation, split env, Trick, selective CPS, eta)
binding-time-improved program p'
   │
   ▼  [3] Offline BTA + Specializer (offline, mixline, or even online!)
clean, folded residual program p'_in1
```
Notably, offline BTA acts as a **diagnostic X-ray** even when your production engine is an *online* specializer: inspecting global `p_ann` reveals structural binding-time leaks immediately without stepping through massive dynamic execution traces.

#### 3. Call-by-Value Soundness Guard
Every BTI must preserve operational semantics (including termination and side effects) under the subject language's evaluation strategy:
```text
UNSOUND under call-by-value:
  car(cons E1 E2)  ==>  E1       (drops E2 — wrong if E2 diverges or throws!)
  0 * E            ==>  0        (drops E  — wrong if E diverges or has effects!)

SOUND under call-by-value:
  car(cons E1 E2)  ==>  letd (_ = E2) in E1   (preserves evaluation of E2; see pe-019)
```
Similarly, algebraic reassociation `(a + b) + c ==> (a + c) + b` is exact for mathematical/modular two's-complement integers, but **not** semantics-preserving for IEEE-754 floating-point arithmetic (where rounding and `NaN`/overflow behavior are non-associative).

### Failure Modes & Traps
- **Unsound CBV simplification:** Dropping dynamic subexpressions (`car(cons E1 E2) => E1`) silently converts non-terminating or erroring programs into terminating ones.
- **Over-engineering the specializer core:** Baking domain-specific rewrites into the specializer engine complicates correctness and self-application when a modular BTI prepass achieves the same power cleanly.
- **Blind online iteration:** Tweaking source code and eyeballing huge residual outputs from an online engine instead of running offline BTA to pinpoint the exact taint site.
- **Non-associative arithmetic:** Reassociating IEEE-754 floats or saturating/overflow-trapping integers without explicit fast-math permission.

### Modern Engineering Mapping
- **Compiler canonicalization prepasses:** MLIR canonicalization & LLVM InstCombine reassociating constants before constant folding and partial evaluation.
- **Truffle/Graal refactoring:** Inspecting IGV (Ideal Graph Visualizer) / Truffle PE logs to spot where a dynamic field taints a `@CompilationFinal` frame or AST node, then refactoring the interpreter.
- **SQL & DataFrame query optimizers:** Reassociating predicates and arithmetic expressions before physical plan compilation.
- **Staged AI/agent pipelines:** Canonicalizing static system prompts, schemas, and tool definitions separately from dynamic user messages before prompt-cache / KV-cache compilation.

---

## pe-046 — Rank #46 | Tier A | Score 82.0 — Multistage Specialization, Binding-Time Annotations as UX, and Mixline `{S, M, D}` Hybridization

- **Citations:** Ch 7 §7.1, 7.2.2, 7.2.3, pp. 145, 150–153, Jones, Gomard & Sestoft (1993).
- **Rule:** Treat binding-time annotations as a first-class developer debugging UX; run static liveness and Holst's "poor man's generalization" even inside online specializers to prune useless static specialization keys; and use a 3-level **mixline** lattice `{S, M, D}` so runtime online-tagging overhead is confined strictly to mixed-binding sites.

### Mechanics / Algorithms / Formalisms

#### 1. The Four-Stage Offline Pipeline
Offline partial evaluation splits execution into four explicit stages:
```text
Stage 1 (Preprocessing):  BTA(p, bt_spec)       --> p_ann       (one-time analysis)
Stage 2 (Compiler Gen):   mix(SPEC, p_ann)      --> p-gen       (BTA excluded from p-gen!)
Stage 3 (Specialization): p-gen(in_1)           --> p_in1       (fast: no BTA, no tags)
Stage 4 (Execution):      p_in1(in_2)           --> out         (fast residual runtime)
```
Because BTA runs in Stage 1 and is completely excluded from `p-gen`, Stage 3 runs fast without runtime value tagging or binding-time tests.

#### 2. Binding-Time Annotations as Diagnostic UX
In Similix and Schism, annotated programs (`p_ann`) serve directly as a **binding-time debugger**:
- An engineer specializing an interpreter `int(pgm, data)` immediately sees if `pgm` or a critical AST parameter accidentally got marked `D` (tainted) instead of `S`.
- Annotations also power downstream static tools: **speedup estimators** (estimating static vs. dynamic work ratio) and **obliviousness checks** (verifying whether a computation's control flow depends only on static inputs).

#### 3. Holst's "Poor Man's Generalization" & Static Analyses Inside Online Engines
Even an **online** specializer benefits massively from offline static preprocessing analyses:
1. **Liveness analysis:** Drop dead static variables from specialization keys `(pp, vs)` so dead static differences never trigger duplicate residual blocks.
2. **Holst's Poor Man's Generalization:** Combine liveness with BTA control-dependency tracking—if a static variable `v` never governs any static branch, loop, or lookup (it only flows into residual output expressions), generalize `v` to `D`! Specializing on `v` would multiply residual code versions while producing zero control-flow simplification.
3. **Duplication & termination pre-analyses:** Flag call sites and expressions prone to work duplication or infinite unfolding before specialization starts.

Note that even "offline" specializers retain two lightweight online mechanisms: online value equality checks in the `pending`/`marked` memoization cache, and optional hybrid call unfolding (`call_d` residualized offline vs. `call_s` checked online for variable-argument growth).

#### 4. Mixline Hybridization: Three-Point Lattice `{S, M, D}`
Instead of a rigid binary choice between offline `{S, D}` (fast, no tags, occasional over-generalization) and online (precise, tagged values everywhere, slow, hard to self-apply), **mixline** partial evaluation uses a three-level domain:
```text
      D      (always dynamic: emit residual code directly, zero tags)
      |
      M      (mixed: check binding time online via tagged values!)
      |
      S      (always static: reduce directly at PE time, zero tags)
```
- Purely `S` operations execute unboxed at full native speed.
- Purely `D` operations emit residual code directly without inspection.
- Only `M`-annotated sites carry runtime `{Static(v) | Dynamic(code)}` tags and perform online dispatch—confining online overhead strictly to the handful of mixed sites where offline BTA loses precision (see `pe-048`).

### Failure Modes & Traps
- **Debugging from residual code instead of BTA:** Reading thousands of lines of unoptimized residual code instead of inspecting the annotated source `p_ann` wastes hours hiding the root taint site.
- **Specializing on non-steering static variables:** Including dead or purely data-flowing static variables in memoization keys triggers code bloat with zero runtime speedup (fixed by liveness + poor man's generalization).
- **Binary offline-vs-online dogma:** Abandoning offline staging entirely because of two mixed-binding sites, rather than isolating those two sites with `{S, M, D}` or targeted BTIs.

### Modern Engineering Mapping
- **Staging diagnostic UX:** Zig `comptime` error traces, Rust `const`-eval diagnostics, JAX `static_argnums` / `ConcretizationTypeError` tracing messages, and Truffle PE diagnostic reports.
- **Dead-key & non-steering-key pruning:** Template/query/JIT code caches stripping unused config fields or literal constants that do not affect plan shape from cache keys.
- **Hybrid AOT+JIT (`{S, M, D}`):** Graal/Truffle partial evaluation (AOT static graph with online speculation guards at mixed polymorphic sites) and PyTorch TorchDynamo (static graph capture with dynamic shape/guard fallbacks).

---

## pe-048 — Rank #48 | Tier A | Score 82.0 — Where Online Specialization Beats Offline BTA (Mixed Branches, Shared Tags, Optimizing Compilers)

- **Citations:** Ch 7 §7.2.1, pp. 147–150, Jones, Gomard & Sestoft (1993), citing Ruf & Weise.
- **Rule:** Diagnose the three exact regimes where conservative offline BTA loses precision to online specialization—(1) mixed-binding conditionals, (2) shared static structure across dynamic joins/returns, and (3) source-dependent constant folding in generated compilers—and resolve them either via targeted BTIs (branch pushing, CPS, tag splitting) or confined online/mixline checks paired with history-based termination guards.

### Mechanics / Algorithms / Formalisms

#### 1. Blind Spot 1 — Mixed-Binding Conditionals
Offline BTA approximates a conditional's result by joining both branches (`bt(e2) ⊔ bt(e3)`) **before** knowing which branch a concrete static `e1` will take:
```scheme
;; e1 is S, e2 is S, e3 is D:
(f (if e1 e2 e3))
;; Offline BTA: (if e1 e2 e3) has binding time S ⊔ D = D!
;; Even with POLYVARIANT BTA on f, f receives D because the join happened BEFORE calling f!
```
An online specializer evaluates `e1` first; when `e1 = true`, it sees static `e2` and specializes `(f e2)` fully.

**Offline BTI Fixes:**
1. **Branch pushing (commuting conversion):**
   ```scheme
   (f (if e1 e2 e3))  ==>  (if e1 (f e2) (f e3))
   ;; Now the true branch calls (f e2) with S, and the false branch calls (f e3) with D!
   ```
2. **Selective CPS conversion (`pe-064`):** Push `f` as a static continuation into the conditional's arms.

#### 2. Blind Spot 2 — Shared Static Structure Across Dynamic Branches / Recursive Calls
Suppose a dynamically typed interpreter evaluates a well-typed program whose runtime values are tagged `Int(d)` or `Bool(d)`:
```scheme
(if dyn_cond
    (tag 'Int dyn_x)
    (tag 'Int dyn_y))
```
- Offline flat BTA marks the entire `if` result as `D`, discarding the fact that **both** branches return tag `'Int` (or a store with identical static shape).
- An online specializer inspects both branch values, sees the shared outer constructor `'Int`, preserves the tag statically, and eliminates downstream runtime type-tag checks!
- **Offline BTI Fixes:** Partially static data / projection BTA (`pe-019`), CPS multi-argument continuations separating static tag from dynamic payload (`pe-064`), or explicit tag-elimination splits.

#### 3. Blind Spot 3 — Generating Optimizing Compilers (Source-Dependent Constant Folding)
Under the 2nd Futamura projection (`compiler = mix(mix, int)`), an offline BTA fixes every operation inside `int` as either compile-time or run-time **before seeing any source program**.
- In `int`, expressions from the *source program* manipulate runtime data, so arithmetic in `int` is annotated `D` (run-time).
- Therefore, a purely offline generated compiler translates `(+ 2 3)` in the source language to residual `(+ 2 3)`—it cannot suddenly fold constants that happen to appear in a particular source program!
- **Fixes:**
  - Add a dedicated post-specialization constant-folding / optimization pass.
  - Use a mixline `{S, M, D}` or online engine at arithmetic sites.
  - **Ruf & Weise two-specializer technique:** Use a strong online partial evaluator to specialize a simpler online partial evaluator, recovering compiler generation with online folding.

#### 4. The Online Precision-Termination Trade-Off
Every increase in online staticness increases the risk of infinite specialization loops. Whenever you introduce online checks (`M` sites or an online reducer), pair them with explicit history-based termination guards ("danger criteria" such as homeomorphic embedding or growing-argument generalization; see sibling skill `unfolding-and-termination-safety`).

### Failure Modes & Traps
- **Relying on polyvariant BTA for `(f (if e1 e2 e3))`:** Polyvariant BTA creates multiple variants of `f`, but cannot recover staticness already lost when `if` merged `S ⊔ D -> D` before the call.
- **Expecting offline Futamura-2 compilers to constant-fold source code:** Offline BTA freezes binding times independently of the source program; source-level constant folding requires hybrid/online checks or a post-pass.
- **Unconstrained online unfolding:** Enabling online checks without history-based termination guards triggers infinite specialization loops on accumulating arguments.

### Modern Engineering Mapping
- **Dynamic-language JITs (V8 TurboFan, Graal, PyPy, TorchDynamo):** Exploit online type/shape specialization and guard-based branch splitting precisely because dynamic languages hit Blind Spots 1 and 2 constantly (mixed branches and shared runtime type tags/shapes).
- **AOT staged frameworks (MetaOCaml, Scala LMS, Zig `comptime`):** Stay fast and predictable by requiring engineers to apply branch pushing, CPS, and split representations instead of unbounded online speculation.
