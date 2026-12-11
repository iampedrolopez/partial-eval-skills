# Futamura Projections, Direct `gex`/`cogen` & Typed Staging

> **Back to Skill:** [SKILL.md](../SKILL.md)  
> **Source Citation:** Neil D. Jones, Carsten K. Gomard, and Peter Sestoft, *Partial Evaluation and Automatic Program Generation* (Prentice Hall International, 1993; ISBN 0-13-020249-5), with Chapter 11 authored by **Lars Ole Andersen** (DIKU, University of Copenhagen).  
> **Covered Items (6):** `pe-004`, `pe-031`, `pe-033`, `pe-045`, `pe-063`, `pe-078`.

---

## `pe-004` — Rank #4 | Tier S | Score 100.0: Equational Mix Contract, Binding-Time Engineering & the Kleene `s-m-n` Triviality Trap

- **Citations:** Preface & Ch 1 §1.1 (1.1.1–1.1.2), pp. x, 1–4; Ch 4 §4.2, pp. 69–73 — Jones, Gomard & Sestoft (1993).
- **Rule:** Specify and test the exact equational mix contract `[[p]]_S [in1, in2] = [[ [[mix]]_L [p, in1] ]]_T in2` over both terminating and diverging inputs, AND pair every functional-equivalence test with structural/cost assertions proving that static dispatch and static loops were eliminated—never accept a Kleene-style currying wrapper that passes correctness tests with zero speedup.

### Mechanics / Algorithms / Formalisms

Let `[[p]]_X d` denote the partial semantic function obtained by running program `p` written in language `X` on input `d`, where equality `=` is Kleene strong equality (either both sides diverge, or both terminate with the same value).

1. **General Mix Correctness Equation (arbitrary subject `S`, implementation `L`, target `T`):**
   ```text
   [[p]]_S [in1, in2]  =  [[ [[mix]]_L [p, in1] ]]_T in2
   ```
   where `p_in1 = [[mix]]_L [p, in1]` is the *residual program* specialized to static input `in1`.

2. **Self-Applicable Closure Specialization (`S = L = T`):**
   ```text
   [[p]]_L [d1, d2]  =  [[ [[mix]]_L [p, d1] ]]_L d2
   ```
   Keeping `S = L` allows `mix` to be passed as its own first argument; keeping `T` separate (e.g., bytecode or machine code) is valid for 1st-projection speedups but prevents direct self-application unless `mix` is also expressible in or bootstrapped across `T`.

3. **Uniform Data/Program Domain (Homoiconic First-Order AST Domain):**
   ```text
   D = Atom + D*
   ```
   Representing both programs and runtime data inside a single structured algebraic domain `D` (S-expressions or uniform AST nodes) avoids parse/unparse friction when treating programs as data.

4. **The Kleene `s-m-n` Triviality Trap (Correctness != Speedup):**
   Kleene's recursion-theoretic `s-m-n` theorem guarantees existence of a total computable function `s_1^1(p, in1)` satisfying the mix equation, typically constructed by prepending a constant assignment:
   ```text
   trivial_mix(p, in1)  :=  "lambda in2. run(p, in1, in2)"   // 100% semantically correct, 0% speedup!
   ```
   Practical specialization requires **binding-time engineering**: evaluating static computations and eliminating static control flow (syntax traversal, opcode dispatch, static loops) at specialization time so only genuinely dynamic operations remain in `p_in1`.

### Failure Modes & Traps

- **Divergence mismatch:** Making a non-terminating subject program terminate (e.g., discarding an infinite loop whose result looks unused in a strict language) or causing specialization itself to diverge on an untaken branch.
- **Closure-wrapping illusion:** Confusing mathematical currying (`lambda in2. p(in1, in2)`) with specialization; functional unit tests pass while runtime latency is unchanged or slightly worse.
- **Fragile program-as-data encoding:** Serializing programs as raw strings instead of a uniform domain `D` makes structural transformation brittle and slow.
- **Target-language self-application deadlock:** Emitting low-level machine code directly from `mix` without maintaining an `S = L` pipeline breaks direct 2nd/3rd Futamura self-application.

### Modern Engineering Mapping

- **Multi-stage programming & JITs:** MetaOCaml, Scala 3 staging, LMS, Graal/Truffle specialization guards, and ahead-of-time config/policy compilers.
- **Verification practice:** Testing SQL query compilers, template engines, and JITs with *dual oracles*—(a) differential input/output equivalence against the reference interpreter, plus (b) IR/bytecode inspection asserting that AST-walking loops and opcode `switch` statements are absent from the generated artifact.
- **Staged AI/agent pipelines:** Compiling static prompt templates, tool schemas, and deterministic workflow graphs into specialized executors rather than re-interpreting them per request.

---

## `pe-031` — Rank #31 | Tier S | Score 89.0: Direct Generating Extensions (`gex`) vs. Self-Application in Typed Languages

- **Citations:** Ch 5 §5.8, pp. 125–126 — Jones, Gomard & Sestoft (1993).
- **Rule:** When building a compiler generator or program-generator framework in a strongly typed host language (Rust, Haskell, Scala, ML, TypeScript, C), hand-code a direct `cogen`/`gex` translator from two-level annotated programs to generating extensions rather than forcing full self-application of a universal `mix` through a rigid type system.

### Mechanics / Algorithms / Formalisms

1. **Generating Extension Equation:**
   For any subject program `pgm`, its generating extension `pgm_gen` maps static input `in1` directly to the specialized residual program:
   ```text
   [[ [[pgm_gen]] in1 ]] in2  =  [[pgm]] [in1, in2]
   ```
   Conceptually, `pgm_gen` can be obtained either by self-applying a specializer (`[[mix]] [mix, pgm_a]`) or directly by applying a handwritten compiler generator `cogen` (`[[cogen]] pgm_a`).

2. **Romanenko's Syntax-Directed `gex` Translation (Book Fig. 5.11):**
   Given a two-level annotated expression `e` (where static operations carry subscript `s` and dynamic code-generating operations carry subscript `d`), `gex` leaves static constructs directly executable and rewrites dynamic constructs into syntax-constructing code:
   ```text
   gex(x)                 = x                                 // both static and dynamic vars
   gex(quote_s c)         = quote c                           // static constant
   gex(lift e)            = list('quote, gex(e))              // promote static value to residual literal
   gex(op_s e1 ... en)    = op gex(e1) ... gex(en)            // execute at stage 1
   gex(op_d e1 ... en)    = list('op, gex(e1), ..., gex(en))  // emit residual syntax for stage 2
   gex(if_s e1 e2 e3)     = if gex(e1) then gex(e2) else gex(e3)
   gex(if_d e1 e2 e3)     = list('if, gex(e1), gex(e2), gex(e3))
   gex(call_s f e1..en)   = f(gex(e1), ..., gex(en))          // static helper call
   gex(call_d f s_args d_args) =
                            memoize_and_emit_call(f, gex(s_args), gex(d_args))
   ```
   Notice that `gex` itself is tiny, purely syntax-directed, and preserves the host's native static types for every stage-1 expression without ever wrapping values in a universal `Value` tag.

3. **Holst & Launchbury's Cogen Approach:**
   In strongly typed languages, writing `cogen` directly via `gex` avoids the universal-datatype bottleneck of self-applicable `mix` while still producing native-speed generating extensions (`pgm_gen`) equivalent to 2nd Futamura compilers.

### Failure Modes & Traps

- **Universal-type encoding penalty:** Forcing `mix(mix, int)` inside a strongly typed language forces all static values into a single tagged sum type, polluting generated compilers with tag/untag overhead.
- **Quotation-level off-by-one bugs:** Forgetting to double-quote constructors inside `gex` (e.g., emitting `(list 'if ...)` when generating code that itself must emit `(list 'if ...)`) causes premature evaluation instead of residual syntax generation.

### Modern Engineering Mapping

- **Staged compiler frameworks:** Scala LMS (Lightweight Modular Staging), MetaOCaml, BuildIt (C++), Terra (Lua/LLVM), and Tempo/C-Mix cogen pipelines—all directly translate two-level annotated programs into typed code generators without self-applying a universal partial evaluator.

---

## `pe-033` — Rank #33 | Tier S | Score 89.0: The Three Futamura Projections, Generated Compiler Structure & Empirical Speedups

- **Citations:** Preface & Ch 1 §1.5 (1.5.1–1.5.4), pp. xi, 13–14; Ch 4 §4.3, pp. 73–76; Ch 4 §4.6, §4.7, §4.10, pp. 86–91, 97 — Jones, Gomard & Sestoft (1993).
- **Rule:** Use the 1st Futamura projection to compile source programs directly from a clean binding-time-separated interpreter; whenever that interpreter will compile many source programs, apply the 2nd projection (`compiler`) or 3rd projection (`cogen`) for an ~8×–10× compile-time speedup, keeping `mix` inside the `S = L` subset and keeping `int` + its division `div_int` static.

### Mechanics / Algorithms / Formalisms

Assume `int` is an `S`-interpreter written in `L` (`[[int]]_L [source, d] = [[source]]_S d`), and `mix` is a self-applicable partial evaluator written in `L` that specializes `L`-programs (`S_mix = L`; output target `T` may equal `L` or a lower-level language for final targets).

1. **First Futamura Projection — Compilation:**
   ```text
   target  :=  [[mix]]_L [int, source]
   Verify: [[target]]_T d  =  [[ [[mix]]_L [int, source] ]]_T d
                           =  [[int]]_L [source, d]
                           =  [[source]]_S d
   ```
   Eliminates instruction fetch, AST/program-counter walking, and opcode dispatch. In the Ch 4 Post Turing-machine interpreter (`Q`, `Qtail`, `Instruction` static; `Left`, `Right` tape halves dynamic), residual code retains only tape manipulations and conditional jumps (~8× faster).

2. **Second Futamura Projection — Compiler Generation:**
   ```text
   compiler  :=  [[mix]]_L [mix, int]
   Verify: [[ [[compiler]]_L source ]]_L d
           =  [[ [[ [[mix]]_L [mix, int] ]]_L source ]]_L d
           =  [[ [[mix]]_L [int, source] ]]_L d
           =  [[target]]_L d  =  [[source]]_S d
   ```
   Crucially, `mix`'s division argument `div_int` must be bound statically alongside `int` while the initial static store `vs0` remains dynamic. Structurally, the generated `compiler` is a stand-alone CFG/recursive-descent compiler whose `pending`/`marked` worklist serves simultaneously as traversal stack and label symbol table.

3. **Third Futamura Projection — Compiler-Generator (`cogen`) Generation:**
   ```text
   cogen  :=  [[mix]]_L [mix, mix]
   Verify: [[cogen]]_L int  =  [[ [[mix]]_L [mix, mix] ]]_L int
                            =  [[mix]]_L [mix, int]  =  compiler
   Fixed point: [[cogen]]_L mix  =  cogen
   Full chain:  [[p]] [in1, in2]  =  [[ [[ [[cogen]] p ]] in1 ]] in2
   ```

4. **Empirical Speedup & Code-Growth Benchmarks (Ch 4, 65-line Flowchart `mix`):**
   - **1st projection** (`target` vs. `int`): ~8× runtime speedup by eliminating interpreter dispatch.
   - **2nd projection** (`[[compiler]] source` vs. `[[mix]] [int, source]`): **~8.3×–9.7× faster compilation** at only **~1.75×–1.94× code size growth**.
   - **3rd projection** (`[[cogen]] int` vs. `[[mix]] [mix, int]`): comparable **~8–10× faster compiler generation**.

### Failure Modes & Traps

- **Breaking `S = L` language closure:** Implementing `mix` using host features that `mix` itself cannot specialize makes 2nd/3rd projections impossible.
- **Skipping the 2nd projection:** Assuming self-application is "only theoretical" leaves an order-of-magnitude (~10×) avoidable compile-time tax on every compilation.
- **Misclassifying `div_int` as dynamic:** If the binding-time division of `int` is not fixed statically during `[[mix]][mix, int]`, self-application collapses into interpretive specialization.
- **Confusing `T` with `S = L`:** Output language `T` can still be a faster target (e.g., stack bytecode in AMIX) even while self-application stays within `S = L`.
- **Missing post-pass cleanup:** Generated target code eliminates interpreter dispatch, not classical backend inefficiencies—dead stores (e.g., unused `Left` tape writes in Ch 4 Fig. 4.5) still need standard dead-code/register passes.
- **Expecting single-pass linear backpatching:** Generated compilers naturally traverse reachable control flow via `pending`/`marked` worklists rather than single-pass lexical emission.

### Modern Engineering Mapping

- **1st projection:** GraalVM/Truffle partial evaluation of AST interpreters, PyPy/RPython meta-tracing JITs, regex-to-native compilation, specializing policy/SQL/workflow interpreters to fixed queries or schemas.
- **2nd & 3rd projections:** AOT compiler generators, parser/lexer generators, staged SQL query-plan compiler generators, and generating dedicated high-speed serializers/validators from schema interpreters.

---

## `pe-045` — Rank #45 | Tier A | Score 82.0: Multi-Level Program Types for Interpreters, Compilers, Partial Evaluators, and `cogen`

- **Citations:** Ch 16 §16.2–16.3, pp. 342–346 — Jones, Gomard & Sestoft (1993).
- **Rule:** When building interpreters, compilers, code generators, or multi-stage pipelines in statically typed hosts, track staged code values with explicit typed code brackets (`Code[T]` / `Expr[T]` / `t_X`) rather than untyped ASTs so host bugs and object-language type errors are separated at compile time; never erase stage/type distinctions across code-generation boundaries.

### Mechanics / Algorithms / Formalisms

1. **Indexed Program-Text Type Constructor `t_X`:**
   For language `X` and semantic type `t`, define the set of well-typed `X`-program texts whose denotation has type `t`:
   ```text
   T(t_X)  =  { p in D  |  [[p]]_X in T(t) }
   ```

2. **Polymorphic Types of Language Processors (no type unicity required):**
   ```text
   Int   : forall a.       a_S -> a
   Comp  : forall a.       a_S -> a_T
   Mix   : forall s, t.    (s -> t)_L -> s -> t_L        (with s first-order / liftable)
   Cogen : forall a, b, c. (a * b -> c)_L -> (a -> (b -> c)_L)_L
   ```
   Notably, `Cogen`'s type reveals that compiler generation is **intensional currying on program texts**: it lifts extensional currying `(a * b -> c) -> a -> (b -> c)` onto code representations.

3. **Type Derivations for All Three Futamura Projections:**
   - **1st projection:** Given `int : (a_S -> a)_L` (i.e., `((a_S * d) -> r)_L` where `s = a_S`, `t = d -> r`) and `src : a_S`, applying `Mix` yields `target : (d -> r)_L`, matching `a_L`.
   - **2nd projection:** Instantiating `Mix` with `mix : ((s -> t)_L -> s -> t_L)_L` and `int : ((a_S * d) -> r)_L` yields `compiler : (a_S -> (d -> r)_L)_L`—literally an `L`-program that compiles `S`-programs to `L`-programs.
   - **3rd projection:** Applying `Mix` to `mix` and `mix` derives `cogen`'s exact polymorphic intensional-currying type above.

4. **Open Typing Boundary (Ch 16 §16.3):**
   Elimination rules (applying `Int`, `Comp`, `Mix`) verify staged pipelines once components are typed, but mechanically constructing values of `t_L` from raw syntax requires **introduction rules** (typed quasiquotation / staged type systems) and computable omega-algebraic domain models.

### Failure Modes & Traps

- **Untyped AST conflation:** Representing code as raw untyped `AST` or `string` makes bugs in the compiler/specializer indistinguishable from type errors in the user's subject program until runtime.
- **Monomorphic type-unicity assumption:** Assuming every term has a single monomorphic type makes it impossible to type a self-interpreter (`up : forall a. a_L -> a`), which must simultaneously inhabit every target type `a`.
- **Missing introduction rules:** Typing the *pipeline* (`Mix`, `Comp`) without typed AST constructors still leaves individual code-emission sites unchecked for object-level type safety.

### Modern Engineering Mapping

- **Typed multi-stage languages:** MetaOCaml (`'a code`), Scala 3 Quotes (`Expr[T]`), Template Haskell (`Code Q a`), Idris/Agda intrinsically typed syntax.
- **Compiler architecture:** Typed tagless-final interpreters (Carette, Kiselyov & Shan) and statically typed compiler IR builders that reject ill-typed residual code before codegen finishes.

---

## `pe-063` — Rank #63 | Tier A | Score 76.0: Binding-Time Annotations as Syntactic Staging Directives for Compact Self-Application

- **Citations:** Ch 7 §7.3.3, pp. 156–157 — Jones, Gomard & Sestoft (1993).
- **Rule:** When generating compilers or program generators via self-application or `cogen`, encode stage boundaries directly in two-level annotated syntax (or per-function divisions) so the outer specializer statically eliminates all evaluation-vs.-codegen dispatch; add selective constant folding inside dynamic builders only where compile-time expression simplification is worth its small cost.

### Mechanics / Algorithms / Formalisms

Consider an interpreter fragment constructing a runtime pair from a static variable-name list and a dynamic value list:
```scheme
;; Annotated two-level subject fragment int_ann:
(cons_d (lift (car_s names)) (car_d values))
```

1. **Offline Untagged Kernel (`OffPE`):**
   Because `OffPE` dispatches solely on syntactic annotations (`_s`, `_d`, `lift`) rather than runtime value tags (`inVal`/`inExp`), specializing `OffPE` with respect to `int_ann` (`comp = [[offmix]] [offmix_ann, int_ann]`) resolves every dispatch statically at compiler-generation time:
   ```text
   ;; Generated compiler fragment (zero runtime tag checks):
   build-cons( build-cst( car(lookup_names(rho)) ),
               build-car( lookup_values(rho) ) )
   ```

2. **Two-Level Staging Semantics:**
   - **Static annotation (`_s`):** Execute at stage 1 (inside the generated compiler).
   - **Dynamic annotation (`_d`):** Emit residual stage-2 target syntax.
   - **Lift (`lift`):** Evaluate a stage-1 expression and embed its resulting value as a literal constant in stage-2 syntax.

3. **Selective Smart Residual Builders:**
   Offline staging does not forbid folding trivial dynamic constants like `(+_d 1 2)`. Replace dumb syntax constructors with lightweight smart builders:
   ```python
   def build_add(e1, e2):
       if is_const(e1) and is_const(e2):
           return Const(e1.val + e2.val)   # selective online folding at low cost
       return Add(e1, e2)
   ```
   Because most interpreter operations are already static and eliminated, the small check inside dynamic builders recovers constant folding cheaply without reintroducing full online tag bloat.

### Failure Modes & Traps

- **Missing `lift` transitions:** Passing a static subexpression directly into a dynamic constructor without `lift` violates untagged `OffPE` invariants, crashing or emitting raw host values instead of residual literal AST nodes.
- **All-or-nothing offline dogma:** Assuming offline generated compilers cannot fold simple residual arithmetic expressions when smart dynamic builders handle them cleanly in a few lines.

### Modern Engineering Mapping

- **Multi-stage & IR engineering:** Smart constructors in LLVM/MLIR `IRBuilder`, Scala LMS `SmartProperties`/staged operators, MetaOCaml combinators, and Scala 3 macro/quote builders that maintain static staging speed while opportunistically folding constant operands.

---

## `pe-078` — Rank #78 | Tier A | Score 72.0: Double-Encoding Overhead in Typed Self-Application & Native Program-Type Promotion

- **Citations:** Ch 11 §11.7, p. 256 — **Lars Ole Andersen** (in Jones, Gomard & Sestoft, 1993).
- **Rule:** When implementing self-applicable specializers, staged compilers, or generic interpreters in statically typed languages, never box AST/program representations inside a universal dynamic `Value` wrapper; promote the program IR type `Pgm` to a first-class base type (or use typed/tagless staging) to eliminate double-encoding overhead.

### Mechanics / Algorithms / Formalisms

1. **The Double-Encoding Blowup in Typed `mix`:**
   In a statically typed host like C, a generic specializer must accept static inputs of arbitrary types by boxing them into a universal tagged union `Value`:
   ```c
   // Naive typed specializer signature:
   Pgm mix(Pgm p, Value s);     // extensional: [[mix]](p_Pgm, s_Value) = ps_Pgm
   ```
   During the 2nd and 3rd Futamura projections, the static argument `s` is itself a program (`int` or `mix`):
   ```text
   2nd projection: [[mix]](mix_Pgm, int_Pgm_Value)
   3rd projection: [[mix]](mix_Pgm, mix_Pgm_Value)
   ```
   Here `int` is first encoded into the AST representation `Pgm`, and then *re-encoded* node-by-node inside the universal tagged `Value` union (`int_Pgm_Value`). Every AST traversal during self-application now pays two layers of allocation, tagging, and unpacking—multiplying memory footprint and degrading generated compiler performance dramatically.

2. **C-Mix Solution — Native `Pgm` Base-Type Promotion:**
   Promote `Pgm` (the AST/program representation) to a built-in primitive/base type recognized directly by the specializer and its binding-time system, rather than representing `Pgm` as a user-defined struct boxed into `Value`:
   ```c
   // Promoted representation: Pgm lives natively beside int/char/ptr, never double-boxed
   enum BaseType { BT_INT, BT_PTR, BT_PGM, ... };
   ```
   Static operations over `Pgm` execute natively without `Value` re-encoding, keeping generated compilers compact and fast.

### Failure Modes & Traps

- **Quadratic boxing in self-application:** Wrapping an AST/IR inside a universal `Any`/`Value`/`Json` container multiplies memory usage and runtime dispatch quadratically across compiler/cogen generation.
- **Unpack/repack dominance:** Self-generated compilers spend the bulk of their execution time marshaling AST nodes in and out of `Value` wrappers rather than performing useful specialization.

### Modern Engineering Mapping

- **Compiler frameworks:** First-class IR handle types in LLVM/MLIR (`mlir::Operation*`, typed dialect handles) rather than generic `std::any`/JSON AST wrappers.
- **Typed metaprogramming:** Tagless-final staging (Carette, Kiselyov & Shan) and avoiding JSON-in-JSON / AST-in-`Any` double serialization in codegen toolchains and schema compilers.
