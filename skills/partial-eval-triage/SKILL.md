---
name: partial-eval-triage
description: >-
  Acts as the front-door engineering triage gate for deciding whether partial evaluation,
  staging, JIT compilation, or code generation is worth building; diagnosing negligible
  speedup or residual code bloat; spotting hidden implicit interpreters and multi-rate
  pipelines; and validating specializers against Jones Optimality. Use before investing in
  staging or codegen, or when auditing specialization ROI. Do NOT use for binding-time
  refactoring (`binding-time-engineering`), infinite-unfolding fixes
  (`unfolding-and-termination-safety`), supercompilation/fusion
  (`program-transformation-and-fusion`), Futamura compiler generation
  (`futamura-staged-compilation`), specializer IR design (`specializer-architecture`),
  static analyses (`program-analysis-for-staging`), or C/closure/Prolog specializer
  mechanics (`higher-order-and-imperative-pe`).
---

# Partial Evaluation Triage, Cost Economics & Optimality

> **Attribution & Rank:** Distilled from *Partial Evaluation and Automatic Program Generation* by Neil D. Jones, Carsten K. Gomard, and Peter Sestoft (Prentice Hall International, 1993; ISBN 0-13-020249-5), with **Chapter 11 (Partial Evaluation for the C Language)** authored by **Lars Ole Andersen**.  
> **Skill Tier:** S-Tier | **Rank Score:** 85.5 (All-Items Avg: 83.2; Top-5 Avg: 98.0) | **Covered Chapters:** Preface, Ch 1, Ch 3, Ch 6, Ch 11, Ch 13, Ch 18

## When to Use (and When Not to Use)

**Use this skill when:**
- Evaluating go/no-go ROI before building a partial evaluator, staged compiler, JIT tier, or domain-specific code generator.
- Diagnosing why an existing specializer, macro/template engine, or JIT yields near-zero speedup, negative net latency, or instruction-cache-thrashing residual code bloat.
- Auditing table-, schema-, query-, graph-, or configuration-driven workloads for hidden implicit interpreters, multi-rate parameter boundaries, or zero-static-input modularity penalties.
- Drawing the architecture boundary between partial evaluation and a downstream optimizing compiler backend (LLVM, Graal, Cranelift, XLA).
- Validating a specializer, meta-tracing JIT, or staging framework against **Jones Optimality**.

**Do NOT use this skill for (hand off instead):**
- Infinite specialization loops, expression duplication, or strictness/termination guarantees → [unfolding-and-termination-safety](../unfolding-and-termination-safety/SKILL.md)
- Semantics-preserving binding-time refactors (`The Trick`, split envs, CPS, arity raising) → [binding-time-engineering](../binding-time-engineering/SKILL.md)
- Breaking the linear speedup barrier via stream/tensor fusion, deforestation, or tupling → [program-transformation-and-fusion](../program-transformation-and-fusion/SKILL.md)
- Building Futamura projections, `cogen`, generating extensions, or binding-time-clean interpreters → [futamura-staged-compilation](../futamura-staged-compilation/SKILL.md)
- Implementing two-level IRs, `pending`/`marked` worklists, transition compression, or fresh-name hygiene → [specializer-architecture](../specializer-architecture/SKILL.md)
- Implementing abstract interpretation, BTA, 0-CFA, Andersen points-to, or domain projections → [program-analysis-for-staging](../program-analysis-for-staging/SKILL.md)
- Specializing higher-order closures, C pointers/aliasing/mutable heaps, or Prolog → [higher-order-and-imperative-pe](../higher-order-and-imperative-pe/SKILL.md)

## Decision & Execution Workflow

Execute these seven triage gates sequentially. Stop and reject, mitigate, or hand off at the first failing gate.

```text
Workload Profile
  ├─ I/O-bound or additive cost f(|s|)+g(|d|) ─────────► REJECT (sb(s) -> 1) [pe-007, pe-008]
  ├─ Needs dynamic Big-O drop (e.g. O(n^2)->O(n log n))► REROUTE to algorithm/fusion [pe-049]
  ├─ Non-oblivious & O(n^2)/O(2^n) code bloat ─────────► MITIGATE (S->D, Batcher, cutoff) [pe-006]
  ├─ Dynamic branch mutates static var (f(x-1, y+2)) ──► FIX BTA control-taint [pe-071]
  └─ Compute-bound + multiplicative + amortized ───────► PROCEED (PE + Backend + Jones gate)
```

1. **Gate 1 — Verify Compute Dominance & Spot Hidden Interpreters or Modularity Tax:**
   - Profile end-to-end wall-clock latency first. If disk, network, or IPC I/O masks CPU work, **reject** specialization—even a 6×–10× CPU speedup on a table-driven lexer yields negligible wall-clock win `[pe-007, Ch 13 §13.1.4, pp. 282–285]`.
   - Inspect hot loops for **implicit interpreters**: engines that repeatedly decode a slowly varying specification (SQL query, LR/Yacc parse table, neural-net graph, 3D scene, sparse matrix pattern, MIMD topology, schema/policy) over fast-varying data. Apply the first Futamura projection to one canonical interpreter instead of hand-forking variants `[pe-007, Preface & Ch 1 §1.2.3, pp. xi, 6; Ch 13 §13.1.4, pp. 282–285]`.
   - Even with **zero external static inputs**, check whether modular boundaries, config-constant modules, or higher-order glue (`map`/`fold`/`reduce`) impose measurable call or closure overhead; flatten them via whole-program specialization while keeping source modular `[pe-027, Ch 13 §13.1.1 & §13.2.1, pp. 277–278, 286–287]`.

2. **Gate 2 — Enforce the Multiplicative-Cost & Amortization Law:**
   - Reject **additive-cost** workloads where $t_p(s, d) = f(|s|) + g(|d|)$: removing $f(|s|)$ yields asymptotic speedup $sb(s) = \lim_{|d|\to\infty} t_p(s, d) / t_{p_s}(d) = 1$ `[pe-008, Ch 6 §6.1, pp. 127–130]`. Require multiplicative interaction (e.g., interpretive overhead $\alpha_p \cdot t_p(d)$ or $O(|s|\cdot |d|) \to O(|d|)$).
   - Partition parameters by change frequency ($\text{rate}(x_1) \ll \text{rate}(x_2) \ll \dots$) and stage at slow-change boundaries (scene, sparsity graph, mesh, query plan) `[pe-011, Ch 13 §13.1.2, pp. 278–281]`.
   - Verify break-even amortization over $k$ runs—or on a single ephemeral large-dataset run `[pe-008, Ch 1 §1.2.1–1.2.2, p. 5; Ch 6 §6.1, pp. 127–130]`:
     - **Multi-run:** $t_{\text{mix}}(p, s) + \sum_{i=1}^k t_{p_s}(d_i) < \sum_{i=1}^k t_p(s, d_i)$
     - **Single-run:** $t_{\text{mix}}(p, s) + t_{p_s}(d) < t_p(s, d)$
   - On large CFGs before committing to full specialization, compute simple-loop speedup intervals $[u, v]$ from $SU(l) = (C_s(l)+C_d(l))/C_d(l)$ (or dual-counter residual basic-block ratios when $s$ is known); treat $[1.0, 1.2]$ as a stop/refactor signal and never misread an isolated pure-static loop's $[u, \infty]$ as guaranteed speedup `[pe-100, Ch 6 §6.3, pp. 132–138]`.

3. **Gate 3 — Respect the Linear Speedup Barrier (Theorem 6.1):**
   - If the performance gap requires an asymptotic complexity reduction in dynamic input size $|d|$ (e.g., $O(2^n)\to O(n)$ or $O(n^2)\to O(n\log n)$), **stop**: terminating standard PE is uniformly bounded by a finite constant $K$ independent of $|d|$ `[pe-049, Ch 6 §6.2, pp. 130–132]`.
   - Never inject unsafe dead-computation drops like `(car (cons e1 e2)) -> e1` without proving `e2` is pure and terminating; reroute Big-O needs to algorithmic redesign or `program-transformation-and-fusion`.

4. **Gate 4 — Run the Obliviousness, Termination & Code-Bloat Audit:**
   - **Strict obliviousness test:** Count dynamic conditionals (`ifd`) in the offline BTA-annotated program. Zero `ifd` guarantees single-trace termination, huge branch-free straight-line blocks (unlocking SIMD, ILP pipelining, and $O(\log n)$ parallel tree-height reduction), and automatic function + array-to-scalar splitting (e.g., RK4 ODE staging across `Eqns -> Coeffs -> Init`). Check only that unrolled dynamic op count fits L1/L2 instruction cache `[pe-047, Ch 13 §13.2 & §13.2.2, pp. 285–288]`.
   - **Weak obliviousness test:** If `ifd` exists, confirm dynamic inputs can never alter the sequence of values assigned to any static variable (guarantees `PE(p, s)` terminates iff `p(s, d)` terminates). If a static counter/accumulator updates under a dynamic branch (e.g., `f(x, y) = if x=0 then y else f(x-1, y+2)`), data-flow-only BTA will diverge infinitely—force control-dependent variables to dynamic `[pe-071, Ch 13 §13.2.3, pp. 289–290]`.
   - **Non-oblivious code-bloat mitigations:** When dynamic tests couple to static variables and cause $O(n)$ (binary search) or $O(n^2)$ (merge sort) blowup, apply one of three structural fixes `[pe-006, Ch 13 §13.2.4, pp. 290–293]`:
     1. Conservatively downgrade the branching-coupled static variable `S -> D` in BTA (trading a tiny constant factor for exponential size savings).
     2. Swap to a practical weakly oblivious algorithm with small constants (Batcher's $O(n\log^2 n)$ sort over Ajtai's impractical $O(n\log n)$ AKS network).
     3. Restrict full specialization to a small base cutoff (e.g., $n < 100$) or apply The Trick with shared residual spanning-tree code.
   - **Frontier-depth unfolding:** For balanced divide-and-conquer with $O(1)$ combine cost (where $15/16$ of nodes lie within distance 3 of a leaf), dispatch `k <= K` ($K \in \{2,3\}$) to a static-depth clone for a constant-size $O(2^K)$ leaf kernel `[pe-066, Ch 13 §13.1.3, pp. 281–282]`.

5. **Gate 5 — Ground Imperative ROI in C-mix Baselines & UB-Free Subsets:**
   - Anchor imperative expectations to Lars Ole Andersen's empirical C-mix benchmarks `[pe-076, Ch 11 §11.8.1, pp. 256–258]`:

   | Benchmark (`C-mix`, ~500 LOC kernel) | Static Input | Speedup | Residual Size Ratio | Triage Takeaway |
   | :--- | :--- | :---: | :---: | :--- |
   | `least_square` (orthogonal poly) | Degree 3, 100 $x$-values | 1.9× | 14.0× (82 → 1,146 LOC) | Linear unrolling growth; watch I-cache |
   | Generic lexical `scanner` | C keyword table | 2.7× | 16.8× (65 → 1,090 LOC) | Matches `lex` speed; large table expansion |
   | Assembly VM `Int` on `Primes` | Primes bytecode | 7.0× | 0.96× (123 → 118 LOC) | Best ROI: true interpreter, zero code bloat |
   | `spec_Int` (2nd Futamura) / `cogen` (3rd) | Interpreter / self-app | 1.2× / 3.1× | ~2,000 LOC (`cogen`) | Generating extensions beat direct `mix` |

   - Restrict imperative input to a well-defined, UB-free typed subset (no arbitrary pointer casts or implementation-defined memory tricks) and budget upfront for binding-time engineering rewrites `[pe-076, Ch 11 §11.1.2 & §11.9, pp. 231–232, 258–259]`.

6. **Gate 6 — Enforce the Two-Tier Capability Boundary:**
   - Use PE to strip the 10×–100× interpretive dispatch layer faithfully from one canonical specification.
   - Delegate the five classical backend problems PE does **not** solve to a proven downstream backend (LLVM, Graal, Cranelift, XLA) `[pe-021, Ch 1 §1.4.1 & Ch 3 §3.5–3.6, pp. 12–13, 60–61]`:
     1. Paradigm/style lowering (value expressions → imperative commands).
     2. Evaluation sequentialization via explicit temporary stacks or SSA form.
     3. Inventing source-tailored target architectures or bytecode ISAs (e.g., P-code).
     4. Flat linear-memory layout for rich algebraic types, closures, and GC headers.
     5. LIFO activation frames, register allocation, and classical CSE / available expressions.

7. **Gate 7 — Measure Interpretive Overhead ($\alpha_p$) & Pass Jones Optimality:**
   - Compute interpreter overhead $\alpha_p \approx t_{\text{int}}(p, d)/t_p(d)$ via op counts (even a 4-line expression evaluator costs $3c+5v+5m$ vs. $c+v+m$, i.e., **3×–5×**; full interpreters cost **10×–200×**) `[pe-040, Ch 3 §3.1.7–3.1.8, pp. 41–43]`.
   - Validate any custom specializer/JIT against **Jones Optimality** (Def. 6.4): specializing a natural self-interpreter `sint` to any program $p$ must yield $p' = \llbracket \text{mix} \rrbracket\, \text{sint}\, p$ with $t_{p'}(d) \le t_p(d)$ and zero residual syntax dispatch or environment lookups, without hard-coding recognition of `sint` `[pe-040, Ch 6 §6.4, pp. 138–139]`.

## Ranked Rules & Guardrails

| Rank | ID | Tier | Actionable Rule | Primary Failure Trap | Citation |
| :---: | :---: | :---: | :--- | :--- | :--- |
| #6 | `pe-006` | S | Mitigate non-oblivious bloat via `S->D` downgrade, practical weakly oblivious swap (Batcher), or small cutoff/shared Trick. | Maximizing staticness blindly (`O(n)` binary search / `O(n^2)` merge sort I-cache thrash). | Ch 13 §13.2.4, pp. 290–293 |
| #7 | `pe-007` | S | Compile compute-bound implicit interpreters (tables, schemas, graphs, queries) via 1st Futamura projection. | Specializing I/O-bound loops or hand-forking brittle specialized variants. | Pref, Ch 1 §1.2.3, Ch 13 §13.1.4 |
| #8 | `pe-008` | S | Require multiplicative static-dynamic interaction and positive $k$-run (or single-run) amortization before staging. | Additive-cost trap ($f(|s|)+g(|d|) \implies sb=1$) or unamortized $t_{\text{mix}}$ churn. | Pref, Ch 1 §1.2, Ch 6 §6.1 |
| #11 | `pe-011` | S | Partition inputs by rate of variation (`rate(x) << rate(y)`) and stage specialization at slow-change boundaries. | Specializing on rapidly changing parameters or restricting to regular/banded shapes. | Ch 13 §13.1.2, pp. 278–281 |
| #21 | `pe-021` | S | Use PE to strip 10×–100× interpretive dispatch, then pair with LLVM/Graal/XLA for layout, CSE, and registers. | Expecting PE alone to invent target ISAs or register-allocated machine code. | Ch 1 §1.4.1, Ch 3 §3.5–3.6 |
| #27 | `pe-027` | S | Apply zero-static-input whole-program PE to flatten clean modules, config constants, and `map`/`fold` glue. | Assuming intraprocedural compilers fold cross-module constants or hand-inlining source. | Ch 13 §13.1.1 & §13.2.1 |
| #40 | `pe-040` | A | Quantify $\alpha_p$ via op counts and require Jones Optimality ($t_{p'}(d)\le t_p(d)$ on `sint`) as a specializer CI gate. | Declaring victory on toy constant folding while leaving env lookups or cheating on `sint`. | Ch 3 §3.1.7–3.1.8, Ch 6 §6.4 |
| #47 | `pe-047` | A | Check offline BTA for zero `ifd` to certify straight-line SIMD/pipelining synergy and multi-stage splitting. | Unbounded oblivious unrolling ($O(p^3)$ matrix multiply) blowing L1/L2 instruction cache. | Ch 13 §13.2 & §13.2.2 |
| #49 | `pe-049` | A | Respect Theorem 6.1: standard PE gives finite linear speedup $K$; use algorithms/fusion for dynamic Big-O drops. | Chasing $O(2^n)\to O(n)$ via PE or adding unsound dead-code drops on diverging terms. | Ch 6 §6.2, pp. 130–132 |
| #66 | `pe-066` | A | In $O(1)$-combine divide-and-conquer, unfold bottom $K\in\{2,3\}$ frontier levels via a static-depth clone. | Unfolding for unbounded $n$ or applying to $O(n)$-combine recurrences expecting huge gains. | Ch 13 §13.1.3, pp. 281–282 |
| #71 | `pe-071` | A | Verify weak obliviousness (no dynamic branch alters static values) or taint control-dependent vars as dynamic. | Naive data-flow BTA marking `y` static in `f(x-1, y+2)` $\implies$ infinite specialization. | Ch 13 §13.2.3, pp. 289–290 |
| #76 | `pe-076` | A | Anchor C/imperative ROI to C-mix baselines (7×/1× on VMs; 2×/14× on loops), UB-free subsets, and BTI budget. | Running automatic PE blindly on UB/cast-heavy legacy C without binding-time rewrites. | Ch 11 §11.1.2, §11.8–11.9 |
| #100 | `pe-100` | B | Run simple-loop static/dynamic cost ratios $SU(l)$ (or residual counters) to estimate $[u,v]$ before specializing. | Treating $[u,\infty]$ from an isolated static loop as guaranteed typical-input speedup. | Ch 6 §6.3, pp. 132–138 |

*(C-Tier domain & compiler-generator lineage catalog `pe-107` is detailed in Deep References below.)*

## Modern Engineering Equivalents

- **Compilers & JITs:** V8/HotSpot tier-up thresholds (`pe-008`), Graal/Truffle PE paired with optimizing native backends (`pe-021`, `pe-040`), PyPy/RPython Jones Optimality benchmarks (`pe-040`), Julia `@nospecialize` and Graal node-count caps (`pe-006`), LTO/ThinLTO & Rust monomorphization (`pe-027`, `pe-076`).
- **DSLs & Parsers:** RE2/PCRE2/Irregexp compiled DFAs, Tree-sitter/Yacc table-to-code compilation, and OPA/Rego-to-Wasm policy compilation (`pe-007`, `pe-107`).
- **SQL & Query Compilers:** PostgreSQL `jit_above_cost`, HyPer, DuckDB, and Spark Tungsten ephemeral single-run query compilation (`pe-007`, `pe-008`, `pe-011`).
- **Config, Schema & UI Compilers:** JSON/Protobuf schema-to-parser codegen, compiled URL routers, and Svelte/Solid/React Compiler flattening modular component trees at build time (`pe-007`, `pe-027`).
- **Static Analyzers & Build/Codegen:** Control-dependence tainting & constant-time crypto (`count(ifd)==0`) verification (`pe-047`, `pe-071`), FFTW codelets & BLAS/introsort small-$N$ micro-kernels (`pe-066`), and Salsa incremental compilation (`pe-107`).
- **ML & Staged AI/Agent Pipelines:** `torch.compile`/XLA/TVM/Triton static-shape and sparsity specialization (`pe-011`, `pe-021`, `pe-047`), Batcher/bitonic GPU warp sorts (`pe-006`), and compiling slowly changing agent tool schemas, structured-output grammars, and declarative workflow DAGs into typed direct state machines (`pe-007`, `pe-008`).

## Verification Checklist

Before recommending, approving, or concluding a specialization/staging design, confirm all seven checks:
1. **CPU-Bound & Multiplicative:** Profile confirms compute (not I/O) dominates AND static parameters interact multiplicatively inside hot dynamic loops (not additive $f(|s|)+g(|d|)$).
2. **Amortization Proven:** Concrete estimate shows $t_{\text{mix}} + k \cdot t_{p_s} < k \cdot t_p$ (or single-run break-even) under actual parameter churn rates.
3. **Asymptotic Realism:** Required speedup is a constant or static-dependent factor (Theorem 6.1); any needed dynamic Big-O reduction is routed to algorithm redesign or fusion.
4. **Obliviousness & Termination Audited:** Offline BTA `ifd` count is checked; no static variable is mutated under dynamic control (weak obliviousness verified or control-dependent vars demoted to `D`).
5. **Code-Size Budget Bounded:** Non-oblivious blowup is mitigated (`S->D`, Batcher swap, or small cutoff $n < N_{\max}$ / frontier cutoff $K$), and emitted straight-line kernels fit L1/L2 instruction cache.
6. **Clean Backend & Subset Boundary:** Input subset is UB-free/typed (with BTI effort budgeted), and low-level lowering, memory layout, CSE, and register allocation are delegated to a proven backend.
7. **Jones Optimality Gate Defined:** Any custom specializer/JIT includes a non-cheating self-interpreter `sint` benchmark verifying $t_{p'}(d) \le t_p(d)$ and zero residual syntax dispatch or env lookups.

## Deep References

- [Cost Models, Speedup Bounds & Empirical Specialization Economics](./references/cost-and-speedup-models.md) — Covers `pe-008` (S), `pe-011` (S), `pe-049` (A), `pe-076` (A), and `pe-100` (B): amortization inequalities, additive vs. multiplicative cost, multi-rate staging, Theorem 6.1 linear speedup barrier proof, Lars Ole Andersen's C-mix empirical benchmarks and ANSI C semantic limits, and static/residual simple-loop speedup interval analysis (`[u, v]`).
- [Obliviousness, Residual Code Bloat & Unfolding Control](./references/obliviousness-and-code-bloat.md) — Covers `pe-006` (S), `pe-047` (A), `pe-066` (A), and `pe-071` (A): zero-`ifd` obliviousness test, straight-line SIMD/tree-height synergy, RK4 multi-stage splitting, weak obliviousness and control-induced static divergence (`f(x-1, y+2)`), three structural non-oblivious mitigations (downgrade, Batcher vs. AKS, cutoffs/Trick), and frontier-depth unfolding for divide-and-conquer.
- [Implicit Domain Interpreters, Capability Boundaries & Jones Optimality](./references/application-domains-and-optimality.md) — Covers `pe-007` (S), `pe-021` (S), `pe-027` (S), `pe-040` (A), and `pe-107` (C): implicit domain interpreters (LR tables, neural nets, DB queries, MIMD), zero-static-input modularity elimination, the five non-automated compiler backend problems, quantitative $\alpha_p$ derivation and Jones Optimality verification protocol, and the Ch 18 six-domain & parser/compiler-generator survey.
