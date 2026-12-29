// ============================================================================
// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 Alexander Allan (MDMAchine) -- A&E Concepts
//
// MD Phase Inversion Guidance v1.1 -- Anti-Phase Noise Cancellation
// C++ header port from md_phase_inversion.lua
//
// Noise cancellation for latent space: decomposes uncond into smooth
// (generic) + specific components, generates anti-phase vector to cancel
// AI smoothness. Sigma-adaptive. Optional detail recovery via post_step.
//
// API:
//   guide(pred_cond, pred_uncond, scale, result, n, sigma, apg_fn)
//   post_step(xt, n)  [optional, when detail_recovery enabled]
// ============================================================================

#pragma once

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <vector>
#include <functional>

namespace md {

struct PhaseInversionParams {
    float cancellation_strength = 0.4f;
    int   smooth_window         = 8;
    float sigma_focus           = 0.5f;
    float sigma_bandwidth       = 0.3f;
    bool  detail_recovery       = false;
    float recovery_strength     = 0.1f;
    float recovery_floor        = 0.3f;
    bool  use_apg_base          = true;
    float momentum              = 0.0f;
};

class PhaseInversionGuider {
public:
    // APG callback type: void(cond, uncond, scale, result, n, norm_threshold)
    using ApgFn = std::function<void(const float*, const float*, float, float*, size_t, float)>;

    void reset() {
        m_anti_phase_ema.clear();
        m_step_index = 0;
    }

    void guide(const float* pred_cond, const float* pred_uncond,
               float guidance_scale, float* result, size_t n, float sigma,
               const PhaseInversionParams& p = {},
               float norm_threshold = 0.0f,
               ApgFn apg_fn = nullptr)
    {
        constexpr float EPS = 1e-8f;

        // Reset on dimension change
        if (n != m_last_n) {
            reset();
            m_last_n = n;
        }

        float cancel_str = clamp(p.cancellation_strength, 0.0f, 1.5f);
        int   window     = std::max(2, std::min(p.smooth_window, 32));
        float focus      = clamp(p.sigma_focus, 0.1f, 0.9f);
        float bandwidth  = clamp(p.sigma_bandwidth, 0.1f, 0.6f);
        float mom        = clamp(p.momentum, -0.8f, 0.0f);

        // Step 1: Base guidance
        if (p.use_apg_base && apg_fn) {
            apg_fn(pred_cond, pred_uncond, guidance_scale, result, n, norm_threshold);
        } else {
            // Standard CFG
            for (size_t i = 0; i < n; ++i) {
                result[i] = pred_uncond[i] + guidance_scale * (pred_cond[i] - pred_uncond[i]);
            }
        }

        if (cancel_str < EPS) {
            m_step_index++;
            return;
        }

        // Step 2: Moving average of uncond (smooth/DC extraction)
        std::vector<float> uncond_smooth(n);
        int half_w = window / 2;
        for (size_t i = 0; i < n; ++i) {
            float sum = 0.0f;
            int count = 0;
            for (int j = -half_w; j <= half_w; ++j) {
                int idx = (int)i + j;
                if (idx < 0) idx = 0;
                if (idx >= (int)n) idx = (int)n - 1;
                sum += pred_uncond[idx];
                count++;
            }
            uncond_smooth[i] = sum / (float)count;
        }

        // Step 3: Anti-phase vector = uncond_smooth - proj_onto_cond(uncond_smooth)
        float dot_sc = dot(uncond_smooth.data(), pred_cond, n);
        float dot_cc = dot(pred_cond, pred_cond, n) + EPS;
        float proj_scale = dot_sc / dot_cc;

        std::vector<float> anti_phase(n);
        for (size_t i = 0; i < n; ++i) {
            anti_phase[i] = uncond_smooth[i] - proj_scale * pred_cond[i];
        }

        // Step 4: Momentum EMA
        if (mom != 0.0f) {
            if (m_anti_phase_ema.empty()) {
                m_anti_phase_ema = anti_phase;
            } else {
                for (size_t i = 0; i < n; ++i) {
                    m_anti_phase_ema[i] = anti_phase[i] + mom * m_anti_phase_ema[i];
                }
                anti_phase = m_anti_phase_ema;
            }
        }

        // Step 5: Sigma-adaptive weight
        float dist = (sigma - focus) / std::max(bandwidth, EPS);
        float sigma_w = std::exp(-0.5f * dist * dist);
        float eff_cancel = cancel_str * sigma_w;

        // Step 6: Subtract anti-phase from result
        for (size_t i = 0; i < n; ++i) {
            result[i] -= eff_cancel * anti_phase[i];
        }

        m_step_index++;
    }

    // Optional post_step: detail recovery
    void post_step(float* xt, size_t n, const PhaseInversionParams& p = {})
    {
        constexpr float EPS = 1e-8f;

        if (!p.detail_recovery) return;
        float rec_str   = clamp(p.recovery_strength, 0.0f, 0.5f);
        float var_floor = clamp(p.recovery_floor, 0.05f, 1.0f);
        if (rec_str < EPS) return;

        // Global variance
        float mean = 0.0f;
        for (size_t i = 0; i < n; ++i) mean += xt[i];
        mean /= (float)n;

        float global_var = 0.0f;
        for (size_t i = 0; i < n; ++i) {
            float d = xt[i] - mean;
            global_var += d * d;
        }
        global_var /= (float)n;
        if (global_var < EPS) return;

        // Sliding window local variance
        int win = std::max(4, std::min((int)std::sqrt((float)n), 64));
        int half_w = win / 2;

        uint32_t rng_state = (42u + (uint32_t)m_step_index * 7919u) % 2147483647u;
        if (rng_state == 0) rng_state = 1;

        for (size_t i = 0; i < n; ++i) {
            // Local mean
            float local_mean = 0.0f;
            int count = 0;
            int jmin = std::max(0, (int)i - half_w);
            int jmax = std::min((int)n - 1, (int)i + half_w);
            for (int j = jmin; j <= jmax; ++j) {
                local_mean += xt[j];
                count++;
            }
            local_mean /= (float)count;

            // Local variance
            float local_var = 0.0f;
            for (int j = jmin; j <= jmax; ++j) {
                float d = xt[j] - local_mean;
                local_var += d * d;
            }
            local_var /= (float)count;

            float ratio = local_var / (global_var + EPS);
            if (ratio < var_floor) {
                float deficit = var_floor - ratio;
                float noise_scale = rec_str * deficit * std::sqrt(global_var);
                float u1 = std::max(lcg(rng_state), EPS);
                float u2 = lcg(rng_state);
                float noise = std::sqrt(-2.0f * std::log(u1)) * std::cos(6.2831853f * u2);
                xt[i] += noise_scale * noise;
            }
        }
    }

private:
    std::vector<float> m_anti_phase_ema;
    size_t   m_last_n     = 0;
    int      m_step_index = 0;

    static float clamp(float v, float lo, float hi) {
        return v < lo ? lo : (v > hi ? hi : v);
    }

    static float dot(const float* a, const float* b, size_t n) {
        float s = 0.0f;
        for (size_t i = 0; i < n; ++i) s += a[i] * b[i];
        return s;
    }

    static float lcg(uint32_t& state) {
        state = (uint32_t)((uint64_t)state * 1664525ULL + 1013904223ULL) & 0x7FFFFFFFu;
        return (float)state / 2147483648.0f;
    }
};

} // namespace md
