![Wave Suite](assets/wave_suite_header_animated.svg)

# MD Wave Suite
### Standing Wave + Psychoacoustic + Phase Inversion
**Acoustic Signal Processing Plugins for Flow-Matching Audio Diffusion**

*Alexander Allan (MDMAchine) - A&E Concepts - GPL v3*

---

## What Is Wave Suite?

Three inference plugins for ACE-Step and other flow-matching audio diffusion models. A solver, a scheduler, and a guider, each applying concepts from acoustic engineering and signal processing to latent space diffusion. They stack, but each works independently with any other solver, scheduler, or guider.

**MD Standing Wave** (solver) detects resonant standing wave patterns in the velocity field and phase-locks integration to reinforce them, producing output with a distinctive tonal character that no other solver achieves.

**MD Psychoacoustic** (scheduler) clusters step density around the phase transition zone where the model makes its core structural decisions, using psychoacoustic masking curves instead of uniform or Karras spacing.

**MD Phase Inversion** (guider) applies noise cancellation from live sound engineering to the guidance system, decomposing uncond into smooth/generic and specific components and subtracting the generic smoothness via an anti-phase vector.

**Validated on:** ACE-Step 2.6B, ACE-Step XL Turbo 4B
**Deployment:** Lua plugin (HOT-Step) - C++ header-only - ComfyUI (planned)
**License:** GPL v3

---

## Quick Start

**Recommended full-stack settings:**

| Setting | Value |
|---|---|
| Solver | MD Standing Wave |
| Scheduler | MD Psychoacoustic |
| Guider | MD Phase Inversion |
| Steps | 20 |
| CFG | 6 |
| Shift | 3 |

All defaults are ear-tested. Drop the lua files into your HOT-Step plugins directory, select the three plugins, and generate.

---

## Standing Wave Solver (v1.3)

Treats the denoising trajectory like sound waves trapped in a tuned acoustic cavity. Maintains a circular buffer of past velocity fields, runs autocorrelation to find dominant resonant periods, decomposes velocity into resonant + transient components, and applies differential gain.

### Algorithm

```
Input: xt (latent), vt (velocity), t_curr, t_prev, n
|
+-- History buffer (circular, configurable depth)
|
+-- Deep scan autocorrelation (strided, lags 1..max_lag)
|   +-- Find dominant period (highest autocorrelation peak)
|   +-- Extract mode direction (averaged velocity at resonant intervals)
|
+-- Velocity decomposition
|   +-- Resonant = projection onto mode direction (boosted)
|   +-- Transient = orthogonal remainder (damped)
|
+-- Anti-node snap (nudge toward constructive interference peaks)
+-- Euler update with modified velocity
+-- NaN guard with Euler fallback
|
Output: xt (modified in place)
```

### Step Range Behavior

| Steps | Character | Endings |
|---|---|---|
| 10-12 | Aggressive, raw, punchy | Natural |
| 14-16 | Expressive, detailed | Natural |
| 20 | Musical, balanced | Natural outro (recommended) |
| 24 | Intense, driven | Intense outro, still resolves |
| 28+ | Full cavity mode | Continuous energy (by design) |

The 28+ continuous energy behavior is architectural: the solver reinforces periodicity throughout the run, and at high step counts the trajectory commits before any late-stage intervention can change it. This is useful for DJ mixing and continuous mix contexts.

**Rule of thumb:** Set cavity_depth = steps - 2 for full history access.

### Parameters

| Parameter | Default | Notes |
|---|---|---|
| Resonance Gain | 0.23 | Main character control. 0 = pure Euler. |
| Transient Damping | 0.3 | Suppression of non-resonant components. |
| Cavity Depth | 20 | Match to step count. Max 64. |
| Deep Scan | on | Extended lag search with strided compute. |
| Deep Scan Max Lag | 24 | Max autocorrelation lag. Max 48. |
| Deep Scan Stride | 4 | Sample every Nth element. Keeps deep scan fast. |
| Anti-Node Snap | 0.05 | Sharpening. Lower = less high-end crispiness. |
| Eta | 0.0 | SDE noise. 0 = pure ODE. |

---

## Psychoacoustic Scheduler (v1.1)

Generates a sigma schedule that clusters step density around the phase transition zone using a Gaussian masking curve. The model makes its core structural decisions in a narrow sigma band -- this scheduler allocates budget where it matters instead of spreading it uniformly.

### Algorithm

```
1. Compute density weight at 1024 sigma points:
   weight(s) = 1 + (contrast - 1) * exp(-0.5 * ((s - center) / width)^2)
   Apply tail rush reduction below transition zone.

2. Build CDF from density profile.

3. Invert CDF via binary search to map evenly-spaced
   targets to sigma values (steps cluster at high-density zones).

4. Optional: blend with Fibonacci golden-ratio spacing.

5. Force endpoints, enforce monotonic decrease, apply shift warp.
```

### Parameters

| Parameter | Default | Notes |
|---|---|---|
| Transition Center | 0.45 | Sigma where structure forms. 0.45 for ACE-Step. |
| Transition Width | 0.35 | Width of dense zone. Wider = smoother transitions. |
| Density Contrast | 1.5 | Peak-to-background density ratio. |
| Fibonacci Blend | 0.0 | Blend with golden-ratio spacing. |
| Tail Rush | 0.15 | Skip low-sigma steps. Lower = cleaner endings. |

**Solver-agnostic.** Tested with 12+ solvers. Improves output quality across the board.

---

## Phase Inversion Guider (v1.1)

Noise cancellation for latent space guidance. Decomposes uncond into a smooth (generic) component and a specific component, then subtracts the smooth part via orthogonal projection, canceling the "AI smoothness" without the oversaturation of high CFG.

### Algorithm

```
1. Base guidance: APG (recommended) or standard CFG.

2. Extract smooth component of uncond via moving average.

3. Anti-phase vector:
   anti_phase = uncond_smooth - proj_onto_cond(uncond_smooth)
   (orthogonal smooth garbage that has nothing to do with the prompt)

4. Sigma-adaptive cancellation:
   effective = strength * exp(-0.5 * ((sigma - focus) / bandwidth)^2)

5. Subtract anti-phase from guided result.
```

### Parameters

| Parameter | Default | Notes |
|---|---|---|
| Cancellation Strength | 0.4 | Anti-phase gain. 0 = off. |
| Smooth Window | 8 | Moving average window for DC extraction. |
| Sigma Focus | 0.5 | Sigma where cancellation peaks. |
| Sigma Bandwidth | 0.3 | Width of sigma-adaptive window. |
| APG Base | on | Use APG as base layer (recommended). |
| Detail Recovery | off | Post-step texture injection. **Off by default.** |
| Momentum | 0.0 | EMA damping on anti-phase vector. |

**Solver-agnostic.** At CFG 0 the guider is bypassed (no uncond to decompose). The scheduler still works at CFG 0.

---

## Deployment

### Lua (HOT-Step-CPP)

Place in your HOT-Step plugins directory:

```
plugins/
  solvers/
    md_standing_wave.lua
  schedulers/
    md_psychoacoustic.lua
  guidance/
    md_phase_inversion.lua
```

The plugins appear in the solver, scheduler, and guidance dropdowns.

### C++ (acestep.cpp / sidestep)

Header-only implementations. Drop into your project:

```cpp
#include "md_standing_wave.hpp"
#include "md_psychoacoustic.hpp"
#include "md_phase_inversion.hpp"

md::StandingWaveParams sw_params;
sw_params.resonance_gain = 0.23f;
sw_params.deep_scan = true;

md::StandingWaveSolver solver;
solver.step(xt, vt, t_curr, t_prev, n, sw_params);
```

### ComfyUI (planned)

Python node ports are planned. The scheduler (pure math, no state) is the simplest port target.

---

## Files

| File | Description |
|---|---|
| `lua/md_standing_wave.lua` | Standing Wave solver v1.3 |
| `lua/md_psychoacoustic.lua` | Psychoacoustic scheduler v1.1 |
| `lua/md_phase_inversion.lua` | Phase Inversion guider v1.1 |
| `hpp/md_standing_wave.hpp` | C++ header port v1.3 |
| `hpp/md_psychoacoustic.hpp` | C++ header port v1.1 |
| `hpp/md_phase_inversion.hpp` | C++ header port v1.1 |
| `docs/MD_WAVE_SUITE_DOCUMENTATION.md` | Full technical documentation |
| `docs/MD_Standing_Wave_User_Manual.md` | Standing Wave user manual |
| `docs/MD_Psychoacoustic_User_Manual.md` | Psychoacoustic user manual |
| `docs/MD_Phase_Inversion_User_Manual.md` | Phase Inversion user manual |
| `docs/MD_Wave_Suite_Usage_Guide.md` | Combined usage guide |

---

## Version History

| Plugin | Version | Key Changes |
|---|---|---|
| Standing Wave | v1.0 | Initial release. Lag-8 cap, depth max 12. |
| Standing Wave | v1.1 | Deep scan mode, strided autocorrelation, step-0 reset fix. |
| Standing Wave | v1.2 | Ear-tested defaults, cavity tuning removed. |
| Standing Wave | v1.3 | Cleaned dead code. Pure ASCII. Documented step range behavior. |
| Psychoacoustic | v1.0 | Initial release. |
| Psychoacoustic | v1.1 | Ear-tested defaults: width 0.35, contrast 1.5, tail rush 0.15. |
| Phase Inversion | v1.0 | Initial release. |
| Phase Inversion | v1.1 | Cancellation strength 0.5 to 0.4. |

---

## Acknowledgments

- **[scragnog / Captain HOT-Step](https://github.com/scragnog/HOT-Step-CPP)**, HOT-Step-CPP maintainer. Primary validation target for all Lua plugins.
- **[serveurperso](https://github.com/ServeurpersoCom/acestep.cpp)**, acestep.cpp maintainer. C++ header port target.

---

## License

**GPL v3**, free for open-source use. See [`LICENSE`](LICENSE).

---

*Copyright 2026 Alexander Allan (MDMAchine) - A&E Concepts*
