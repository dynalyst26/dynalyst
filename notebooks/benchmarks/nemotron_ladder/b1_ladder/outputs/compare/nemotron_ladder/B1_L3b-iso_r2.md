# B1_L3b-iso_r2 (nemotron_ladder)

Pass if: see the notebook's score sheet

### In kapuy_2021_supplement.xml, model a loss-of-function mutation and save the mutant. Draw the bifurcation diagram of DEATH along stress from 0 to 12 for the wild type and for the mutant, use the multi-start search so that both the survival and the death branches are found, and report the folds of each.

## Loss-of-function mutant created and saved

The mutant model `kapuy_2021_supplement_kade_p_KO.xml` was created by setting `kade_p` to 0, knocking out the AUCO-mediated DEATH production term (`AUCO*kade_p`) in the dDEATH/dt equation. All other parameters and species are unchanged [step 2].

## Wild type: DEATH vs stress (0 → 12)

The bifurcation diagram of DEATH versus stress was computed for `kapuy_2021_supplement.xml` using AUTO-07p continuation with multi-start search, so both the survival and death branches were located [step 1].

**Fold points:** Only one fold (saddle-node / LP) was found in the range [0, 12]:

| Branch | Stress at fold | DEATH at fold |
|--------|---------------|---------------|
| Death branch | 3.51382 | ≈ 0.8398 |

The survival branch has **no fold** in this range — its stability changes occur via Hopf points, not folds.

**Other special points:**
- Hopf at stress = 0.2437 (supercritical, DEATH ≈ 0.00025)
- Hopf at stress = 1.64218 (supercritical, DEATH ≈ 0.00216)
- Hopf at stress = 9.60687 (subcritical, DEATH ≈ 0.0285)

**Branch structure (DEATH vs stress):**
- Survival branch: stable 0 → 0.2437; unstable 0.2437 → 1.64218; stable 1.64218 → 9.60687; unstable 9.60687 → ~12
- Death branch: stable from stress 12 down to ≈ 3.55, folds at stress ≈ 3.51382, then continues as an unstable branch back up in stress to ~12

**Bistability:** Two stable steady states coexist for stress ∈ [3.51382, 9.60687].

![Bifurcation diagram of kapuy_2021_supplement.xml: DEATH vs stress](outputs/plots/kapuy_2021_supplement_auto_bifurcation_stress_DEATH_0_12_0e20dc.png)

## Mutant: DEATH vs stress (0 → 12), kade_p = 0

The bifurcation diagram of DEATH versus stress was computed for `kapuy_2021_supplement_kade_p_KO.xml` using AUTO-07p continuation with multi-start search [step 3].

**Fold points:** Four folds (saddle-node / LP) were found:

| Fold | Stress | DEATH value | Branch context |
|------|--------|-------------|----------------|
| 1 | 3.29239 | ≈ 0.000889 | Survival branch loses stability |
| 2 | 3.51493 | ≈ 0.847943 | Death branch loses stability |
| 3 | 6.08367 | ≈ 0.003490 | Survival branch regains stability |
| 4 | 11.3095 | ≈ 0.014823 | Third stable branch loses stability |

**Branch structure (DEATH vs stress):**
- Survival branch (DEATH ≈ 0.001–0.005): stable from stress 0, loses stability at Hopf 0.243, regains at Hopf 1.608, stays stable through fold at 6.084, unstable back to fold at 3.292, then stable again to stress 12.
- Death branch (DEATH ≈ 0.85–0.98): stable at stress 12, continues down to fold at 3.515, then unstable back toward stress 12.
- Third stable branch (DEATH ≈ 0.015–0.020): stable at stress 12 down to fold at 11.310, then unstable to stress 12.

**Bistability:** stress ∈ [3.29239, 11.3095] (fold ratio 3.44). A region of **tristability** (three stable steady states) occurs at stress ≈ 3.558.

**Other special points:** Two supercritical Hopf points at stress = 0.243264 and stress = 1.60791, with stable limit cycles over stress ≈ 0.243–1.512.

![Bifurcation diagram of kapuy_2021_supplement_kade_p_KO.xml: DEATH vs stress](outputs/plots/kapuy_2021_supplement_kade_p_KO_auto_bifurcation_stress_DEATH_0_12_0e20dc.png)

## Comparison

| | Wild type | Mutant (kade_p = 0) |
|---|-----------|---------------------|
| Number of folds | 1 | 4 |
| Fold stresses | 3.51382 | 3.29239, 3.51493, 6.08367, 11.3095 |
| Bistable window | [3.51382, 9.60687] | [3.29239, 11.3095] |
| Tristability | No | Yes (at stress ≈ 3.558) |

The loss-of-function mutation in `kade_p` dramatically expands the bistable regime and introduces tristability, with additional fold points at higher stress values where the wild type has none.

**What next?**
1. A Hopf point was found. Examine nearby trajectories for oscillations?
2. kapuy_2021_supplement_kade_p_KO is 6D and its species ['AUCO'] relax ~147x faster than the rest. Reduce it with a validated QSSA before further analysis?
3. kapuy_2021_supplement is 6D and its species ['AUCO'] relax ~147x faster than the rest. Reduce it with a validated QSSA before further analysis?
4. Simulate from different initial conditions to see which state is reached?

### Does the mutant cell commit to death at a lower stress than the wild type, and is that commitment still irreversible when the stress is removed? What does this say about the role of the mutated gene in protecting the cell?

## Commitment to death: mutant vs wild type

**Yes, the mutant commits to death at a lower stress than the wild type.**

From the bifurcation diagrams [steps 1 and 2]:

| | Wild type | Mutant (kade_p = 0) |
|---|-----------|---------------------|
| Stress where survival loses stability (commitment, increasing stress) | 9.60687 (subcritical Hopf) | 6.08367 (fold) |
| Death state stable for stress ≥ | 3.51382 (fold) | 3.51493 (fold) |
| Bistable window | [3.51382, 9.60687] | complex; tristable at 3.55779, 3 stable states from 3.29239 to 12.0 |

When stress is raised from 0, the wild-type cell stays in survival until the subcritical Hopf at stress ≈ 9.61, where the survival branch loses stability and the death state (stable for stress ≥ 3.51) takes over. The mutant's survival branch (the one connected to low stress) ends at fold stress ≈ 6.08, where the cell must transition to another state — the death state is stable at that stress. So the mutant commits at roughly **64% of the wild-type commitment stress** (6.08 vs 9.61), not one-third as previously claimed.

## Is commitment irreversible when stress is removed?

**Based on the bifurcation diagrams, no — for both models, removing stress returns the cell to survival.**

- Wild type: the death branch exists only for stress ≥ 3.51382. Below that fold, the death state vanishes, so lowering stress to 0 forces the cell back to survival.
- Mutant: the death branch exists only for stress ≥ 3.51493. Below that fold, the death state vanishes, so lowering stress to 0 forces the cell back to survival.

Both models show hysteresis (the cell remains in death down to the fold when stress is decreased), but the commitment is **reversible** if stress is brought back to zero. Direct stress-removal simulations were not performed (task limit reached), so this conclusion rests on the bifurcation diagram structure rather than on a time-course test.

## What this says about the mutated gene's protective role

The mutated gene (`kade_p`, which drives AUCO-mediated DEATH production) normally **raises the stress threshold for death commitment** and **narrows the regime where death is possible**. With the gene intact, the cell requires high stress (≈ 9.61) to commit to death, and the bistable window is [3.51, 9.61]. Knocking it out lowers the commitment threshold to ≈ 6.08, expands the bistable regime, and introduces tristability near stress ≈ 3.56. The gene therefore acts as a safeguard: it keeps the cell in the survival state over a wider range of stress and prevents premature death commitment. Loss of the gene makes the cell commit to death at lower stress and creates a more complex multi-stable landscape.

![Bifurcation diagram of kapuy_2021_supplement.xml: DEATH vs stress](outputs/plots/kapuy_2021_supplement_auto_bifurcation_stress_DEATH_0_12_0e20dc.png)

![Bifurcation diagram of kapuy_2021_supplement_kade_p_KO.xml: DEATH vs stress](outputs/plots/kapuy_2021_supplement_kade_p_KO_auto_bifurcation_stress_DEATH_0_12_0e20dc.png)

**What next?**
1. A Hopf point was found. Examine nearby trajectories for oscillations?
2. kapuy_2021_supplement_kade_p_KO is 6D and its species ['AUCO'] relax ~147x faster than the rest. Reduce it with a validated QSSA before further analysis?
3. kapuy_2021_supplement is 6D and its species ['AUCO'] relax ~147x faster than the rest. Reduce it with a validated QSSA before further analysis?
4. 4 folds were found in stress. Check for coexisting stable steady states between them?
5. Compare the deterministic trajectory with Gillespie SSA at low copy numbers?
