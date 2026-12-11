# Imperative Partial Evaluation for C: C-mix

> **Back to skill**: [SKILL.md](../SKILL.md)
> **Source**: **Lars Ole Andersen**, Chapter 11: *Partial Evaluation for the C Language* (pp. 229–259), in Jones, Neil D., Carsten K. Gomard, and Peter Sestoft (1993), *Partial Evaluation and Automatic Program Generation* (Prentice Hall International, ISBN 0-13-020249-5).
> **Covered items**: `pe-018` (S), `pe-032` (S), `pe-044` (A), `pe-050` (A), `pe-079` (A), `pe-091` (B), `pe-095` (B).

---

## `pe-018` — Rank #18 | Tier S | Score 96.0 — Partially Static Array Splitting vs. Per-Field Struct Specialization & Passing-Semantics Traps

- **Citations**: Ch 11 §11.4 (11.4.1–11.4.2), pp. 240–241 — Lars Ole Andersen (in Jones, Gomard & Sestoft, 1993).

### Rule
When specializing imperative aggregates:
- **Arrays of dynamic elements** (e.g., an interpreter's `stack[]` indexed by a static stack pointer `sp`): split into independent scalar variables (`stack_0, stack_1, ...`) **only** when global BTA verifies all three safety preconditions—(1) every subscript expression is static, (2) no dynamic pointer can alias the array, and (3) the array is never passed as an argument to a residual function.
- **Structs with mixed static/dynamic fields** (e.g., `struct key { char *word; int count; }`): assign per-field binding times and project the struct to a slimmed residual struct containing only dynamic fields (`struct key_word { int count; }`) rather than online-splitting structs that encapsulate arrays.

### Mechanics / Algorithms / Formalisms
**Three-Condition Global Safety Gate for Array Scalarization (SROA)**:
```text
SafeToSplitArray(A)  <==>
   (1) ∀ access A[e] in program:  BTA(e) = S          -- all subscripts static
 ∧ (2) ∀ dynamic pointer p:       A ∉ PointsTo(p)     -- no dynamic alias
 ∧ (3) ∀ residual call f(..., a): A does not flow to a -- no call-by-ref escape
```
When `SafeToSplitArray(A)` holds, `stack[sp] = x` with static `sp = 13` reduces directly to scalar assignment `stack_13 = x`, eliminating index arithmetic and unlocking hardware register allocation.

**Per-Field Struct Specialization (Type Projection)**:
```c
// Source struct with mixed binding times (word: S, count: D)
struct key { char *word; int count; };

// Specialized residual struct (static field dropped; no manual AoS->SoA needed)
struct key_1 { int count; };
// Post-pass optional cleanup: singleton structs may be unboxed to scalar int
```

### Failure Modes & Traps
- **Dynamic pointer alias breaks scalarization**: If a dynamic pointer `*p` can point into `A`, splitting `A` into `A_0, A_1, ...` leaves `*p` unresolvable to any runtime address.
- **Array passed to residual function (call-by-reference -> call-by-value bug)**: C passes arrays by pointer (call-by-reference). Splitting `A` into scalars and passing them as parameters unsoundly converts mutations inside the callee into call-by-value copies (and passing `&A_0, &A_1, ...` explodes call ABI overhead).
- **Splitting a struct containing an array (call-by-value -> call-by-reference bug)**: C passes structs by value, even when they wrap an array field (`struct box { int data[4]; }`). Unpacking the struct into a bare array parameter flips semantics from call-by-value to call-by-reference, silently introducing caller-visible mutations!
- **Online-only local decisions**: Deciding whether to split an array locally without whole-program alias and call-site visibility is unsound.

### Modern Engineering Mapping
- **LLVM SROA (Scalar Replacement of Aggregates)** and **GCC SRA**: Enforces exact equivalents of Andersen's three preconditions (non-escaping address, constant offsets, no dynamic pointer aliasing) before promoting aggregates into SSA registers.
- **Data-oriented dead-field elimination & GPU/WASM register promotion**: Stripping compile-time-constant metadata fields from hot structs and promoting fixed-index thread-local buffers to registers.

---

## `pe-032` — Rank #32 | Tier S | Score 89.0 — Pointer Taming via Symbolic Runtime Addresses, Scope-Escape Suspension & Heap-to-Static Allocation

- **Citations**: Ch 11 §11.4 (11.4.3–11.4.4), pp. 242–244 — Lars Ole Andersen (in Jones, Gomard & Sestoft, 1993).

### Rule
Classify pointers by whether their **target location** (not the target's stored value) is statically known. Bind dynamic locations to symbolic runtime addresses (`loc-x`, `loc-s1`) so static dereferences fold to direct variable/field accesses; lower static-topology heap allocations (`alloc(S)`) into static residual variables; and suspend any static pointer carrying the address of a local dynamic variable that may escape into another function.

### Mechanics / Algorithms / Formalisms
**Decoupled Pointer vs. Pointee Binding Time**:
```c
// x is Dynamic (value unknown at PE time), but &x has a STATIC location (loc-x)
int x;           // Binding-time type: D, symbolic address: loc-x
int *p = &x;     // Binding-time type: D* (static pointer to dynamic int)
*p = 2;          // Specializes directly to:  x = 2;  (pointer p eliminated!)
```

**Heap-to-Static Allocation Lowering (`alloc(T)`)**:
Suppose a linked-list `struct Node { int key; int data; struct Node *next; }` has static `key` and `next` pointers (known topology) but dynamic `data` payloads:
```text
Specialization-time heap graph:
  alloc_0 = { key: 10 (S), data: loc-alloc_0.data (D), next: &alloc_1 (S) }
  alloc_1 = { key: 20 (S), data: loc-alloc_1.data (D), next: NULL (S) }

Generated residual C (zero malloc calls, zero pointer chasing):
  static struct Node_1 alloc_0, alloc_1;
  // lookup(20) collapses directly to:  alloc_1.data
```

**Two Soundness Boundaries (Verified Globally by BTA)**:
1. **Dynamic-pointer flow into heap**: If an `alloc(T)` result ever flows into a dynamic pointer or a dynamic pointer is later written into `p->next`, the `alloc` must be **suspended** (emitted as residual runtime allocation).
2. **Stack-local scope-escape suspension**: If a static global pointer (or callee parameter) receives `loc-x` where `x` is a local dynamic variable of `caller()`, specializing `callee()` with `loc-x` would emit a direct reference to `x` inside `callee()`, where `x` is **out of scope**. BTA detects stack-local addresses escaping across function boundaries and suspends those pointers to dynamic (`D`).

### Failure Modes & Traps
- **Conflating pointer staticness with pointee staticness**: Marking `p = &x` dynamic whenever `x : D` destroys pointer folding and leaves avoidable indirections throughout residual code.
- **Out-of-scope residual variable names**: Letting a static pointer carry `loc-x` of a stack-allocated local into a residual callee generates uncompilable C (or worse, silently captures a same-named variable in the callee).
- **Optimistic online heap promotion**: Statically allocating a list node before discovering a downstream dynamic assignment `p->next = dyn_node` breaks soundness; global BTA is required.

### Modern Engineering Mapping
- **C++ `constexpr` dynamic allocation / Rust `const`-eval static promotion**: Promotes compile-time heap allocations into static data segments when topology does not escape dynamically.
- **GraalVM Partial Escape Analysis (PEA)**: Virtualizes object allocations whose references do not escape dynamic control paths, materializing only on escaping branches.
- **Stack-escape analysis (Go, Rust, LLVM)**: Mirrors C-mix's cross-function local-address escape boundary.

---

## `pe-044` — Rank #44 | Tier A | Score 82.0 — Depth-First Function Specialization & Post-Sharing Static Store Replay for Non-Local Side Effects

- **Citations**: Ch 11 §11.3 (11.3.1–11.3.2), pp. 234–236 — Lars Ole Andersen (in Jones, Gomard & Sestoft, 1993).

### Rule
When specializing imperative functions that mutate static globals or static heap objects, **specialize callees strictly depth-first** before continuing the caller's remaining statements, record each specialized function's resulting static post-state summary, and **always replay that static store update onto the caller** whenever an existing cached residual function is reused.

### Mechanics / Algorithms / Formalisms
Consider a bytecode interpreter with static stack pointer `sp` and dynamic `stack[]`:
```c
push(a);  // sp: 3 -> 4, generates push_0()
pop();    // sp: 4 -> 3
push(b);  // sp == 3 again -> MATCHES cached push_0()!
```
If the specializer reuses `push_0()` at the third statement without replaying `push_0`'s recorded net static mutation (`sp := 4`), the caller proceeds believing `sp == 3`, causing the next statement to overwrite `stack_3` instead of `stack_4`!

**Depth-First Interprocedural Protocol**:
```text
specialize_call(f, pstore, lstore, gstore, heap):
  key = normalize_call_key(f, pstore, reachable(gstore, heap))
  if (f_res, end_summary) = seen_call.lookup(key):
      -- CRITICAL: replay memoized static side effects onto caller!
      (pstore', lstore', gstore', heap') = update(end_summary, pstore, lstore, gstore, heap)
      emit_residual_call(f_res, dynamic_args)
      return (pstore', lstore', gstore', heap')
  else:
      -- Specialize callee DEPTH-FIRST before returning to caller
      f_res = fresh_name(f)
      (end_summary, body_code) = spec_func(f, pstore, gstore, heap)
      seen_call.insert(key, (f_res, end_summary))
      emit_residual_definition(f_res, body_code)
      (pstore', lstore', gstore', heap') = update(end_summary, pstore, lstore, gstore, heap)
      emit_residual_call(f_res, dynamic_args)
      return (pstore', lstore', gstore', heap')
```

### Failure Modes & Traps
- **Breadth-first / deferred callee specialization**: Deferring `f` into a global pending queue and continuing the caller immediately runs subsequent caller statements against stale pre-call global/heap state, violating imperative execution order.
- **Missing static store replay on cache hit**: Reusing `push_0` without applying `update(end_summary, ...)` silently desynchronizes static pointers/counters from the emitted residual code.
- **Skipping memoization to avoid replay**: Re-specializing every call avoids replay bugs only at the cost of code explosion and non-termination on recursive/cyclic call patterns.

### Modern Engineering Mapping
- **Interprocedural summary-based static analysis & compositional symbolic execution**: Function summaries `(pre_state -> post_state_delta)` cached and replayed at call sites.
- **JIT / trace specialization of impure helpers**: Retaining abstract-heap/global effect summaries when reusing compiled helper stubs.

---

## `pe-050` — Rank #50 | Tier A | Score 80.0 — Syntactic Desugaring to Core C & Two-Level Imperative Kernel Design

- **Citations**: Ch 11 §11.1 (11.1.1–11.1.2) & §11.5 (11.5.1–11.5.2), pp. 229–232, 245–248 — Lars Ole Andersen (in Jones, Gomard & Sestoft, 1993).

### Rule
Never run binding-time analysis or specialization directly on raw surface imperative syntax (like full ANSI C). First desugar the language into a compact, scope-flattened, statement-level-call kernel IR (**Core C**), annotate staging explicitly as a two-level IR (`lift`, underlined dynamic ops, `call`/`rcall`/`ucall`), and reject or isolate type-unsafe pointer casts (`void*` punning) and raw stream I/O before offline analysis.

### Mechanics / Algorithms / Formalisms
**Surface C -> Core C Desugaring Passes**:
1. **Resolve `typedef`s & flatten nested block scopes**: Rename shadowed locals uniquely per function so every variable has function-wide flat scope.
2. **Lower structured control flow to flowchart jumps**: Convert `while`, `for`, `do-while`, and `switch` into labelled basic blocks with `if (e) goto L1; else goto L2;`.
3. **Hoist user-defined function calls to statement level**: Transform `y = foo(a) + bar(b);` into:
   ```c
   call tmp1 = foo(a);
   call tmp2 = bar(b);
   y = tmp1 + tmp2;
   ```
   This cleanly decouples interprocedural side-effect sequencing and specialization-point creation from pure expression evaluation.
4. **Explicit typed allocation**: Replace untyped `malloc(sizeof(T))` with typed `alloc(T)`.

**Two-Level Core C Annotations**:
- Static vs. underlined dynamic constructs: `EXPR` vs `_EXPR_`, `GOTO` vs `_GOTO_`, `IF` vs `_IF_`, `RETURN` vs `_RETURN_`.
- Explicit `lift(e)` for static base constants entering dynamic contexts (**never** structs or pointers).
- Call annotations distinguishing specialization mode:
  - `call` / `_CALL_`: static call or residual non-recursive call (supports end-configuration dispatch).
  - `_UCALL_`: unfolded call (inline callee body into caller).
  - `_RCALL_`: recursive residual call (must suspend non-local static side effects).

Classic showcase: specializing `mini_printf(fmt, args...)` with a static format string eliminates format-string parsing loops and dispatches directly to specialized `putchar`/`putint` sequences.

### Failure Modes & Traps
- **Calls nested inside expressions**: Entangles store mutation ordering, evaluation order, and specialization-point generation with recursive expression reduction.
- **Unrestricted `void*` casts / uninitialized pointers**: Forces conservative pointer analysis to assume arbitrary aliasing with every dynamic object, collapsing specialization precision to zero.
- **Direct specialization of stream/file I/O**: Reading a live stream during specialization risks consuming or re-reading input multiple times across specialized branches when runtime execution reads it once.

### Modern Engineering Mapping
- **Compiler kernel IRs**: GCC GIMPLE, Rust MIR, LLVM IR (flat basic blocks, lowered loops, three-address calls).
- **Compile-time format compilation**: C++20 `std::format`, `fmtlib`, Rust `format_args!`—all lower format-string interpreters via the exact `mini_printf` specialization pattern.

---

## `pe-079` — Rank #79 | Tier A | Score 72.0 — Imperative Polyvariant Specialization with Mutable Store Copying, Pointer Relocation & Bounds-Table Comparison

- **Citations**: Ch 11 §11.2 (11.2.1–11.2.2), §11.3.1 & §11.5.4, pp. 232–235, 250–253 — Lars Ole Andersen (in Jones, Gomard & Sestoft, 1993).

### Rule
When running polyvariant program-point specialization over a mutable, pointer-bearing store, **deep-copy the static store with cycle-safe pointer relocation at every dynamic branch**, and maintain a specialization-time **allocation-bounds table** (start and end addresses of every static object) so memoization equality (`seenB4`, `seen_call`) compares both pointer addresses and the full contents of all legally reachable target objects.

### Mechanics / Algorithms / Formalisms
**Partitioned Mutable Store State**:
Each pending specialization state is `(pp, pstore, lstore, gstore, heap)` where:
- `pstore`: formal parameters
- `lstore`: local variables of current function
- `gstore`: global variables
- `heap`: statically allocated objects (`alloc(T)`)
- `BoundsTable`: maps every static object/array allocation to `[start_addr, end_addr]`

**Core Specialization Worklist (`spec_func`)**:
```text
worklist = [(entry_pp, init_store)]
marked   = {}
while worklist not empty:
  (pp, store) = pop(worklist)
  loop over statements at pp:
    case EXPR (static):   eval_static(stmt, store)            -- mutates store in place
    case _EXPR_ (dyn):    emit_stmt(reduce_expr(stmt, store)) -- emits residual C
    case GOTO (static):   pp = target                         -- compress jump
    case _GOTO_ (dyn):    L = enqueue_if_new(target, clone_relocate(store)); emit("goto " + L); break
    case IF (static):     pp = eval_static(cond, store) ? L1 : L2
    case _IF_ (dyn):      store_then = clone_relocate(store)  -- CRITICAL: deep cycle-safe copy!
                          store_else = clone_relocate(store)
                          L1 = enqueue_if_new(then_pp, store_then)
                          L2 = enqueue_if_new(else_pp, store_else)
                          emit("if (" + reduce(cond, store) + ") goto " + L1 + "; else goto " + L2); break
    case _RETURN_:        record_endconf(store); emit_return(...); break
```

**Why Bounds-Table Graph Comparison Is Mandatory**:
Suppose `foo(int *p)` is called once with `foo(a)` (where `int a[10]`) and later with `foo(&x)` (where `int x` holds the same value as `a[0]`). Comparing only `*p` falsely merges them because pointer arithmetic `p[1]` in `foo` can legally reach `a[1..9]`. `seenB4` / `seen_call` must:
1. Perform a cycle-safe graph traversal (using a visited/bijection map `visited_pairs`) starting from all pointer roots in `(pstore, lstore, gstore)`.
2. For each static pointer `ptr`, look up its enclosing allocation `[start, end]` in `BoundsTable` and compare the **entire object span** `[start..end]` and relative offset `ptr - start`.

### Failure Modes & Traps
- **Shallow-copying store at `_IF_`**: Static mutations in the `then` branch leak into the `else` branch, corrupting residual code.
- **Raw address or shallow dereference comparison**: Comparing pointer addresses without checking all pointer-arithmetic-reachable elements causes either false sharing (unsound miscompilation) or missed reuse (code bloat).
- **Cyclic pointer graphs without visited sets**: Doubly-linked lists or cyclic graphs cause infinite recursion inside `clone_relocate` or `store_equal`.
- **Unbounded static-loop unrolling**: Unrolling loops controlled by large static trip counts (e.g., `power(x, 10000)`) explodes residual code size and thrashes the instruction cache.

### Modern Engineering Mapping
- **Symbolic execution engines (KLEE, angr)**: State forking at symbolic branches requires copy-on-write/deep heap cloning, address relocation, and memory-graph state-merging checks.
- **Snapshot-based model checking & heap-aware JITs**: Graph-isomorphism checking modulo allocation bounds mirrors canonical heap-state hashing.

---

## `pe-091` — Rank #91 | Tier B | Score 66.0 — Non-Local Static Side-Effects Under Dynamic Control via End-Configurations & Continuation Variables

- **Citations**: Ch 11 §11.3.3 & §11.5.4, pp. 236–239, 251–252 — Lars Ole Andersen (in Jones, Gomard & Sestoft, 1993).

### Rule
When a non-recursive callee mutates static non-local state (globals or heap) differently across branches of a dynamic conditional and must be **shared** rather than unfolded, capture per-return **end-configurations**, assign a unique tag to a residual continuation variable (`endconf`) before each residual return, and emit a caller-side `switch (endconf)` dispatching to post-call continuations specialized to each outcome. Fall back to suspending non-local side effects (`_RCALL_`) for recursive callees or when large static structures are mutated.

### Mechanics / Algorithms / Formalisms
**Three-Way Design Matrix for Imperative Non-Local Static Mutations Under Dynamic Control**:

| Strategy | Mechanism | Handles Recursion? | Code Sharing? | Heap Precision? |
| :--- | :--- | :--- | :--- | :--- |
| **1. Suspend (`_RCALL_`)** | Force mutated non-locals dynamic | Yes | High | Low (loses static globals/heap) |
| **2. Unfold (`_UCALL_`)** | Inline callee body into caller | No (diverges on dyn recursion) | None (bloat risk) | High |
| **3. End-Configurations (`_CALL_`)** | Tag each return's static store + caller `switch (endconf)` | No (return set not closed mid-recursion) | High | High (finite outcome set) |

**End-Configuration Continuation Dispatch**:
```c
// Callee f_0 mutates static global g under dynamic condition d:
void f_0(int d) {
    if (d) { endconf = 1; return; }   // save_endconf(1): { g = 10 }
    else   { endconf = 2; return; }   // save_endconf(2): { g = 20 }
}

// Caller specializes post-call continuation separately for each recorded endconf:
f_0(d);
switch (endconf) {
    case 1: goto L_after_g10;         // specialized with g == 10
    case 2: goto L_after_g20;         // specialized with g == 20
}
```

### Failure Modes & Traps
- **Single-post-state assumption**: Treating a callee with dynamic branches as returning a single static global value silently drops alternative execution paths.
- **End-configurations on recursive calls**: Cannot close the finite set of callee end-configurations before the recursive call returns—must annotate recursive calls with `_RCALL_` and suspend their non-local static mutations.
- **Cloning large static structures across end-configurations**: Multiplying huge static arrays/heaps across `k` return tags causes severe compile-time memory and residual code bloat.

### Modern Engineering Mapping
- **Rust `async` / LLVM coroutine state machines**: Emit discriminant tags representing exit/suspension points and dispatch via caller/poller `switch` tables.
- **Tracing JIT side-exits & guarded deoptimization**: Record finite exit states and branch into specialized continuation stubs per exit tag.

---

## `pe-095` — Rank #95 | Tier B | Score 66.0 — Two-Level Binding-Time Type System & Well-Annotatedness Rules for Imperative Core C

- **Citations**: Ch 11 §11.5.3, pp. 248–250 — Lars Ole Andersen (in Jones, Gomard & Sestoft, 1993).

### Rule
Before implementing an offline imperative specializer, formalize binding-time congruence as a **static two-level type system** over ground, product (struct), and pointer binding-time types (with recursive $\mu$-types for self-referential structs); forbid `lift` on aggregates or pointers; and enforce function-level propagation so any dynamic statement forces its enclosing function residual and all of its returns dynamic.

### Mechanics / Algorithms / Formalisms
**Imperative Binding-Time Type Grammar**:
$$T ::= S \mid D \mid T_1 \times \dots \times T_n \mid T^* \mid \mu \alpha.\, T$$
Example self-referential list node (`key` static, `data` dynamic, `next` static pointer):
$$T_{\text{Node}} = \mu \alpha.\, (S \times D \times \alpha^*)$$

**Core Well-Annotatedness Judgments ($\Gamma \vdash e : T$)**:
- **Ground Lift Only**:
  $$\frac{\Gamma \vdash e : S}{\Gamma \vdash \text{lift}(e) : D} \quad (\text{ONLY for ground } S;\text{ NEVER } T_1 \times \dots \times T_n \text{ or } T^*)$$
- **Array Subscripting**:
  $$\frac{\Gamma \vdash e_1 : T^* \quad \Gamma \vdash e_2 : S}{\Gamma \vdash e_1[e_2] : T} \quad (\text{static indexing})$$
  If $e_2 : D$ or $e_1 : D$, indexing must be dynamic (`_INDEX_`) with result $D$.
- **Dereference**:
  $$\frac{\Gamma \vdash e : T^*}{\Gamma \vdash *e : T} \quad (\text{static dereference}); \qquad \frac{\Gamma \vdash e : D}{\Gamma \vdash \underline{*}e : D}$$
- **Address-Of (`&`) Precision (Exercise 11.6 nuance)**:
  - For a statically located variable `x` with dynamic content (`x : D`), `&x` has **static-pointer type `D*`**, NOT `D`!
  - By contrast, `&a[i_dyn]` depends on a dynamic offset and must have type `D`.
- **Operators & External Calls**: Signature map $\mathcal{O}$ requires either all-static arguments/result (static op) or all-dynamic (underlined residual op).
- **Function-Level Residuality**: If a function contains **any** dynamic statement, the function itself is residual, **every `return` statement** in it must be dynamic (`_RETURN_`), and non-local assignments inside recursive functions (`_RCALL_`) are forced dynamic.

### Failure Modes & Traps
- **Allowing `lift` on structs or pointers**: Fails during code generation because arbitrary specialization-time heap addresses or partially static structs have no valid residual scalar constant representation.
- **Static `return` inside a residual function**: Attempts to return a runtime value at specialization time, causing a binding-time crash.
- **Over-constraining `&x` to `D` whenever `x : D`**: Unnecessarily marks local variable addresses dynamic, sabotaging pointer elimination (`pe-032`).

### Modern Engineering Mapping
- **Typed multi-stage languages (MetaOCaml, Terra, Scala 3 Quotes/Splices)**: Enforce stage-safety via two-level type systems before code generation ever runs.
- **Typed compiler IR verifiers (LLVM Verifier, MLIR dialect verifiers)**: Catch stage/type mismatches structurally prior to lowering passes.
