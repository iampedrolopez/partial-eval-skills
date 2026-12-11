---
name: futamura-staged-compilation
description: >-
  Guides interpreter-to-compiler specialization, Futamura projections (1/2/3),
  direct generating extensions (gex/cogen), metalanguage tower collapse,
  binding-time-clean interpreter architecture, and three-stage compiler
  bootstrapping. Use when compiling a DSL, query engine, or rule interpreter by
  specialization, designing a staged code generator in a typed or untyped host,
  collapsing stacked interpreter layers, or bootstrapping a self-hosting
  compiler/specializer. Do not use for ROI triage or Jones Optimality
  benchmarking (use partial-eval-triage), low-level binding-time rewrites like
  CPS or The Trick (use binding-time-engineering), internal worklist/two-level
  IR design (use specializer-architecture), termination/unfolding guards (use
  unfolding-and-termination-safety), static analysis design (use
  program-analysis-for-staging), deforestation/supercompilation (use
  program-transformation-and-fusion), or pointer/closure/Prolog specialization
  mechanics (use higher-order-and-imperative-pe).
---

# Futamura Projections, Interpreters & Generating Extensions

> **Attribution & Rank** — Distilled from Neil D. Jones, Carsten K. Gomard, and Peter Sestoft, *Partial Evaluation and Automatic Program Generation* (Prentice Hall International, 1993; ISBN 0-13-020249-5), with Chapter 11 authored by **Lars Ole Andersen** (C-Mix) and cross-paradigm references to **Anders Bondorf** (Similix) and **Torben Mogensen**.  
> **Skill Rank Score:** `82.1` | **Tier:** `A-Tier` | **Chapters:** Preface, Ch 1, Ch 3, Ch 4, Ch 5, Ch 6, Ch 7, Ch 11, Ch 13, Ch 16, Ch 18 (`17` items: `5` S, `7` A, `2` B, `3` C).

## When to Use (and When Not to Use)

**Use this skill when:**
- Turning an executable DSL, query, policy, regex, or protocol interpreter into a compiler via specialization (1st, 2nd, or 3rd Futamura projections) instead of maintaining a parallel handwritten compiler.
- Designing a direct generating extension (`gex`) or compiler generator (`cogen`) in a statically typed host language (Rust, Scala, OCaml, TypeScript, Haskell, C).
- Auditing an interpreter prior to specialization to eliminate binding-time leakage, exponential loop call duplication, or universal-`Value` double encoding.
- Collapsing 2+ stacked interpretation layers (e.g., rule DSL atop a scripting VM atop a runtime) using a single base-layer specializer/IR.
- Bootstrapping a new self-applicable specializer (11-step recipe) or gating a self-hosting compiler extension (3-stage textual fixed-point check).

**Do NOT use this skill — hand off to sibling skills:**
- Deciding whether staging/PE is worth building, finding hidden interpreters, or validating Jones Optimality → [`partial-eval-triage`](../partial-eval-triage/SKILL.md).
- Applying concrete semantics-preserving rewrites ("The Trick", split environments, CPS, `redcps`, eta, arity raising) to untangle dynamic taint → [`binding-time-engineering`](../binding-time-engineering/SKILL.md).
- Designing internal polyvariant worklists (`pending`/`marked`), two-level IR `lift` nodes, dead static key pruning, or fresh-name hygiene → [`specializer-architecture`](../specializer-architecture/SKILL.md).
- Fixing infinite specialization loops, expression duplication, strictness/side-effect drift, or adding generalization/let-insertion guards → [`unfolding-and-termination-safety`](../unfolding-and-termination-safety/SKILL.md).
- Designing BTA lattices, Henglein constraint BTA, 0-CFA, Andersen points-to analysis, or domain projections → [`program-analysis-for-staging`](../program-analysis-for-staging/SKILL.md).
- Breaking the linear-speedup barrier via deforestation, stream/tensor fusion, fold/unfold, or supercompilation → [`program-transformation-and-fusion`](../program-transformation-and-fusion/SKILL.md).
- Handling escaping closures, C pointers/mutable heaps, or Prolog unification/backtracking inside a specializer → [`higher-order-and-imperative-pe`](../higher-order-and-imperative-pe/SKILL.md).

## Decision & Execution Workflow

### 1. Lock the Equational Mix Contract & Defeat the Kleene `s-m-n` Trap
`[pe-004, Preface & Ch 1 §1.1, pp. x, 1–4; Ch 4 §4.2, pp. 69–73]`
- Specify and test Kleene strong equality (matching both outputs and non-termination):
  ```text
  [[p]]_S [in1, in2]  =  [[ [[mix]]_L [p, in1] ]]_T in2
  ```
- Pair every functional-equivalence test with a **structural/IR assertion** proving static dispatch, syntax walking, and static loops were eliminated. Never accept a trivial Kleene currying wrapper (`lambda in2. p(in1, in2)`), which passes correctness tests with 0× speedup.
- Represent program IRs natively in a uniform structured algebraic domain `D` rather than flat string serialization (`pe-103`).

### 2. Establish One Authoritative Executable Interpreter
`[pe-041, Ch 1 §1.3, pp. 7–11; Ch 3 §3.4.2, p. 60]`
- Write a clean definitional interpreter first as the single source of truth so compilers derived via specialization/staging are faithful by construction (no spec-vs.-compiler drift).
- Measure all three latency tiers independently: target runtime `t_{p_in1}(in2)`, compiler/generator speed `t_{p-gen}(in1)`, and generator-builder speed `t_{cogen}(p)`.
- If formal concurrency proofs or non-determinism dominate over compilation, prefer SOS/Natural Semantics over a sequential definitional interpreter (`pe-101`).

### 3. Enforce Interpreter Binding-Time Hygiene, Compositionality & Zero Call Duplication
`[pe-010, Ch 1 §1.6, pp. 15–16; pe-026, Ch 13 §13.2.4, p. 293]`
- Treat BTA diagnostics like Yacc shift/reduce warnings: refactor tangled static/dynamic data in the interpreter before trying to tune the specializer.
- Eliminate dynamic variable-name lookups (split static lexical slot tables from dynamic value frames) and remove runtime code synthesis (`eval`) so symbol tables and source ASTs never leak into target code.
- Keep evaluation **compositional** over strict subterms of the fixed input AST with statically bounded lexical environments (guaranteeing bounded static variation and termination).
- Audit every loop and branching rule (`while E do C`, `for`, `switch`) so each subexpression/subcommand recursive evaluator appears **at most once** syntactically—duplicating `eval(E)` or `exec(C)` inside a loop rule triggers `2^d` exponential residual blowup across `d` nested loops:
  ```text
  // SAFE (single syntactic call site for E and C -> linear residual size):
  exec_while(E, C, env, st) =
      if eval(E, env, st) then exec_while(E, C, env, exec(C, env, st)) else st
  ```

### 4. Choose the Right Staged-Compilation Architecture
`[pe-033, Preface & Ch 1 §1.5, pp. xi, 13–14; Ch 4 §4.3/4.6–4.7/4.10, pp. 73–76, 86–91, 97; pe-031, Ch 5 §5.8, pp. 125–126; pe-085, Ch 18 §18.2–18.3, pp. 368–372]`

| Scenario | Pattern | Core Equation / Mechanism | Expected Gain / Constraint |
|---|---|---|---|
| Compile one DSL program or JIT hot AST | **1st Futamura Projection** | `target = [[mix]]_L [int, source]` | ~8× speedup; eliminates fetch/dispatch; `T` may be faster than `L` |
| Compile many programs (untyped / `S = L`) | **2nd / 3rd Projection** | `compiler = [[mix]][mix, int]`; `cogen = [[mix]][mix, mix]` | ~8.3×–9.7× faster compilation at ~1.8× size; requires `S = L` + static `div_int` |
| Build compiler generator in typed host | **Direct `gex` / `cogen`** | Syntax-directed translation of two-level syntax (`pe-031`) | Native host types; avoids universal-`Value` boxing & rigid-type friction |
| 2+ stacked DSL/VM interpreters | **Tower Collapse** | `int2_0 = [[mix]]_L0 [int1_0, int2_1]`; `comp2_0 = [[cogen]]_L0 int2_0` | Collapses `alpha_1 * alpha_2 * ...` slowdown to `~1` using one base `mix_L0` |
| Max static precision, no self-application | **Online PE** | Tagged values (`inVal`/`inExp`) (`pe-085`, `pe-096`) | Simpler & sharper on one-off targets; **never self-apply** without BTA |

### 5. Enforce Typed Staging Boundaries, Offline Annotations & Native IR Types
`[pe-045, Ch 16 §16.2–16.3, pp. 342–346; pe-063, Ch 7 §7.3.3, pp. 156–157; pe-078, Ch 11 §11.7, p. 256; pe-096, Ch 7 §7.3.1–7.3.2, pp. 153–155]`
- Parameterize staged code with typed brackets (`Code[T]` / `Expr[T]` / `t_X`) so processor signatures separate host bugs from object-language type errors:
  ```text
  Int   : forall a.       a_S -> a
  Comp  : forall a.       a_S -> a_T
  Mix   : forall s, t.    (s -> t)_L -> s -> t_L
  Cogen : forall a, b, c. (a * b -> c)_L -> (a -> (b -> c)_L)_L   // intensional currying
  ```
- **Never box `Pgm` inside a universal dynamic `Value` union (`pe-078`).** Promote the program IR type `Pgm` to a first-class base type (as in Lars Ole Andersen's C-Mix) or use tagless-final staging to prevent quadratic `int_Pgm_Value` double-encoding bloat.
- **Never self-apply a purely online specializer (`pe-096`).** Drive self-application with explicit two-level syntax annotations (`_s`, `_d`, `lift`) so an untagged offline kernel eliminates all tag dispatch at compiler-generation time (`pe-063`); add lightweight smart-constructor constant folding only inside dynamic code builders.

### 6. Collapse Multi-Level Metalanguage Towers from the Bottom Up
`[pe-038, Ch 1 §1.5.5, p. 15; Ch 3 §3.1.6, pp. 40–41; Ch 6 §6.5, pp. 139–141]`
- Audit hot-path stacks for 2+ nested interpretation loops (each layer multiplies latency by `alpha_i`, turning 10× per layer into 100×–1000× total slowdown).
- Invest in one strong base-layer specializer/cogen (`mix_L0`, `cogen_L0`), specialize lower interpreters to upper interpreters (`int2_0 = [[mix]]_L0 [int1_0, int2_1]`), and generate direct `L2 -> L0` compilers (`comp2_0 = [[cogen]]_L0 int2_0`) rather than building redundant compilers per DSL layer.

### 7. Bootstrap Incrementally & Gate Compiler Upgrades via 3-Stage Fixed Point
`[pe-073, Ch 7 §7.4, pp. 157–159; pe-074, Ch 3 §3.4.1, pp. 58–59]`
- **New self-applicable specializer (11-step recipe, `pe-073`):**
  1. Desugar surface syntax (`while`, pattern matching, nested sugar) to a minimal core `L`; define static/dynamic domains and specialization points.
  2. Author a bare-bones self-interpreter `sint` in `L` and hand-specialize it on a tiny program `p` to confirm target residual shape.
  3. Design two-level annotations, hand-annotate `p` and `sint`, and build the specializer kernel in a convenient host language.
  4. **Polya proxy gate:** verify near-optimal `[[mix]] [sint_ann, p] ~ p` (and `sint_ann` on itself) before touching BTA or self-application.
  5. Port the kernel into core `L`, automate BTA against the proven annotations, run self-application, and optionally add a back-end resugarer.
- **Self-hosting compiler conservative upgrade (`pe-074`):** Run three sequential deterministic compilations from trusted binary `t` and extended source `h'`:
  ```text
  t1' = [[t]]_T h'     t2' = [[t1']]_T h'     t3' = [[t2']]_T h'
  ```
  - Assert bit-for-bit/textual equality **`t2' == t3'`** (zero-false-positive bug detector under deterministic codegen).
  - Never compare `t1'` against `t2'`—legitimate codegen improvements in `h'` make `t2'` differ textually from `t1'`.
  - Strip timestamps, pointer addresses, and randomized map iteration order before asserting the fixed point.

## Ranked Rules & Guardrails

| Rank | ID | Tier | Core Rule | Primary Failure Trap | Citation |
|---:|:---:|:---:|---|---|---|
| #4 | `pe-004` | S | Verify `[[p]][s,d] = [[mix(p,s)]][d]` (including divergence) AND assert static dispatch/loops vanished. | Kleene `s-m-n` currying wrapper passes functional tests with 0× speedup. | Preface, Ch 1 §1.1, Ch 4 §4.2, pp. x, 1–4, 69–73 |
| #10 | `pe-010` | S | Separate static lexical structure from dynamic data in interpreters using BTA diagnostics. | Dynamic scoping or `eval` leaks symbol lookups and source ASTs into target code. | Ch 1 §1.6, pp. 15–16 |
| #26 | `pe-026` | S | Keep interpreters compositional over fixed AST subterms with `<= 1` eval call per sub-construct. | Calling `eval(E)` or `exec(C)` twice in a `while` rule causes `2^d` blowup. | Ch 13 §13.2.4, p. 293 |
| #31 | `pe-031` | S | Hand-code direct `gex`/`cogen` from two-level syntax in statically typed host languages. | Forcing universal `mix(mix, int)` through rigid types introduces boxing bloat. | Ch 5 §5.8, pp. 125–126 |
| #33 | `pe-033` | S | Use 1st projection for single targets; use 2nd/3rd projections for ~8×–10× faster repeated compiles. | Leaving `mix` outside `S = L` or leaving `div_int` dynamic breaks self-application. | Ch 1 §1.5, Ch 4 §4.3/4.6–4.7/4.10, pp. xi, 13–14, 73–76, 86–91, 97 |
| #38 | `pe-038` | A | Collapse multi-layer DSL towers (`L2` on `L1` on `L0`) with one base `mix_L0` / `cogen_L0`. | Treating 10× per-layer slowdowns as benign compounds to 1000× across 3 layers. | Ch 1 §1.5.5, Ch 3 §3.1.6, Ch 6 §6.5, pp. 15, 40–41, 139–141 |
| #41 | `pe-041` | A | Derive compilers from one authoritative executable interpreter; track target, compiler, and cogen speed. | Parallel handwritten compiler drifts silently from the reference interpreter. | Ch 1 §1.3, Ch 3 §3.4.2, pp. 7–11, 60 |
| #45 | `pe-045` | A | Type generated code with `Code[T]` / `t_X` brackets so `cogen` is typed intensional currying. | Untyped ASTs conflate compiler bugs with subject-program type errors. | Ch 16 §16.2–16.3, pp. 342–346 |
| #63 | `pe-063` | A | Drive self-application with two-level syntax annotations; put selective folding in dynamic builders. | Missing `lift` transitions break untagged offline kernel invariants. | Ch 7 §7.3.3, pp. 156–157 |
| #73 | `pe-073` | A | Desugar to a minimal core and hit near-optimal `mix(sint, p)` before automating BTA or self-applying. | Building BTA and self-application simultaneously on full surface syntax stalls. | Ch 7 §7.4, pp. 157–159 |
| #74 | `pe-074` | A | Validate self-hosting compiler extensions via 3-stage bootstrap and assert `t2' == t3'`. | Comparing `t1'` to `t2'` gives false positives; non-determinism masks real bugs. | Ch 3 §3.4.1, pp. 58–59 |
| #78 | `pe-078` | A | Promote program IR `Pgm` to a native base type instead of boxing it in a universal `Value` union. | Double-encoding `int_Pgm_Value` causes quadratic memory and unpacking overhead. | Ch 11 §11.7, p. 256 (Lars Ole Andersen) |

## Modern Engineering Equivalents (2026)

- **Compilers & Polyglot JITs:** GraalVM/Truffle (1st projection of AST interpreters with `@CompilationFinal` / `@TruffleBoundary` / `LoopNode` enforcing `pe-010`, `pe-026`, `pe-041`) and PyPy/RPython meta-tracing JITs.
- **Typed Multi-Stage DSLs (`gex`/`cogen`):** MetaOCaml (`'a code`), Scala 3 Quotes (`Expr[T]`), LMS/Delite, BuildIt, Terra, and Template Haskell (`Code Q a`) implementing `pe-031`, `pe-045`, `pe-063`, and tagless-final avoidance of `pe-078`.
- **SQL & Query Compilers:** Compiling static SQL query plans (DuckDB/Umbra/Hyper codegen) and Datalog/Prolog planners to native loops instead of tuple-at-a-time AST interpretation (`pe-004`, `pe-033`).
- **Config, Policy & Schema Compilers:** Ahead-of-time specialization of OPA/Rego policies, CEL expressions, regex engines, GraphQL resolvers, and JSON-schema validators (`pe-004`, `pe-038`).
- **Static Analyzers & ML Compilers:** `torch.compile` (TorchDynamo graph breaks = `pe-010` dynamic leakage), JAX concretization errors, Triton, and MLIR dialect lowering towers (`pe-038`, `pe-073`).
- **Build & Codegen Pipelines:** GCC/LLVM/`rustc`/Go/TypeScript stage-2 vs. stage-3 reproducible bootstrap CI gates (`pe-074`) and front-end desugaring into minimal cores (GHC Core, Rust MIR — `pe-073`).
- **Staged AI & Agent Pipelines:** Compiling fixed prompt templates, tool schemas, routing policies, and multi-layer agent planners into specialized deterministic executors (`pe-004`, `pe-038`) rather than re-interpreting meta-prompts per turn.

## Verification Checklist

- [ ] **Equational & Anti-Triviality Gate (`pe-004`):** Differential tests verify output and non-termination equivalence against the interpreter AND inspect residual IR/bytecode to confirm static AST/opcode dispatch loops vanished.
- [ ] **Interpreter Hygiene Audit (`pe-010`, `pe-026`):** Zero dynamic symbol-name lookups, zero runtime AST synthesis/`eval`, statically bounded environments, and `<= 1` recursive eval call per child construct in every loop rule.
- [ ] **Typed Staging & Zero Double-Encoding (`pe-031`, `pe-045`, `pe-078`):** Typed hosts use direct `gex`/`cogen` with `Code[T]`/`Expr[T]` brackets and native IR handles—never ASTs boxed inside `Any`/`Value`/JSON.
- [ ] **Self-Application Readiness (`pe-033`, `pe-063`, `pe-096`):** If self-applying, `mix` stays strictly inside `S = L`, binds `int` + `div_int` statically, and uses explicit two-level annotations with zero residualized `inVal`/`inExp` tag tests.
- [ ] **Three-Tier Latency Budget (`pe-041`):** Benchmarked target execution `t_{p_in1}`, compiler latency `t_{p-gen}`, and cogen build time `t_{cogen}`—not target speed alone.
- [ ] **Tower Collapse Audit (`pe-038`):** Multi-layer DSL stacks collapse onto a single base specializer/IR rather than compounding per-layer interpretation multipliers.
- [ ] **Bootstrap Verification (`pe-073`, `pe-074`):** New specializers pass near-optimal `mix(sint, p)` on a desugared core before self-application; self-hosting compiler upgrades run deterministic builds and pass bit-for-bit `t2' == t3'`.

## Deep References

- [Futamura Projections, Direct `gex`/`cogen` & Typed Staging](./references/futamura-and-cogen-patterns.md) — Exact formalisms, typing derivations, Romanenko's `gex`, empirical Ch 4 benchmarks, smart residual builders, and Lars Ole Andersen's Ch 11 double-encoding analysis (`pe-004`, `pe-031`, `pe-033`, `pe-045`, `pe-063`, `pe-078`).
- [Interpreter Design, Tower Collapse & Bootstrapping](./references/interpreter-and-tower-design.md) — Binding-time separation feedback loop, compositionality and single-call-site loop laws, semantics-directed compiler generation, multi-level tower collapse, the 11-step self-application playbook, and 3-stage bootstrap verification (`pe-010`, `pe-026`, `pe-038`, `pe-041`, `pe-073`, `pe-074`).
- [Foundations, Cross-Paradigm Taxonomy & Lineage](./references/foundations-and-lineage.md) — Cross-paradigm taxonomy & seven PE pillars, online self-application failure autopsy ("crazy" inverted compilers), semantic formalism selection (definitional interpreters vs. SOS/axiomatic), Rogers acceptable systems, and 1952–1993 lineage (`pe-085`, `pe-096`, `pe-101`, `pe-103`, `pe-110`).
