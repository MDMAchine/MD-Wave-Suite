# ============================================================================
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Alexander Allan (MDMAchine) -- A&E Concepts
#
# MD Psychoacoustic Scheduler v1.1 -- Complexity-Adaptive Sigma Decay
# ComfyUI node port from md_psychoacoustic.lua
#
# Clusters step density around phase transition zones using psychoacoustic
# masking curves. Optional Fibonacci golden-ratio spacing. Focuses compute
# where perceptual impact is highest.
# ============================================================================

import torch
import math

PHI_INV = 0.6180339887498949  # 1 / golden ratio


class MD_Psychoacoustic_Scheduler:
    """
    Generates a sigma schedule that clusters step density around the phase
    transition zone using a Gaussian masking curve. Drop-in replacement for
    KarrasScheduler, BasicScheduler, etc.
    """

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "model": ("MODEL",),
                "steps": ("INT", {
                    "default": 20, "min": 1, "max": 200, "step": 1,
                    "tooltip": "Total number of denoising steps."
                }),
                "denoise": ("FLOAT", {
                    "default": 1.0, "min": 0.0, "max": 1.0, "step": 0.01,
                    "tooltip": "Fraction of the full schedule to use. 1.0 = full denoise."
                }),
                "transition_center": ("FLOAT", {
                    "default": 0.45, "min": 0.15, "max": 0.75, "step": 0.05,
                    "tooltip": "Sigma value where steps cluster. 0.45 for ACE-Step."
                }),
                "transition_width": ("FLOAT", {
                    "default": 0.35, "min": 0.05, "max": 0.50, "step": 0.05,
                    "tooltip": "Width of the high-density zone. Wider = smoother transitions."
                }),
                "density_contrast": ("FLOAT", {
                    "default": 1.5, "min": 1.0, "max": 5.0, "step": 0.25,
                    "tooltip": "Step density ratio: peak vs background. 1 = uniform."
                }),
                "fibonacci_blend": ("FLOAT", {
                    "default": 0.0, "min": 0.0, "max": 1.0, "step": 0.1,
                    "tooltip": "Blend with golden-ratio Fibonacci spacing. 0 = pure complexity curve."
                }),
                "tail_rush": ("FLOAT", {
                    "default": 0.15, "min": 0.0, "max": 0.8, "step": 0.05,
                    "tooltip": "Skip low-sigma detail steps. Lower = cleaner endings."
                }),
            }
        }

    RETURN_TYPES = ("SIGMAS",)
    FUNCTION = "generate"
    CATEGORY = "sampling/custom_schedulers"

    def generate(self, model, steps, denoise,
                 transition_center, transition_width, density_contrast,
                 fibonacci_blend, tail_rush):

        total_steps = steps
        if denoise < 1.0:
            total_steps = max(1, int(steps * denoise))

        # Get sigma range from model
        sigmas = self._build_schedule(
            total_steps, transition_center, transition_width,
            density_contrast, fibonacci_blend, tail_rush
        )

        # Scale to model's sigma range
        model_sampling = model.get_model_object("model_sampling")
        sigma_max = float(model_sampling.sigma_max)
        sigma_min = float(model_sampling.sigma_min)

        scaled = []
        for s in sigmas:
            scaled.append(sigma_min + (sigma_max - sigma_min) * s)
        scaled.append(0.0)  # terminal sigma

        return (torch.FloatTensor(scaled),)

    def _build_schedule(self, num_steps, center, width, contrast,
                        fib_blend, tail):
        EPS = 1e-8
        FINE_N = 1024

        # Step 1: Complexity-weighted density
        density = []
        density_sum = 0.0
        for i in range(FINE_N):
            sigma = 1.0 - i / (FINE_N - 1)
            dist = (sigma - center) / max(width, EPS)
            w = 1.0 + (contrast - 1.0) * math.exp(-0.5 * dist * dist)

            threshold = center - width
            if sigma < threshold:
                tail_factor = 1.0 - tail * (1.0 - sigma / max(threshold, EPS))
                tail_factor = max(0.2, min(1.0, tail_factor))
                w *= tail_factor

            density.append(w)
            density_sum += w

        # Build CDF
        cdf = []
        running = 0.0
        for i in range(FINE_N):
            running += density[i] / density_sum
            cdf.append(running)
        cdf[-1] = 1.0

        # Step 2: CDF inversion
        sigmas_c = []
        for s in range(num_steps + 1):
            target = s / max(num_steps, 1)
            lo, hi = 0, FINE_N - 1
            while lo < hi:
                mid = (lo + hi) // 2
                if cdf[mid] < target:
                    lo = mid + 1
                else:
                    hi = mid
            if 0 < lo < FINE_N:
                t_lo = cdf[lo - 1]
                t_hi = cdf[lo]
                dt = t_hi - t_lo
                frac = (target - t_lo) / dt if dt > EPS else 0.0
                sigmas_c.append(1.0 - (lo - 1 + frac) / (FINE_N - 1))
            else:
                sigmas_c.append(1.0 - s / max(num_steps, 1))

        # Step 3: Fibonacci schedule
        sigmas_f = None
        if fib_blend > 0.0:
            np_ = num_steps + 1
            pts = sorted([(i * PHI_INV) % 1.0 for i in range(np_)])
            sigmas_f = []
            for fp in pts:
                pulled = fp + 0.3 * math.sin(math.pi * fp) * (center - 0.5)
                pulled = max(0.0, min(1.0, pulled))
                sigmas_f.append(1.0 - pulled)
            sigmas_f.sort(reverse=True)

        # Step 4: Blend
        sigmas = []
        for i in range(num_steps + 1):
            if fib_blend > 0.0 and sigmas_f:
                sigmas.append((1.0 - fib_blend) * sigmas_c[i] + fib_blend * sigmas_f[i])
            else:
                sigmas.append(sigmas_c[i])

        # Force endpoints, monotonic
        sigmas[0] = 1.0
        sigmas[num_steps] = 0.0
        for i in range(1, num_steps + 1):
            if sigmas[i] >= sigmas[i - 1]:
                sigmas[i] = sigmas[i - 1] - EPS

        # Return num_steps values (not num_steps+1)
        return sigmas[:num_steps]


NODE_CLASS_MAPPINGS = {
    "MD_Psychoacoustic_Scheduler": MD_Psychoacoustic_Scheduler,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "MD_Psychoacoustic_Scheduler": "MD Psychoacoustic Scheduler v1.1",
}
