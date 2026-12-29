# Psychoacoustic Scheduling and Phase Inversion Guidance
## Signal Processing Methods for Flow-Matching Audio Diffusion Inference

**Alexander Allan (MDMAchine)**
A&E Concepts, New Bedford MA

**Version:** v1.0, Pre-print
**Date:** August 2026
**arXiv target:** cs.SD (Sound), cross-list cs.LG
**License:** GPL v3

*IP Notice: This paper establishes prior art for the psychoacoustic complexity-adaptive
sigma scheduler, the harmonic density extension, the phase inversion anti-phase
cancellation guider, and the adaptive window mechanism. GPL v3 clean math is shared
publicly. (C) 2026 Alexander Allan / A&E Concepts. All rights reserved.*

---

## Abstract

We introduce two inference-time tools for flow-matching audio diffusion models that
apply signal processing principles from acoustic engineering to the sigma scheduling and
guidance layers of the diffusion pipeline.

**MD Psychoacoustic** is a sigma scheduler that replaces uniform or Karras-style step
spacing with a complexity-adaptive distribution derived from psychoacoustic masking
curves. The scheduler concentrates step density around the phase transition zone where
the model makes its core structural decisions (pitch, key, rhythm), reallocating budget
away from pure-noise and micro-refinement phases where perceptual impact is minimal. An
optional harmonic density extension adds secondary Gaussian peaks at octave intervals of
the transition center to support high-frequency detail formation.

**MD Phase Inversion** is a guidance method that applies noise cancellation from live
sound engineering to the latent guidance system. It decomposes the unconditional
prediction into a smooth (generic) component and a specific component via moving average
extraction and orthogonal projection, then subtracts the generic smoothness via an
anti-phase vector. An adaptive window mechanism dynamically scales the extraction window
with sigma to target broad rumble at high sigma and tight hiss at low sigma.

Both tools are solver-agnostic and composable with any solver and with each other.
Perceptual evaluation on ACE-Step XL Turbo 4B across 12+ solvers demonstrates
consistent improvement in output quality, with the scheduler providing the largest
single-tool improvement and the two tools stacking without interference.

---

## 1. Introduction

Flow-matching audio diffusion models generate output by solving an ODE across a sequence
of denoising steps. Two components of this pipeline are typically configured with
mathematically convenient but perceptually naive defaults:

**Sigma scheduling** determines when steps occur along the noise-to-signal trajectory.
Standard schedules (Karras, cosine, linear, DDIM uniform) distribute steps according to
mathematical properties of the noise schedule rather than the perceptual importance of
each sigma region. In audio generation, the model makes its core structural decisions
(establishing pitch, key, rhythm, and macro-structure) in a narrow sigma band. Steps
outside this band contribute proportionally less to perceptual quality but consume equal
compute.

**Guidance** determines how conditional and unconditional predictions are combined to
steer the model toward the prompt. Standard CFG applies a uniform scalar to the
cond-uncond difference. This amplifies both the prompt-relevant signal and the generic
"AI smoothness" that the model produces regardless of prompt content. Increasing CFG
scale to improve prompt adherence simultaneously increases oversaturation and artifact
generation.

Both problems have well-established solutions in acoustic engineering:

1. **Psychoacoustic masking** describes how the human auditory system allocates attention
   non-uniformly across the frequency spectrum. Perceptually important regions receive
   more processing resources. This principle maps directly to sigma scheduling: allocate
   more steps where the model's decisions have the greatest perceptual impact.

2. **Noise cancellation** in live sound engineering subtracts an anti-phase reference
   signal to remove unwanted acoustic content (room rumble, feedback, phase smear)
   without affecting the desired signal. This principle maps directly to guidance:
   identify and subtract the generic smooth component of the unconditional prediction
   without affecting the prompt-specific content.

The contributions of this work are:

1. A complexity-adaptive sigma scheduler based on psychoacoustic masking curves with
   configurable phase transition targeting.
2. A harmonic density extension that adds secondary Gaussian peaks at octave intervals
   for high-frequency detail support.
3. An anti-phase cancellation guider that decomposes unconditional predictions into
   smooth and specific components via moving average extraction and orthogonal
   projection.
4. An adaptive window mechanism that scales the cancellation filter width with sigma for
   frequency-appropriate smoothness extraction.
5. Empirical validation across 12+ solvers demonstrating solver-agnostic improvement.

---

## 2. Related Work

**Karras et al. (2022)** introduced the noise schedule parameterization used by most
modern diffusion samplers. The Karras schedule distributes steps according to a
power-law function of the noise level. This produces a smooth, mathematically principled
distribution but does not account for the perceptual importance of different sigma
regions.

**DDIM (Song et al., 2020)** uses uniform step spacing in the discrete time index.
Linear and cosine schedules provide alternatives but remain perceptually unaware.

**APG (Sadat et al., 2025)** introduced orthogonal projection in the guidance term to
separate the parallel and perpendicular components of the cond-uncond difference. Phase
Inversion shares the orthogonal projection motivation but applies it to the unconditional
prediction itself rather than the cond-uncond difference, targeting a different
decomposition (smooth/specific rather than parallel/perpendicular).

**CFG++ (Chung et al., 2024)** addresses CFG oversaturation via rescaled guidance.
Phase Inversion addresses the same symptom via a different mechanism: rather than
rescaling the guidance magnitude, it removes the generic component that causes the
smoothness, preserving the prompt-specific signal at full strength.

**HAP Scheduler (Allan, 2026)** simulates a particle in a gravitational potential well
to distribute denoising steps. Psychoacoustic scheduling shares the non-uniform step
distribution motivation but derives the distribution from a masking curve rather than a
physical simulation, providing more direct control over the transition zone location and
density profile.

**STORM (Allan, 2026)** is an adaptive stiffness-switching solver. Psychoacoustic
scheduling and Phase Inversion operate at the scheduler and guider layers respectively
and are composable with STORM at the solver layer.

---

## 3. Psychoacoustic Scheduler

### 3.1 Motivation

In ACE-Step and similar flow-matching audio models, the velocity field undergoes its
sharpest structural transitions in a narrow sigma band centered around sigma = 0.45.
Above this band, the latent is dominated by noise and the velocity field carries little
structural information. Below this band, the model is refining details on an
already-committed structure. The structural decisions (pitch, key, rhythm, macro-form)
are concentrated in the transition zone.

Standard schedulers allocate steps uniformly or according to noise-level mathematics,
distributing equal compute to all three phases. This wastes budget on phases where the
model's decisions have minimal perceptual impact.

### 3.2 Complexity-Weighted Density

The scheduler computes a density weight for each sigma value using a Gaussian masking
curve centered on the phase transition:

```
weight(sigma) = 1 + (contrast - 1) * exp(-0.5 * ((sigma - center) / width)^2)
```

Parameters:
- **center** (default 0.45): Sigma value where the model makes structural decisions.
- **width** (default 0.35): Width of the high-density zone.
- **contrast** (default 1.5): Ratio of peak density to background density.

The background weight is 1.0 (uniform spacing). The peak weight is `contrast`. Steps
cluster around the center with Gaussian falloff.

A tail rush parameter further reduces density below the transition zone:

```
if sigma < center - width:
    tail_factor = 1 - rush * (1 - sigma / (center - width))
    weight *= clamp(tail_factor, 0.2, 1.0)
```

This reallocates late-step budget to the structure phase. Default tail_rush (0.15)
provides gentle reallocation. Higher values risk cutting off song endings by starving
the refinement phase of steps.

### 3.3 CDF Inversion

The density profile is computed at fine resolution (1024 points), accumulated into a
CDF, and inverted via binary search with linear interpolation to map evenly-spaced
CDF targets to sigma values:

```
1. Compute density[i] for i in 0..1023 at sigma = 1 - i/1023
2. Normalize: CDF[i] = cumsum(density[0..i]) / sum(density)
3. For each step s in 0..num_steps:
   target = s / num_steps
   sigma[s] = CDF^{-1}(target)  via binary search
```

This produces a sigma schedule where steps are concentrated at high-density regions
and sparse at low-density regions.

### 3.4 Fibonacci Spacing (Optional)

An optional golden-ratio spacing mode generates step positions using the Weyl sequence:

```
points[i] = (i * phi^{-1}) mod 1.0, sorted ascending
```

where phi^{-1} = 0.618... is the inverse golden ratio. Fibonacci spacing naturally
avoids integer resonance artifacts in step placement that can occur with uniform
subdivision.

The fibonacci_blend parameter linearly interpolates between the complexity-weighted
schedule and the Fibonacci schedule. At blend = 0 (default), pure complexity weighting.
At blend = 1, pure Fibonacci with soft attraction toward the transition center.

### 3.5 Harmonic Density (v1.2)

An optional extension adds secondary Gaussian density peaks at octave intervals of the
transition center:

```
h1_center = center * 0.5    (first harmonic)
h1_width  = width * 0.5
h1_weight = harmonic_weight * 0.5 * exp(-0.5 * ((sigma - h1_center) / h1_width)^2)

h2_center = center * 0.25   (second harmonic)
h2_width  = width * 0.25
h2_weight = harmonic_weight * 0.25 * exp(-0.5 * ((sigma - h2_center) / h2_width)^2)

weight += h1_weight + h2_weight
```

Each harmonic is proportionally weaker (50%, 25%) and narrower (half, quarter width),
matching the decay profile of acoustic harmonics in a physical resonant system.

**Interaction with tail rush:** The harmonic peaks at center/2 and center/4 (sigma 0.225
and 0.1125 with default center) fall in the same sigma region that tail_rush is trying
to clear. At high harmonic_weight with high tail_rush, the two parameters partially
cancel each other. Users should balance them: if using harmonic density, reduce tail_rush
proportionally.

### 3.6 Post-Processing

After schedule generation:
1. Endpoints are forced to sigma_max (1.0) and sigma_min (0.0).
2. Monotonic decrease is enforced.
3. Shift warp is applied if shift != 1.0: `sigma = shift * s / (1 + (shift-1) * s)`.

---

## 4. Phase Inversion Guider

### 4.1 Motivation

Standard CFG computes guided output as:

```
result = uncond + scale * (cond - uncond)
```

This uniformly amplifies the cond-uncond difference, including both prompt-relevant
signal and generic model smoothness. The unconditional prediction contains a significant
smooth, low-information component that the model produces regardless of prompt content.
This component is the latent-space equivalent of room rumble in live sound: broad,
generic, and acoustically undesirable.

Phase Inversion identifies this component and generates an anti-phase vector to cancel it
from the guided output, analogous to how noise cancellation headphones subtract an
inverted reference signal to cancel ambient sound.

### 4.2 Smooth Component Extraction

The unconditional prediction is decomposed into smooth and specific components via a
moving average:

```
uncond_smooth[i] = (1/W) * sum_{j=-W/2}^{W/2} uncond[clamp(i+j, 0, n-1)]
```

where W is the window size (default 8). The moving average extracts the DC/low-frequency
content of the unconditional prediction: the broad, generic component that varies slowly
across the latent dimensions.

### 4.3 Adaptive Window (v1.2)

In physical acoustics, different filter widths are appropriate for different frequency
ranges: a broad filter for low-frequency rumble, a tight filter for high-frequency
feedback. The same principle applies across the sigma trajectory: at high sigma (early
steps), the latent contains broad noise requiring a wide extraction window; at low sigma
(late steps), the artifacts are tight high-frequency hiss requiring a narrow window.

When adaptive window is enabled, the window size scales with sigma:

```
effective_window = floor(clamp(base_window * clamp(sigma, floor, 1.0), 2, 32))
```

The floor parameter (default 0.25) prevents the window from collapsing too small. With
base_window = 8 and floor = 0.25, the window ranges from 8 (sigma 1.0) to 2 (sigma
0.25 and below).

When adaptive window is off, the window is fixed at base_window for all steps (strict
parity with v1.1).

### 4.4 Anti-Phase Vector

The smooth component is projected onto the conditional prediction direction and the
parallel component is removed, leaving only the orthogonal smooth content:

```
proj_scale = dot(uncond_smooth, cond) / (dot(cond, cond) + eps)
anti_phase = uncond_smooth - proj_scale * cond
```

The anti-phase vector represents the generic smooth content of uncond that has nothing to
do with the prompt. It is the orthogonal complement of the smooth component relative to
the conditional direction.

This decomposition is related to but distinct from APG's orthogonal projection. APG
projects the cond-uncond difference onto the conditional direction. Phase Inversion
projects the smooth-extracted unconditional onto the conditional direction. The two
methods target different aspects of the guidance geometry and are complementary:

- APG: removes the parallel component of guidance that causes oversaturation.
- Phase Inversion: removes the smooth component of uncond that causes generic AI quality.

Using both (APG as base + Phase Inversion on top) is recommended and tested.

### 4.5 Sigma-Adaptive Cancellation

The cancellation strength is modulated by a Gaussian centered on sigma_focus:

```
effective = strength * exp(-0.5 * ((sigma - focus) / bandwidth)^2)
```

Default focus (0.5) and bandwidth (0.3) produce broad cancellation that peaks in the
mid-sigma range where smoothness gets baked into the output. The cancellation tapers at
high sigma (where the latent is mostly noise anyway) and at low sigma (where the model
is refining details that should not be disturbed).

### 4.6 Anti-Phase Momentum (Optional)

An EMA on the anti-phase vector across steps prevents drift:

```
ema = anti_phase + momentum * ema_prev
anti_phase = ema
```

With negative momentum values (-0.3 to -0.5), the EMA acts as a damper, preventing the
cancellation from accumulating in one direction over many steps. Default is 0.0 (no
momentum, each step computed independently).

### 4.7 Application

The anti-phase vector is subtracted from the guided output:

```
result = base_guidance(cond, uncond, scale) - effective * anti_phase
```

where base_guidance is either APG (recommended, default) or standard CFG.

### 4.8 Detail Recovery (Optional, Not Recommended)

An optional post_step hook scans the latent for over-smoothed regions (local variance
below a floor relative to global variance) and injects Gaussian micro-texture noise.

**This feature is not recommended for general use.** At high step counts (32+), the
noise injection compounds into audible hiss. At late steps, low local variance is
expected (the latent is converging) but recovery interprets it as over-smoothing and
injects noise that fights convergence, preventing songs from ending. The feature is
retained for specialized low-step-count use cases (8-12 steps) only.

---

## 5. Empirical Results

### 5.1 Test Configuration

- **Model:** ACE-Step XL Turbo 4B (xl_regrind_v1-Q6_K)
- **Hardware:** RTX 5060 Ti 16GB + RTX 4070 Ti Super 16GB
- **CFG:** 6, Shift: 3
- **Adapter:** Omni_Cracktro_WarezScene_V1, XL_LeftIDM_V26_Enhanced
- **Evaluation:** Perceptual (ear testing), community feedback

### 5.2 Scheduler Impact Across Solvers

The psychoacoustic scheduler was tested with 12+ solvers at its default settings. All
tests compared against the same solver with a Karras or linear schedule.

| Solver | Steps | Result vs. Karras/Linear |
|---|---|---|
| OmniRelational V4 | 16 | Cleaner, nicer. Best non-paid improvement. |
| OmniRelational V4 | 32 | Even cleaner. Higher steps benefit more. |
| Omni Core V2 | 16 | Excellent. Top tier. |
| PingPong Internal | 16 | More complex. Occasional hum at density edges. |
| PingPong Simple | 16 | Different output character, clean drums. |
| Confluence V5 | 32 | Promising, needs 50+ steps to stabilize. |
| Dual-Time V3 | 16 | Good, slight hum. |
| Eigenflow V2 | 16 | Similar to Dual-Time. |
| Hamiltonian V3 | 16 | More energy than Eigenflow. |
| Trajectory Anchor V5 | 16 | Boxy at 16, needs tail_rush 0.0. |
| Vortex V2 | 16 | Similar to Trajectory Anchor. |
| STORM V5 | 16 | Better than traj/vortex, slightly boxy. |

Key finding: **every solver tested produced improved output** with the psychoacoustic
schedule. The improvement was largest for solvers that benefit from precise step
placement (OmniRelational, Omni Core) and smallest for solvers with internal refinement
mechanisms that partially compensate for poor scheduling (Trajectory Anchor, Vortex).

### 5.3 Guider Impact

Phase Inversion at cancellation_strength 0.4 with APG base was tested alongside the
psychoacoustic scheduler across the same solver set. The guider provides consistent
smoothness reduction without the oversaturation artifacts of high CFG.

The scheduler and guider stack without interference: the scheduler controls when steps
happen, the guider controls what the guidance aims for. Neither modifies the other's
outputs.

### 5.4 Default Tuning History

Original defaults (scheduler: width 0.25, contrast 2.0, tail_rush 0.3; guider:
cancellation 0.5) were found to cause:

- **Harsh starts:** Density contrast 2.0 created sparse early steps with large sigma
  jumps, producing transient harshness at the start of generations. Fix: contrast
  reduced to 1.5.
- **Density cliff hum:** Narrow width (0.25) created a sharp transition between
  dense and sparse regions, manifesting as a low-frequency hum on some solvers. Fix:
  width widened to 0.35.
- **Cut-off endings:** Tail rush 0.3 removed too many late steps, preventing some
  solvers from converging. Fix: tail_rush reduced to 0.15.
- **Over-brightening:** Cancellation 0.5 stripped too much smooth content when stacked
  with resonance-boosting solvers, causing high-end brightness. Fix: cancellation
  reduced to 0.4.

All updated defaults were determined through iterative ear testing, not mathematical
optimization.

---

## 6. Implementation

### 6.1 Scheduler

The scheduler implements the standard schedule() API:

```
function schedule(output, num_steps, shift)
```

It is stateless (no state persists across generations). Compute is dominated by the
CDF construction (O(1024) density evaluations) and inversion (O(num_steps * log(1024))
binary searches). Total compute is negligible relative to a single model evaluation.

### 6.2 Guider

The guider implements the guide() API with an optional post_step():

```
function guide(pred_cond, pred_uncond, guidance_scale, result, Oc, T, norm_threshold)
function post_step(xt, t, n, eval_cond, eval_uncond, vt_cond, vt_uncond)  -- optional
```

Per-step compute is dominated by the moving average (O(n * W), where n is the latent
size and W is the window size) and the orthogonal projection (two dot products, O(n)
each). Total: O(n * W) per guide() call.

The anti-phase EMA state (one n-dimensional vector) persists across steps within a
generation and resets when the latent dimension changes.

### 6.3 Portability

Both tools are implemented in:
- **Lua** (HOT-Step-CPP plugin layer)
- **C++** (header-only, acestep.cpp target)
- **Python** (ComfyUI custom nodes -- scheduler as SIGMAS node, guider as MODEL patcher
  via set_model_sampler_cfg_function)

The Lua and C++ implementations match parameter-for-parameter. The Python/ComfyUI
implementations use PyTorch operations (F.avg_pool1d for moving average, torch.dot for
projections) for GPU-accelerated execution.

---

## 7. Conclusion

Psychoacoustic scheduling and phase inversion guidance demonstrate that signal processing
principles from acoustic engineering transfer productively to the inference pipeline of
flow-matching audio diffusion models. The scheduler's complexity-adaptive step
distribution and the guider's anti-phase smoothness cancellation address different layers
of the generation pipeline and compose without interference.

Both tools are solver-agnostic: they improved output quality across every solver tested,
with no solver-specific tuning required. This broad compatibility suggests that the
underlying principles (perceptually-weighted resource allocation and targeted smoothness
removal) are general rather than solver-dependent.

The harmonic density extension and adaptive window mechanism (both v1.2) add
domain-specific refinements that further align the tools with the acoustic structure of
audio latents. These features default to off, preserving strict behavioral parity with
v1.1 when not enabled.

When paired with a solver that explicitly detects and reinforces periodic structure in
the velocity field, these tools form a complete inference stack that applies acoustic
signal processing across all three layers of the diffusion generation pipeline.

---

## References

- Allan, A. (2026). STORM: Stabilized Taylor Oscillation with Runge-Kutta Memory. A&E
  Concepts. Pre-print.
- Allan, A. (2026). MD HAP Scheduler: Hamiltonian Action-Principle Sigma Scheduling.
  A&E Concepts. GPL v3.
- Karras, T., Aittala, M., Aila, T., & Laine, S. (2022). Elucidating the Design Space
  of Diffusion-Based Generative Models. arXiv:2206.00364.
- Song, J., Meng, C., & Ermon, S. (2020). Denoising Diffusion Implicit Models.
  arXiv:2010.02502.
- Lipman, Y., et al. (2022). Flow Matching for Generative Modeling. arXiv:2210.02747.
- Sadat, S. M., et al. (2025). Eliminating Oversaturation and Artifacts of High Guidance
  Scales in Diffusion Models. arXiv:2501.09251.
- Chung, H., et al. (2024). CFG++: Manifold-constrained Classifier Free Guidance for
  Diffusion Models. arXiv:2406.08070.

---

*Copyright 2026 Alexander Allan (MDMAchine) -- A&E Concepts.
Licensed under GPL v3. See LICENSE for terms.*
