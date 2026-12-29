# MD Psychoacoustic v1.1 — User Manual

**Type:** Scheduler
**Author:** Alexander Allan (MDMAchine) — A&E Concepts
**License:** GPL v3

---

## What It Does

Standard schedulers (Karras, cosine, linear) spread the AI's processing steps evenly across the entire generation, wasting equal effort on pure noise and micro-refinement. The AI makes its core structural decisions (pitch, key, rhythm, macro-structure) in a narrow sigma band. This scheduler concentrates step density around that critical window using a psychoacoustic masking curve, like a photographer using burst mode at the moment of action instead of shooting at a fixed interval.

This is a solver-agnostic tool. It pairs with any solver and improves output quality across the board.

---

## Quick Start

**Recommended starting settings (all defaults):**

- Phase Transition Center: **0.45**
- Transition Width: **0.35**
- Density Contrast: **1.5**
- Fibonacci Blend: **0.0**
- Tail Rush: **0.15**

These defaults were tested across 12+ solvers and consistently produced the best results.

---

## Parameters

### Phase Transition Center (default: 0.45)

The sigma value where the AI makes its core structural decisions. Steps cluster here.

- **0.45:** Default for ACE-Step. This is where structure forms (pitch, rhythm, key).
- **0.30-0.40:** Earlier structure. Shifts the dense zone toward the detail phase.
- **0.50-0.60:** Later structure. More steps allocated to the noisy early phase.

**Tip:** Unless you have a specific reason to change this, leave it at 0.45. It was determined from observing where ACE-Step's velocity field undergoes its sharpest transitions.

### Transition Width (default: 0.35)

How wide the high-density zone is around the transition center.

- **0.10-0.20:** Very narrow focus. Extreme clustering. Can cause harsh transitions at the edges where step density suddenly changes.
- **0.35:** Recommended. Wide enough to avoid density cliffs while still concentrating effort.
- **0.45-0.50:** Very wide. Spreads the clustering effect broadly. Approaches uniform spacing.

**Note:** The original default (0.25) caused audible harshness at the start of generations. Widening to 0.35 fixed this by giving early steps more gradual spacing transitions.

### Density Contrast (default: 1.5)

How much denser the transition zone is compared to the background.

- **1.0:** Uniform spacing. No clustering effect. The scheduler does nothing.
- **1.5:** Recommended. Gentle clustering. 1.5x more steps at the center vs the edges.
- **2.0:** Original default. Noticeable clustering. Can cause harsh starts at higher step counts because early steps are too sparse.
- **3.0-5.0:** Extreme clustering. Most steps packed around the center. Early and late phases are very sparse. Experimental only.

### Fibonacci Blend (default: 0.0)

Blends the complexity-weighted schedule with golden-ratio Fibonacci spacing. Fibonacci spacing naturally avoids integer resonance artifacts in step placement.

- **0.0:** Pure complexity curve. No Fibonacci.
- **0.3-0.5:** Hybrid. Adds some golden-ratio irregularity to the step placement.
- **1.0:** Pure Fibonacci spacing with attraction toward the transition center.

**Tip:** This is an experimental parameter. The pure complexity curve (0.0) tested best. Try Fibonacci blend for variety but don't expect consistent improvement.

### Tail Rush (default: 0.15)

How aggressively to skip through low-sigma detail steps, reallocating that budget to the structure phase.

- **0.0:** Even tail. No rushing. All late steps are evenly spaced.
- **0.15:** Recommended. Gentle rush. Saves a few steps from the tail without cutting off endings.
- **0.3:** Original default. Moderate rush. Can cause songs to not end cleanly, especially with solvers that need late steps to converge.
- **0.6-0.8:** Aggressive. Most of the tail is skipped. Only use at very high step counts (40+) where you have budget to spare.

**Note:** Tail rush directly affects whether songs end naturally. If endings are cut off or abrupt, reduce this first. The change from 0.3 to 0.15 was one of the key crispiness/ending fixes found during testing.

---

## Solver Pairing Results

All tests at v1.1 defaults unless noted, using Omni_Cracktro_WarezScene_V1 adapter:

| Solver | Steps | Result |
|---|---|---|
| MD Standing Wave v1.2 | 20 | Natural outro. Recommended pairing. |
| MD Standing Wave v1.2 | 24 | More intense outro. Top contender. |
| MD Standing Wave v1.2 | 32 | Full cavity mode. Unique character. |
| OmniRelational V4 | 16 | Clean, nice. Best non-paid option. |
| OmniRelational V4 | 32 | Even cleaner. Higher steps benefit this solver. |
| Omni Core V2 | 16 | Excellent. Top tier. |
| PingPong Internal | 16 | Complex, good. Ohhs and ahhs can become a hum. |
| PingPong Simple | 16 | Different output, clean drums, good buildup. |
| Confluence V5 | 32 | Promising but warbles. Needs 50+ steps. |
| Dual-Time V3 | 16 | Good, slight hum. |
| Eigenflow V2 | 16 | Similar to Dual-Time. |
| Hamiltonian V3 | 16 | Similar with more energy. |
| Trajectory Anchor V5 | 16 | Boxy, needs more steps. Try tail_rush 0.0. |
| Vortex V2 | 16 | Similar to Trajectory Anchor. |
| STORM V5 | 16 | Better than traj/vortex, still slightly boxy. |

**If a solver sounds boxy or fuzzy:** try tail_rush 0.0 or lower density_contrast to 1.25. Stateful solvers with refinement phases need more late steps.

---

## Version History

| Version | Changes |
|---|---|
| v1.0 | Initial release. |
| v1.1 | Ear-tested defaults: transition_width 0.25->0.35, density_contrast 2.0->1.5, tail_rush 0.3->0.15. |
