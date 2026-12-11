# Logic Programming Partial Evaluation: Prolog & Logimix

> **Back to skill**: [SKILL.md](../SKILL.md)
> **Source**: **Torben Mogensen**, Chapter 9: *Partial Evaluation for Prolog* (pp. 192–203), in Jones, Neil D., Carsten K. Gomard, and Peter Sestoft (1993), *Partial Evaluation and Automatic Program Generation* (Prentice Hall International, ISBN 0-13-020249-5).
> **Covered items**: `pe-089` (B), `pe-090` (B), `pe-099` (B), `pe-102` (C).

---

## `pe-089` — Rank #89 | Tier B | Score 66.0 — Dual-Engine Architecture: Ground-Program / Non-Ground-Value Representation in Logimix

- **Citations**: Ch 9 Intro & §9.2 (9.2.1–9.2.2), pp. 194–197 — Torben Mogensen (in Jones, Gomard & Sestoft, 1993).

### Rule
When building a self-applicable specializer for a logic or meta-programmable language:
1. Pass the subject program explicitly as a **ground term parameter** (never store subject clauses in a mutable global database).
2. Keep runtime data values **non-ground** so unification and backtracking delegate natively to the host engine.
3. Split the system into two cooperating engines: a **nondeterministic meta-circular static interpreter** (which may fail or backtrack over multiple solutions) and a **deterministic dynamic specializer** (which must always succeed with exactly one residual goal).

### Mechanics / Algorithms / Formalisms
**Representation Trade-Off Matrix (Ch 9 Design Evolution)**:

| Representation | Program Encoding | Runtime Values | Self-Applicable? | Performance |
| :--- | :--- | :--- | :--- | :--- |
| Fujita & Furukawa | Global Prolog DB | Non-ground | **Broken** (DB scope collision) | Fast |
| Fuller / Bondorf et al. | Ground term | Ground (meta-unification) | Yes | Slow & bloated compilers |
| **Logimix (Mogensen)** | **Ground term param** | **Non-ground (native unification)** | **Yes** | **Fast & compact** |

**Dual-Engine Contract**:
```prolog
%% 1. Static interpreter (nondeterministic: 0, 1, or N solutions via backtracking)
%%    Evaluates static goals against explicit ground program Prog.
eval_static(Goal, Prog, SubstIn, SubstOut).

%% 2. Dynamic specializer (deterministic: ALWAYS succeeds with exactly 1 ResidualGoal)
%%    Specializes dynamic goals; collects all static solutions via findall/bagof
%%    and combines their specialized continuations into a residual disjunction ( ; ).
spec_goal(Goal, Prog, SubstIn, ResidualGoal).
```
Note: Cut (`!`) is excluded from native meta-circular delegation because host choice-point pruning crosses interpreter boundaries unsoundly; structured conditionals (`-> ;` and `if/3`) replace arbitrary cuts.

### Failure Modes & Traps
- **Global clause-database contamination**: Placing the subject program in Prolog's global database makes the running specializer and the specializer-being-specialized share clause space during self-application (2nd/3rd Futamura projection), causing name/scope collisions.
- **Ground-encoding runtime variables**: Simulating unification in meta-level Prolog preserves purity but produces huge, slow generated compilers.
- **Meta-circular cut (`!`)**: Executing a subject cut via host `!` prunes choice points belonging to the interpreter/specializer itself rather than the subject predicate.

### Modern Engineering Mapping
- **Staged interpreters & rule-engine compilers (Graal/Truffle, MetaOCaml, Datalog/OPA compilers)**: Treat the subject AST/rulebase as immutable input data passed explicitly, while delegating low-level matching/search primitives to host runtime machinery and strictly separating compile-time search from deterministic code emission.

---

## `pe-090` — Rank #90 | Tier B | Score 66.0 — Four-Component Logic BTA, Forward-Only Unification & Unification Chain Folding

- **Citations**: Ch 9 §9.2 (9.2.2–9.2.3), pp. 197–201 — Torben Mogensen (in Jones, Gomard & Sestoft, 1993).

### Rule
When specializing unification-based languages with side effects and meta-logical predicates (`var/1`, `nonvar/1`):
1. Run a **four-component BTA**: dependency analysis, groundness analysis, determinacy analysis, and side-effect analysis.
2. Enforce **forward-only static binding propagation** (forbid backwards unification from later goals into earlier static variables).
3. Reclassify a static variable unified with a dynamic variable as dynamic **only when groundness cannot be proven**.
4. Preserve exact conditional semantics between committed-choice `(G1 -> G2 ; G3)` and multi-solution `if(G1, G2, G3)`.
5. Run a semantics-preserving **post-specialization forward-unification folding pass** to collapse intermediate variable chains.

### Mechanics / Algorithms / Formalisms
**Four-Component Logic BTA**:
1. **Dependency Analysis**: Tracks data/unification flow between variables and predicate arguments.
2. **Groundness Analysis**: Proves whether a static variable `S` is guaranteed ground (contains no unbound logic variables).
   - If `S` is **provably ground** and unified with dynamic `D` (`D = S`), `S` stays static (binding flows only from `S` into residual `D = <ground-value>`).
   - If `S` **may be non-ground** and unified with `D`, `S` must be reclassified dynamic (otherwise `D` could instantiate subterms inside `S`).
3. **Determinacy Analysis**: Marks static goals with superscript `1` (at-most-one solution, `G^1`) vs. potentially multiple solutions (`G^*`), dramatically simplifying self-application by avoiding unnecessary `findall`/disjunction machinery on deterministic static subgoals.
4. **Side-Effect Analysis**: Forces any goal that performs I/O, asserts/retracts, or invokes meta-logical tests on dynamic terms to be dynamic.

**Specialization Judgments ($\sigma \vdash G \to G'$ calling static $\sigma \vdash G \Rightarrow \sigma_1, \dots, \sigma_n$)**:
```text
Static conjunction (G1 static, G2 dynamic):
  If  σ ⊢ G1 => [σ_1, ..., σ_n]   and   ∀i: σ_i ⊢ G2 -> G2'_i
  Then σ ⊢ (G1, G2) -> (G2'_1 ; G2'_2 ; ... ; G2'_n)     (or fail if n = 0)

Committed choice (G1 static -> G2 ; G3):
  If  σ ⊢ G1 => [σ_1, σ_2, ...] (non-empty)  ==>  specialize G2 under FIRST σ_1 ONLY!
  If  σ ⊢ G1 => []                           ==>  specialize G3 under σ

Soft-cut / multi-solution if(G1, G2, G3):
  If  σ ⊢ G1 => [σ_1, ..., σ_n] (n >= 1)     ==>  specialize G2 under ALL σ_1..σ_n (disjunction)
  If  σ ⊢ G1 => []                           ==>  specialize G3 under σ
```

**Post-Pass Forward-Unification Chain Folding**:
```prolog
%% Before post-pass (residual code from unfolding):
X = [A | B], B = [C | D], D = [], process(X).

%% After semantics-preserving forward-unification folding:
process([A, C]).
```
Forward-only propagation guarantees that at every program point, static variables are neither more nor less instantiated than during standard left-to-right execution, preserving meta-logical predicates like `var/1`.

### Failure Modes & Traps
- **Backwards unification**: Propagating bindings from later goals backwards into earlier static variables changes what `var(X)` observes at runtime, silently breaking soundness.
- **Coarse static-dynamic unification**: Marking every `S = D` dynamic loses crucial specialization (e.g., `S1` bound ground by `first(R, S1)` in regex compilation); conversely, treating non-ground `S` unified with `D` as static is unsound.
- **Conflating `-> ;` with `if/3`**: Dropping `σ_2..σ_n` on `if/3` loses valid solutions; keeping `σ_2..σ_n` on `(G1 -> G2 ; G3)` introduces spurious backtracking solutions.
- **Omitting unification-chain folding**: Unfolded residual logic code accumulates long intermediate variable chains (`X=[A|B], B=[C|D]...`) that cause heavy runtime allocation and matching overhead.

### Modern Engineering Mapping
- **Mode & groundness analyzers (Mercury, Curry)**: Static determinism (`det`, `semidet`, `multi`, `nondet`) and groundness modes drive zero-overhead compilation.
- **Pattern-match & query-plan compilers (SQL/Datalog/Rust match lowering)**: Collapse intermediate binding/destructuring chains in post-lowering passes while preserving short-circuit vs. set-valued conditional semantics.

---

## `pe-099` — Rank #99 | Tier B | Score 59.0 — Self-Application Bottlenecks & Conjunction-Parenthesization Binding Barriers in Logic PE

- **Citations**: Ch 9 §9.3, pp. 200–202 — Torben Mogensen (in Jones, Gomard & Sestoft, 1993).

### Rule
When writing subject code for a logic specializer, avoid left-nested dynamic conjunctions `((s1, d), s2)` and dynamic predicates that must export static bindings to subsequent caller goals. When building the specializer itself, **thread trailing goals as a continuation parameter** (or return `(residual_goal, static_bindings)` pairs) to break parenthesization barriers, and minimize dynamic post-processing passes if self-application speed matters.

### Mechanics / Algorithms / Formalisms
**The Conjunction-Parenthesization Binding Barrier**:
Because standard single-goal specialization has signature $\sigma \vdash G \to G'$ (returning only residual syntax, not an updated static substitution):

```text
Right-nested (WORKS):  (s1, (d, s2))
  1. s1 runs statically -> produces static bindings σ_1
  2. (d, s2) specializes under σ_1 -> d emits residual d', s2 STILL sees σ_1!

Left-nested (BROKEN):  ((s1, d), s2)
  1. (s1, d) is classified dynamic overall (contains d) -> returns ONLY residual goal d'
  2. s1's static bindings σ_1 are TRAPPED inside (s1, d) and NEVER reach s2!
```
Unfolding a dynamic predicate call `p(X)` whose body is `(s1, d)` acts identically to implicit parentheses `((s1, d), s2)`—blocking `s1`'s static bindings from propagating to goals after `p(X)`.

**Two Structural Fixes in the Specializer**:
1. **Continuation-Passing Goal Specialization**: Pass the remaining conjunction `Rest` as an explicit continuation parameter so `s1` extends `σ` before specializing `d` and `Rest`:
   ```prolog
   spec_goal((G1, G2), Cont, Prog, Subst, Res) :-
       spec_goal(G1, (G2, Cont), Prog, Subst, Res).
   ```
2. **Pair-List Return Lifting**: Return `[(ResGoal_1, Subst_1), ...]` from every goal specialization so outer conjunctions receive exported static bindings.

**Empirical Self-Application Bottleneck (SICStus Prolog Benchmarks, Sec 9.3)**:
- Interpreting `sint` vs. specialized target: **13.7x** speedup (strong 1st Futamura projection).
- Generated compiler vs. specializer: **1.78x** speedup.
- `cogen` on `sint`: **1.35x**; `cogen` on `mix`: **1.14x**.
- **Root cause**: Unification-chain folding is a completely dynamic post-process, and static-value equality checks inside the specializer turn dynamic during self-application, dominating compilation runtime.

### Failure Modes & Traps
- **Left-associated conjunctions `((s1, d), s2)`**: Silently block static binding flow from `s1` to `s2`, leaving `s2` unspecialized.
- **Dynamic wrapper predicates hiding static setup**: Calling a residualized helper that computes static metadata prevents callers from seeing those bindings without CPS threading.
- **Heavy dynamic post-passes in self-applicable compilers**: Putting major optimization work into an unspecialized post-pass caps 2nd/3rd Futamura projection speedups.

### Modern Engineering Mapping
- **ANF / CPS normalization in compilers**: Flattening nested block scopes into linear right-nested continuations ensures constant propagation and value numbering flow cleanly across sub-blocks.
- **Metaprogramming compile-time budgets**: Moving optimizations from unspecialized post-passes into binding-time-aware staged generation prevents macro/JIT compile-time bottlenecks.

---

## `pe-102` — Rank #102 | Tier C | Score 56.0 — Why Unbound Prolog Execution Is Not Partial Evaluation & Static-Proxy BTA Tricks

- **Citations**: Ch 9 Intro & §9.1, pp. 192–196, 198 — Torben Mogensen (in Jones, Gomard & Sestoft, 1993).

### Rule
Never treat running a Prolog/logic engine with unbound variables as partial evaluation—use a binding-time-guided specializer with explicit static/dynamic separation and polyvariant predicate renaming. When a dynamic input would otherwise taint a static lookup table or transition predicate, apply the **static-proxy variable trick**: generate a static candidate `S1` first, unify `S = S1`, and pass `S1` (not `S`) to downstream static predicates.

### Mechanics / Algorithms / Formalisms
**Why Naive Unbound Execution Fails as Partial Evaluation**:
1. **Divergence**: Insufficiently instantiated queries frequently loop infinitely under standard SLD resolution.
2. **Wrong artifact**: Even when terminating, Prolog yields answer substitutions, not a specialized residual program.
3. **Meta-logical unsoundness (`var/1`)**:
   ```prolog
   p(X, Y) :- var(X), !, Y = 1.
   p(X, Y) :- Y = 2.
   %% Naive run with unbound X (standing for unknown runtime input):
   %%   var(X) SUCCEEDS -> returns Y = 1!
   %% Actual runtime call p(7, Y):
   %%   var(7) FAILS -> returns Y = 2!  (SILENT SEMANTIC CORRUPTION)
   ```
   Cuts (`!`) and negation-by-failure (`\+`) fail analogously when evaluated with under-instantiated dynamic inputs.

**Static-Proxy Variable BTI Trick (Regex-to-DFA Compilation Example)**:
```prolog
%% BAD: Dynamic input symbol S flows directly into static lookup first/2 & next/3,
%% tainting R1 dynamic and preventing DFA state compilation!
generate(R, [S | Rest]) :-
    first(R, S),
    next(R, S, R1),
    generate(R1, Rest).

%% GOOD: Introduce static proxy S1 (bound ground by first/2), then unify S = S1!
%% Because S1 is provably ground (pe-090), unifying S = S1 keeps S1 static,
%% allowing next(R, S1, R1) to evaluate statically and compile the regex into
%% a 4-state DFA (generate_0 .. generate_3) via polyvariant predicate renaming!
generate(R, [S | Rest]) :-
    first(R, S1),       % static: binds S1 to concrete ground char from regex R
    S = S1,             % dynamic guard emitted as residual matching
    next(R, S1, R1),    % static: computes next regex state R1
    generate(R1, Rest). % polyvariant specialization on static state R1
```
**Polyvariant Predicate Renaming**: Renaming specialized predicates by their static arguments (`generate_0(Rest)`, `generate_1(Rest)`, ...) drops the static argument from clause heads altogether—shrinking residual clauses and eliminating runtime head-unification overhead.

### Failure Modes & Traps
- **Evaluating `var(X)`, `\+ G`, or `!` with unbound placeholders**: Produces answers that contradict concrete runtime calls.
- **Direct dynamic lookup taint**: Passing dynamic `S` straight into `first(R, S)` collapses the entire transition table to dynamic, preventing DFA generation.
- **Skipping predicate renaming**: Retaining static regex terms in clause heads wastes runtime unification work even when clauses are specialized.

### Modern Engineering Mapping
- **Datalog/Prolog query-plan compilers & regex-to-DFA generators**: Enumerate static transition keys (the logic analogue of "The Trick" / bounded static variation) to compile interpreters into tight state machines.
- **SQL / GraphQL / Policy-engine partial evaluators (OPA/Rego)**: Meta-predicates (`IS NULL`, type reflection, negation-as-failure) must never be evaluated early on unknown dynamic inputs.
