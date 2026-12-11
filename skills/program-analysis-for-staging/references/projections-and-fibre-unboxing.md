# Uniform Domain Projections & Fibre Unboxing

> **Parent Skill:** [SKILL.md](../SKILL.md) (`program-analysis-for-staging`)
> **Primary Source:** Neil D. Jones, Carsten K. Gomard, and Peter Sestoft, *Partial Evaluation and Automatic Program Generation* (Prentice Hall International, 1993; ISBN 0-13-020249-5) — Chapter 15 (§15.4–15.6), presenting **John Launchbury's** projection-based binding-time analysis and fibre factorization.
> **Covered Items (3):** `pe-052` (A), `pe-081` (A), `pe-094` (B).

---

## pe-052 — Factoring Dynamic Data: Projection Complements vs. Fibres for Unboxing & Arity Raising (Rank #52 | A-Tier | Score 79.0)

- **Citations:** Ch 15 §15.6, p. 332 — Neil D. Jones, Carsten K. Gomard & Peter Sestoft (1993), presenting John Launchbury.
- **Rule:** When lowering partially static data structures into residual code, factor each value by the **fibre** (inverse image `pi^-1(s)`) of its static projection `pi` rather than by its least projection complement `pi'`, so static constructor tags and known container spines are erased into flat unboxed scalar/tuple arguments.

### Mechanics / Algorithms / Formalisms

1. **Why Projection Complements Fail:**
   Given a static projection `pi : X -> X`, a **projection complement** `pi'` satisfies `pi(x) lub pi'(x) = x` for all `x in X` (meaning the static and dynamic projections together reconstruct `x`). Restricting `pi'` to admissible projections yields suboptimal residual layouts:
   - **Tagged sum (`Val = Int n | Bl b`) with static tags (`pi = TAG`):**
     The least admissible complement is `pi' = ID`! Why? Because `ABS` loses the payload, and any admissible non-`ABS` sum projection must carry all constructor tags. Result: residual code **keeps redundant runtime tags and tag checks** even though every tag is statically known.
   - **Association list (`Env = List (Name x Val)`) with static keys & spine (`pi = STRUCT(LEFT)`):**
     The least admissible complement is `pi' = STRUCT(RIGHT)` (or `ID`). Result: residual code still treats the **linked-list spine and length as dynamic**, allocating cons cells at runtime instead of flattening the known-length environment into flat scalar registers.

2. **Launchbury's Fibre (Inverse-Image) Factorization:**
   For any static projection `pi : X -> X` and any static value `s in Im(pi)`, define the **fibre** over `s`:
   ```text
   Fibre_pi(s) = pi^-1(s) = { x in X | pi(x) = s }
   ```
   This yields an exact dependent-sum isomorphism:
   ```text
   X  ~=  Sigma_{s in Im(pi)} Fibre_pi(s)
   ```
   Each static value `s` precisely determines the **residual type** of the remaining dynamic payload:
   - For `pi = TAG`:
     - `s = Int bottom`  ==>  `Fibre(s) ~= Int` (bare unboxed integer—tag erased!)
     - `s = Bl bottom`   ==>  `Fibre(s) ~= Bool` (bare unboxed boolean—tag erased!)
   - For `pi = STRUCT(LEFT)` on an environment `[(k_1, bottom), (k_2, bottom), (k_3, bottom)]`:
     - `Fibre(s) ~= Val x Val x Val` (fixed 3-tuple of flat scalar parameters—entire linked list erased, unlocking systematic **variable splitting** and **arity raising**!)

### Failure Modes & Traps
- **Using least projection complements for tagged sums (`TAG -> ID`):** Retains useless runtime tag discrimination and heap boxing in residual code.
- **Using least projection complements for fixed-shape lists (`STRUCT(LEFT) -> STRUCT(RIGHT)`):** Forces dynamic linked-list allocation and pointer chasing despite statically known list length.
- **Stopping before variable splitting / arity raising:** Keeping the fibre tuple packed as a single heap struct inside hot residual loops forfeits register allocation.

### Modern Engineering Mapping
Directly corresponds to LLVM Scalar Replacement of Aggregates (SROA), Graal Partial Escape Analysis (PEA), MLton and GHC worker-wrapper unboxing, and zero-overhead lowering of interpreter stack frames into flat machine registers.

---

## pe-081 — Uniform Domain Projections for Partially Static Algebraic Data Structures (Rank #81 | A-Tier | Score 72.0)

- **Citations:** Ch 15 §15.4, pp. 323–328 — Neil D. Jones, Carsten K. Gomard & Peter Sestoft (1993), presenting John Launchbury.
- **Rule:** When specializing strongly typed programs over composite or recursive algebraic data (ASTs, configs, interpreter environments), model staticity using inductively defined **uniform** admissible domain projections (`ABS`, `ID`, products `pi_1 x pi_2`, all-tag sums `sum C_i pi_i`, uniform recursive `mu`-projections) so the projection lattice stays finite-height while preserving static structure alongside dynamic payloads.

### Mechanics / Algorithms / Formalisms

1. **Static Domain Projection Axioms (Watch the Ordering!):**
   A domain projection `pi : X -> X` is a continuous function satisfying:
   ```text
   (1) Reductive:   pi(x) <= x        (projects out a static part; discards dynamic info as bottom)
   (2) Idempotent:  pi(pi(x)) = pi(x) (extracting the static part twice changes nothing)
   (3) Monotonic:   x <= y ==> pi(x) <= pi(y)
   ```
   **CRITICAL ORDERING REVERSAL:** Projections are ordered pointwise (`pi_1 <= pi_2  <==>  forall x: pi_1(x) <= pi_2(x)`), so **LARGER projections are MORE static**:
   ```text
   ABS (lambda x. bottom)  <  ...  <  ID (lambda x. x)
   ABS = completely dynamic (nothing known statically)
   ID  = completely static  (entire value known statically)
   ```
   This is the exact reverse of `{S < D}`!

2. **Inductive Grammar of Finite Admissible Projections (Type-Indexed):**
   - **Atomic type `A`:** `{ ABS, ID }`
   - **Product type `T_1 x T_2`:** `pi_1 x pi_2` where `(pi_1 x pi_2)(x, y) = (pi_1 x, pi_2 y)` (note: `ABS = ABS x ABS`, `LEFT = ID x ABS`, `RIGHT = ABS x ID`, `ID = ID x ID`)
   - **Tagged sum type `C_1 T_1 | ... | C_m T_m`:** either `ABS` (tags dynamic), OR `sum_i C_i pi_i` (ALL constructor tags static, payloads projected by `pi_i`; special case `TAG = sum_i C_i ABS`)
   - **Recursive type `List T = Nil | Cons(T x List T)` (Uniformity Constraint):**
     Restrict recursive projections to **uniform** `mu`-projections where every list element uses the *same* element projection `pi'`:
     ```text
     ABS                                     -- spine and elements all dynamic
     STRUCT(pi') = mu gamma. Nil + Cons(pi' x gamma)
     ```
     Examples:
     - `STRUCT = STRUCT(ABS)`: list length/spine is static, elements are dynamic.
     - `STRUCT(LEFT)`: association-list spine AND keys are static, values are dynamic!
     - `STRUCT(ID) = ID`: entire list is static.
   Because uniformity forbids varying projections by list depth, every algebraic type induces a **finite-height lattice** of admissible projections.

### Failure Modes & Traps
- **Allowing non-uniform recursive projections:** Permitting different projections at list index 0, 1, 2, ... creates an infinite-height projection lattice, causing BTA fixpoint iteration to diverge.
- **Allowing partial-tag sum projections:** Mapping `Int n -> Int bottom` while mapping `Bl b -> bottom` is unusable by a specializer, which must know *all* tags (`TAG`) to branch statically on a sum.
- **Forgetting the reversed order (`ABS < ID`):** Porting `{S < D}` code with `lub` instead of `glb` silently inverts the analysis and produces unsound or all-`ABS` results.
- **Applying directly to untyped languages:** Admissible projection lattices are generated by structural induction over static algebraic type definitions.

### Modern Engineering Mapping
Partially static data in LMS, BuildIt, and Graal Truffle (partial evaluation of AST/frame objects), schema-specialized JSON/Protobuf/row-format compilers, and columnar/struct-of-arrays query engines where schemas/keys are `STRUCT(LEFT)` static while column payloads are dynamic.

---

## pe-094 — Projection-Based BTA (PEL) and Safety as Uniform Congruence (Rank #94 | B-Tier | Score 66.0)

- **Citations:** Ch 15 §15.5, pp. 328–331 — Neil D. Jones, Carsten K. Gomard & Peter Sestoft (1993), presenting John Launchbury.
- **Rule:** When implementing projection-based BTA for a strongly typed first-order language (PEL), compute both abstract function transformers `phi : Fun -> (Proj -> Proj)` and monovariant argument divisions `delta : Fun -> Proj`, combine `case` branches and call sites with greatest lower bound (`glb`), solve for the **greatest fixed point** (initializing from `ID`), and verify safety via the projection-commutation uniform-congruence equation.

### Mechanics / Algorithms / Formalisms

1. **PEL Analysis Maps:**
   Unlike Scheme0 `{S, D}` BTA, a function on partially static data can return a static component extracted from a partially dynamic tuple (e.g., `fst (static_k, dyn_v)` returns `ID` even though its input is `LEFT < ID`). Thus PEL requires:
   - `phi : Fun -> (Proj -> Proj)` — monotonic input-projection to output-projection transformer for each function.
   - `rho : Var -> Proj` — local variable projection environment.
   - `delta : Fun -> Proj` — monovariant input projection (division) for each function.

2. **Abstract Semantics `Bpe` and Call-Argument Propagation `Bpv` (Over `glb`):**
   ```text
   -- Expression projection evaluator Bpe[[e]](phi, rho):
   Bpe[[ c ]]                         = ID
   Bpe[[ x ]]                         = rho(x)
   Bpe[[ (e1, e2) ]]                  = Bpe[[e1]] x Bpe[[e2]]
   Bpe[[ fst e ]]                     = pi_1   where Bpe[[e]] = pi_1 x pi_2  (or ABS if ABS)
   Bpe[[ C_i e ]]                     = C_i(Bpe[[e]])   -- lifted to sum projection
   Bpe[[ call f e ]]                  = phi(f)(Bpe[[e]])
   Bpe[[ case e0 of { C_i x_i => e_i } ]]:
     if Bpe[[e0]] == ABS:
       return ABS                     -- dynamic scrutinee forces result ABS
     else (Bpe[[e0]] == sum_i C_i pi_i):
       return glb_i (Bpe[[e_i]](phi, rho[x_i |-> pi_i]))

   -- Argument propagation Bpv[[e]](phi, rho, g) collects glb of projections passed to g:
   Bpv[[ call f e ]] g                = (Bpe[[e]] if f == g else ID)  glb  Bpv[[e]] g
   Bpv[[ case e0 of { C_i x_i => e_i } ]] g:
     let pi_i = (ABS if Bpe[[e0]] == ABS else component_i(Bpe[[e0]]))
     return Bpv[[e0]] g  glb  (glb_i Bpv[[e_i]](phi, rho[x_i |-> pi_i], g))
   ```
   **Greatest Fixed Point Iteration:**
   Initialize `phi_0(f) = lambda pi. ID` and `delta_0(f) = ID` (except goal function `delta(f_0) = pi_init`), then descend monotonically via `glb` until stabilization:
   ```text
   phi_{k+1}(f)(pi) = Bpe[[ body(f) ]](phi_k, [x_f |-> pi])
   delta_{k+1}(g)   = delta_init(g) glb (glb_f Bpv[[ body(f) ]](phi_k, [x_f |-> delta_k(f)], g))
   ```
   Finite projection-lattice height guarantees termination at the **greatest** (most static) safe fixed point.

3. **Safety Theorem (Uniform Congruence Commutation):**
   A division `delta` is safe iff for every call `(call g e)` inside function `f(x)` and every concrete input `v`:
   ```text
   (delta g)(E[[ e ]][x |-> (delta f) v])  =  (delta g)(E[[ e ]][x |-> v])
   ```
   Read plainly: computing the static part `delta g` of any callee's argument depends **exclusively** on the static part `delta f` of the caller's input—exact generalization of uniform congruence (`pe-055`) to arbitrary algebraic projections.

### Failure Modes & Traps
- **Using least fixed point and `lub` instead of greatest fixed point and `glb`:** Reversed projection order (`ABS < ID`) causes `lfp`/`lub` to converge immediately to trivial `ABS` (all-dynamic) or produce unsound staticness.
- **Omitting the function transformer `phi`:** Forces conservative `ABS` whenever any argument is partially dynamic, even if the callee projects out a static key/tag.
- **Forgetting to bind pattern variables `x_i |-> ABS` in `Bpv` when `Bpe[[e0]] == ABS`:** Leaks unsound static projections into function calls nested inside dynamic `case` branches.
- **Collapsing `case` branches to `ABS` when scrutinee has static tags (`TAG`):** Throws away static branch selection and payload projections unnecessarily.

### Modern Engineering Mapping
Powers GHC Haskell's strictness and demand analysis (built directly on Wadler/Hughes/Launchbury projections), field-sensitive BTA in typed staging frameworks, and schema-aware dataflow optimization in dataframe and SQL query compilers.
