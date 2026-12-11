# Cost Models, Speedup Bounds & Empirical Specialization Economics

> **Parent Skill:** [Partial Evaluation Triage, Cost Economics & Optimality](../SKILL.md)  
> **Primary Source:** Neil D. Jones, Carsten K. Gomard, and Peter Sestoft (with chapters by Lars Ole Andersen and Torben Mogensen), *Partial Evaluation and Automatic Program Generation*, Prentice Hall International, 1993 (ISBN 0-13-020249-5). Chapter 11 authored by **Lars Ole Andersen** (DIKU, University of Copenhagen).  
> **Covered Items:** `pe-008` (S), `pe-011` (S), `pe-049` (A), `pe-076` (A), `pe-100` (B)

This reference provides the quantitative decision models for evaluating whether partial evaluation, staging, JIT compilation, or code generation is economically viable, what speedup ceilings apply, and how real imperative codebases behave under specialization.

---

## `pe-008` — Rank #8 | Tier S | Score 100.0 | Specialization Break-Even Economics, Speedup Laws & the Additive-Cost Trap

- **Citations:** Preface & Ch 1 §1.2 (1.2.1–1.2.2), pp. xi, 5; Ch 6 §6.1, pp. 127–130 — Jones, Gomard & Sestoft (1993).
- **Rule:** Before specializing or JIT-compiling a subsystem, verify two necessary conditions: (1) static parameters interact **multiplicatively** with dynamic hot-loop work (not additively as $f(|s|) + g(|d|)$), and (2) specialization latency $t_{\text{mix}}(p, s)$ amortizes cleanly over the expected reuse count $k$ of the specialized residual $p_s$. Maintain a single clean parameterized source and regenerate specialized artifacts on slow-input updates instead of hand-forking variants.

### Mechanics, Equations & Formalisms

Let $p$ be a program taking slow-changing static input $s$ and fast-changing dynamic input $d$, and let $p_s = \llbracket \text{mix} \rrbracket\, p\, s$ be the specialized residual program. Define execution time $t_p(s, d)$ for the general program, $t_{p_s}(d)$ for the residual program, and $t_{\text{mix}}(p, s)$ for running the specializer.

1. **Pointwise speedup and asymptotic speedup bound:**
   $$su_s(d) = \frac{t_p(s, d)}{t_{p_s}(d)}, \qquad sb(s) = \lim_{|d| \to \infty} su_s(d)$$

2. **Break-even inequalities:**
   - **Single-run break-even** (ephemeral "compile, run once on large dataset, discard"):
     $$t_{\text{mix}}(p, s) + t_{p_s}(d) < t_p(s, d)$$
   - **Amortized $k$-run break-even** over dynamic inputs $d_1, \dots, d_k$ for a fixed static input $s$:
     $$t_{\text{mix}}(p, s) + \sum_{i=1}^{k} t_{p_s}(d_i) < \sum_{i=1}^{k} t_p(s, d_i)$$
   Solving for minimum reuse threshold $k^*$ under uniform average dynamic cost ($\bar{t}_p > \bar{t}_{p_s}$):
   $$k^* = \left\lceil \frac{t_{\text{mix}}(p, s)}{\bar{t}_p(s) - \bar{t}_{p_s}} \right\rceil$$

3. **Additive vs. multiplicative cost regimes:**
   - **Additive cost** $t_p(s, d) = f(|s|) + g(|d|)$ where specialization eliminates $f(|s|)$ leaving $t_{p_s}(d) = g(|d|)$:
     $$sb(s) = \lim_{|d| \to \infty} \frac{f(|s|) + g(|d|)}{g(|d|)} = 1$$
     On large dynamic inputs, the savings vanish asymptotically.
   - **Multiplicative cost** $t_p(s, d) = \alpha(s) \cdot g(|d|)$ where specialization removes $\alpha(s)$ (e.g., interpretive overhead $\alpha_p \cdot t_p(d) \le t_{\text{int}}(p, d)$ or naive pattern matching $O(|s| \cdot |d|) \to O(|d|)$):
     $$sb(s) = \lim_{|d| \to \infty} \frac{\alpha(s) \cdot g(|d|)}{g(|d|)} = \alpha(s)$$
     Note that $sb(s)$ may grow with $|s|$ (e.g., $sb(s) = |s|$), yet for any **fixed** $s$ the speedup in $|d|$ remains a constant factor (linear speedup).

```python
def triage_amortization(t_mix: float, t_general: float, t_residual: float, k_runs: int) -> dict:
    """Evaluate single-run and k-run specialization ROI."""
    saving_per_run = t_general - t_residual
    if saving_per_run <= 0:
        return {"viable": False, "reason": "No per-run speedup (residual not faster)."}
    net_savings = k_runs * saving_per_run - t_mix
    break_even_k = (t_mix / saving_per_run)
    return {
        "viable": net_savings > 0,
        "speedup_ratio": t_general / t_residual,
        "break_even_runs": break_even_k,
        "single_run_viable": (t_mix + t_residual) < t_general,
        "net_savings": net_savings,
    }
```

### Failure Modes & Traps
- **Additive-cost illusion:** Investing in staging when static input is only parsed/validated once before an independent dynamic loop ($f(|s|) + g(|d|)$); $sb(s) \to 1$. *Guard:* Profile where cycles go inside the innermost dynamic loop and verify static-dependent work executes *per dynamic iteration*.
- **Unamortized churn:** Re-specializing when $s$ changes nearly as often as $d$, so $t_{\text{mix}}(p, s)$ exceeds cumulative runtime savings. *Guard:* Measure actual cache hit rate / reuse count $k$ against $k^*$; fall back to interpretation below threshold.
- **Semantic drift from hand-forking:** Maintaining $N$ hand-specialized copies of a hot module instead of generating them from one canonical source. *Guard:* Keep one declarative/parameterized implementation and treat residual code as a build/JIT artifact.
- **Confusing $|s|$-dependent speedup with superlinear speedup in $|d|$:** Observing $O(m \cdot n) \to O(n)$ when specializing a pattern of length $m$ and mistakenly attributing it to an asymptotic reduction in $n$ (it is linear with factor $m$ for fixed $s$). *Guard:* Distinguish fixed-$s$ asymptotic behavior from $|s|$-parameterized overhead removal.

### Modern Engineering Mapping
- **JIT compilation tier-up thresholds:** V8 TurboFan, HotSpot C2, and PostgreSQL's `jit_above_cost` implement the exact $k^*$ amortization inequality before compiling bytecode/plans.
- **Zero-cost abstractions & monomorphization:** Rust generics and C++ templates eliminate abstraction/marshaling overhead across module interfaces at compile time.
- **ML & agent compilation:** `torch.compile` warmup amortization across training steps; compiling slowly changing JSON/tool schemas or prompt routing tables once for millions of streaming agent requests.

---

## `pe-011` — Rank #11 | Tier S | Score 97.0 | Staging by Rate of Parameter Variation (Ray Tracing, Sparse Linear Systems, Scientific Models)

- **Citations:** Ch 13 §13.1.2, pp. 278–281 — Jones, Gomard & Sestoft (1993); citing Mogensen (1986) and Gustavson, Liniger & Willoughby (1970).
- **Rule:** When profiling any compute-heavy pipeline $f(x_1, x_2, \dots, x_m)$ invoked repeatedly across varying inputs, rank parameters by their rate of change ($\text{rate}(x_1) \ll \text{rate}(x_2) \ll \dots \ll \text{rate}(x_m)$) and stage specialization at each rate boundary where significant inner-loop work depends solely on the slower parameters.

### Mechanics, Algorithms & Formalisms

Multi-rate staging generalizes binary static/dynamic separation into a staged tower:

$$f(x_{\text{slow}}, x_{\text{med}}, x_{\text{fast}}) \xrightarrow{\text{Stage 1: fix } x_{\text{slow}}} f_{x_{\text{slow}}}(x_{\text{med}}, x_{\text{fast}}) \xrightarrow{\text{Stage 2: fix } x_{\text{med}}} f_{x_{\text{slow}}, x_{\text{med}}}(x_{\text{fast}})$$

Canonical non-interpretive patterns from Ch 13 §13.1.2:
1. **3D Ray Tracing (Mogensen 1986):** `raytrace(Scene, LightSources, Viewpoint, Ray)` has `Scene` fixed across all frames/pixels while `Ray` changes millions of times per frame. Specializing to `Scene` yields **8×–12×** speedup (~2.5× from specialized object-intersection geometry, ~4× from specialized shading/lighting dispatch).
2. **Arbitrary Sparse Linear Solvers (Gustavson et al. 1970, GNSO):** In $Ax = b$ inside Newton or PDE time-stepping loops, the *sparsity pattern* $\text{pat}(A)$ is fixed across all iterations, the numeric matrix entries $A$ change per Newton step, and the RHS $b$ may change even more frequently. Specializing Crout LU factorization to $\text{pat}(A)$ emits loop-free straight-line numerical code that skips all zero-entries and index indirection for *arbitrary* (non-banded) sparsity structures.
3. **Scientific Parameter Sweeps:** Topographical grids, finite-element meshes, or coupled ODE system structures remain constant across thousands of boundary-condition or parameter-fitting runs.

```text
Multi-Rate Audit Procedure:
1. Enumerate all inputs to hot kernel f(p_1, ..., p_k).
2. Measure change frequency freq(p_i) (e.g., per-deploy, per-session, per-batch, per-item).
3. Partition into rate tiers R_0 (slowest) < R_1 < ... < R_t (fastest).
4. For each boundary R_j -> R_{j+1}, check:
   - Does inner loop branch on or index via R_j?
   - Does amortization hold: t_stage(R_j) + N_j * t_spec < N_j * t_unspec?
   - Does emitted code fit instruction cache for typical |R_j|?
```

### Failure Modes & Traps
- **Wrong rate boundary:** Specializing on a parameter whose change frequency matches the dynamic workload (e.g., per-ray data instead of scene geometry), causing compile-time overhead to dominate. *Guard:* Instrument real production parameter churn before choosing binding times.
- **Regularity assumption:** Writing hand-tuned optimizations only for regular shapes (dense/banded matrices) when specialization uniformly handles irregular sparsity patterns and arbitrary scene/mesh graphs. *Guard:* Prefer structural specialization over hand-coded shape-specific forks.

### Modern Engineering Mapping
- **Graphics & shaders:** Per-scene and per-material shader specialization (Vulkan/Metal pipeline specialization constants, NVIDIA OptiX).
- **ML & tensor compilers:** `torch.compile`, XLA, TVM, and Triton specializing kernels to static tensor shapes, layouts, quantization configs, and structured sparsity masks.
- **Databases & physics:** Prepared SQL execution plans; fixed-mesh FEM/CFD and robotics kinematics codegen.

---

## `pe-049` — Rank #49 | Tier A | Score 80.0 | Linear Speedup Barrier for Standard Partial Evaluation (Theorem 6.1)

- **Citations:** Ch 6 §6.2, pp. 130–132 — Jones, Gomard & Sestoft (1993); citing Andersen & Gomard, Gurevich, and Hansen.
- **Rule:** Never deploy standard partial evaluation expecting an asymptotic complexity drop in dynamic input size $|d|$ (e.g., $O(2^n) \to O(n)$ or $O(n^2) \to O(n \log n)$). Use partial evaluation strictly to eliminate constant or static-parameter-dependent factors; when dynamic Big-O must improve, escalate to algorithmic redesign, memoization, deforestation/supercompilation, or algebraic CSE (see `program-transformation-and-fusion`).

### Mechanics, Algorithms & Formalisms

**Theorem 6.1 (Linear Speedup Barrier for Flowchart `mix`):** Let `mix` be a terminating flowchart partial evaluator performing only program-point specialization, constant folding, transition compression, and unfolding. For any program $p$ and static input $s$ on which `mix` terminates, there exists a finite constant $K$ (independent of dynamic input $d$) such that for all $d$:

$$su_{s}(d) = \frac{t_p(s, d)}{t_{p_s}(d)} \le K, \qquad \text{hence } sb(s) < \infty$$

**Proof sketch (transition-sequence partitioning):**
1. Partition any concrete execution trace of $p(s, d)$ into alternating static transitions (total cost $t_s$) and dynamic transitions (total cost $t_d$), so $t_p(s, d) = t_s + t_d$.
2. Because `mix` preserves dynamic operations without inventing memoization or discarding non-trivial dynamic work, the residual program executes at least the dynamic transitions: $t_{p_s}(d) \ge t_d$ (up to constant overhead).
3. Suppose `mix` terminates on $(p, s)$ in $K$ total steps. Since `mix` executes static transitions no faster than direct execution of $p$, any contiguous block of purely static transitions between two dynamic steps can have length at most $K - 1$ (otherwise `mix` itself would exceed $K$ steps or loop forever).
4. Therefore $t_s \le (K - 1) \cdot (t_d + 1)$, yielding:
   $$\frac{t_p(s, d)}{t_{p_s}(d)} = \frac{t_s + t_d}{t_{p_s}(d)} \le K$$
   uniformly over all $d$. (Hansen proved an analogous linear-speedup theorem for pure fold/unfold logic-program specialization.)

**What breaks the linear barrier (outside standard PE):**
- Algorithmic transformation / tupling / accumulating parameters (Burstall-Darlington fold/unfold, supercompilation)
- Dynamic programming / runtime memoization
- Common subexpression elimination (CSE) across dynamic terms
- Unsafe dead-computation discarding, e.g. rewriting `(car (cons e1 e2)) -> e1` when `e2` may diverge or perform side effects

### Failure Modes & Traps
- **Chasing asymptotic miracles with pure PE:** Expecting specialization of a naive exponential recursion (e.g., Fibonacci) or quadratic sort over dynamic inputs to magically invent memoization or $O(n \log n)$ complexity. *Guard:* Check whether the bottleneck scales superlinearly in $|d|$; if so, change the algorithm or apply supercompilation/fusion first.
- **Unsound dead-code elimination:** Adding `(car (cons e1 e2)) -> e1` to force superlinear savings without proving `e2` is pure and terminating, silently changing crash/divergence semantics. *Guard:* Gate non-strict reductions behind purity and termination proofs.

### Modern Engineering Mapping
- **Compiler & JIT expectations:** Explains why LLVM constant folding, Graal/Truffle PE, and PyPy tracing remove 5×–100× abstraction/interpretation overhead but never turn a dynamic $O(n^2)$ algorithm into $O(n \log n)$.
- **Architecture handoff:** When profiling shows dynamic algorithmic complexity is the bottleneck, route immediately to `program-transformation-and-fusion` (deforestation, stream/tensor fusion, tupling) or algorithmic redesign.

---

## `pe-076` — Rank #76 | Tier A | Score 73.0 | Empirical C-mix Benchmarks, Speed/Size Trade-offs & Semantic Limits of Full ANSI C

- **Citations:** Ch 11 §11.1.2, §11.8 (11.8.1) & §11.9, pp. 231–232, 256–259 — **Lars Ole Andersen** (in Jones, Gomard & Sestoft, 1993).
- **Rule:** When triaging real imperative codebases (C/C++/systems code), prioritize interpreter-like, table-driven, or parameter-heavy kernels (scanners, formatters, VMs, weighted numerical loops), budget explicitly for linear code-size growth, restrict input to a well-defined UB-free subset, and expect upfront binding-time refactoring rather than zero-effort speedup on legacy code.

### Mechanics, Benchmarks & Structural Limits

**Empirical C-mix Benchmark Table** (~500 LOC specialization kernel; ~2,500 LOC full offline C partial evaluator):

| Benchmark | Static Input | Speedup | Source LOC | Residual LOC | Size Ratio | Takeaway |
| :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| `least_square` (orthogonal polynomials) | Degree 3, 100 static $x$-values | **1.9×** | 82 | 1,146 | **14.0×** | Unrolling scales linearly with static array length |
| Generic lexical `scanner` | C keyword/token table | **2.7×** | 65 | 1,090 | **16.8×** | Matches `lex`-quality speed; large table expansion |
| Assembly interpreter `Int` on `Primes` | Primes bytecode program | **7.0×** | 123 | 118 | **0.96×** | Highest ROI: 7× faster with *zero* code bloat |
| Generated compiler `spec_Int` vs. direct `mix(Int, p)` | Same interpreter | **1.2×** (compile) | — | — | — | 2nd Futamura projection beats direct specialization |
| Self-generated `cogen` (~2,000 LOC) vs. `mix(mix, Int)` | Self-application | **3.1×** (gen) | — | ~2,000 | — | 3rd Futamura projection speeds up compiler generation |

**Andersen's Two-Barrier Model for Full ANSI C (§11.9):**
1. **The Binding-Time Engineering Gap:** Existing imperative code written without staging in mind mixes static control with dynamic state (shared structs, aliased pointers, dynamic loop exits), yielding poor BTA separation and near-zero speedup until refactored (see `binding-time-engineering` and `higher-order-and-imperative-pe`).
2. **The Undefined/Representation-Dependent Semantics Barrier:** Full ANSI C permits arbitrary pointer casts, uninitialized memory reads, pointer arithmetic across objects, and implementation-defined integer/endianness tricks. Without a sound, UB-free semantic subset, automatic meaning-preserving specialization risks silent miscompilation.

### Failure Modes & Traps
- **Blindly running PE on legacy C:** Expecting automatic speedup without separating static/dynamic fields and breaking spurious aliasing. *Guard:* Run a BTA inspection pass first; budget time for binding-time improvements (BTIs).
- **Ignoring linear code bloat in numerical/table kernels:** Letting 14×–17× residual expansion thrash the instruction cache on large static tables ($N = 10{,}000$ instead of $100$). *Guard:* Bound static unrolling by instruction-cache capacity and benchmark wall-clock time including I-cache misses.
- **Specializing UB-laden code:** Allowing a specializer to fold or reorder expressions that depend on undefined casts or aliasing violations. *Guard:* Restrict specialization to a typed, UB-free IR or safe language subset (Rust, Wasm, typed SSA IR).

### Modern Engineering Mapping
- **Why typed/safe IRs win:** Explains why modern automatic specialization thrives on Rust monomorphization, LLVM typed/MLIR dialects, Wasm, and Graal/Truffle ASTs while raw C requires heavy sanitizers and restricted subsets.
- **Empirical ROI priors:** Use the C-mix table as a realistic baseline: ~2×–3× with 10×–17× size growth for unrolled numeric/scanner code vs. **7×+ with ~1× size** for true interpreters.

---

## `pe-100` — Rank #100 | Tier B | Score 59.0 | Static Loop-Based Speedup Interval Analysis (Pre- and Post-Specialization)

- **Citations:** Ch 6 §6.3 (6.3.1–6.3.5), pp. 132–138 — Jones, Gomard & Sestoft (1993).
- **Rule:** Before committing heavy engineering or compile-time compute to specializing a large program—or when deciding which static bindings to demote to dynamic to curb code bloat—run simple-loop static/dynamic cost-ratio analysis on the BTA-annotated CFG (or dual-counter residual basic-block instrumentation when $s$ is known). Treat intervals near $[1.0, 1.2]$ as a stop/refactor signal, and never mistake an unbounded upper bound $[u, \infty]$ from an isolated static loop for guaranteed real-world speedup.

### Mechanics, Algorithms & Formalisms

1. **Safe Speedup Interval (Definition 6.2):** An interval $[u, v] \subseteq [1, \infty]$ is a *safe speedup interval* for annotated program $p_{\text{ann}}$ on static input $s$ if for every $\varepsilon > 0$, all sufficiently long executions of $p(s, d)$ satisfy:
   $$u - \varepsilon \le su_s(d) \le v + \varepsilon$$

2. **Pre-specialization Simple-Loop Estimator (Theorem 6.2):** Given a BTA-annotated flowchart CFG where each basic command has static cost $C_s$ or dynamic cost $C_d$, enumerate all simple (elementary) cycles $\mathcal{L}$ in the CFG. For each simple loop $l \in \mathcal{L}$, compute:
   $$SU(l) = \begin{cases} \dfrac{C_s(l) + C_d(l)}{C_d(l)} & \text{if } C_d(l) > 0 \\[8pt] \infty & \text{if } C_d(l) = 0 \end{cases}$$
   Aggregate across all simple loops:
   $$u = \min_{l \in \mathcal{L}} SU(l), \qquad v = \max_{l \in \mathcal{L}} SU(l)$$
   **Soundness (Theorem 6.2 — Loop Peeling):** Any arbitrarily long execution trace can be decomposed by iteratively peeling off simple cycles until only an acyclic path of bounded length $|V|$ remains. As trace length $\to \infty$, the acyclic remainder contributes $O(1)$ relative weight, so the overall ratio $(C_s + C_d)/C_d$ is bounded by the convex hull $[\min_l SU(l), \max_l SU(l)]$.

3. **Post-specialization Dual-Counter Variant (§6.3.5, when $s$ is fixed):** Instrument residual basic-block generation inside `mix` with two counters per emitted block $B$:
   - `total_src(B)`: total source commands traversed while generating $B$ (static + dynamic)
   - `emitted_dyn(B)`: residual dynamic commands emitted into $B$
   Run simple-loop ratio analysis on the **residual CFG** using `SU(l_res) = sum(total_src) / sum(emitted_dyn)`. Because unreachable branches for fixed $s$ are already pruned, this produces much tighter bounds (validated on C-mix `Add` and `Scanner`).

```python
def simple_loop_speedup_interval(simple_loops: list[tuple[float, float]]) -> tuple[float, float]:
    """
    Compute safe asymptotic speedup interval [u, v] from (C_s, C_d) pairs
    for all simple cycles in a BTA-annotated or residual CFG.
    """
    if not simple_loops:
        raise ValueError("Acyclic CFG: simple-loop analysis is vacuous; use acyclic path costs.")
    ratios = [
        float("inf") if c_d == 0 else (c_s + c_d) / c_d
        for (c_s, c_d) in simple_loops
    ]
    return (min(ratios), max(ratios))
```

### Failure Modes & Traps
- **Vacuous bounds on loop-free code:** Running simple-loop analysis on an acyclic CFG yields an empty loop set. *Guard:* Fall back to min/max root-to-exit acyclic path cost ratios.
- **The $[u, \infty]$ pure-static-loop mirage:** An isolated purely static loop (e.g., an interpreter's `JUMP` label search or a static preprocessing pass) has $C_d(l) = 0 \implies SU(l) = \infty$, widening the interval to $[u, \infty]$ even when typical runs spend 95% of time in a loop with $SU = 1.1$. *Guard:* Inspect individual hot loops separately and use the lower bound $u$ (or weighted profile counts) for go/no-go decisions.
- **Uncorrelated sequential loop looseness:** Two sequential non-interfering loops that share the exact same trip count $N$ (e.g., one static loop of cost 3 and one dynamic loop of cost 1) yield $[3, \infty]$ when analyzed independently instead of the true fused $[4, 4]$. *Guard:* Correlate or fuse matched-trip-count loops before interpreting wide intervals.

### Modern Engineering Mapping
- **Selective JIT & inlining ROI:** Feeds static cost-benefit heuristics for Graal/HotSpot inlining budgets, polyvariant specialization caps, and binding-time debuggers.
- **Query & tensor compiler profiling:** Predicts whether compiling a query plan or static subgraph justifies codegen latency before emitting machine code.
