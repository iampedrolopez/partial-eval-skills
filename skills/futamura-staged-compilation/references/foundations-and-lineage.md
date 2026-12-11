# Foundations, Cross-Paradigm Taxonomy & Lineage

> **Back to Skill:** [SKILL.md](../SKILL.md)  
> **Source Citation:** Neil D. Jones, Carsten K. Gomard, and Peter Sestoft, *Partial Evaluation and Automatic Program Generation* (Prentice Hall International, 1993; ISBN 0-13-020249-5), referencing work across paradigms including **Lars Ole Andersen**'s C-Mix (Ch 11), **Anders Bondorf**'s Similix, and **Torben Mogensen**'s Prolog/functional PE.  
> **Covered Items (5):** `pe-085`, `pe-096`, `pe-101`, `pe-103`, `pe-110`.

---

## `pe-085` — Rank #85 | Tier B | Score 69.0: Cross-Paradigm Specializer Taxonomy and the Seven Engineering Pillars of PE

- **Citations:** Ch 18 §18.2–18.3, pp. 368–372 — Jones, Gomard & Sestoft (1993).
- **Rule:** When architecting a specializer for a given host language, choose offline BTA (preferring near-linear constraint/type-inference BTA such as Henglein's, paired with automatic arity raising and CPS/continuation-based BTIs) when specialization speed and self-application dominate, and choose online PE when maximal precision or implementation simplicity without self-application dominates; never omit arity raising or BTIs on real imperative, OO, or higher-order code.

### Mechanics / Algorithms / Formalisms

1. **Cross-Paradigm Proven Landscape:**
   | Paradigm | Landmark Systems | Core Specializer Target |
   |---|---|---|
   | Imperative / C | Bulyonkov/Ershov, Gomard/Jones, Andersen's self-applicable **C-Mix** | Static control, pointers, arrays, structs, heap aliasing |
   | Functional / Lambda | Redfun, DIKU `mix`, Consel's Schism, Bondorf/Danvy's **Similix**, Mogensen, Weise et al. | Higher-order closures, partially static data, currying |
   | Term Rewriting / Refal | Turchin **Supercompilation** | Driving, generalization, deforestation/fusion |
   | Logic / Prolog | Sahlin, **Logimix** (distinguishing pure *partial deduction* from full side-effecting *partial evaluation*) | Unification, backtracking, non-logical built-ins |
   | Object-Oriented | Khoo/Sundaresh (via Schism), Steensgaard/Marquard | Inheritance resolution, virtual method-lookup elimination |

2. **The Seven Orthogonal Engineering Pillars:**
   ```text
   1. Polyvariant specialization    — specialize each function/block per distinct static state (parallelizable on shared memory)
   2. BTA formalism                 — atomic S/D -> domain projections -> PERs (Hunt/Sands) -> 0-CFA (Similix)
                                      -> polyvariant BTA (Rytz/Gengler) -> near-linear type-inference BTA (Gomard, Henglein)
   3. Automatic arity raising       — split partially static composite structs/tuples into scalar parameters (Romanenko, Mogensen, Steensgaard/Marquard)
   4. Call-unfolding control        — prevent infinite unfolding & expression duplication while exposing static opportunities
   5. Binding-time improvements     — notably CPS transformation and continuation-based reduction (Consel/Danvy, Bondorf)
   6. Speedup/reducedness diagnostics — measure static-overhead elimination and flag residualized static code
   7. Online vs. offline selection  — offline for self-application & speed; online for simplicity & maximal static precision (Ruf & Weise; Glück showed online self-application is theoretically possible but costly)
   ```

### Failure Modes & Traps

- **Conflating partial deduction with partial evaluation:** Pure declarative logic *partial deduction* breaks when applied to real Prolog containing cuts (`!`), `assert`/`retract`, `var/1`, or I/O side effects.
- **Ideological online-vs.-offline choice:** Ignoring the concrete engineering trade-off (offline wins on compile speed and self-application; online wins on static precision and simplicity when self-application is unneeded).
- **Skipping BTIs and arity raising:** Even sophisticated BTA cannot untangle artificial static-dynamic coupling or boxed records without CPS/continuation-based BTIs and automatic arity raising.

### Modern Engineering Mapping

- **Architecture decision matrix:** Graal/Truffle (OO devirtualization + partial escape analysis/arity raising), LLVM/MLIR (imperative pointer/constant specialization), Scala/MetaOCaml (type-based offline staging), and Datalog/Prolog query-plan specialization.

---

## `pe-096` — Rank #96 | Tier B | Score 66.0: Why Online Self-Application Fails: Tag Retention and "Crazy" Over-General Compilers

- **Citations:** Ch 7 §7.3, §7.3.1–7.3.2, pp. 153–155 — Jones, Gomard & Sestoft (1993).
- **Rule:** Never attempt to self-apply a purely online specializer without supplying explicit binding-time separation for the subject program's inputs; diagnose bloated generated compilers or generators by auditing for surviving value-vs.-code tag tests (`inVal`/`inExp`) and unnecessary polymorphism over which arguments are static.

### Mechanics / Algorithms / Formalisms

When an online partial evaluator `OnPE` (which tags every intermediate result at specialization time as either a concrete value `inVal(v)` or residual syntax `inExp(e)`) is self-applied to an interpreter `int`:
```text
mix_int  :=  [[OnPE]] [OnPE, int]
```
Operational tracing on an interpreter expression such as `(cons (car names) (car values))` exposes two structural pathologies (empirically measured by Andersen as **2–3× larger generated compilers** and **2–6× slower compilation** when switching an offline PE to online):

1. **Pathology 1 — Tag-Test Retention:**
   At compiler-generation time, `source` is not yet known, so `OnPE` cannot determine whether `(car names)` evaluates to `inVal(...)` or `inExp(...)`. Consequently, `OnPE`'s tag-dispatching helpers (`reduce-car`, `reduce-cons`) survive verbatim inside `mix_int`:
   ```scheme
   ;; Bloated online-generated compiler fragment (tag checks remain at compile time!):
   (reduce-cons (reduce-car (lookup 'names env))
                (reduce-car (lookup 'values env)))
   ```
   Compare this with offline two-level self-application (`pe-063`), where every tag check vanishes completely.

2. **Pathology 2 — Excessive Generality ("Crazy" Inverted Specialization):**
   Because the inner `OnPE` is never told that `source` is always static and `data` is always dynamic, `mix_int` retains extra code paths capable of specializing `int` to fixed runtime `data` with an *unknown* `source` program:
   ```text
   crazy  :=  [[mix_int]] [unknown_source, fixed_data]
   [[crazy]] source  =  [[int]] [source, fixed_data]  =  [[source]] fixed_data
   ```
   Paying size and runtime overhead to support this inverted "crazy" compilation mode—which nobody wants from a compiler—degrades every normal compilation.

### Failure Modes & Traps

- **Residualized tag dispatchers:** Leaving `reduce-car`/`reduce-cons` or `is_concrete`/`is_symbolic` case splits inside a generated compiler because input binding times were not fixed beforehand.
- **Unwanted argument-role polymorphism:** Generating a bloated generalizer capable of inverting static/dynamic roles instead of a lean compiler specialized to fixed `source = Static, data = Dynamic`.

### Modern Engineering Mapping

- **Tracing tracers in Python/ML:** Explains why naively meta-compiling or tracing a dynamic tracer/symbolic engine (e.g., tracing JAX/PyTorch proxy tracers or self-hosting an unannotated meta-evaluator) causes severe IR explosion and surviving proxy/tag checks unless staging boundaries are declared explicitly.

---

## `pe-101` — Rank #101 | Tier C | Score 56.0: Choosing Semantic Formalisms: Executable Interpreters vs. Rule-Based & Axiomatic Semantics

- **Citations:** Ch 3 §3.1 (3.1.1), p. 38 — Jones, Gomard & Sestoft (1993).
- **Rule:** When specifying a language or DSL, choose an executable definitional interpreter when rapid prototyping and automatic compiler generation via partial evaluation are primary; choose rule-based operational semantics (SOS / Natural Semantics) when formal proof, non-determinism, or concurrent process communication is primary; avoid expecting axiomatic or algebraic specifications to yield efficient compilers automatically.

### Mechanics / Algorithms / Formalisms

Four semantic formalisms trade off mathematical abstraction against direct executability and compiler-generation leverage:

| Formalism | Representation | Strengths | Limitations |
|---|---|---|---|
| **Definitional Interpreter** (Concrete Operational) | Executable host program `int(p, d)` | Immediately runnable; directly yields compilers via PE/Futamura projections | Risks leaking host sequential execution-order assumptions |
| **Plotkin's SOS** (Small-Step Operational) | Inference rules `<e, s> -> <e', s'>` | Compact, machine-independent, excels at concurrency & non-determinism | Not directly fast to execute; needs translation for efficient compilation |
| **Kahn's Natural Semantics** (Big-Step) | Inference rules `rho |- e => v` | Clean structural induction for type-soundness & compiler-correctness proofs | Harder to model non-termination and fine-grained interleaving |
| **Axiomatic / Algebraic** (Hoare logic, equational specs) | Pre/post-conditions & equational laws | Best for program verification and abstract data-type invariants | Hardest to automate into efficient compilers |

### Failure Modes & Traps

- **Accidental sequentialization:** Encoding host-language evaluation order into a definitional interpreter when specifying a concurrent, parallel, or non-deterministic language.
- **Expecting free compilation from abstract specs:** Authoring an SOS or axiomatic specification and expecting off-the-shelf high-speed execution without building an intermediate compilation or interpreter lowering layer.

### Modern Engineering Mapping

- **Language & protocol design:** Choosing between executable reference interpreters (WebAssembly spec interpreter, Truffle ASTs) vs. formal semantic rule frameworks (PLT Redex, K Framework, Coq/Ott SOS rules) for smart-contract VMs, DSLs, and network protocols.

---

## `pe-103` — Rank #103 | Tier C | Score 53.0: Acceptable Programming Systems, Homomorphic Representation, and Efficient `s-m-n`

- **Citations:** Ch 16 §16.1, pp. 335–337 — Jones, Gomard & Sestoft (1993).
- **Rule:** When designing metaprogramming systems, DSLs, or self-applicable transformers, represent program IRs natively in the host's structured algebraic/list data domain `D` rather than flat serialized encodings, and engineer `s-m-n` specialization as an efficiency-driven optimization pass rather than syntactic closure wrapping; avoid multi-layer serialization towers in self-interpreters.

### Mechanics / Algorithms / Formalisms

1. **Rogers's Axioms Mapped to Language Engineering:**
   In computability theory, an *acceptable programming system* `{phi_p}` satisfies three axioms that map 1-to-1 onto practical metaprogramming primitives:
   ```text
   Axiom 1 — Completeness       <-->  Turing-complete host language L
   Axiom 2 — Universal Function <-->  Self- / meta-circular interpreter:  phi_u(p, x) = phi_p(x)
   Axiom 3 — Kleene s-m-n       <-->  Mix equation:  phi_p(x, y) = phi_{phi_mix(p, x)}(y)
   ```
   Computability theory proves `s-m-n` via a trivial constant-prepending encoding with zero speedup; **partial evaluation** is the engineering discipline of constructing *efficient* realizations of `s-m-n`.

2. **Homomorphic Code-as-Data over Structured Domain `D`:**
   Classical recursion theory encodes syntax as Gödel numbers (`Nat`), incurring exponential arithmetic overhead for every syntax operation. Representing programs homomorphically inside the host's native structured domain `D` (algebraic datatypes / S-expressions / typed ASTs) gives `O(1)` node construction and structural pattern matching, making self-interpreters and specializers fast enough to self-apply.

### Failure Modes & Traps

- **Trivial `s-m-n` wrappers:** Implementing `specialize(p, a)` as `lambda y. p(a, y)` satisfies the `s-m-n` equation while delivering zero speedup or net closure-call slowdown.
- **Modern Gödel numbering:** Representing program IRs as flat strings, opaque byte blobs, or serialized JSON across metaprogramming stages forces repeated lexing/parsing/encoding overhead at every step.

### Modern Engineering Mapping

- **Homoiconic & AST-native platforms:** Lisp/Racket syntax objects, MLIR dialects, LLVM IR, Graal ASTs, and WebAssembly typed IRs dramatically outperform string-templated code generation for multi-stage metaprogramming.

---

## `pe-110` — Rank #110 | Tier C | Score 36.0: Historical Lineage of Partial Evaluation: From `s-m-n` to Practical Self-Application

- **Citations:** Ch 18 §18.1, pp. 366–368 — Jones, Gomard & Sestoft (1993).
- **Rule:** When citing or tracing foundational partial-evaluation concepts (or explaining why offline BTA unlocked practical compiler generation), attribute `s-m-n` to Kleene (1952), projections 1–2 to Futamura (1971), projection 3 (`cogen`) to Beckman et al. / Turchin, "mixed computation" and the name "Futamura projections" to Ershov, and the first working self-applicable `mix` via BTA to Jones, Sestoft & Søndergaard (1984).

### Mechanics / Algorithms / Formalisms

**Canonical Chronology (1952–1993):**
```text
1952  Stephen C. Kleene            — Proves the s-m-n theorem (theoretical foundation of specialization).
1964  L. A. Lombardi               — Coins "partial evaluation" for incremental computation in Lisp.
1971  Yoshihiko Futamura           — Formulates the 1st (compilation) and 2nd (compiler generation) projections.
1975  Beckman et al. (Redfun) &    — Independently identify the 3rd projection (double self-application -> cogen).
1970s Valentin Turchin (Refal)
1977+ Andrei P. Ershov             — Coins "mixed computation", "generating extension", and "Futamura projections".
1984  Jones, Sestoft & Søndergaard — Build the first practical self-applicable partial evaluator (`mix` at DIKU),
                                     solving the 13-year self-application barrier via offline Binding-Time Analysis (BTA).
1987  PEMC Workshop (Gammel Avernæs) — Consolidates the international partial evaluation & mixed computation field.
1991+ ACM SIGPLAN PEPM             — Establishes the dedicated Partial Evaluation & Program Manipulation conference series.
1993  Jones, Gomard & Sestoft      — Publish *Partial Evaluation and Automatic Program Generation* (with Andersen & Mogensen).
```

### Failure Modes & Traps

- **Misattributing the 3rd projection:** Crediting Futamura's 1971 paper alone with all three projections (Futamura 1971 stated projections 1 and 2; Beckman et al. and Turchin independently recognized projection 3).
- **Overlooking the 13-year BTA gap (1971–1984):** Treating self-application as an automatic corollary of `s-m-n` misses the core systems lesson: without offline BTA, online self-application exploded in time and compiler size (`pe-096`).

### Modern Engineering Mapping

- **Intellectual lineage for modern runtimes:** Directly anchors the pedigree of GraalVM/Truffle, PyPy/RPython, LuaJIT, MetaOCaml, LMS, and ongoing ACM SIGPLAN PEPM research in staged compilation and interpreter-to-JIT generation.
