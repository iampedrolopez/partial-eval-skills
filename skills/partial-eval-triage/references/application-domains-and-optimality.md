# Implicit Domain Interpreters, Capability Boundaries & Jones Optimality

> **Parent Skill:** [Partial Evaluation Triage, Cost Economics & Optimality](../SKILL.md)  
> **Primary Source:** Neil D. Jones, Carsten K. Gomard, and Peter Sestoft (with chapters by Lars Ole Andersen and Torben Mogensen), *Partial Evaluation and Automatic Program Generation*, Prentice Hall International, 1993 (ISBN 0-13-020249-5).  
> **Covered Items:** `pe-007` (S), `pe-021` (S), `pe-027` (S), `pe-040` (A), `pe-107` (C)

This reference equips agents to spot high-ROI implicit interpreters in non-compiler systems, use zero-static-input specialization to eliminate modularity taxes, set realistic boundaries between partial evaluators and optimizing backends, and verify specializer quality against Jones Optimality.

---

## `pe-007` — Rank #7 | Tier S | Score 100.0 | Recognizing and Compiling Implicit Domain Interpreters

- **Citations:** Preface & Ch 1 §1.2 (1.2.3), pp. xi, 6; Ch 13 §13.1.4 (and intro, Ex 13.3), pp. 277, 282–285, 294 — Jones, Gomard & Sestoft (1993); citing Berlin & Weise, Jacobsen, Pingali & Rogers, Penello.
- **Rule:** When profiling any data-, schema-, graph-, or table-driven engine (SQL query executor, parser/lexer, ML graph runtime, rule engine, renderer, simulator), check whether hot inner loops repeatedly decode a slowly varying structural specification and confirm **compute—not I/O—dominates** runtime. Specialize the single generic engine to that specification into direct code via the first Futamura projection rather than hand-authoring parallel specialized variants.

### Mechanics, Algorithms & Formalisms

Many production systems start as specialized solvers, evolve into parameterized engines, and end up as **implicit interpreters**—running a generic interpreter loop over a declarative structural artifact (`structure`) for millions of runtime inputs (`data`):

$$\llbracket \text{solver} \rrbracket\, [\text{structure}, \text{data}] \;\equiv\; \llbracket \llbracket \text{mix} \rrbracket\, [\text{solver}, \text{structure}] \rrbracket\, \text{data}$$

**High-ROI Implicit Interpreter Archetypes (Ch 13 §13.1.4):**
1. **Table-Driven Parsers & Lexers (Penello):** LR/Yacc parse tables and DFA transition tables encode `(state, char_class) -> (next_state, action)`. Specializing the generic driver to the table compiles transitions into direct `goto` labels + inlined semantic actions, achieving **6×–10×** speedup (provided lexing is compute-bound, not disk/network I/O-bound).
2. **Neural-Network / Circuit / Scene Graphs (Jacobsen):** Specializing a generic C neural-network backpropagation engine to a fixed layer/connection topology strips graph traversal and indexing overhead, delivering **25%–50%** speedup on C code without hand-rewriting per topology.
3. **Database Queries & Ray Tracing (Ephemeral Specialization):** Even when a specialized program will never be reused again, "compile query/scene $\to$ run once over millions of tuples/rays $\to$ discard" is strongly net-positive whenever $t_{\text{mix}} + t_{\text{spec}} < t_{\text{interp}}$.
4. **MIMD / Distributed Topology Specialization (Pingali & Rogers):** Specializing generic stencil/communication code per processor node role (interior node vs. boundary node vs. neighbor of a faulty node) strips dead boundary conditionals from every inner-loop step.

```text
Implicit Interpreter Triage Checklist:
1. Does the hot loop walk an AST, DAG, state table, schema, or rule list?  (YES -> implicit interpreter)
2. Does that structure change orders of magnitude slower than runtime records/tokens/epochs?
3. Is CPU decode/dispatch >= 30% of wall-clock time (i.e., NOT masked by network/disk I/O)?
4. If YES to all three -> apply 1st Futamura projection (handoff to `futamura-staged-compilation`).
```

### Failure Modes & Traps
- **Compiler-tunnel-vision:** Assuming partial evaluation only applies to programming-language interpreters while overlooking massive wins in SQL, regex, ML graphs, serializers, and workflow engines. *Guard:* Scan every table/schema-driven inner loop as a candidate interpreter.
- **Specializing I/O-bound scanners:** Achieving a 6× CPU reduction on a lexer or parser whose total wall-clock time is 95% disk/socket I/O, delivering near-zero end-to-end gain (Amdahl's law). *Guard:* Always verify CPU-bound execution via profiling before building a specializer.
- **Assuming specialized artifacts must be long-lived:** Rejecting specialization for ad-hoc queries or per-request schemas when single-run amortization already holds on large datasets. *Guard:* Test the single-run break-even inequality (`pe-008`).
- **Hand-forking specialized variants:** Writing dozens of manual specialized routines (like legacy game sprite blitters) that drift semantically. *Guard:* Generate variants from one canonical interpreter/specification.

### Modern Engineering Mapping
- **Query engines:** HyPer, DuckDB, PostgreSQL LLVM JIT, and Spark Tungsten compiling physical query plans to native/bytecode loops.
- **ML & shaders:** XLA, TVM, TensorRT, Triton compiling static computation graphs; OptiX scene specialization.
- **Systems, parsers & agents:** JSON/Protobuf schema-to-parser codegen, compiled regex/URL routers, eBPF/Synthesis OS kernel specialization, and compiling declarative AI agent tool/workflow DAGs into typed direct state machines.

---

## `pe-021` — Rank #21 | Tier S | Score 93.0 | Capability Boundary: What Automatic Partial Evaluation Achieves vs. Handwritten Compilers

- **Citations:** Ch 1 §1.4 (1.4.1), pp. 12–13; Ch 3 §3.5–3.6, pp. 60–61 — Jones, Gomard & Sestoft (1993).
- **Rule:** Use partial evaluation / meta-compilation to rapidly eliminate the single largest cost tier—10×–100× interpretive dispatch overhead—with guaranteed semantic faithfulness, then **compose it with a proven optimizing backend** (LLVM, Graal, JVM, Cranelift, XLA) for lowering, memory layout, CSE, and register allocation. Never expect a partial evaluator alone to invent custom target ISAs or low-level memory representations.

### Mechanics, Algorithms & Formalisms

**What Automatic Partial Evaluation Reliably Achieves (Ch 1 §1.4.1):**
1. **Interpretation-overhead elimination:** Strips syntax dispatch, AST traversal, and static environment lookup.
2. **Minimal runtime work:** Residual code executes only operations mandated by the source program's semantics.
3. **Per-program specialization:** Tailors general interpreter logic to each source program automatically from one verified interpreter specification.

**The Five Classical Compiler Backend Problems PE Does *Not* Automatically Solve (Ch 3 §3.5–3.6):**
1. **Paradigm / style change:** Lowering value-oriented functional expressions into linear imperative command sequences.
2. **Evaluation sequentialization:** Introducing explicit temporary stacks or SSA/three-address temporaries for nested expression trees.
3. **Target-architecture invention:** Designing a source-tailored virtual machine or bytecode ISA (such as Pascal's P-code).
4. **Linear-memory data layout:** Mapping rich algebraic data types, closures, and tagged unions onto flat byte-addressed memory and GC headers.
5. **Low-level resource management & classical opts:** Managing LIFO activation frames, register allocation, instruction scheduling, common subexpression elimination (CSE), and available-expression analysis.

```text
Winning Two-Tier Hybrid Architecture:
  [DSL Source + Clean Interpreter]
        │
        ▼  Tier 1: Partial Evaluation / Staging (eliminates 10x–100x dispatch overhead)
  [Specialized Host/IR Residual]
        │
        ▼  Tier 2: Optimizing Compiler Backend — LLVM / Graal / Cranelift / XLA
           (handles lowering, memory layout, SROA, CSE, register allocation, SIMD)
  [Native Machine / GPU Code]
```

### Failure Modes & Traps
- **Demanding full backend codegen from PE:** Rejecting or over-engineering a partial evaluator because it emits high-level host code instead of register-allocated assembly. *Guard:* Emit clean residual code in a host IR that feeds directly into LLVM/Graal/C compiler.
- **Undervaluing dispatch removal:** Dismissing PE because it lacks register allocation, even though stripping interpretive dispatch is typically the 10×–100× win while backend tuning provides the final 2×–5×. *Guard:* Measure interpretive overhead $\alpha_p$ (`pe-040`) first.
- **Expecting PE to invent runtime representations:** Hoping a specializer will automatically invent unboxed layouts instead of encoding target-friendly structures in the interpreter or backend. *Guard:* Design clean, backend-friendly runtime structs in the interpreter itself.

### Modern Engineering Mapping
- **Language runtimes:** Truffle (AST partial evaluation) $\to$ Graal (optimizing native backend); PyPy/RPython meta-tracing $\to$ native JIT backend.
- **ML stacks:** PyTorch/JAX Python tracing & staging $\to$ XLA / LLVM / PTX backends for memory planning, fusion, and register allocation.

---

## `pe-027` — Rank #27 | Tier S | Score 93.0 | Zero-Static-Input Specialization: Eliminating the Modularity Penalty & Unifying Compiler Optimizations

- **Citations:** Ch 13 §13.1.1 & §13.2.1, pp. 277–278, 286–287 — Jones, Gomard & Sestoft (1993); citing Ershov (1977) and Appel (1992).
- **Rule:** Even when a program receives **zero external static inputs**, apply whole-program partial evaluation / specialization whenever clean modular boundaries, configuration modules, or higher-order combinators (`map`, `fold`, `reduce`) impose measurable call, marshaling, or closure overhead. Keep human-maintained source modular and treat compressed residual code strictly as a build artifact.

### Mechanics, Algorithms & Formalisms

Let $p(d)$ take only dynamic input $d$ (no runtime static parameter $s$), yet internally compose modules $M_{\text{config}}$ (constants, feature flags, hardware parameters) and higher-order combinators $M_{\text{lib}}$ (`map`, `filter`, `fold`):

$$p_{\text{flat}} = \llbracket \text{mix} \rrbracket\, p\, \varnothing$$

**Optimizations Unified Under Zero-Static-Input PE (Ershov 1977; Appel 1992):**
1. **Interprocedural constant propagation & folding:** Propagates configuration constants and fixed module parameters across arbitrary call chains—including folding compiler-generated array-index and struct-offset arithmetic.
2. **Cross-module loop unrolling:** Unrolls loops whose bounds come from configuration modules or constant table sizes.
3. **Procedure cloning:** Clones generic helpers specialized to specific constant call-site arguments without mutating source modularity.
4. **Closure re-opening & combinator compression:** Inlines higher-order glue (`map f xs`, `fold op init xs`) to eliminate closure allocation and indirect calls across module interfaces.

### Failure Modes & Traps
- **Assuming standard compilers already do this:** Most single-unit compilers propagate constants only *intraprocedurally* and rarely unroll loops or clone procedures driven by cross-module configuration data. *Guard:* Verify in generated assembly/IR whether cross-module constants actually folded; enable LTO/whole-program specialization if not.
- **Hand-inlining source modules prematurely:** Destroying clean modular architecture by manually copying and tangling hot modules before trying build-time specialization. *Guard:* Keep source modular; automate compression in the build/compiler pipeline.
- **Treating residual output as editable source:** Residual compressed code is intentionally flattened and unreadable. *Guard:* Keep residual output strictly in build artifacts, never checked in as primary source.

### Modern Engineering Mapping
- **Systems & compilers:** Whole-program Link-Time Optimization (LTO / ThinLTO), Rust/C++ monomorphization, JVM/Graal cross-method inlining + escape analysis.
- **Frontend & bundlers:** Svelte, Solid, React Compiler, and bundler constant-folding/dead-code elimination flattening declarative component trees and feature flags at build time.

---

## `pe-040` — Rank #40 | Tier A | Score 83.0 | Quantitative Interpretation Overhead Law & Jones Self-Interpreter Optimality Criterion

- **Citations:** Ch 1 §1.4, Ch 3 §3.1 (3.1.7–3.1.8) & §3.6, pp. 12, 41–43, 61; Ch 6 §6.4, pp. 138–139 — Jones, Gomard & Sestoft (1993).
- **Rule:** Quantify any interpreter's overhead factor $\alpha_p$ via operation counts before optimizing, and validate every partial evaluator, JIT, or staging framework against **Jones Optimality** (Definition 6.4): specializing a natural self-interpreter `sint` to any program $p$ must yield $p'$ with $t_{p'}(d) \le t_p(d)$ ($\alpha_p \to 1$), eliminating 100% of AST-dispatch and environment-lookup overhead without special-casing `sint`.

### Mechanics, Algorithms & Formalisms

1. **Quantitative Interpretation Overhead Law (Ch 3 §3.1.7–3.1.8):**
   $$t_{\text{int}}(p, d) \approx \alpha_p \cdot t_p(d) \qquad (\text{formally } \alpha_p \cdot t_p(d) \le t_{\text{int}}(p, d))$$
   **Exact 4-line expression-evaluator derivation:**
   Consider an expression with $c$ constants, $v$ variable references, and $m$ multiplications:
   - Direct execution cost: $t_{\text{exp}} = c + v + m$
   - Simple AST interpreter cost: $t_{\text{int}}(\text{exp}) = 3c + 5v + 5m$
   - Therefore, even a trivial 4-line evaluator incurs **$3\times \le \alpha_{\text{exp}} \le 5\times$** overhead! For realistic full-language interpreters (environment search, type tags, call frames, syntax dispatch), $\alpha_p$ scales to **$10\times\text{–}200\times$** (and even worse—growing linearly with program size—if variable lookup uses linear association lists instead of hash tables/trees).

2. **Jones Optimality Criterion (Definition 6.4, Ch 6 §6.4):**
   Let `sint` be a natural, idiomatic self-interpreter for language $L$ written in $L$. A partial evaluator `mix` for $L$ is **Jones-optimal** if for every $L$-program $p$ and dynamic input $d$, letting $p' = \llbracket \text{mix} \rrbracket\, \text{sint}\, p$:
   $$t_{p'}(d) \le t_p(d)$$
   Equivalently, $\alpha_p \to 1$: `mix` strips 100% of `sint`'s syntax dispatch, variable lookup, and control-flow interpretation, recovering $p$ up to renaming/reordering (or faster), **subject to the anti-cheating constraint** that `mix` must not hard-code pattern recognition for `sint`.

```text
Jones Optimality Validation Protocol:
1. Write a clean, natural self-interpreter `sint` for the target/host IR (no specializer hints beyond standard BTA annotations).
2. Select diverse benchmark programs p_1, ..., p_m (recursion, loops, env lookups, branches).
3. Compute p'_i = mix(sint, p_i).
4. Inspect p'_i structurally: confirm ZERO residual AST nodes, ZERO syntax-switch dispatches, ZERO variable-name lookup calls.
5. Benchmark t_{p'_i}(d) vs t_{p_i}(d): pass iff t_{p'_i}(d) <= t_{p_i}(d) across all benchmarks.
```

### Failure Modes & Traps
- **Underestimating "tiny" dispatch overhead:** Assuming a small AST evaluator is fast enough when even a 4-line evaluator costs 3×–5× and realistic ones cost 10×–200×. *Guard:* Count interpreter operations per source operation explicitly.
- **Linear-list environment blowup:** Storing variables in a flat association list makes $\alpha_p$ grow linearly with program/scope size unless specialized away. *Guard:* Use indexed/split environments (`binding-time-engineering`) or verify specialization removes lookups completely.
- **Toy-demo validation fallacy:** Declaring a specializer "production-ready" after constant-folding `power(x, 5)` while it fails to erase environment lookups inside `sint`. *Guard:* Make Jones Optimality on `sint` a mandatory CI gate.
- **Benchmark overfitting:** Adding ad-hoc recognizer rules for `sint` inside `mix` rather than fixing general binding-time/unfolding weaknesses. *Guard:* Test optimality across *multiple* independently written interpreters (e.g., bytecode VM + AST interpreter).

### Modern Engineering Mapping
- **Gold-standard JIT & staging benchmark:** PyPy/RPython meta-tracing JITs, Oracle Truffle/Graal PE JITs, and multi-stage frameworks (MetaOCaml, LMS, Scala 3 staging) all benchmark against Jones Optimality to prove zero-overhead meta-compilation.
- **Query/rule engine profiling:** Quantifying $\alpha_p$ separates genuine interpretive tax from raw data-processing cost.

---

## `pe-107` — Rank #107 | Tier C | Score 53.0 | Proven Application Domains and Synergy with Parser & Compiler Generators

- **Citations:** Ch 18 §18.4–18.5, pp. 372–375 — Neil D. Jones, Carsten K. Gomard & Peter Sestoft (1993).
- **Rule:** Whenever a system repeatedly applies a slowly varying specification (grammar, regex/pattern, type system, embedded DSL, policy, incremental state, or physics/ML model) to rapidly varying inputs, treat it as a candidate for specialization of a single generic interpreter/engine before building a bespoke one-off compiler—and recognize parser/compiler generators (Yacc, attribute grammars, SIS, CERES) as instances of the same specialization principle.

### Mechanics, Lineage & Domain Taxonomy

**Six Proven Application Domains Beyond General-Purpose Compilers (Ch 18 §18.4):**
1. **Parsers & Pattern Matchers:** Specializing general Earley context-free parsers to fixed grammars (Dybkjaer); deriving linear-time Knuth-Morris-Pratt (KMP) string matching automatically from a naive $O(m \cdot n)$ matcher via partial evaluation (Consel & Danvy); multi-pattern matchers.
2. **Compile-Time Checkers from Dynamic Checkers:** Deriving a static type checker automatically by partially evaluating a type-checking interpreter with respect to a program (Consel & Danvy).
3. **Embedded DSLs & Meta-Interpreters:** Collapsing multi-layer domain abstractions and meta-interpreters back to direct host code.
4. **Incremental Computation:** Staging recomputation when only part of an input changes (Lombardi; Sundaresh & Hudak's partial-evaluation framework for incremental updates).
5. **AI & Symbolic Inference:** Specializing rule engines, expert systems, and constraint/logic interpreters to fixed knowledge bases.
6. **Scientific & Numerical Computing:** Ray tracing, planetary N-body trajectories, ODE integrators, and neural-network training loops specialized to fixed geometry/topology.

**Unifying Lineage with Program Transformation & Compiler Generators (Ch 18 §18.5):**
- **Program transformation:** Connected to McCarthy, Boyer-Moore, and Scherlis transformational derivation.
- **Parser generators:** Yacc and attribute-grammar processors are implicit specializers of a generic parser with respect to a static grammar specification.
- **Semantics-directed compiler generators:** Mosses's SIS (denotational symbolic composition—conceptually clean but slow without aggressive binding-time separation), CERES (Tofte—self-generating symbolic composition), and Paulson's semantic grammars all share partial evaluation's core goal of turning semantic definitions into compilers.

### Failure Modes & Traps
- **Siloing parser/compiler generators from PE:** Treating Yacc, schema compilers, and semantics-directed generators as unrelated to partial evaluation misses reusable binding-time and staging insights. *Guard:* Analyze any spec-to-code generator through the uniform lens of `mix(generic_engine, spec)`.
- **Unreduced symbolic composition (SIS trap):** Composing denotational semantics symbolically without binding-time separation and reduction emits bloated, slow target code. *Guard:* Pair semantic staging with explicit BTA and aggressive static reduction (`binding-time-engineering`).
- **Unbounded scientific unrolling:** Specializing numerical/scientific loops without monitoring residual instruction-cache growth. *Guard:* Enforce I-cache bounds (`pe-006`, `pe-047`).

### Modern Engineering Mapping
- **Regex & parser JITs:** RE2, PCRE2 JIT, V8 Irregexp, Tree-sitter / Yacc grammar compilation.
- **Query, ML & policy compilers:** DuckDB/HyPer/Spark Tungsten SQL compilation, XLA/TVM/TensorRT ML graph compilation, OPA/Rego-to-Wasm policy compilation.
- **Incremental build & UI engines:** Salsa (rust-analyzer), Adapton, Build Systems à la Carte, and React Compiler incremental memoization.
