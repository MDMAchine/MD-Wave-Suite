# MD Phase Inversion v1.1 — User Manual

**Type:** Guider (guide() + optional post_step())
**Author:** Alexander Allan (MDMAchine) — A&E Concepts
**License:** GPL v3

---

## What It Does

Applies noise cancellation from live sound engineering to the AI's guidance system. In a live concert venue, sound engineers subtract the room's acoustic signature (rumble, echo, muddiness) from the mix. This guider does the same thing in the AI's latent space: it identifies the generic "AI smoothness" in the unconditional prediction and generates an anti-phase vector to cancel it out.

The result is cleaner, more natural output without the oversaturation artifacts that come from simply turning up CFG.

**Relationship to APG:** Complementary, not competing. APG handles the cond-uncond projection geometry. Phase Inversion handles the smoothness problem on uncond itself. Using both (APG Base ON) is recommended.

---

## Quick Start

**Recommended starting settings:**

- Cancellation Strength: **0.4** (default)
- Smooth Window: **8** (default)
- APG Base: **ON** (default)
- Detail Recovery: **OFF** (default)
- Everything else: defaults

This is a solver-agnostic tool. It pairs with any solver and any scheduler.

---

## Parameters

### Cancellation Strength (default: 0.4)

Anti-phase gain on the generic smooth component extracted from uncond.

- **0.0:** Off. Standard CFG or APG only. No phase inversion effect.
- **0.2-0.3:** Subtle. Light smoothness removal without changing the character much.
- **0.4:** Recommended. Balanced cancellation. Removes AI smoothness without stripping warmth.
- **0.5:** Original default. Works well standalone but can over-brighten when stacked with resonance-boosting solvers like Standing Wave.
- **0.7-1.0:** Strong. Aggressive smoothness removal. Can sound harsh or thin.
- **1.0+:** Experimental. Risk of artifacts.

### Smooth Window (default: 8)

Moving average window size for extracting the smooth/DC component of uncond. This controls what counts as "smooth" vs "specific" in the decomposition.

- **2-4:** Very small window. Only catches very local smoothness. Leaves broader smooth patterns intact.
- **8:** Recommended for audio latents. Captures the typical scale of AI smoothness.
- **16-32:** Large window. Catches broader smooth structures. Can start removing intentional smooth content (pads, sustained notes).

### Sigma Focus (default: 0.5)

Sigma value where cancellation strength peaks. The cancellation is applied with a Gaussian curve centered here.

- **0.3-0.4:** Focus on detail steps. Cancellation peaks during refinement.
- **0.5:** Default. Cancellation peaks in the mid-range where smoothness gets baked into the output.
- **0.7-0.9:** Focus on structure steps. Cancellation peaks during initial structure formation.

### Sigma Bandwidth (default: 0.3)

How wide the sigma-adaptive window is.

- **0.1:** Very narrow. Cancellation only active in a tight sigma band around the focus.
- **0.3:** Default. Broad application across most of the generation.
- **0.6:** Very broad. Cancellation active almost everywhere.

### APG Base (default: ON)

Whether to use APG (Adaptive Projected Guidance) as the base guidance layer before applying phase inversion.

- **ON (recommended):** APG handles the cond-uncond geometry, then phase inversion subtracts the residual smoothness. Best results.
- **OFF:** Standard CFG as base. Phase inversion still works but you lose APG's benefits.

### Anti-Phase Momentum (default: 0.0)

EMA (exponential moving average) on the anti-phase vector across steps. Negative values damp the cancellation over time.

- **0.0:** Off. Each step's anti-phase vector is computed independently.
- **-0.3 to -0.5:** Recommended if enabled. Prevents the anti-phase vector from drifting, which can happen at high step counts.
- **-0.8:** Heavy damping. The anti-phase effect weakens significantly after the first few steps.

---

## Detail Recovery (post_step)

An optional post-step feature that detects over-smoothed regions in the latent and injects micro-texture noise to restore detail.

### IMPORTANT WARNING

Detail Recovery adds noise every step. At high step counts (32) this compounds into audible hiss. At late steps where the latent is converging, low local variance is EXPECTED (the output is supposed to be smooth there), but recovery interprets it as over-smoothing and injects noise that fights convergence. This causes hiss and can prevent songs from ending.

**Recommendation:** Leave OFF unless you are running very low step counts (8-12) and specifically hearing over-smoothed output.

### Recovery Strength (default: 0.1)

How much micro-texture to inject in detected smooth regions.

- **0.0:** Off even when Detail Recovery is toggled on.
- **0.03-0.05:** Very subtle. Safe for moderate step counts.
- **0.1:** Default. Only safe at low step counts (8-12).
- **0.15+:** Aggressive. Will cause graininess at most step counts.

### Variance Floor (default: 0.3)

Local variance threshold below which detail recovery triggers. Relative to global variance.

- **0.05-0.1:** Very sensitive. Triggers on most regions.
- **0.3:** Default. Only triggers on significantly smoother-than-average regions.
- **0.5-1.0:** Less sensitive. Only triggers on extremely flat regions.

---

## CFG Interaction

Phase Inversion interacts with CFG scale:

- **CFG 0 (no guidance):** Phase Inversion has no effect. The guider is bypassed entirely because there is no uncond prediction to decompose. Use the psychoacoustic scheduler alone in this scenario.
- **CFG 1-3:** Light cancellation works well. The uncond prediction is weak so there's less smooth content to cancel.
- **CFG 4-7:** Sweet spot for this guider. Enough guidance for the cancellation to find meaningful smooth content.
- **CFG 8+:** Be careful. High CFG already oversaturates. Adding cancellation on top can over-brighten. Consider reducing cancellation_strength to 0.2-0.3.

---

## Version History

| Version | Changes |
|---|---|
| v1.0 | Initial release. |
| v1.1 | cancellation_strength default 0.5->0.4 from ear testing. Original stripped too much smooth content when stacked with resonance-boosting solvers. |
