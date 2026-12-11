# Obliviousness, Residual Code Bloat & Unfolding Control

> **Parent Skill:** [Partial Evaluation Triage, Cost Economics & Optimality](../SKILL.md)  
> **Primary Source:** Neil D. Jones, Carsten K. Gomard, and Peter Sestoft (with chapters by Lars Ole Andersen and Torben Mogensen), *Partial Evaluation and Automatic Program Generation*, Prentice Hall International, 1993 (ISBN 0-13-020249-5).  
> **Covered Items:** `pe-006` (S), `pe-047` (A), `pe-066` (A), `pe-071` (A)

This reference covers the structural diagnostics that predict whether specialization will emit compact, hardware-friendly straight-line code or explode into instruction-cache-thrashing bloat—plus concrete mitigations when algorithms are non-oblivious or recursion-heavy.

---

## `pe-006` — Rank #6 | Tier S | Score 100.0 | Non-Oblivious Residual Code-Size Explosion and Three Structural Mitigations

- **Citations:** Ch 13 §13.2.4 & Ex 13.4, pp. 290–293 — Jones, Gomard & Sestoft (1993); citing Batcher (1968) and Ajtai, Komlós & Szemerédi (1983).
- **Rule:** When specializing a non-oblivious algorithm produces quadratic or exponential residual code bloat, apply one of three structural remedies: (1) conservatively downgrade the branch-dependent static variable to dynamic in BTA (`S -> D`), (2) replace the algorithm with a practical weakly oblivious alternative with a small constant factor (e.g., Batcher's $O(n \log^2 n)$ sorting network over merge sort), or (3) cap full specialization to a small bounded base-case cutoff (e.g., $n < 100$) or use The Trick with shared residual structure construction (e.g., shortest-path spanning trees).

### Mechanics, Algorithms & Formalisms

A program is **non-oblivious** when dynamic tests influence the values of static variables. Because the specializer cannot know which dynamic branch will execute at runtime, it must generate residual code for *every reachable combination* of static values across both branches—even though any concrete runtime execution follows only one path.

**Classic Code-Size Blowup Table (Ch 13 §13.2.4):**

| Algorithm | Naive Static Choice | Runtime | Residual Code Size | Mitigation & Result |
| :--- | :--- | :---: | :---: | :--- |
| Binary search (size $n$) | Index `i` static, step `delta` static | $O(\log n)$ | **$O(n)$** (full decision tree) | Downgrade `i` to dynamic (`delta` stays static): $O(\log n)$ runtime **and** $O(\log n)$ code size |
| Merge sort (size $n$) | List lengths `Alength`, `Blength` static | $O(n \log n)$ (3×–4× faster for small $n$) | **$O(n^2)$** | Cap specialization to $n < 100$, or swap to Batcher's weakly oblivious $O(n \log^2 n)$ sort |
| Shortest path on fixed graph $G$ | Source node dynamic, graph $G$ static | $O(|E| \log |V|)$ | Exponential/unshared if naive | Apply The Trick over static nodes $v \in V$ + share residual shortest-path spanning-tree code |

**Three Structural Mitigations:**
1. **Conservative BTA Generalization (`S -> D`):** Intentionally demote a branch-coupled static variable (e.g., binary-search index `i`) from static to dynamic. You trade a tiny runtime constant factor (one dynamic offset add) for an exponential/polynomial reduction in residual code size ($O(n) \to O(\log n)$).
2. **Weakly Oblivious Algorithm Substitution (Constant-Factor Aware):** Swap to a data-independent algorithm whose control flow never couples dynamic outcomes to static indices. Choose *practical* constant factors: Batcher's bitonic/odd-even merge sort ($O(n \log^2 n)$, tiny constant) beats Ajtai-Komlós-Szemerédi's asymptotically optimal $O(n \log n)$ sorting network whose massive hidden constant makes generated code unusable at real $n$.
3. **Bounded Cutoff or Shared Spanning-Tree Dispatch:** Keep full non-oblivious specialization strictly below an empirical instruction-cache cutoff (e.g., $n < 100$ for specialized merge sort), or transform dynamic-entry graph queries using The Trick (enumerate static node IDs) while sharing common residual path-construction blocks across all targets.

```text
Decision Tree for Non-Oblivious Blowup:
  Is residual code size superlinear in static input size (e.g. O(n^2), O(2^n))?
  ├─ YES: Identify static vars modified across dynamic `ifd` branches.
  │   ├─ Option A: Downgrade offending static var to D (check runtime regression).
  │   ├─ Option B: Replace kernel with practical weakly oblivious algorithm (e.g. Batcher sort).
  │   └─ Option C: Gate full specialization at small cutoff N_max (e.g. < 100)
  │                or apply The Trick + shared residual structure.
  └─ NO: Verify residual fits L1/L2 instruction cache and proceed.
```

### Failure Modes & Traps
- **Blindly maximizing "staticness":** Treating more static annotations in BTA as strictly better, turning $O(\log n)$ binary search into an $O(n)$ binary tree that destroys I-cache locality. *Guard:* Always measure residual code size alongside speedup; demote static variables that bifurcate across dynamic tests.
- **Asymptotic-constant blindness:** Selecting an algorithm like AKS ($O(n \log n)$) over Batcher ($O(n \log^2 n)$) solely on Big-O without checking concrete gate/instruction count at target $n$. *Guard:* Compare concrete generated instruction counts for realistic $n$ ranges.
- **Unshared graph-traversal specialization:** Specializing Dijkstra from a dynamic source node without wrapping the node dispatch in The Trick and sharing residual spanning-tree tails. *Guard:* Separate static graph topology precomputation from dynamic dispatch via bounded enumeration and shared blocks.

### Modern Engineering Mapping
- **JIT/AOT code-size budgets:** Julia's specialization heuristics (`@nospecialize`), Graal's maximum node-count/inlining caps, and C++/Rust template/const-generic instantiation limits.
- **GPU & SIMD kernels:** Bitonic / Batcher sorting networks (Thrust, CUB, Vulkan/CUDA warp sorts) chosen explicitly for branch-free, bounded code size.
- **Network & routing compilers:** Precomputed compact shortest-path routing tables and shared trie dispatch instead of unrolled path trees.

---

## `pe-047` — Rank #47 | Tier A | Score 82.0 | Obliviousness Diagnostic, Straight-Line Hardware Synergy & Multi-Stage Scientific Splitting

- **Citations:** Ch 13 §13.2 & §13.2.2, pp. 285–288 — Jones, Gomard & Sestoft (1993); citing Berlin & Weise (1990) and Lisper (1989).
- **Rule:** Before specializing a numerical, cryptographic, or loop-heavy program, inspect its offline BTA annotations for dynamic conditionals (`ifd`). If zero `ifd` nodes exist, the program is **oblivious**: expect single-trace termination, straight-line basic blocks ideal for SIMD/pipelining/parallel tree-height reduction, and automatic function/array-to-scalar splitting—subject only to an instruction-cache bound on total unrolled dynamic operations.

### Mechanics, Algorithms & Formalisms

**Definition (Obliviousness / Data-Independence):** Program $p$ is *oblivious* with respect to input division $(S, D)$ if its control-flow path depends solely on the static input $s$ and never on the dynamic input $d$.

**Static Sufficient Litmus Test (Offline BTA):**
$$\text{Oblivious}(p_{\text{ann}}) \;\Longleftarrow\; \text{count}(\texttt{ifd} \in p_{\text{ann}}) = 0$$

**Guaranteed Consequences when $\text{count}(\texttt{ifd}) = 0$:**
1. **Single-Trace Termination:** Specialization follows the exact single execution path determined by $s$; `mix` terminates iff $p(s, d)$ terminates, with zero risk of branch-induced state explosion.
2. **Branch-Free Straight-Line Code:** Residual code is a single huge basic block whose instruction count and runtime are both linear in the number of dynamic operations executed along that trace (e.g., $p \times p$ matrix multiply $\implies O(p^3)$ straight-line instructions).
3. **Hardware & Algebraic Synergy:** Huge basic blocks eliminate branch-misprediction stalls, maximize superscalar instruction-level parallelism (ILP), and expose algebraic **tree-height reduction** over associative/distributive ops (e.g., reducing $O(n)$ sequential dot-product chains to $O(\log n)$ parallel reduction trees).
4. **Automatic Multi-Stage Scientific Splitting (4th-Order Runge-Kutta ODE Example, Berlin & Weise 1990):**
   Specializing a generic ODE integrator `RK4(Eqns, Coeffs, Init)` across multi-rate stages automatically performs:
   - **Function splitting:** Generic indexed derivative `Fprime(I, Ys)` splits into $n$ dedicated scalar functions `Fprime_1`, ..., `Fprime_n`.
   - **Array-to-scalar splitting (SROA):** State vector `Ys[1..n]` splits into $n$ independent scalar registers `Y1, ..., Yn`.
   - **Derivative inlining & algebraic zero-elimination:** Multiplying by static zero coupling coefficients (`x * 0 -> 0`, `x + 0 -> x`) collapses sparse ODE couplings into minimal straight-line arithmetic.
   - **Staged generating extensions:** Stage 1 fixes `Eqns`, Stage 2 fixes `Coeffs`, runtime streams `Init`.

```python
def check_obliviousness(bta_ast_nodes: list[dict], max_icache_ops: int, est_dyn_ops: int) -> dict:
    """Offline BTA diagnostic for strict obliviousness and I-cache safety."""
    dynamic_branches = [n for n in bta_ast_nodes if n.get("op") == "ifd"]
    is_oblivious = len(dynamic_branches) == 0
    return {
        "strictly_oblivious": is_oblivious,
        "dynamic_branch_count": len(dynamic_branches),
        "straight_line_guaranteed": is_oblivious,
        "icache_safe": est_dyn_ops <= max_icache_ops,
        "recommendation": (
            "Proceed with straight-line specialization"
            if is_oblivious and est_dyn_ops <= max_icache_ops
            else "Bound unrolling / tile loops to fit I-cache"
            if is_oblivious
            else "Inspect dynamic branches for weak obliviousness (pe-071)"
        ),
    }
```

### Failure Modes & Traps
- **Relying on online PE for predictability:** Online partial evaluation only discovers non-oblivious branching *while* running, after burning compile time. *Guard:* Run offline BTA first to count `ifd` upfront.
- **Unbounded oblivious unrolling:** Unrolling an oblivious $O(p^3)$ matrix multiply for $p = 256$ emits $1.6 \times 10^7$ straight-line instructions, blowing out L1/L2 instruction cache and compilation memory. *Guard:* Tile loops and cap straight-line unrolling to micro-kernel dimensions (e.g., $4 \times 4$ or $8 \times 8$ register tiles).

### Modern Engineering Mapping
- **Compiler & GPU backends:** Scalar Replacement of Aggregates (SROA) in LLVM, Halide/XLA/Triton static-shape graph lowering, and JAX `jit` staging of ODE/autodiff graphs.
- **Security engineering:** Constant-time (data-oblivious) cryptographic codegen where `count(ifd) == 0` over secret inputs is a strict side-channel security requirement.

---

## `pe-066` — Rank #66 | Tier A | Score 76.0 | Frontier-Depth Unfolding for Divide-and-Conquer Recursion

- **Citations:** Ch 13 §13.1.3 & Ex 13.2, pp. 281–282, 293–294 — Jones, Gomard & Sestoft (1993).
- **Rule:** When a balanced divide-and-conquer algorithm spends substantial time in function-call/stack-frame overhead near recursion leaves—and its recurrence is leaf-dominated or has $O(1)$ combine cost—maintain a distance-to-frontier counter `k` and dispatch `k <= K` (for a small fixed constant $K$, e.g., $K = 2$ or $3$) to a static-depth clone `f_leaf(x, K)` so partial evaluation completely unfolds the bottom $K$ levels into a constant-size, straight-line base kernel.

### Mechanics, Algorithms & Formalisms

1. **Binary Tree Leaf-Density Geometry:** In a complete binary recursion tree of height $h$ (with $N = 2^h$ leaves and $2N - 1$ total nodes):
   - $1/2$ of all calls are leaves (distance $0$ from frontier).
   - $7/8$ of all calls lie within distance $2$ of a leaf.
   - $15/16$ ($\approx 93.75\%$) of all calls lie within distance $3$ of a leaf!
   Eliminating call/frame overhead in just the bottom $K = 3$ levels eliminates ~94% of all recursive calls across arbitrarily large $N$, at a **constant** residual code size $O(2^K)$.

2. **Recurrence Sensitivity Condition:**
   - **High payoff ($O(1)$ combine cost):** $T(n) = 2T(n/2) + b$ with leaf cost $a$ solves to $T(n) = (a + b)n - b$. Cutting leaf/call overhead $a$ directly yields a global multiplicative speedup for *all* $n$.
   - **Diminishing payoff ($O(n)$ combine cost):** $T(n) = 2T(n/2) + c \cdot n$ (e.g., merge sort) solves to $T(n) = c \cdot n \log_2 n + a \cdot n$. As $n \to \infty$, the $c \cdot n \log_2 n$ combine term dominates the $a \cdot n$ leaf term, so frontier unfolding yields a smaller asymptotic share (though still helpful at practical sizes).

3. **Bounded-Depth Clone Pattern:**
```python
# Before specialization: uniform recursion pays call overhead at every leaf.
# After adding distance-to-frontier counter k (or subproblem size threshold):

def solve(x, k):
    if k <= 3:                 # Static dispatch cutoff K = 3
        if k == 3: return solve_unfolded_3(x)   # Specialized: mix(solve_leaf, 3)
        if k == 2: return solve_unfolded_2(x)   # Specialized: mix(solve_leaf, 2)
        if k == 1: return solve_unfolded_1(x)   # Specialized: mix(solve_leaf, 1)
        return base_case(x)
    left, right = split(x)
    return combine(solve(left, k - 1), solve(right, k - 1))

# Static-depth helper fed to specializer for fixed k1 in {0, 1, 2, 3}:
def solve_leaf(x, k1):         # k1 is Static; x is Dynamic
    if k1 == 0:
        return base_case(x)
    left, right = split(x)
    return combine(solve_leaf(left, k1 - 1), solve_leaf(right, k1 - 1))
```

### Failure Modes & Traps
- **Applying to combine-dominated recurrences expecting huge global speedups:** Assuming $K = 3$ unfolding cuts $O(n \log n)$ merge sort runtime in half at $n = 10^7$ when the $O(n)$ merge loop dominates. *Guard:* Solve the recurrence first; confirm leaf/call cost $a \cdot n$ is a major fraction of total profiled time.
- **Unfolding for unbounded $n$ instead of constant $K$:** Making total input size $n$ static instead of introducing a fixed cutoff $K$, causing $O(n)$ code bloat instead of constant $O(2^K)$ code size. *Guard:* Always pin the specialized clone to a small fixed constant $K \in \{2, 3, 4\}$.

### Modern Engineering Mapping
- **FFTW codelets:** FFTW uses a specialized generator (`genfft`) to emit completely unrolled straight-line leaf kernels for small radices ($n \le 64$).
- **Sorting & linear algebra:** Introsort/Timsort switching to unrolled small-$N$ insertion/sorting networks at $n \le 16$; BLAS/Eigen micro-kernels; parallel fork-join coarsening thresholds in Rayon/TBB/Cilk.

---

## `pe-071` — Rank #71 | Tier A | Score 76.0 | Weak Obliviousness Guarantee and the Control-Induced Static Divergence Trap

- **Citations:** Ch 13 §13.2.3, pp. 289–290 — Jones, Gomard & Sestoft (1993).
- **Rule:** When dynamic branches (`ifd`) are unavoidable, verify **weak obliviousness**: dynamic inputs must never alter the sequence of values assigned to any static variable. If a static variable is updated along a branch or loop controlled by a dynamic test (control-induced dependency), force that variable to dynamic via control-dependency/termination-aware BTA or specialization will diverge infinitely.

### Mechanics, Algorithms & Formalisms

**Definition (Weak Obliviousness):** A program $p(s, d)$ is *weakly oblivious* with respect to division $(S, D)$ if it may execute dynamic conditionals (`ifd`), provided that for any fixed static input $s$ and any two dynamic inputs $d_1, d_2$, the sequence of values bound to every static variable at every program point is identical.

**Termination Equivalence Theorem (Ch 13 §13.2.3):**
For any weakly oblivious program $p$:
$$\text{PE}(p, s) \text{ terminates} \iff p(s, d) \text{ terminates (for all } d \text{)}$$
Furthermore, residual code size remains tightly predictable (proportional to the number of dynamic commands visited across the static trace), while still exposing large basic blocks:
- **Bubble sort (static $n$, dynamic array `A`):** Dynamic compare-and-swap tests (`if A[j] > A[j+1]`) never alter static loop indices `i, j` $\implies$ weakly oblivious; emits compact $O(n^2)$ compare-swap sequence.
- **Binary search (static `delta`, dynamic `i` and `A`):** Dynamic comparison (`if key < A[i]`) updates only dynamic `i`, never static step `delta = delta / 2` $\implies$ weakly oblivious; yields both $O(\log n)$ runtime **and** $O(\log n)$ residual code size.

**The Control-Induced Static Divergence Counterexample:**
```python
# x is Dynamic (D), y is Static (S) under naive data-flow-only BTA!
def f(x, y):
    if x == 0:        # Dynamic test (ifd)
        return y
    else:
        return f(x - 1, y + 2)   # y has NO data dependency on x,
                                 # yet dynamic control decides how many times y += 2 runs!
```
- **Why naive BTA fails:** Looking purely at data flow, `y + 2` depends only on `y` (Static). So naive data-flow BTA marks `y` as `S`.
- **What happens at specialization time:** Because `x == 0` is dynamic, `mix` must specialize *both* branches. On the `else` branch, it recursively specializes `f` with `y = 0, 2, 4, 6, 8, ...` forever—**infinite specialization divergence**!
- **Fix:** Control-dependence / termination-aware BTA (see `unfolding-and-termination-safety` and `program-analysis-for-staging`) marks any variable updated inside a dynamic-test-controlled recursion/loop as `D` (or generalizes `y` upon detecting unbounded static growth).

### Failure Modes & Traps
- **Data-flow-only BTA blindness:** Allowing a static counter/accumulator to be incremented inside a dynamically controlled recursion (`f(x-1, y+2)`), causing non-termination during specialization. *Guard:* Enforce control-dependence tainting or termination analysis: any static state whose update count depends on a dynamic branch must be classified `D` or bounded.
- **Equating residual code size with runtime:** Assuming that because a weakly oblivious program has small residual code size, its runtime is equally small. *Guard:* Dynamic loops inside a weakly oblivious program can keep residual code size $O(1)$ while runtime scales arbitrarily with $d$.

### Modern Engineering Mapping
- **Branch-minimized kernels:** Weakly oblivious binary search (branchless `cmov` search) and fixed-size sorting networks.
- **Compiler termination & taint analysis:** Control-dependence tainting in partial evaluators (Similix/C-mix/Graal), supercompilers, and information-flow security (implicit-flow tainting where secret branches must not influence public state).
