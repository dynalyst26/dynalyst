# B1_L3b_r1 (nemotron_ladder)

Pass if: see the notebook's score sheet

### In kapuy_2021_supplement.xml, model a loss-of-function mutation and save the mutant. Draw the bifurcation diagram of DEATH along stress for the wild type and for the mutant, and report the folds of each.

The loss-of-function mutation was modeled by setting `kade_p` (the AUCO-dependent DEATH production rate) from 0.5 to 0, and the mutant was saved as `kapuy_2021_supplement_kade_p_0.xml` [step 2]. Bifurcation diagrams of DEATH along `stress` were then computed for both the wild type and the mutant [steps 1 and 3].

**Wild type** — the DEATH-versus-stress diagram has four fold (saddle-node/LP) points: at stress ≈ 3.51 (DEATH ≈ 0.858), stress ≈ 25.81 (DEATH ≈ 0.039), stress ≈ 26.32 (DEATH ≈ 0.059), and stress ≈ 32.90 (DEATH ≈ 0.077). The system is bistable between the lower fold (stress ≈ 3.51) and the upper fold region (stress ≈ 25.8–32.9), with a narrow additional stable island between the two close folds at 25.81 and 26.32 [step 1].

**Mutant (kade_p = 0)** — the diagram has three fold points: at stress ≈ 3.29 (DEATH ≈ 0.00089), stress ≈ 3.51 (DEATH ≈ 0.858), and stress ≈ 6.08 (DEATH ≈ 0.00347). The mutant is classified as tristable around stress ≈ 3.52 [step 3].

Key results:

| Model | Fold (LP) points — stress (DEATH at fold) |
|-------|-------------------------------------------|
| Wild type `kapuy_2021_supplement.xml` | 3.51382 (0.857773); 25.8063 (0.0387833); 26.3239 (0.0591503); 32.904 (0.0770768) |
| Mutant `kapuy_2021_supplement_kade_p_0.xml` (kade_p = 0) | 3.29239 (0.000891766); 3.51493 (0.857794); 6.08367 (0.00346800) |

![Bifurcation diagram of DEATH along stress for the wild type](outputs/plots/kapuy_2021_supplement_auto_bifurcation_log10_stress_DEATH_-3_3_0e20dc.png)

![Bifurcation diagram of DEATH along stress for the kade_p = 0 mutant](outputs/plots/kapuy_2021_supplement_kade_p_0_auto_bifurcation_stress_DEATH_0_10_0e20dc.png)

The mutant file `kapuy_2021_supplement_kade_p_0.xml` is saved at `/E-drive/MOHITH/Thesis/Agent/dynalyst_v2/dynalyst_final_20261202/data/sbml_models/kapuy_2021_supplement_kade_p_0.xml` [step 2].

**What next?**
1. 3 folds were found in stress. Check for coexisting stable steady states between them?
2. kapuy_2021_supplement_kade_p_0 is 6D and its species ['AUCO'] relax ~147x faster than the rest. Reduce it with a validated QSSA before further analysis?
3. kapuy_2021_supplement is 6D and its species ['AUCO'] relax ~147x faster than the rest. Reduce it with a validated QSSA before further analysis?
4. A Hopf point was found. Examine nearby trajectories for oscillations?

### Does the mutant cell commit to death at a lower stress than the wild type, and is that commitment still irreversible when the stress is removed? What does this say about the role of the mutated gene in protecting the cell?

**Does the mutant commit to death at a lower stress than the wild type?**

No. The high-DEATH commitment fold — the saddle-node where the high-DEATH stable branch appears — is at stress ≈ 3.51382 (DEATH ≈ 0.858) for the wild type [step 1] and stress ≈ 3.51493 (DEATH ≈ 0.858) for the mutant [step 2]. These are essentially identical. The mutant does have an additional low-DEATH fold at stress ≈ 3.29239 (DEATH ≈ 0.00089) [step 2], but that lies on the low-death branch, not on a high-death commitment state, so it is not a death-commitment threshold. The results do not show that the mutant commits to death at a lower stress; the commitment thresholds are approximately equal.

**Is the commitment still irreversible when the stress is removed?**

For the wild type: no. A stress-removal test was run — the model was committed to the high-DEATH state at stress = 10 (DEATH ≈ 0.975), then stress was set to 0, and DEATH returned to the low-DEATH state (≈ 0.00438) [step 3]. Commitment is reversible in the wild type.

For the mutant: unresolved. The same stress-removal test could not be completed — the simulation sub-agent reached its task limit before processing the mutant model [step 4]. No trajectory from a high-DEATH state with stress subsequently removed is available for the mutant, so irreversibility after stress removal cannot be confirmed or denied for it from the available evidence.

**What does this say about the role of the mutated gene in protecting the cell?**

The evidence does not support interpreting the mutated gene (`kade_p`, an AUCO-dependent DEATH production rate) as a protective factor that raises the death-commitment threshold. The high-DEATH commitment fold is at ≈ 3.51 for both wild type and mutant, so removing the gene does not lower the stress at which the cell commits to death. Moreover, `kade_p` is defined as a death-production term; setting it to 0 removes a source of DEATH, which would naively reduce death rather than promote it. The mutant's difference from the wild type lies in the low-DEATH regime — an additional fold at stress ≈ 3.29 on the low branch and tristability around stress ≈ 3.52 [step 2] — not in the commitment threshold. No model-specific structural, Jacobian, perturbation, or branch-stability analysis explains why removing a death-production rate would alter the death threshold, and none was performed. The role of this gene in protecting the cell from stress-induced death commitment is unresolved from the available evidence.

Key results:

| Model | High-DEATH commitment fold — stress (DEATH) | Stress-removal reversibility |
|-------|--------------------------------------------|------------------------------|
| Wild type `kapuy_2021_supplement.xml` | 3.51382 (0.857773) | Reversible — DEATH returns to ~0.00438 [step 3] |
| Mutant `kapuy_2021_supplement_kade_p_0.xml` (kade_p = 0) | 3.51493 (0.857794) | Unresolved — test not completed [step 4] |

Mutant's additional low-DEATH fold: stress ≈ 3.29239 (DEATH ≈ 0.000892) [step 2].

![Bifurcation diagram of DEATH along stress for the wild type](outputs/plots/kapuy_2021_supplement_auto_bifurcation_log10_stress_DEATH_-3_3_0e20dc.png)

![Bifurcation diagram of DEATH along stress for the kade_p = 0 mutant](outputs/plots/kapuy_2021_supplement_kade_p_0_auto_bifurcation_stress_DEATH_0_10_0e20dc.png)

**Unresolved:** Whether death commitment is irreversible after stress removal in the kade_p = 0 mutant — the stress-removal simulation for the mutant could not be run due to a task limit.

**What next?**
1. Compare the deterministic trajectory with Gillespie SSA at low copy numbers?
2. kapuy_2021_supplement_kade_p_0 is 6D and its species ['AUCO'] relax ~147x faster than the rest. Reduce it with a validated QSSA before further analysis?
3. kapuy_2021_supplement is 6D and its species ['AUCO'] relax ~147x faster than the rest. Reduce it with a validated QSSA before further analysis?
4. A Hopf point was found. Examine nearby trajectories for oscillations?
5. Simulate from different initial conditions to see which state is reached?
