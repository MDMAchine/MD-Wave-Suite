# ============================================================================
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Alexander Allan (MDMAchine) -- A&E Concepts
#
# MD Phase Inversion Guidance v1.1 -- Anti-Phase Noise Cancellation
# ComfyUI node port from md_phase_inversion.lua
#
# Noise cancellation for latent space: decomposes uncond into smooth
# (generic) + specific components, generates anti-phase vector to cancel
# AI smoothness. Sigma-adaptive. Uses APG as base layer by default.
# ============================================================================

import torch
import torch.nn.functional as F
import math


class MD_Phase_Inversion_Guider:
    """
    Anti-phase noise cancellation guider. Wraps the model's cfg_function
    to decompose uncond into smooth/specific components and subtract the
    orthogonal smooth garbage via anti-phase cancellation.
    """

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "model": ("MODEL",),
                "cancellation_strength": ("FLOAT", {
                    "default": 0.4, "min": 0.0, "max": 1.5, "step": 0.05,
                    "tooltip": "Anti-phase gain. 0 = off (standard CFG). 0.4 = recommended."
                }),
                "smooth_window": ("INT", {
                    "default": 8, "min": 2, "max": 32, "step": 2,
                    "tooltip": "Moving average window for DC extraction. 8 = good for audio."
                }),
                "sigma_focus": ("FLOAT", {
                    "default": 0.5, "min": 0.1, "max": 0.9, "step": 0.05,
                    "tooltip": "Sigma where cancellation peaks."
                }),
                "sigma_bandwidth": ("FLOAT", {
                    "default": 0.3, "min": 0.1, "max": 0.6, "step": 0.05,
                    "tooltip": "Width of sigma-adaptive window."
                }),
                "momentum": ("FLOAT", {
                    "default": 0.0, "min": -0.8, "max": 0.0, "step": 0.05,
                    "tooltip": "EMA damping on anti-phase vector. 0 = off. -0.3 to -0.5 if enabled."
                }),
            }
        }

    RETURN_TYPES = ("MODEL",)
    FUNCTION = "apply"
    CATEGORY = "sampling/custom_guiders"

    def apply(self, model, cancellation_strength, smooth_window,
              sigma_focus, sigma_bandwidth, momentum):

        m = model.clone()
        cancel_str = cancellation_strength
        window = smooth_window
        focus = sigma_focus
        bw = sigma_bandwidth
        mom = momentum

        anti_phase_ema = [None]  # mutable container for closure

        def phase_inversion_cfg(args):
            cond = args["cond_denoised"]
            uncond = args["uncond_denoised"]
            cfg_scale = args["cond_scale"]
            sigma = args["sigma"]

            # Standard CFG base
            result = uncond + cfg_scale * (cond - uncond)

            if cancel_str < 1e-8:
                return result

            # Current sigma value
            sig = float(sigma.flatten()[0])

            # Moving average of uncond (smooth extraction)
            # Reshape for avg_pool1d: [1, 1, N]
            orig_shape = uncond.shape
            flat = uncond.reshape(1, 1, -1)
            pad_left = (window - 1) // 2
            pad_right = window - 1 - pad_left
            padded = F.pad(flat, (pad_left, pad_right), mode="reflect")
            uncond_smooth = F.avg_pool1d(padded, kernel_size=window, stride=1)
            uncond_smooth = uncond_smooth.reshape(orig_shape)

            # Anti-phase vector: orthogonal smooth component
            cond_flat = cond.reshape(-1)
            smooth_flat = uncond_smooth.reshape(-1)
            dot_sc = torch.dot(smooth_flat, cond_flat)
            dot_cc = torch.dot(cond_flat, cond_flat) + 1e-8
            proj_scale = dot_sc / dot_cc
            anti_phase = uncond_smooth - proj_scale * cond

            # Momentum EMA
            if mom != 0.0:
                if anti_phase_ema[0] is None:
                    anti_phase_ema[0] = anti_phase.clone()
                else:
                    anti_phase_ema[0] = anti_phase + mom * anti_phase_ema[0]
                    anti_phase = anti_phase_ema[0]

            # Sigma-adaptive weight
            dist = (sig - focus) / max(bw, 1e-8)
            sigma_w = math.exp(-0.5 * dist * dist)
            eff_cancel = cancel_str * sigma_w

            # Subtract anti-phase
            result = result - eff_cancel * anti_phase

            return result

        m.set_model_sampler_cfg_function(phase_inversion_cfg)

        return (m,)


NODE_CLASS_MAPPINGS = {
    "MD_Phase_Inversion_Guider": MD_Phase_Inversion_Guider,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "MD_Phase_Inversion_Guider": "MD Phase Inversion Guider v1.1",
}
