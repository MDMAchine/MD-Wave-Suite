![MD Wave Suite](assets/md_wave_suite_header_animated.svg)

# MD Wave Suite

**Psychoacoustic Scheduler (v1.2) + Phase Inversion Guider (v1.2) for Flow-Matching Audio Diffusion**

![Verification](https://img.shields.io/badge/verification-CI--verified%20via%20C%2B%2B20%20compile%20%2B%20pytest%3B%20live%20ComfyUI%20feedback%20welcome-00b8f0)
![License](https://img.shields.io/badge/license-GPL%20v3-4b8fe8)

*Alexander Allan (MDMAchine Audio) - A&E Concepts - GPL v3*

---

## Overview

MD Wave Suite brings acoustic signal processing to latent-space audio diffusion (ACE-Step 2.6B, ACE-Step XL Turbo 4B, and other flow-matching DiTs). Both components are solver-agnostic, stack cleanly together, and work independently with any ODE or SDE sampler.

- **MD Psychoacoustic Scheduler (v1.2):** Clusters sigma step density around the perceptual phase-transition zone using Gaussian masking curves, optional harmonic octave peaks, and optional golden-ratio Fibonacci blending.
- **MD Phase Inversion Guider (v1.2):** Applies anti-phase noise cancellation to latent guidance by decomposing the unconditional prediction into smooth (generic) and specific components, then subtracting the orthogonal smooth component with sigma-adaptive weighting and optional adaptive windowing.

---

## Three Runtimes

| Runtime | Directory | Files | Target |
|---|---|---|---|
| **Lua** | `lua/` | `md_psychoacoustic_v1_2.lua`, `md_phase_inversion_v1_2.lua` (v1.1 preserved) | HOT-Step-CPP |
| **C++20 Header-Only** | `hpp/` | `md_psychoacoustic_v1_1.hpp`, `md_phase_inversion_v1_1.hpp` | acestep.cpp / sidestep / native C++ |
| **ComfyUI (Python)** | `comfyui/` | `MD_Psychoacoustic_Scheduler.py`, `MD_Phase_Inversion_Guider.py` | ComfyUI custom nodes |

---

## Quickstart

### HOT-Step-CPP (Lua)

Copy the v1.2 Lua scripts into your HOT-Step plugins folders:

```text
plugins/
  schedulers/
    md_psychoacoustic_v1_2.lua
  guidance/
    md_phase_inversion_v1_2.lua
```

Recommended starting settings: **Steps: 20**, **CFG: 6**, **Shift: 3**, **Scheduler: MD Psychoacoustic**, **Guider: MD Phase Inversion**.

### ComfyUI

Clone this repository into `ComfyUI/custom_nodes/MD-Wave-Suite` and restart ComfyUI. Two nodes appear in the node menu:

- `MD Psychoacoustic Scheduler` (`sampling/custom_schedulers`, returns `SIGMAS`)
- `MD Phase Inversion Guider` (`sampling/custom_guiders`, wraps `MODEL`)

### C++20 Header-Only

Include either header directly in your C++20 project (zero external dependencies):

```cpp
#include "hpp/md_psychoacoustic_v1_1.hpp"
#include "hpp/md_phase_inversion_v1_1.hpp"
```

---

## Documentation

- [Psychoacoustic Scheduler User Manual](docs/MD_Psychoacoustic_User_Manual.md)
- [Phase Inversion Guider User Manual](docs/MD_Phase_Inversion_User_Manual.md)
- [Technical White Paper](docs/MD_Psychoacoustic_Phase_Inversion_White_Paper_v1.md)

---

## Verification

Run the mechanical verification suite locally:

```bash
pytest -v tests/test_wave_suite_verify.py
```

The suite compile-checks both C++20 headers, validates ComfyUI node schemas and synthetic tensor execution, and checks Lua structure and public-repo hygiene.

---

## More from MDMAchine Audio

- Website: [https://mdmachine.audio](https://mdmachine.audio)
- **BOUNCE** - Acoustic transient and dynamics processing
- **BALANCE** - Spectral balance and tonal sculpting
- **hs-link** - HOT-Step workflow bridge and tooling
- **STORM-Sampler** - Adaptive stiffness-switching ODE sampler for flow-matching diffusion

---

## License

GPL v3. See [LICENSE](LICENSE).
