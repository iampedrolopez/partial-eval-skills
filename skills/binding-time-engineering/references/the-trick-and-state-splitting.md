# The Trick, State Splitting & Partially Static Data Structures

> **Parent Skill:** [Binding-Time Engineering & Semantics-Preserving Refactors (BTIs)](../SKILL.md)
> **Source:** Jones, Neil D., Carsten K. Gomard, and Peter Sestoft. *Partial Evaluation and Automatic Program Generation*. Prentice Hall International, 1993 (ISBN 0-13-020249-5). Electronic edition © 1999 by the authors.
> **Contributors & Credited Foundations:** Anders Bondorf (Similix `letd` & `redcps` integration, regex DFA specialization), Torben Mogensen (grammar-based partially static BTA, regex DFA), Jesper Jørgensen (regex DFA), Charles Consel & Olivier Danvy (KMP positive/negative static state, cons-point analysis), John Launchbury (domain projections), Sergei Romanenko (arity raising), Bjarne Steensgaard & Morten Marquard (higher-order arity raising).
> **Covered Items:** `pe-002`, `pe-009`, `pe-019`, `pe-051`, `pe-077`

---

## pe-002 — Rank #2 | Tier S | Score 100.0 — Bounded Static Variation ('The Trick'), Mixed-Binding Traps & Static Short-Circuit Guards

- **Citations:** Ch 4 §4.8.2–4.8.3 (pp. 92–93), Jones, Gomard & Sestoft (1993); Ch 12 §12.2 & Ex 12.1 (pp. 266–270, 274–275), Jones, Gomard & Sestoft (1993), with regular-expression DFA derivation credited to Mogensen, Jørgensen & Bondorf.
- **Rule:** Whenever a dynamic value `d` is guaranteed to inhabit a small, statically enumerable finite domain `F` (program labels, AST tags, opcodes, enum variants, regex first-sets) and feeds into a static table lookup or dispatch, rewrite `C[d]` into a static loop over `a ∈ F` testing `d == a` and specializing `C[a]` under static `a` ("The Trick"); always hoist static emptiness/short-circuit checks ahead of dynamic reads, and never enumerate large or unbounded `F`.

### Mechanics / Algorithms / Formalisms

#### 1. The Mixed-Binding Collapse
Standard base operators (`lookup`, `assoc`, `fetch_block`) reduce at specialization time only when **all** arguments are static:
```text
BTA(lookup(d_key, s_table)) = D ⊔ S = D
```
Even though `s_table` is 100% static, indexing it with a dynamic key `d_key` forces the returned entry to `D`, blocking downstream specialization (for instance, preventing an interpreter or self-applied `mix` from unpacking the instructions of a program point).

#### 2. Bounded Static Variation ("The Trick")
If static analysis or domain knowledge guarantees `d ∈ F` where `F = {a_1, ..., a_k}` is finite and statically known, replace `C[d]` with a static recursion over `F`:
```scheme
;; Before: d is D, table is S -> entire C[d] collapses to D
(C d)

;; After ("The Trick"): loop is static over F; d is tested dynamically,
;; but every arm receives a statically known constant a_i
(define (dispatch-trick d candidates)
  (cond
    ((null? candidates) (error "unreachable"))
    ((equal? d (car candidates)) (C (car candidates))) ; static (car candidates)!
    (else (dispatch-trick d (cdr candidates)))))

(dispatch-trick d F)
```
Specializing `dispatch-trick` unrolls the static traversal of `F` and emits a residual decision tree / `switch` whose arms are fully specialized for each `a_i`:
```scheme
;; Residual code emitted by partial evaluation:
(if (equal? d 'a1)
    <specialized C[a1]>
    (if (equal? d 'a2)
        <specialized C[a2]>
        ...))
```
Because `C[a_i]` now sees a static key, `lookup(a_i, s_table)` folds away completely.

#### 3. Brzozowski Regular-Expression Derivatives -> Minimal DFA Synthesis
In Ch 12 §12.2, a regular-expression matcher tracks a static regex `r` and dynamic input string `s` using three static operations on `r`:
- `generate-empty?(r)`: does `r` match the empty string `ε`?
- `first(r)`: finite static set of characters that can begin a string matching `r`.
- `next(r, c)`: derivative of `r` with respect to character `c` (the residual regex after consuming `c`).

Applying The Trick to `(car s)` against the statically known set `F = first(r)` turns the dynamic character into static `c ∈ first(r)`, allowing `next(r, c)` to compute the next DFA state statically!

#### 4. Static Short-Circuit & Emptiness Guards
Ordering static guards before dynamic loads eliminates dead runtime memory reads:
```scheme
;; Bad: evaluates (null? s) and (car s) before knowing if first(r) is empty
(define (match r s)
  (if (null? s)
      (generate-empty? r)
      (let ((c (car s)))                  ; dynamic load even if first(r) = ∅!
        (try-first (first r) c r (cdr s)))))

;; Good: check static emptiness first; dead branches vanish at PE time
(define (match r s)
  (if (null? (first r))
      (and (null? s) (generate-empty? r)) ; no (car s) ever emitted when first(r)=∅
      (if (null? s)
          (generate-empty? r)
          (try-first (first r) (car s) r (cdr s)))))
```
Similarly, for mixed conjunctions `(if (and static_cond dyn_cond) e_then e_else)`, check `static_cond` first without duplicating `e_else` (bind a shared continuation/join or hoist the static branch cleanly when `static_cond = false`).

### Failure Modes & Traps
- **Opaque mixed-binding lookup:** Leaving `lookup(d, s_table)` unrefactored taints the entire retrieved AST/rule/config as dynamic, nullifying specialization.
- **Over-broad finite domain `F`:** Enumerating all labels in a program or all 256 byte values instead of the reachable subset (e.g., `first(r)` or CFG successors) explodes residual switch tables exponentially.
- **Unbounded or huge `F`:** Applying The Trick over integers, arbitrary strings, or unpruned product domains causes specializer non-termination or megabyte-scale residual code.
- **Dynamic load before static guard:** Reading `(car s)` or dereferencing a dynamic pointer before testing a static emptiness/eligibility check leaves dead runtime null checks and loads in residual code.
- **Unsound short-circuit rewrite:** Naively rewriting `(if (and S D) e3 e4)` into `(if S (if D e3 e4) e4)` duplicates `e4` (exponential blowup if nested) and must preserve strictness of `D` when `S` is true.

### Modern Engineering Mapping
- **JIT devirtualization & Polymorphic Inline Caches (PICs):** V8, HotSpot C2, and Graal enumerate the small observed set of hidden classes / receiver types (`d ∈ {Shape_1, Shape_2}`) and specialize each branch into direct method calls.
- **Regex / lexer / protocol DFA compilation:** Turning declarative regex or state-table interpreters into compiled switch-driven DFAs (e.g., Rust `regex-automata`, Ragel, RE2).
- **Web framework & LLM router dispatch:** Specializing dynamic route/tool-name dispatch over a closed, statically registered enum of handlers or agent tools.

---

## pe-009 — Rank #9 | Tier S | Score 97.0 — Delayed-Substitution Closures & Split Name/Value Environments for Binding-Time Separation

- **Citations:** Ch 3 §3.3 (3.3.1, 3.3.2), pp. 50–54, Jones, Gomard & Sestoft (1993).
- **Rule:** Build interpreters intended for partial evaluation around environments and explicit closures rather than eager syntactic substitution, and split environments into parallel static-key and dynamic-value structures `(names, values)` instead of interleaved `(name, value)` association lists.

### Mechanics / Algorithms / Formalisms

#### 1. Delayed Substitution via First-Order Closures
Eager syntactic substitution `[N/x]M` copies `N` into every occurrence of `x`, risking exponential term blowup (`O(2^n)`). Environment-based evaluators defer substitution by pairing an abstraction with its lexical environment:
```text
Closure ::= Cl(Abs(x, body), env)
eval(Abs(x, e), env)      = Cl(Abs(x, e), env)
eval(App(e1, e2), env)    = let Cl(Abs(x, body), env_c) = eval(e1, env)
                                v = eval(e2, env)
                            in eval(body, extend(env_c, x, v))
```
For first-order recursion equations, explicitly thread both the lexical environment and static program definition table: `eval(e, env, pgm)`.

#### 2. Why Interleaved Association Lists Collapse BTA
Consider a standard association list `env = [(x1, v1), (x2, v2), ...]`:
- Variable names `x_i` come from the static AST (`S`).
- Values `v_i` come from runtime inputs (`D`).
- Under standard monovariant/flat BTA (where a list has one binding time for its spine and elements), pairing `x_i` with `v_i` taints each cons cell `(x_i . v_i)` to `D`, which in turn taints the entire `env` list to `D`!
- Consequently, `lookup(x, env)` becomes dynamic, leaving linear runtime string-key searches inside the compiled residual program.

#### 3. Split Parallel Environments `(ns, vs)`
Represent the environment as a pair of parallel lists—static names `ns : List(Name)` and dynamic values `vs : List(Val)`:
```scheme
;; Environment representation: (ns, vs) where ns is S and vs is D
;; Closure representation:     Closure(Abs(x, body), ns, vs)

(define (lookup x ns vs)
  (if (equal? x (car ns))        ; STATIC test! Both x and (car ns) are S
      (car vs)                   ; DYNAMIC projection emitted directly
      (lookup x (cdr ns) (cdr vs))))
```
When `x` is the 3rd variable in static `ns`, partial evaluation completely unfolds `lookup` at specialization time and emits purely positional access `(car (cdr (cdr vs)))` (or scalar register slot `v2` after arity raising). Every variable name disappears from residual code.

### Failure Modes & Traps
- **Eager syntactic substitution:** Causes exponential AST growth on nested let/lambda bindings and breaks sharing of dynamic expressions.
- **Single `(name . value)` alist:** Causes flat BTA to mark the entire environment dynamic whenever values are dynamic, leaking interpreter symbol-table lookups into residual code.
- **Unvalidated open/ill-typed expressions:** Without explicit domain checks or static validation, lookup failures (unbound variables) or tag mismatches (adding a closure to an integer) crash or emit malformed residual code.

### Modern Engineering Mapping
- **Struct-of-Arrays (SoA) vs. Array-of-Structs (AoS):** Splitting compile-time metadata arrays from runtime payload arrays so compilers fold index math into fixed offsets.
- **Graal/Truffle:** `FrameDescriptor` (static slot names/layouts) separated from `VirtualFrame` (dynamic runtime slot array), enabling partial evaluation to compile lexical lookups into direct local-variable accesses.
- **V8 / SpiderMonkey / PyPy:** Hidden classes / Maps (static property-name -> offset layout) separated from per-object property backing arrays (dynamic values).

---

## pe-019 — Rank #19 | Tier S | Score 96.0 — Partially Static Data Structures, Arity Raising & Safe `letd`-Wrapped Construction

- **Citations:** Ch 10 §10.6 (10.6.1–10.6.3), pp. 223–225, Jones, Gomard & Sestoft (1993), citing Mogensen, Consel, Launchbury, Romanenko, Steensgaard & Marquard (with Similix implementation by Anders Bondorf).
- **Rule:** When specializing strict languages with partially static data structures (records, ASTs, environments), model recursive binding-time shapes via grammar/cons-point/projection analysis to enable static/dynamic splitting and arity raising, and wrap every dynamic constructor argument in a non-unfoldable `letd` paired with continuation-based reduction (`redcps`) so dynamic subexpressions are neither dropped nor duplicated.

### Mechanics / Algorithms / Formalisms

#### 1. Representing Partially Static Shapes
Rather than collapsing a composite structure to `D`, represent its recursive binding-time shape:
- **Mogensen's context-free binding-time grammar** over labelled constructor sites:
  ```text
  mkenv -> S | cons_1
  cons_1 -> P(cons_2, mkenv)     ; spine of association list
  cons_2 -> P(S, D)              ; each entry pairs static Name (S) with dynamic Val (D)
  ```
- **Consel's cons-point analysis** tracks abstract constructor allocation sites directly.
- **Launchbury's domain projections** factor any value `v` into static projection `γ(v)` and dynamic complement `γ̄(v)` via finite-domain projection lattices.

#### 2. Arity Raising (Romanenko; Steensgaard–Marquard)
Once a structured parameter's static shape is fixed at a specialization point (e.g., an environment of length 3 with static names `[x, y, z]` and dynamic values `[v1, v2, v3]`), **arity raising** replaces the single structured parameter `env` with flat scalar residual parameters:
```scheme
;; Before arity raising:
(define (f_spec vs) (+ (car vs) (cadr vs)))

;; After arity raising (forward shape propagation + backward dead-component pruning):
(define (f_spec v1 v2) (+ v1 v2))
```
Romanenko's forward/backward analysis determines splitting arity and drops unused components; Steensgaard & Marquard extend this to higher-order closures.

#### 3. Strictness & Duplication Hazards on Partially Static Constructors
In a call-by-value (strict) language, naively reducing selectors over partially static pairs breaks operational semantics in two ways:
1. **Termination / effect loss (discarding):**
   ```scheme
   (let ((z (cons static_e1 dyn_e2))) (car z))
   ;; Naive reduction -> static_e1   (WRONG if dyn_e2 diverges or has effects!)
   ```
2. **Work duplication (re-evaluating):**
   ```scheme
   (let ((z (cons static_e1 dyn_e2))) (+ (cdr z) (cdr z)))
   ;; Naive substitution -> (+ dyn_e2 dyn_e2)   (WRONG: computes dyn_e2 twice!)
   ```

#### 4. Similix's Safe Rewrite: `letd` + `redcps`
To keep the pair partially static *and* guarantee `dyn_e2` evaluates strictly once:
```scheme
;; Safe constructor prepass rewrite:
(cons static_e1 dyn_e2)  ==>  (letd ((y dyn_e2)) (cons static_e1 y))
```
where `y` is a residual variable (trivially copyable and droppable without altering work or termination).
- Without continuation-based reduction (`redcps`), wrapping `(cons ...)` inside `letd` would cause naive BTA to taint the whole expression as `D`.
- With `redcps` (see `pe-039` in [cps-redcps-and-higher-order-btis.md](./cps-redcps-and-higher-order-btis.md)), the outer consumer context `K` (such as `(car [])` or `(+ (cdr []) (cdr []))`) floats *inside* the `letd` body:
  ```scheme
  ;; Case 1 (discarding prevented):
  (letd ((y dyn_e2)) (car (cons static_e1 y)))  ==>  (letd ((y dyn_e2)) static_e1)

  ;; Case 2 (duplication prevented):
  (letd ((y dyn_e2)) (+ (cdr (cons static_e1 y)) (cdr (cons static_e1 y))))
  ==>  (letd ((y dyn_e2)) (+ y y))
  ```

### Failure Modes & Traps
- **All-or-nothing binding times on composites:** Treating pairs/structs as purely `S` or `D` forces interpreter environments and partially static ASTs to collapse into dynamic code.
- **Unsound selector reduction (`car(cons s d) -> s`):** Silently eliminates non-termination or side effects in `d` under call-by-value.
- **Unbound duplication (`cdr(cons s d)` used twice):** Copies `d` across residual uses, causing exponential runtime slowdown.
- **Inserting `letd` without `redcps`:** Re-taints the constructed pair as fully dynamic because standard direct-style BTA marks `letd` results dynamic.

### Modern Engineering Mapping
- **Scalar Replacement of Aggregates (SROA) & Escape Analysis:** LLVM SROA, HotSpot C2, and Graal Partial Escape Analysis split virtual objects into scalar SSA registers when allocation does not escape, preserving evaluation order of side-effecting field initializers.
- **ML Compilers (JAX PyTrees / PyTorch TorchDynamo):** Separates static container tree definitions (`treedef`) from dynamic tensor leaves (`leaves`), flattening structured arguments into flat kernel argument lists (arity raising).

---

## pe-051 — Rank #51 | Tier A | Score 79.0 — Explicit Static Knowledge Propagation (Positive & Negative) to Synthesize KMP

- **Citations:** Ch 12 §12.1, pp. 264–267, Jones, Gomard & Sestoft (1993), originating from Consel & Danvy (1989).
- **Rule:** When a residual program repeatedly re-examines dynamic inputs after branching on earlier comparisons, explicitly thread bounded static accumulators recording both confirmed equalities (**positive information**) and refuted equalities (**negative information**) so fallback shifts resolve completely at specialization time.

### Mechanics / Algorithms / Formalisms

#### 1. Why Naive Specialization Stays `O(m · n)`
In a naive string matcher `match(pattern, str)` with static `pattern` (length `m`) and dynamic `str` (length `n`):
- When `pattern[i]` mismatches `str[j]`, the naive matcher restarts at `pattern[0]` against `str[j - i + 1]`.
- Because `str` is dynamic, the partial evaluator forgets that `str[j-i .. j-1]` already matched `pattern[0 .. i-1]` and that `str[j] != pattern[i]`.
- Specializing the naive matcher simply unrolls the inner loop and still executes `O(m · n)` character comparisons at runtime.

#### 2. Threading Positive (`ff`) and Negative (`neg`) Static State
Refactor the matcher to carry two **bounded static** arguments alongside the current dynamic stream tail `d`:
1. **`ff` (positive info):** The prefix of `pattern` known to match the characters just consumed from `str`. Bounded because `ff` is always a proper prefix of static `pattern` (`|ff| < m`).
2. **`neg` (negative info):** The set of distinct characters from `pattern` already proven `!= (car d)` at the current cursor position. Bounded because `neg ⊆ alphabet(pattern)`.

```scheme
;; Static: pat (full pattern), p (remaining pattern), ff (matched prefix), neg (refuted chars for car d)
;; Dynamic: d (remaining input stream starting at current cursor)

(define (loop pat p ff neg d)
  (cond
    ((null? p) #t)                             ; Static win: full match
    ((null? d) #f)                             ; Dynamic EOF check
    ((member (car p) neg)                      ; STATIC! We already know (car d) != (car p)
     (shift pat ff neg d))                     ; Shift statically without touching (car d)!
    (else
     (if (equal? (car p) (car d))              ; Dynamic test emitted ONLY when unresolved
         (loop pat (cdr p) (append ff (list (car p))) '() (cdr d))
         (shift pat ff (cons (car p) neg) d)))))

;; shift advances static prefix ff against pat statically until a valid overlap is found;
;; every overlap comparison compares two STATIC characters from ff and pat!
```
When `mix` specializes `loop` for a fixed static pattern (e.g., `"aab"`):
- Every shift calculation over `ff` and `neg` runs at specialization time.
- Polyvariant memoization generates one residual function per reachable `(p, ff, neg)` state—producing the exact `O(n)` Knuth–Morris–Pratt failure automaton with zero redundant runtime re-checks against the mismatched character.

#### 3. Clarification on the Linear Speedup Bound
Synthesizing KMP (`O(n)`) from a naive matcher (`O(m · n)`) does **not** contradict partial evaluation's linear speedup theorem: for any fixed specialized residual program, `m = |pattern|` is a constant factor, so `O(m · n)` vs. `O(n)` is a constant-factor (`m×`) speedup per specialized pattern.

### Failure Modes & Traps
- **Positive info without negative info:** Tracking `ff` alone eliminates re-reading earlier characters, but still emits redundant runtime comparisons testing `(car d)` against the same character that just failed at the current position.
- **Unbounded static history:** Recording arbitrary dynamic indices or unbounded histories instead of bounding `ff` to prefixes of `pattern` and `neg` to subsets of `pattern`'s symbols causes infinite specialization loops.
- **Misstating complexity bounds:** Claiming partial evaluation achieves unbounded superlinear asymptotic improvement (for genuinely superlinear fusion/tupling, see `program-transformation-and-fusion`).

### Modern Engineering Mapping
- **Path-sensitive compiler optimization:** LLVM Correlated Value Propagation (CVP) / GVN-PRE threading branch-implied equalities and inequalities along CFG edges.
- **Protocol, parser & regex engines:** Compiling backtracking parsers or wire-protocol matchers into zero-backtrack DFAs by threading known lookahead facts.
- **Query predicate pushdown:** Tracking both satisfied and refuted filter predicates across decision trees and routing rules to prune redundant checks.

---

## pe-077 — Rank #77 | Tier A | Score 73.0 — Functional Self-Application Binding-Time Improvements: CPS Lookup and Split Environments

- **Citations:** Ch 5 §5.4, pp. 113–118, Jones, Gomard & Sestoft (1993).
- **Rule:** When engineering a self-applicable functional specializer, interpreter, or staged evaluator, combine two structural BTIs: (1) split environments into parallel static-name and dynamic-value lists `(vn, vv)`, and (2) convert dynamic-key lookups over static program definitions into continuation-passing static recursion (`generate`) so looked-up AST bodies stay static.

### Mechanics / Algorithms / Formalisms

#### 1. Why a Straightforward Functional Specializer Fails Self-Application
In the second Futamura projection (`mix(mix, int)`), the subject program is `mix` itself, its first argument `pgm = int` is static (`S`), and the worklist `pending` (containing function names `f` to specialize) is dynamic (`D`). Two binding-time bottlenecks ruin the generated compiler:

**Bottleneck A — Dynamic-Keyed Function Body Lookup:**
```scheme
;; Broken for self-application: f is D (from dynamic pending), pgm is S
(let* ((def (lookup-def f pgm))       ; D! Because f is D
       (params (def-params def))      ; D!
       (body   (def-body def)))       ; D! reduce cannot unpack int's AST!
  (reduce body ...))
```
Because `lookup-def` returns the body across a dynamic branch on `f`, BTA merges all possible function bodies into a single dynamic value `D`, preventing `mix` from compiling `int`.

**Bottleneck B — Single Association-List Environment:**
```scheme
;; Broken: env = ((x1 . v1) (x2 . v2) ...)
;; Under mix(mix, int), names x_i are S (from int) but values v_i are D (from source pgm).
;; Single alist forces env -> D, so variable lookups survive in the generated compiler!
```

#### 2. BTI Pair: CPS Lookup (`generate`) + Split `(vn, vv)` Environments

**Fix A — CPS Lookup (Functional "The Trick"):**
Push the specialization continuation *inside* the static traversal over `pgm`'s function definitions `defs`:
```scheme
;; generate traverses static defs; inside the matching branch,
;; (car defs) is STATIC, so params and body stay S!
(define (generate f vs defs pgm)
  (let ((def (car defs)))
    (if (equal? f (def-name def))                 ; Dynamic test on f, static def-name
        (reduce (def-body def)                    ; STATIC AST body!
                (def-params def)                  ; STATIC parameter names vn!
                vs                                ; DYNAMIC values vv
                pgm)
        (generate f vs (cdr defs) pgm))))         ; Static recursion over finite defs
```
Now `mix(mix, int)` unrolls `generate` over the fixed list of functions in `int` and emits a direct residual case dispatch whose arms have `reduce` completely specialized to each function body of `int`!

**Fix B — Split Parallel Environment `(vn, vv)`:**
Pass `vn` (static list of variable names) and `vv` (dynamic list of corresponding values) as two separate arguments to `reduce`:
```scheme
(define (reduce exp vn vv pgm)
  (cond
    ((var? exp) (lookup-var exp vn vv))           ; Static index resolution on vn!
    ...))

(define (lookup-var x vn vv)
  (if (equal? x (car vn))                         ; STATIC test -> fully folded!
      (car vv)                                    ; Direct positional residual access
      (lookup-var x (cdr vn) (cdr vv))))
```
During compiler generation (`mix(mix, int)`), every variable lookup inside `int` dissolves into direct positional projections on `vv`.

### Failure Modes & Traps
- **Returning AST nodes from dynamic-key lookup:** Returning `body` out of `lookup-def(f, pgm)` merges control flow and taints `body` to `D`, leaving an unspecialized interpreter loop inside the generated compiler.
- **Unified `(name . value)` environment:** Keeps symbol-table lookups alive in generated compilers and staged evaluators whenever values are dynamic.
- **Unbounded static definition list:** `defs` must be the static finite list of definitions in `pgm` so `generate` terminates statically.

### Modern Engineering Mapping
- **Compiler generators & staged evaluators (LMS, MetaOCaml, Truffle):** Splitting static compile-time symbol tables (`vn`) from dynamic runtime value slots (`vv`), and pushing code-generation continuations inside finite AST/IR tag switches so each handler specializes cleanly without boxing.
