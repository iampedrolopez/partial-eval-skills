# Interpreter Design, Tower Collapse & Bootstrapping

> **Back to Skill:** [SKILL.md](../SKILL.md)  
> **Source Citation:** Neil D. Jones, Carsten K. Gomard, and Peter Sestoft, *Partial Evaluation and Automatic Program Generation* (Prentice Hall International, 1993; ISBN 0-13-020249-5).  
> **Covered Items (6):** `pe-010`, `pe-026`, `pe-038`, `pe-041`, `pe-073`, `pe-074`.

---

## `pe-010` — Rank #10 | Tier S | Score 97.0: Interpreter-Style Leakage & Binding-Time Separation Feedback Loop

- **Citations:** Ch 1 §1.6, pp. 15–16 — Jones, Gomard & Sestoft (1993).
- **Rule:** When writing an interpreter or generic engine intended for specialization or JIT compilation, enforce static lexical structure (no dynamic variable-name lookup, no runtime code synthesis/`eval`) and iterate with binding-time diagnostics to untangle mixed static/dynamic data before shipping—never expect an automatic specializer to rescue a binding-time-tangled interpreter.

### Mechanics / Algorithms / Formalisms

1. **Direct Leakage Principle:**
   Partial evaluation is faithful to the interpreter's operational semantics, which means architectural choices in the interpreter surface verbatim in generated target code:
   - **Dynamic scoping / runtime name lookup** in the interpreter → every compiled target program retains runtime string/symbol hash lookups.
   - **Dynamic code synthesis (`eval`)** in the interpreter → every compiled target program embeds source-language syntax trees at runtime.
   - **Unbounded static state growth** without generalization → specialization diverges or causes exponential residual code bloat.

2. **The Yacc vs. Partial Evaluation Analogy:**
   Just as Yacc guarantees parser correctness while requiring the author to refactor ambiguous grammars using shift/reduce diagnostics (so users rarely need to read generated C parser tables), a partial evaluator guarantees semantic faithfulness while requiring the author to inspect **binding-time separation diagnostics** and refactor tangled data structures (so users rarely need to hand-audit residual target code).

3. **Generalization Valve:**
   When a static parameter varies unboundedly across dynamic branches, explicitly **generalize** it (lift its binding time from `Static` to `Dynamic`) to preserve termination and bound residual code size. (For concrete refactoring patterns such as split environments, "The Trick", and CPS, see [`binding-time-engineering`](../../binding-time-engineering/SKILL.md).)

### Failure Modes & Traps

- **Runtime symbol searches in compiled code:** Storing `(name, value)` pairs together in one dynamic association list leaks lookup loops into every variable access.
- **Embedded source text:** Supporting runtime `eval` inside the core evaluation loop prevents AST elimination.
- **Semantic drift via manual hacks:** Adding ad-hoc manual unfolding annotations to force speedups without BTA diagnostics risks altering termination or backtracking semantics.
- **Reverse-engineering opaque output:** Debugging performance by reading giant residual dumps instead of inspecting the binding-time annotations on the subject interpreter.

### Modern Engineering Mapping

- **GraalVM / Truffle:** `@CompilerDirectives.CompilationFinal`, `@TruffleBoundary`, splitting frame descriptors (static slot layout) from `VirtualFrame` (dynamic values), and avoiding megamorphic/dynamic lookups.
- **ML compilers:** `torch.compile` graph breaks and JAX `ConcretizationTypeError`—both are modern binding-time diagnostics signaling dynamic values leaking into static control flow.

---

## `pe-026` — Rank #26 | Tier S | Score 93.0: Why Non-Oblivious Interpreters Specialize Well: Compositionality & Zero Call Duplication

- **Citations:** Ch 13 §13.2.4 (Interpreters), p. 293 — Jones, Gomard & Sestoft (1993).
- **Rule:** When designing an interpreter or DSL evaluator for specialization/compilation, structure evaluation compositionally over fixed input AST subterms with statically bounded lexical environments (no runtime AST synthesis), and ensure every subexpression or subcommand evaluator call appears **at most once** per syntactic rule (especially inside loops).

### Mechanics / Algorithms / Formalisms

Any interpreter for a language with dynamic conditionals (`if d then c1 else c2`) is necessarily *non-oblivious* (control flow depends on dynamic data). Yet well-structured interpreters still specialize in linear time and linear residual size without non-termination when they uphold two checkable invariants:

1. **Invariant 1 — Compositionality (Bounded Static Variation):**
   Every recursive call to `eval(e, env, store)` or `exec(c, env, store)` receives a strict subterm of the fixed input AST `p` and a statically bounded lexical environment `env` (e.g., variable-name list whose length is bounded by lexical nesting depth in `p`). Because the set of reachable `(subterm, env)` pairs is finite, polyvariant specialization terminates cleanly.

2. **Invariant 2 — Zero Call Duplication (Single-Call-Site Loop Rule):**
   Compare two semantically identical interpreter rules for `while E do C`:
   ```text
   // BAD: duplicates eval(E) / exec(C) across two syntactic positions -> 2^d blowup for d nested loops!
   exec(While(E, C), env, st) =
       if eval(E, env, st) then
           let st1 = exec(C, env, st) in
           if eval(E, env, st1) then exec(While(E, C), env, st1) else st1
       else st

   // GOOD: single syntactic call site for eval(E) and exec(C) -> O(size(p)) residual code
   exec(While(E, C), env, st) = exec_while(E, C, env, st)
   exec_while(E, C, env, st) =
       if eval(E, env, st) then
           exec_while(E, C, env, exec(C, env, st))
       else st
   ```
   When `exec` is unfolded along a depth-`d` nest of `while` loops, any construct with `k >= 2` syntactic invocations of a child evaluator replicates the inner loop's residual code `k^d` times. Keeping every child evaluator at `<= 1` syntactic occurrence guarantees linear residual size.

### Failure Modes & Traps

- **Exponential `2^d` loop blowup:** Unrolling the first iteration of a `while` loop or duplicating an expression evaluator inside a `case`/loop rule causes residual size to explode exponentially with loop nesting depth `d`.
- **Breaking bounded static variation:** Dynamically synthesizing fresh AST nodes during interpretation (runtime macros/`eval`) or pushing unboundedly onto a dynamic-scope binding stack creates infinitely many static states and hangs specialization.

### Modern Engineering Mapping

- **Language & DSL runtimes:** Truffle/Graal AST interpreters (`LoopNode` / `RepeatingNode` enforcing single-body evaluation), RPython/PyPy meta-tracing interpreters, Futamura-style DSL compilers, and declarative rule/workflow engines compiled into state machines.

---

## `pe-038` — Rank #38 | Tier A | Score 83.0: Collapsing Multiplicative Overhead in Multi-Level Metalanguage Towers

- **Citations:** Ch 1 §1.5 (1.5.5), p. 15; Ch 3 §3.1 (3.1.6), pp. 40–41; Ch 6 §6.5, pp. 139–141 — Jones, Gomard & Sestoft (1993).
- **Rule:** Audit multi-layered DSLs, policy engines, and workflow stacks for 2+ stacked interpretation loops; invest in one strong specializer/cogen at the base execution layer `L0` and collapse upper interpreter layers by specializing lower interpreters to upper ones rather than writing redundant compilers for every layer.

### Mechanics / Algorithms / Formalisms

1. **Multiplicative Overhead Compounding:**
   In a tower where language `L_k` is interpreted by `int_k` written in `L_{k-1}`, down to machine/base layer `L_0`, interpretive overheads multiply across layers:
   ```text
   t_stack(p, d)  ~=  (alpha_1 * alpha_2 * ... * alpha_k) * t_p(d)
   ```
   Even a modest `10x` interpretive slowdown per layer compounds to `100x` across 2 layers and `1000x` across 3 layers.

2. **Single-Base Tower Collapse Equations (T-Diagram Composition):**
   Given a tower `L2` (interpreted by `int2_1` written in `L1`) atop `L1` (interpreted by `int1_0` written in `L0`), plus a single base specializer `mix_L0` and compiler generator `cogen_L0`:
   ```text
   // Step 1: Collapse L1's interpreter into L2's interpreter -> direct L2 interpreter in L0
   int2_0   :=  [[mix]]_L0 [int1_0, int2_1]

   // Step 2a (1st projection): Compile an L2 program p2 directly to L0
   target_0 :=  [[mix]]_L0 [int2_0, p2]

   // Step 2b (2nd/3rd projection on machine-generated code): Derive a direct L2 -> L0 compiler!
   comp2_0  :=  [[cogen]]_L0 int2_0
   ```
   Resulting overhead reduction: `alpha^2_1 * alpha^1_0 -> ~1`. Empirically validated by Jørgensen's denotational Miranda compiler (generated by collapsing a metalanguage tower with a single specializer), which outperformed a commercial compiler.

### Failure Modes & Traps

- **Local-overhead myopia:** Treating each layer's 5×–10× slowdown as "acceptable" in isolation while ignoring multiplicative compounding across 2–3 layers.
- **Compiler proliferation:** Building separate partial evaluators or handwritten compilers for each intermediate DSL layer instead of concentrating investment in one base-layer specializer/IR.
- **Shipping uncollapsed towers in production:** Running a JSON rule DSL on a Python workflow interpreter on CPython incurs severe multiplicative latency on hot paths.

### Modern Engineering Mapping

- **Polyglot & DSL stacks:** GraalVM/Truffle polyglot towers, LMS/Delite multi-level DSL compilation, compiling Numba/TorchDynamo/Triton out of Python, and lowering declarative specs (SQL, OPA/Rego, CEL, GraphQL resolvers) through reusable MLIR/LLVM dialects.
- **Agent orchestration:** Collapsing nested planner/router/prompt-interpreter layers into direct compiled execution graphs.

---

## `pe-041` — Rank #41 | Tier A | Score 83.0: Semantics-Directed Compiler Generation from Executable Specifications

- **Citations:** Ch 1 §1.3 (1.3.1–1.3.5), pp. 7–11; Ch 3 §3.4 (3.4.2), p. 60 — Jones, Gomard & Sestoft (1993).
- **Rule:** When building a new DSL, query language, or protocol processor where semantic fidelity is critical and engineering budget for a handwritten compiler is limited, write a clean executable interpreter first as the single source of truth and derive the compiler via specialization/staging; avoid maintaining parallel independent interpreters and handwritten compilers that silently diverge.

### Mechanics / Algorithms / Formalisms

1. **Specification Executor & Ershov's Generating Extension:**
   Given a specification executor `spec-exec` (e.g., an interpreter `int` or general Earley/CYK parser):
   ```text
   [[spec-exec]]_L [spec, in1, ..., in_n]  =  output
   p-gen   :=  [[cogen]] spec-exec              // Ershov's generating extension
   p_in1   :=  [[p-gen]] spec                   // e.g., compiled target or LR(k)-style parser
   ```
   Because `p-gen` and `p_in1` are derived mechanically from `spec-exec`, semantic equivalence between the language definition and the generated compiler holds **by construction**, collapsing three historically separate activities (writing a spec, writing a compiler, debugging semantic drift between them) into one authoritative artifact.

2. **Three-Tier Efficiency Criteria:**
   Always measure and optimize all three latencies—not just target speed:
   - `t_{p_in1}(in2)` — **target program speed** (runtime execution).
   - `t_{p-gen}(in1)` — **generator / compiler speed** (compile-time latency).
   - `t_{cogen}(p)` — **compiler-generator speed** (toolchain build time).

### Failure Modes & Traps

- **Garbage-in fidelity:** Semantics-directed generation preserves bugs in the executable specification itself faithfully into every generated compiler and target binary; the interpreter still needs rigorous spec-level testing.
- **Single-metric tunnel vision:** Optimizing only `t_{p_in1}(in2)` while ignoring a pathologically slow compiler (`t_{p-gen}`) or generator build (`t_{cogen}`).
- **Confusing syntax-directed with semantics-directed tools:** Yacc/ANTLR automate parsing only; they give zero guarantee that handwritten code-generation actions preserve language semantics.

### Modern Engineering Mapping

- **Interpreter-to-JIT platforms:** GraalVM Truffle (author an AST interpreter, obtain an optimizing JIT automatically), PyPy RPython meta-tracing toolchain, WebAssembly/DSL reference-interpreter-to-JIT pipelines, and single-source-of-truth executable specifications for domain rule engines.

---

## `pe-073` — Rank #73 | Tier A | Score 75.0: The 11-Step Self-Application Recipe: Self-Interpreter Proxy & Core-Language Desugaring

- **Citations:** Ch 7 §7.4, pp. 157–159 — Jones, Gomard & Sestoft (1993).
- **Rule:** When building a partial evaluator, staged compiler, or self-hosting code generator for a new language, first desugar the surface language to a minimal core IR, achieve near-optimal specialization of a clean self-interpreter (`[[mix]] sint p ~ p`) using manual two-level annotations, and only automate BTA and attempt self-application (`[[mix]] mix p`) after that milestone passes.

### Mechanics / Algorithms / Formalisms

Applying Polya's problem-solving heuristic—and observing that any non-trivial `mix` contains an embedded self-interpreter `sint`—decouple **annotation expressiveness** (two-level syntax) from **annotation inference** (BTA) via the 11-step build order:

```text
Phase A — Minimal Core & Manual Design
  1. Desugar surface syntax (while loops, pattern matching, deep nesting) into a minimal core L;
     define static/dynamic data domains and specialization program points.
  2. Write a clean, bare-bones self-interpreter `sint` in L.
  3. Hand-specialize `sint` on a tiny sample program `p` to see the exact desired residual shape.
  4. Design two-level syntax annotations expressive enough to reproduce that hand-specialized output.
  5. Hand-annotate sample program `p`.
  6. Hand-annotate `sint` into `sint_ann`.

Phase B — Host-Language Kernel & Optimality Proxy
  7. Implement the specializer kernel `mix_host` in any convenient host language (fast iteration).
  8. Specialize `sint_ann` to simple programs `p` AND to `sint_ann` itself;
     GATE: verify `[[mix_host]] [sint_ann, p] ~ p` (near-optimal Jones Optimality; no interpreter residue).

Phase C — Porting, BTA & Self-Application
  9. Port the validated specializer kernel into the minimal core language L (`mix_L`).
 10. Implement automated Binding-Time Analysis (BTA) targeting the already-proven two-level annotations.
 11. Self-apply (`compiler = [[mix_L]] [mix_L_ann, int_ann]`, `cogen = [[mix_L]] [mix_L_ann, mix_L_ann]`)
     and add a back-end resugaring pass if human-readable output is required.
```

### Failure Modes & Traps

- **Premature self-application:** Attempting `[[mix]] [mix, p]` before `[[mix]] [sint, p]` reaches near-optimality virtually guarantees non-termination or unreadable code blowup.
- **Full-surface-language BTA:** Building BTA and self-application directly on a rich surface language instead of desugaring to a minimal core multiplies corner cases combinatorially.
- **Blind BTA authoring:** Writing an automated BTA before manually verifying that the target two-level annotation language can even express optimal specialization.

### Modern Engineering Mapping

- **Compiler core-IR discipline:** GHC Core, Rust MIR, MLIR minimal dialects, Truffle core ASTs—front-end desugaring + minimal core optimization/staging + optional back-end resugaring.
- **Incremental agent-driven toolchain builds:** Staging verification gates cleanly so each layer (`sint` → manual annotations → kernel → BTA → self-application) is independently testable.

---

## `pe-074` — Rank #74 | Tier A | Score 75.0: Three-Stage Compiler Bootstrapping & Textual Fixed-Point Bug Diagnostic

- **Citations:** Ch 3 §3.4 (3.4.1), pp. 58–59 — Jones, Gomard & Sestoft (1993).
- **Rule:** When conservatively extending a self-hosting compiler, transpiler, or code generator from version `S` to `S'`, execute the full three-stage bootstrap (`t1' -> t2' -> t3'`) and assert bit-for-bit/textual equality **`t2' == t3'`**; never stop at stage 1 or expect `t1'` and `t2'` to be textually identical.

### Mechanics / Algorithms / Formalisms

Suppose we have a trusted existing compiler pair for language `S`: source `h` written in `S` and compiled target `t` written in `T` with `[[h]]_S = [[t]]_T`. Now we author an extended compiler `h'` (still written in `S`, so `t` can compile it) that compiles `S'` to `T` and is a **conservative extension** of `h` (agrees with `h` on all `S`-programs).

Run three sequential compilations:
```text
Stage 1:  t1'  :=  [[t]]_T   h'    // old binary compiles new compiler source
Stage 2:  t2'  :=  [[t1']]_T h'    // stage-1 binary compiles new compiler source
Stage 3:  t3'  :=  [[t2']]_T h'    // stage-2 binary compiles new compiler source
```

**Correctness Proof & Diagnostic:**
1. If `h'` is bug-free (and `t` is correct): `[[t1']]_T = [[h']]_S`. Because `t1'` and `t2'` both implement `[[h']]_S`, we have `[[t1']]_T = [[t2']]_T = [[t3']]_T`.
2. **Why `t1'` and `t2'` may legitimately differ textually:** `t1'` was emitted by the *old* code generator `t`, whereas `t2'` was emitted by the *new* code generator `t1'` (which may include better optimizations or new codegen idioms).
3. **Why `t2'` and `t3'` MUST be textually identical:** Both `t2'` and `t3'` are produced by running semantically identical compilers (`[[t1']]_T = [[t2']]_T`) on the exact same input `h'`. Assuming deterministic compilation:
   ```text
   t2' != t3' (textually / bit-for-bit)   ==>   GUARANTEED BUG in h' (or t)
   ```
   This check has **zero false positives** under deterministic builds.

### Failure Modes & Traps

- **False-positive stage-1/stage-2 comparison:** Asserting `t1' == t2'` fails whenever `h'` legitimately improves target code generation.
- **Stopping at stage 2:** Generating only `t1'` and `t2'` without running stage 3 misses miscompilations in `h'` that only manifest when `h'` compiles itself.
- **Non-deterministic codegen:** Embedding timestamps, memory addresses, or randomized hash-map iteration order into emitted code breaks the `t2' == t3'` textual fixed point and masks real compiler bugs.
- **Non-conservative extension:** Changing `S` semantics inside `h'` without first verifying backward compatibility on all `S`-programs invalidates the Stage 1 bootstrap invariant.

### Modern Engineering Mapping

- **Industrial compiler CI:** GCC, LLVM/Clang, `rustc`, Go, and TypeScript multi-stage reproducible bootstrap pipelines (`stage2` vs. `stage3` binary hash equality) and reproducible-build release gates.
