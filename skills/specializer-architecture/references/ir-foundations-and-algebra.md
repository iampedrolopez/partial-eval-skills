# IR Foundations, Flowchart Store Semantics & Algebraic Data Divisions

> **Parent Skill:** [SKILL.md](../SKILL.md) (`specializer-architecture`)  
> **Primary Source:** Jones, Neil D., Carsten K. Gomard, and Peter Sestoft (with chapters by Lars Ole Andersen and Torben Mogensen). *Partial Evaluation and Automatic Program Generation*. Prentice Hall International, 1993. ISBN 0-13-020249-5.  
> **Covered Items (`3`):** `pe-088` (B), `pe-097` (B), `pe-105` (C)

This reference formalizes the mathematical and data-structure foundations beneath specializer IRs: least-fixed-point recursive ASTs and tagged S-expression encodings, imperative basic-block store/control semantics, and the paradigm-independent `(stat, dyn, pair)` algebraic data-division model.

---

## `pe-088` — Recursive AST Data Types (Least Fixed Points) & Tagged S-Expression Encoding

- **Rank:** `#88` | **Tier:** `B` | **Weighted Score:** `69.0`
- **Citations:** Ch 2 §2.3 (§2.3.1–2.3.4), §2.4 (pp. 32–37) — Jones, Gomard & Sestoft (1993)

### Rule
Always operate interpreters, static analyzers, and specializers over constructor-labeled recursive Abstract Syntax Trees (ASTs) rather than concrete syntax strings. In dynamically typed host languages lacking native algebraic sum types, encode every AST constructor `C(v1, ..., vn)` uniformly as a tagged list/tuple `(C, v1', ..., vn')` dispatched on the leading tag, omitting tags for primitives only when host predicates cleanly partition them from compound nodes.

### Mechanics / Algorithms / Formalisms

**1. Least Fixed-Point Construction of Recursive ASTs:**
An abstract syntax domain (e.g., arithmetic expressions `Nexp`) is the least fixed-point solution to a recursive set equation:
```text
Nexp = Int(ℕ)  ∪  Add(Nexp × Nexp)  ∪  Mul(Nexp × Nexp)

Iterative construction:
  T_0     = ∅
  T_{k+1} = F(T_k) = { Int(n) | n ∈ ℕ } ∪ { Add(e1, e2), Mul(e1, e2) | e1, e2 ∈ T_k }
  Nexp    = ⋃_{k ≥ 0} T_k
```
Every finite AST node has a finite depth `k`, guaranteeing well-founded structural recursion and structural induction proofs for interpreters and specializers.

**2. Canonical Tagged S-Expression / Tuple Encoding (Dynamically Typed Hosts):**
```text
Algebraic constructor:     C(v1, v2, ..., vn)
Tagged list encoding:      (C v1' v2' ... vn')
Tag dispatch:              car(node)   -> C
Field destructuring:       cadr(node)  -> v1',  caddr(node) -> v2', ...
```
*Tag-elision optimization:* In Scheme/Lisp/Python/JSON encodings, leaf wrappers such as `(Int 5)` or `(Var x)` may drop their outer tag **if and only if** built-in predicates (`number?`, `symbol?`, `pair?` / `isinstance(n, (int, str, tuple))`) strictly separate leaves from tagged compound nodes.

### Failure Modes & Traps
- **Operating on concrete CFG token strings:** Concrete strings carry operator-precedence ambiguity and formatting noise, making structural transformation brittle. *Guard:* Parse once into an unambiguous constructor-labeled AST before any BTA or specialization pass.
- **Ambiguous tag elision in dynamically typed hosts:** Dropping tags when raw values and AST nodes share the same representation (e.g., both lists or both strings) causes silent misclassification in online reducers (`pe-017`). *Guard:* Verify that native predicates partition every unboxed leaf type disjointly from all compound AST tags; otherwise keep explicit tags everywhere.
- **Manual pointer graphs without algebraic discipline:** Representing ASTs via raw mutable pointer structs (classic C/Pascal) invites aliasing bugs and cycle hazards during specialization. *Guard:* Use immutable algebraic sum types (Rust `enum`, ML `type`, TypeScript discriminated unions) or arena-allocated tagged nodes.

### Modern Engineering Mapping
- **Compiler & Tooling IRs:** Rust `enum Expr`, TypeScript discriminated unions (`{ kind: 'add', lhs, rhs }`), Python `@dataclass` AST nodes, JSON/S-expression ASTs in Babel, SWC, WebAssembly WAT, and MLIR.
- **Serialization & Metaprogramming:** Tagged-union wire schemas (Protobuf `oneof`, Serde adjacently/internally tagged enums), Lisp/Clojure/Elixir quoted ASTs.

---

## `pe-097` — State-Transition Semantics of Imperative Flow Charts (Store Transformers & Control Functions)

- **Rank:** `#97` | **Tier:** `B` | **Weighted Score:** `66.0`
- **Citations:** Ch 3 §3.3 (§3.3.3–3.3.4, pp. 54–58) — Jones, Gomard & Sestoft (1993)

### Rule
Normalize imperative programs, bytecodes, and state machines into labeled basic blocks of pure-expression assignments ending in explicit control transfers (`goto`, conditional branch, or `return`). Model each block `l` mathematically by its store transformer `w_l` and control function `c_l` so program points (`pp`) and static/dynamic store slices evolve cleanly as explicit state transitions `(pp, v) -> (pp', v')`.

### Mechanics / Algorithms / Formalisms

**Canonical Basic-Block Form:**
```text
Program ::= read(x1, ..., xk); bb_0 ... bb_n
bb_l    ::= l: a_1; a_2; ...; a_r; jump
a_i     ::= x_j := e                  (e is a pure, side-effect-free expression)
jump    ::= goto l'
          | if e goto l' else l''
          | return e
```

**Mathematical Semantics (Store Transformer + Control Function):**
Let store `v ∈ Value^m` hold the values of all `m` variables.
- Single assignment transformer: `t[[ x_j := e ]](v) = v[j ↦ E[[ e ]](v)]`
- Basic-block store transformer:
  ```text
  w_l : Value^m -> Value^m
  w_l(v) = (t[[ a_r ]] ∘ ... ∘ t[[ a_1 ]])(v)
  ```
- Basic-block control function:
  ```text
  c_l : Value^m -> Labels ∪ Value
  c_l(v') = l'                                       (for goto l')
          = l' if E[[ e ]](v') else l''              (for if e goto l' else l'')
          = E[[ e ]](v')                             (for return e)
  ```

**State-Transition Trace:**
Execution from initial label `l_0` and input store `v_0` generates a trace of pairs `(pp_i, v_i)`:
```text
(pp_0, v_0)  ->  (pp_1, v_1)  ->  ...  ->  (pp_t, v_t)
where:  v_{i+1}  = w_{pp_i}(v_i)
        pp_{i+1} = c_{pp_i}(v_{i+1})
```
If `pp_t ∈ Value`, the program terminates with result `pp_t`; otherwise it diverges (`⊥`). Operational interpreter equivalence `run(l_0, bb_0, v_0, prog) == trace_result` holds directly by induction on step count `t`.

### Failure Modes & Traps
- **Side effects inside expressions:** Allowing mutations, I/O, or traps inside `e` breaks the clean factoring into pure expression evaluation `E[[e]]` followed by store update `w_l`, invalidating `reduce` constant folding and dead-code elimination. *Guard:* Lower side-effecting subexpressions into explicit sequential commands (three-address / ANF / SSA form) before specialization.
- **Entangling control point with mutable state:** Hiding the program counter inside ad-hoc recursion or dynamic dispatch obscures reachability closure `poly` (`pe-058`). *Guard:* Represent control points as an explicit finite label set separate from the variable store.
- **Undefined store initialization or dangling labels:** Uninitialized variables or out-of-range jump targets cause silent UB or interpreter crashes during static evaluation. *Guard:* Specify deterministic defaults (e.g., zero/nil initialization) and validate all jump targets before specializing.

### Modern Engineering Mapping
- **Compiler CFG IRs:** LLVM IR basic blocks (instructions + explicit terminator), MLIR `cf` dialect, Cranelift CLIF, WebAssembly control-flow graphs.
- **Static Analysis & Verification:** Abstract interpretation over `(pc, abstract_store)` state spaces; formal state-machine verification and trace/method JIT IRs.

---

## `pe-105` — Lossless Data-Division Algebraic Model of Program Specialization

- **Rank:** `#105` | **Tier:** `C` | **Weighted Score:** `53.0`
- **Citations:** Ch 4 §4.11 (pp. 98–99) — Jones, Gomard & Sestoft (1993)

### Rule
When porting partial evaluation to a new language paradigm, protocol engine, or stateful pipeline, define its state transitions `(pp, v) => (pp', v')` and construct an explicit **lossless data division** `(stat, dyn, pair)` satisfying the round-trip isomorphism axioms. Verify congruence (`vs'` determined solely by `vs`) before implementing residual code generation.

### Mechanics / Algorithms / Formalisms

**Lossless Data Division Axioms:**
A data division factors runtime state `v ∈ V` into static component `vs ∈ V_S` and dynamic component `vd ∈ V_D` via three functions `(stat, dyn, pair)`:
```text
stat : V -> V_S
dyn  : V -> V_D
pair : V_S × V_D -> V

Round-trip laws (bijection / lens isomorphism):
  1. pair(stat(v), dyn(v))  = v      (lossless reconstruction)
  2. stat(pair(vs, vd))     = vs     (clean static projection)
  3. dyn(pair(vs, vd))      = vd     (clean dynamic projection)
```

**Specialization as Reassociation (Moving Static Data into Control):**
```text
Original transition:       (pp,  pair(vs,  vd))  =>  (pp',  pair(vs',  vd'))
Reassociated transition:  ((pp,  vs),  vd)       =>  ((pp', vs'),  vd')
```
- **Congruence:** `vs'` depends *only* on `(pp, vs)` (independent of `vd`), allowing the specializer to compute `vs'` purely at specialization time.
- **Transition compression criterion:** Whenever `vd' = vd` (the transition performs no dynamic state update), the step is purely static and can be compressed away on the fly.

**Cross-Paradigm Instantiations:**
| Paradigm | Control Point `pp` | State `v` | Static `vs` | Dynamic `vd` |
|---|---|---|---|---|
| Imperative Flowchart | Basic-block label | Mutable store | Static variables | Dynamic variables |
| Functional (`Scheme0`) | Function name | Argument tuple / env | Static parameters | Dynamic parameters |
| Logic (`Prolog`) | Predicate name | Argument list | Bound static terms | Unbound/dynamic terms |

### Failure Modes & Traps
- **Lossy static/dynamic split:** Choosing `stat`/`dyn` projections where `pair(stat(v), dyn(v)) != v` silently drops fields, aliasing metadata, or environment bindings, corrupting residual semantics. *Guard:* Property-test all three round-trip axioms on your state representation before writing specialization rules.
- **Reinventing architecture per paradigm:** Treating imperative, functional, query, and workflow specializers as unrelated systems duplicates bugs across caching, congruence, and compression. *Guard:* Reuse the same `(pp, vs)` reassociation, congruence check, and `vd' = vd` compression invariants across paradigms.

### Modern Engineering Mapping
- **Optics & State Staging:** Functional lenses/isomorphisms separating immutable static configuration/schemas from mutable dynamic event payloads in stream processors (Flink, Kafka Streams, SQL query compilers).
- **Cross-Paradigm Compilers:** MLIR dialect-agnostic specialization passes and staged agent/workflow planners separating static tool/policy schemas from dynamic user payloads.
