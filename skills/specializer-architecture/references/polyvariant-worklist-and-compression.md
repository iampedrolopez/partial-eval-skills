# Polyvariant Worklist Specialization, Liveness Pruning & Transition Compression

> **Parent Skill:** [SKILL.md](../SKILL.md) (`specializer-architecture`)  
> **Primary Source:** Jones, Neil D., Carsten K. Gomard, and Peter Sestoft (with chapters by Lars Ole Andersen and Torben Mogensen). *Partial Evaluation and Automatic Program Generation*. Prentice Hall International, 1993. ISBN 0-13-020249-5.  
> **Covered Items (`8`):** `pe-012` (S), `pe-016` (S), `pe-042` (A), `pe-058` (A), `pe-068` (A), `pe-070` (A), `pe-080` (A), `pe-092` (B)

This reference provides the concrete execution architecture for polyvariant partial evaluators across both imperative control-flow graphs (flowchart `mix`) and modular offline functional pipelines (`Scheme0`), covering reachability closure, interleaved `pending`/`marked` worklists, live-static cache-key pruning, transition compression, and Romanenko's pending-block optimization.

---

## `pe-012` — Three Core Specialization Mechanics: Symbolic Execution, Unfolding & Program-Point Memoization

- **Rank:** `#12` | **Tier:** `S` | **Weighted Score:** `97.0`
- **Citations:** Ch 1 §1.1 (pp. 2–3) — Jones, Gomard & Sestoft (1993)

### Rule
Verify that static inputs actually control branches, loop bounds, or structural dispatch so all three specialization mechanics—symbolic folding, call unfolding, and polyvariant program-point memoization—can fire. Do not invest in specializing on passive static values that remain opaque leaves inside dynamic control flow.

### Mechanics / Algorithms / Formalisms

Partial evaluation realizes Ershov's **mixed computation** (interleaving static execution with residual code emission) via three coupled primitives:

1. **Symbolic Computation & Algebraic Simplification:** Evaluate operations on static operands (`2 + 3 => 5`) and apply algebraic identities on mixed operands (`x * 1 => x`, `x + 0 => x`, `if true then e1 else e2 => e1`).
2. **Call Unfolding:** Replace a call `f(s, d)` with a specialized copy of `f`'s body when static arguments govern control flow (e.g., recursion over a static AST, interpreter dispatch table, or fixed exponent `n` in `power(n, x)`).
3. **Program-Point Specialization (Memoization = Definition + Folding):** Index residual variants by `(program_point, static_state)`. When a point is reached with previously seen static state, emit a jump/call to the already-created specialized variant instead of unfolding again.

```text
Good static dimension (power with static n=3, dynamic x):
  power(3, x) -> unfold -> x * power(2, x) -> x * (x * power(1, x)) -> x * (x * (x * 1))
  -> algebraic simplify -> x * x * x   (loop & dispatch eliminated)

Bad static dimension (power with dynamic n, static x=5):
  power(n, 5) -> n is dynamic, loop test (n == 0) cannot fold
  -> residual loop identical to original, only substituting literal 5 for x (negligible gain)
```

### Failure Modes & Traps
- **Specializing the wrong input dimension:** Fixing passive data (`x = 5`) while loop/branch drivers (`n`) stay dynamic yields zero control-flow collapse and negligible speedup. *Guard:* Trace whether static inputs flow into branch predicates, loop counters, or dispatch keys before specializing.
- **Unfolding without memoization:** Unbounded call unfolding over recursive or cyclic control flow triggers infinite specialization or exponential residual bloat. *Guard:* Pair unfolding with polyvariant memoization (`pe-058`, `pe-042`) and termination guards (see `../unfolding-and-termination-safety/SKILL.md`).
- **Missing algebraic post-simplification:** Leaving trivial artifacts like `x * 1`, `0 + y`, or dead branches degrades residual quality and can block downstream optimizations. *Guard:* Fold identity/absorbing laws inside `reduce` or a linear post-cleanup pass.

### Modern Engineering Mapping
- **Compilers & JITs:** LLVM/GCC interprocedural constant propagation (IPCP) + loop unrolling + function cloning/specialization.
- **Templates & Staged Compute:** C++ `constexpr`/template specialization; PyTorch `torch.compile` and `jax.jit` trace specialization keyed on static tensor shapes, dtypes, and hyperparameters.

---

## `pe-016` — Eliminating Dead Static Variable Explosion via Live Static Variable Analysis

- **Rank:** `#16` | **Tier:** `S` | **Weighted Score:** `96.0`
- **Citations:** Ch 4 §4.9.2 (pp. 95–96) — Jones, Gomard & Sestoft (1993)

### Rule
Before inserting or looking up any specialized imperative program point `(pp, vs)` in the `pending`/`marked` cache, run backward liveness analysis on static variables and project `vs` strictly onto the set of static variables **live at `pp`**. Never key polyvariant caches on full global stores containing dead temporaries.

### Mechanics / Algorithms / Formalisms

At merge points following dynamic branches, static temporary variables that are overwritten before any subsequent read often hold distinct values along the two incoming paths (e.g., `(next, {Q: q, tmp: 1})` vs. `(next, {Q: q, tmp: 2})`). Keying on the full static store emits duplicate identical residual blocks for every irrelevant dead value.

**Backward Live Static Variable Analysis (`find-projections`):**
For each basic block `pp` with static variables `S_vars`:
```text
LIVE_OUT(pp) = ⋃_{pp' ∈ succ(pp)} LIVE_IN(pp')
LIVE_IN(pp)  = USE_S(pp) ∪ (LIVE_OUT(pp) \ DEF_S(pp))
```
where `USE_S(pp)` are static variables read before redefinition in `pp` (including reads inside dynamic expressions or branch conditions!), and `DEF_S(pp)` are static variables definitely assigned in `pp`.

**Key Projection Operator (Pointwise Dead-Static-to-Dynamic Erasure):**
```python
def project_live(pp, vs, live_in):
    # Retain only static bindings live at entry to pp; canonical sorted tuple for hashing
    return tuple((k, vs[k]) for k in sorted(live_in[pp]))
```
*Empirical benchmark from Jones et al.:* Projecting static stores onto live static variables was required to make flowchart `mix` self-applicable at all, and collapsed the Turing-machine interpreter's pending state keys down to only `(jump: Nextlabel, Q)` and `(cont: Qtail, Q)`.

### Failure Modes & Traps
- **Full-store cache keys:** Dead temporaries set differently on preceding dynamic branches multiply residual block count exponentially (`O(|D_tmp|^k)` copies of identical downstream code). *Guard:* Canonicalize every pending/marked key through `project_live(pp, vs, live_in)`.
- **Dead-counter non-termination:** A dead static loop counter or step trace retained in `vs` takes infinitely many values across a dynamic loop, preventing cache hits and causing the specializer to diverge. *Guard:* Liveness projection automatically drops dead counters at the loop header.
- **Omitting static reads inside dynamic expressions from `USE_S`:** If a static variable is read inside a dynamic assignment `y := x_static + z_dyn`, it *is* live for `reduce(exp, vs)`. *Guard:* Include all static variable references in both static and dynamic expressions inside `USE_S(pp)`.

### Modern Engineering Mapping
- **Tracing & Method JITs:** Liveness-pruned specialization cache keys and OSR frame state maps.
- **Binary Translators:** Dead-register and dead-flag pruning in QEMU/Rosetta translated block caches.
- **Verification & Symbolic Execution:** Live-variable state-space projection in model checkers and symbolic executors.

---

## `pe-042` — Interleaved Worklist Specialization Algorithm (`pending`/`marked` Loop)

- **Rank:** `#42` | **Tier:** `A` | **Weighted Score:** `83.0`
- **Citations:** Ch 4 §4.5 (pp. 85–87, Fig. 4.7) — Jones, Gomard & Sestoft (1993)

### Rule
Implement polyvariant CFG specialization as a single-pass interleaved worklist loop maintaining `pending` and `marked` sets: pop `(pp, vs)`, mark it immediately, and run an inner loop that evaluates static assignments/branches and compresses unconditional gotos directly into one residual basic block until hitting a `return` or a dynamic conditional (which enqueues unmarked target pairs). Do not materialize an uncompressed full-state graph first.

### Mechanics / Algorithms / Formalisms

```python
def specialize_flowchart(prog, pp0, vs0, live_in):
    start_key = (pp0, project_live(pp0, vs0, live_in))
    pending = {start_key}
    marked = set()
    residual_blocks = {}

    while pending:
        pp, vs_key = pending.pop()
        marked.add((pp, vs_key))             # Mark BEFORE processing to break self-loops!
        vs = dict(vs_key)                    # Local mutable copy for inner compression loop
        code = []

        # Inner loop: compress straight-line static steps & unconditional gotos
        cur_pp = pp
        while True:
            for cmd in prog[cur_pp].assignments:
                if is_static_var(cmd.lhs):
                    vs[cmd.lhs] = eval_static(cmd.rhs, vs)
                else:
                    code.append(Assign(cmd.lhs, reduce_expr(cmd.rhs, vs)))

            jump = prog[cur_pp].jump
            match jump:
                case Goto(target):
                    cur_pp = target          # Compress goto on the fly
                case If(cond, then_pp, else_pp) if is_static_expr(cond):
                    cur_pp = then_pp if eval_static(cond, vs) else else_pp
                case If(cond, then_pp, else_pp):
                    # Dynamic conditional: cut-point! Snapshot vs via live projection
                    t_key = (then_pp, project_live(then_pp, vs, live_in))
                    e_key = (else_pp, project_live(else_pp, vs, live_in))
                    if t_key not in marked:
                        pending.add(t_key)
                    if e_key not in marked:
                        pending.add(e_key)
                    code.append(If(reduce_expr(cond, vs), t_key, e_key))
                    break
                case Return(expr):
                    code.append(Return(reduce_expr(expr, vs)))
                    break

        residual_blocks[(pp, vs_key)] = code

    return relabel_flat_names(residual_blocks, start_key)
```

### Failure Modes & Traps
- **Late marking:** Adding `(pp, vs)` to `marked` *after* emitting its block causes infinite re-enqueueing when a dynamic branch jumps back to `(pp, vs)` itself. *Guard:* Insert into `marked` immediately on pop.
- **Unfiltered enqueueing:** Adding targets to `pending` without checking `target not in marked` regenerates blocks and loops forever on CFG cycles. *Guard:* Maintain the invariant `pending ∩ marked == ∅`.
- **Stale `vs` inside the inner compression loop:** Failing to update the local `vs` dictionary during static assignments causes later instructions in the same compressed block to fold against stale values. *Guard:* Update `vs` in place sequentially across all compressed blocks within the outer iteration.

### Modern Engineering Mapping
- **Compiler Monomorphization:** Demand-driven worklist instantiation of generic functions in Rust (`rustc` monomorphization collector) and C++ template instantiation queues.
- **Regex & Automata:** On-the-fly lazy DFA subset construction from NFAs (`pending`/`marked` state sets).
- **JIT Compilers:** Worklist-driven basic-block specialization and trace stitching.

---

## `pe-058` — Polyvariant Program-Point Specialization and Reachability Closure (`poly`)

- **Rank:** `#58` | **Tier:** `A` | **Weighted Score:** `79.0`
- **Citations:** Ch 4 §4.4.2–4.4.3, §4.4.8 (pp. 78–81, 85) — Jones, Gomard & Sestoft (1993)

### Rule
Represent residual control labels as `(program_point, static_store)` pairs, explore only the reachable closure `poly` from `(pp_0, vs_0)`, dispatch expressions through dual `eval` (static) and `reduce` (dynamic constant-folding) handlers, and snapshot immutable copies of `vs` at every dynamic branch so alternate paths cannot cross-contaminate static state.

### Mechanics / Algorithms / Formalisms

**Reachability Closure `poly`:**
`poly` is the least set of specialized points `(pp, vs)` satisfying:
1. `(pp_0, vs_0) ∈ poly`.
2. If `(pp, vs) ∈ poly` and `(pp', vs') ∈ successors(pp, vs)`, then `(pp', vs') ∈ poly`.

**Dual Expression Handlers:**
- `eval(exp, vs) -> Value`: Evaluates an expression whose variables are all static, returning a concrete host value.
- `reduce(exp, vs) -> Expr`: Partially evaluates a dynamic expression by replacing static variables with their values in `vs` and folding all static subexpressions (`e.g., reduce(x_dyn + (2 * s), {s: 3}) => x_dyn + 6`).

**Transition Rules per Basic Block `pp`:**
| Source Construct | Action on `vs` | Residual Code | Successors Added to `poly` |
|---|---|---|---|
| `x_s := e` (static) | `vs' = vs[x_s ↦ eval(e, vs)]` | *(none)* | continues block |
| `x_d := e` (dynamic) | `vs' = vs` | `x_d := reduce(e, vs)` | continues block |
| `goto pp'` | `vs' = vs` | `goto (pp', vs')` | `{(pp', vs')}` |
| `if e_s goto pp' else pp''` | `vs' = vs` | *(none)* | `{(pp', vs')}` if `eval(e_s, vs)` else `{(pp'', vs')}` |
| `if e_d goto pp' else pp''` | `vs' = vs` | `if reduce(e_d, vs) goto (pp', vs') else (pp'', vs')` | `{(pp', vs'), (pp'', vs')}` |
| `return e` | — | `return reduce(e, vs)` | `∅` |

After generation, composite labels `(pp, vs)` are bijectively relabeled to compact target identifiers (`L0, L1, ...`).

### Failure Modes & Traps
- **Shared mutable `vs` across dynamic branches:** Mutating one shared map/dict across both arms of a dynamic conditional corrupts the static store of the second arm. *Guard:* Snapshot `vs` into an immutable tuple/hashable record before enqueueing successors.
- **Exhaustive state enumeration:** Generating blocks for the Cartesian product `Labels × StaticStates` instead of reachable `poly` causes exponential bloat with unreachable dead code. *Guard:* Drive generation strictly via forward reachability from `(pp_0, vs_0)`.
- **Unrelabeled composite keys in target output:** Emitting raw `(pp, vs)` tuples as jump targets produces invalid syntax or huge symbol tables. *Guard:* Assign sequential flat labels in a final renaming pass.

### Modern Engineering Mapping
- **Optimizing Compilers:** LLVM jump-threading, path-sensitive sparse conditional constant propagation (SCCP), and interprocedural function specialization.
- **Interpreter Compilation:** Compiling bytecode/AST interpreters into specialized finite state machines where `(pc, static_env)` becomes a compiled label.

---

## `pe-068` — Modular Offline Functional Specializer Pipeline, Unified Divisions & Goal-Function Preconditions

- **Rank:** `#68` | **Tier:** `A` | **Weighted Score:** `76.0`
- **Citations:** Ch 5 §5.1, §5.6 (pp. 101–106, 122–123); Appendix A §A.1, §A.2.3 (pp. 376–379) — Jones, Gomard & Sestoft (1993)

### Rule
Architect an offline functional specializer as four cleanly decoupled passes—`BTA (finddivision) -> Annotate -> Specialize -> Emit (scheme/make)`—communicating via a single partial-order-sorted division format, and isolate the program entry point inside a non-recursive goal wrapper so recursive calls can never widen or reorder the entry function's binding-time signature.

### Mechanics / Algorithms / Formalisms

**Flowchart-to-Functional Isomorphism:**
```text
Flowchart label   <-> Functional named function
Mutable store     <-> Immutable parameter tuple
Goto / branch     <-> Tail/non-tail function call
Jump compression  <-> Function call unfolding
```

**Four-Stage Offline Pipeline:**
```text
1. finddivision(prog, goal_bt) -> div        # Monovariant or polyvariant BTA
2. annotate(prog, div)         -> ann_prog   # Congruence-checked two-level IR + {0,1,2} occs + lift
3. spec(ann_prog, s_in)        -> res_prog   # Polyvariant function specialization worklist
4. emit(res_prog)              -> target     # Name mangling + external ABI wrapper (`make`)
```

**Unified Partial-Order-Sorted Division Structure:**
```text
Division ::= [ (fun_name, [sd_pattern_1, sd_pattern_2, ...]), ... ]
```
where each `sd_pattern` is a tuple over `{S, D}` ordered with `S < D` (componentwise). Every function entry uniformly represents:
- **Dead / unreachable function:** empty pattern list `[]`
- **Monovariant function:** singleton list `[pat]`
- **Polyvariant function:** multiple patterns sorted by partial order (`S < D`)

Because the exact same structure covers all three cases, `annotate` and `spec` work unchanged for both monovariant and polyvariant BTA.

**Goal-Function Entry Precondition:**
The residual entry point is always `(head res_prog)`. Recursive calls directly targeting the goal function `f_goal` break invariants if their call binding-time pattern `pat_call` violates:
- **Monovariant BTA:** Must satisfy `pat_call <= goal_bt` (otherwise `f_goal`'s static entry parameters get widened to `D`).
- **Polyvariant BTA:** Must **never** satisfy `pat_call < goal_bt` (strictly more static), because partial-order sorting places `pat_call` *ahead* of `goal_bt` in `f_goal`'s pattern list, displacing the true entry variant from `(head res_prog)`.

*Standard fix:* Always prepend a non-recursive 1-line wrapper `define (entry_wrapper s1..sm d1..dn) (f_goal s1..sm d1..dn)` so no recursive call ever targets the entry function.

### Failure Modes & Traps
- **Recursive calls to the goal function:** Silently widens entry parameters (mono) or swaps the emitted entry point to a more-static internal variant (poly). *Guard:* Enforce a non-recursive entry stub automatically in the front-end wrapper.
- **Unfolding hazards absent in flowcharts:** Functional call unfolding substitutes arbitrary argument *expressions* for parameters, risking work duplication or side-effect reordering unlike pure flowchart goto compression. *Guard:* Gate unfolding on precomputed `{0,1,2}` occurrence counts (`pe-061`) and termination rules (`../unfolding-and-termination-safety/SKILL.md`).
- **ABI mismatch in residual output:** Normalized residual functions often take a single dynamic argument list `(apply f d_args)`; direct callers expecting positional parameters fail without an adapter stub. *Guard:* Emit a thin ABI wrapper (`make`) restoring the expected calling convention.

### Modern Engineering Mapping
- **Compiler Pass Pipelines:** LLVM/MLIR pass separation with typed IR contracts between analysis, lowering, specialization, and codegen.
- **ABI / FFI Entry Stubs:** Wasm/FFI/C-ABI wrapper thunks decoupling external signatures from internal polyvariant monomorphizations; Nix/Cue/Dhall staged evaluators.

---

## `pe-070` — Transition Compression and Its Code-Duplication / Looping Pitfalls

- **Rank:** `#70` | **Tier:** `A` | **Weighted Score:** `76.0`
- **Citations:** Ch 4 §4.4.4 (pp. 81–82) — Jones, Gomard & Sestoft (1993)

### Rule
Compress unconditional gotos and resolved static conditionals on the fly into straight-line residual basic blocks, while always preserving targets of **dynamic conditionals** as residual cut-point labels. Never blindly inline across dynamic branches or compress static cycles without a termination/cut-point guard.

### Mechanics / Algorithms / Formalisms

**Transition Compression Definition:**
If specialized block `L1` ends in an unconditional jump `goto L2` and `L2` is the sole jump target (or inlineable), replace `goto L2` with the body of `L2`:
```text
Before:  L1: y := y + 1; goto L2        L2: z := y * 2; return z
After:   L1: y := y + 1; z := y * 2; return z
```

**Dynamic-Conditional Cut-Point Heuristic (Flowchart `mix`):**
- **Compress:** every `goto pp'` and every static `if e_s goto pp' else pp''` (only one branch exists).
- **Do NOT compress (emit residual label + enqueue):** both branches `pp'` and `pp''` of any dynamic `if e_d goto pp' else pp''`.

Because every residual loop must contain at least one dynamic test to terminate at runtime (unless the subject program contains an unconditional static infinite loop), stopping compression at dynamic conditionals guarantees finite basic-block construction in normal programs while eliminating interpreter dispatch chains.

### Failure Modes & Traps
- **Compressing across dynamic loops:** Inlining dynamic conditional targets without a cut-point guard unrolls dynamic loops infinitely at specialization time. *Guard:* Treat every dynamic conditional target as a memoized cut-point in `pending`/`marked`.
- **Join-point code duplication:** If two distinct compressed straight-line paths both hit an unconditional `goto J` targeting a shared block `J` containing a dynamic conditional, on-the-fly compression copies `J` into both paths. *Guard:* Acceptable for small tail blocks; for large shared blocks, compute CFG in-degree (`indeg(J) > 1`) and preserve multi-predecessor join blocks as residual labels.
- **The static "bomb" (unconditional static infinite loop):** A subject program with an unreachable or static infinite loop (`L: goto L`) causes on-the-fly compression to diverge even when an uncompressed reachability pass + post-phase compression would terminate (Jones et al., Exercise 4.1). *Guard:* Track visited `(cur_pp, vs)` pairs inside the inner compression loop to detect static cycles and break with a residual self-jump or error.

### Modern Engineering Mapping
- **JIT Trace Compilation:** LuaJIT and PyPy trace recording linearizing straight-line code and stopping/guarding at dynamic branch merges and loop headers.
- **Optimizing Compilers:** LLVM `SimplifyCFG` block coalescing, jump-threading, and bounded tail-duplication thresholds.

---

## `pe-080` — Three-Step Polyvariant Program Specialization Architecture

- **Rank:** `#80` | **Tier:** `A` | **Weighted Score:** `72.0`
- **Citations:** Ch 4 §4.1 (pp. 68–69) — Jones, Gomard & Sestoft (1993)

### Rule
Design any automatic specializer around the language-independent three-step architecture—(1) reachable state approximation, (2) polyvariant control-point specialization (0, 1, or many variants per source point), and (3) transition compression—and prototype it on a minimal core IR first before lowering richer surface syntax onto it.

### Mechanics / Algorithms / Formalisms

```text
Input: Subject Program P (in Minimal Core IR) + Static Input s_0
  │
  ├─ Step 1: Reachable State Approximation
  │          Compute reachable pairs (pp, vs) from (pp_0, vs_0)
  │
  ├─ Step 2: Polyvariant Point Specialization
  │          Fold static vs into control point pp -> emit 0, 1, or N residual variants per pp
  │
  └─ Step 3: Transition Compression
             Coalesce trivial static jumps / unfold static calls into straight-line residual code
```
In production (`pe-042`), Steps 1–3 are **interleaved** inside a single `pending`/`marked` worklist loop for speed and memory efficiency, while conceptually remaining three cleanly separable correctness obligations.

### Failure Modes & Traps
- **Building directly on rich surface syntax:** Coupling specialization rules to syntactic sugar, nested loops, exceptions, or language quirks obscures core binding-time and termination bugs. *Guard:* Lower surface languages to a minimal canonical core IR first (`pe-061`, `pe-097`).
- **Manual user advice inside the transformation loop:** Requiring interactive hints breaks automatic compiler generation (`cogen`) and self-application. *Guard:* Restrict user input strictly to the initial static/dynamic input division.
- **Skipping Step 3 (transition compression):** Emitting raw polyvariant points leaves residual code full of one-line trampoline jumps and interpreter dispatch shells. *Guard:* Always integrate transition compression (`pe-070`, `pe-092`).

### Modern Engineering Mapping
- **Staged IR Architectures:** Graal/Truffle partial evaluation over canonical Truffle graphs; MLIR lowering high-level dialects (SQL, tensor, DSL) to small canonical dialects prior to specialization.
- **Query & Template Compilers:** Normalizing SQL or template ASTs into minimal operator graphs before polyvariant specialization and block fusion.

---

## `pe-092` — On-the-Fly Transition Compression with Pending-Block Pruning (Romanenko's Optimization)

- **Rank:** `#92` | **Tier:** `B` | **Weighted Score:** `66.0`
- **Citations:** Ch 4 §4.8.4 (pp. 93–94) — Jones, Gomard & Sestoft (1993)

### Rule
When pairing worklist specialization with "The Trick" (bounded static variation over pending labels), always compress trivial transitions **on the fly** and precompute `blocks-in-pending`—strictly the initial entry label plus targets of dynamic conditionals—to bound the static label enumeration domain. Never defer compression to a post-pass or enumerate all labels in the subject program.

### Mechanics / Algorithms / Formalisms

When self-applying a flowchart specializer (`mix(mix, interp)`), the outer `mix` encounters `pp` popped from a dynamic `pending` worklist. Applying "The Trick" (see `../binding-time-engineering/SKILL.md`) enumerates all statically possible values of `pp` via a residual `case`/`if` dispatch table whose size scales linearly with `|PendingCandidates|`.

**Romanenko's `find-blocks-in-pending` Prepass:**
Because on-the-fly transition compression (`pe-042`, `pe-070`) inlines all unconditional `goto` and static-conditional targets directly into the caller's basic block, the **only** labels that can ever enter `pending` are:
```python
def find_blocks_in_pending(prog, entry_pp):
    candidates = {entry_pp}
    for block in prog.values():
        match block.jump:
            case If(cond, then_pp, else_pp) if not is_static_expr(cond):
                candidates.add(then_pp)
                candidates.add(else_pp)
    return candidates
```
*Empirical impact from Jones et al.:* In the Turing-machine interpreter, `find-blocks-in-pending` shrinks the generated compiler's dispatch table from all **15** interpreter labels down to just **3** (`init`, `cont`, `jump`)—a **5×** reduction in generated compiler size and specialization overhead.

### Failure Modes & Traps
- **Post-pass compression instead of on-the-fly compression:** Deferring compression puts every `goto` target into `pending`, exploding the self-applied compiler's dispatch table by 5× or more. *Guard:* Interleave compression inside the worklist loop (`pe-042`).
- **Scanning the entire program label set in "The Trick":** Enumerating `prog.keys()` instead of `find_blocks_in_pending(prog, entry_pp)` emits dead `case` arms for internal labels that can never appear on the worklist. *Guard:* Pass `find_blocks_in_pending` as the exact finite domain for bounded static variation.

### Modern Engineering Mapping
- **JIT OSR & Deoptimization Tables:** Restricting on-stack replacement (OSR) entry points and indirect-branch jump tables solely to loop headers and dynamic merge targets rather than every bytecode PC.
- **Self-Hosting Code Generators:** Pruning unreachable states from generated bytecode/IR dispatch loops before emitting switch/jump tables.
