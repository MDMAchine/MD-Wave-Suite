// ============================================================================
// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 Alexander Allan (MDMAchine) -- A&E Concepts
//
// MD Psychoacoustic Scheduler v1.1 -- Complexity-Adaptive Sigma Decay
// C++ header port from md_psychoacoustic.lua
//
// Clusters step density around phase transition zones using Gaussian
// masking curves. Optional Fibonacci golden-ratio spacing. Focuses
// compute where perceptual impact is highest.
//
// API: schedule(output, num_steps, shift)
//   output    - float array to write sigma values (length num_steps)
//   num_steps - number of steps
//   shift     - shift warp (1.0 = no warp)
// ============================================================================

#pragma once

#include <cmath>
#include <cstddef>
#include <vector>
#include <algorithm>

namespace md {

struct PsychoacousticParams {
    float transition_center = 0.45f;
    float transition_width  = 0.35f;
    float density_contrast  = 1.5f;
    float fibonacci_blend   = 0.0f;
    float tail_rush         = 0.15f;
};

class PsychoacousticScheduler {
public:
    void schedule(float* output, int num_steps, float shift,
                  const PsychoacousticParams& p = {})
    {
        constexpr float EPS  = 1e-8f;
        constexpr int FINE_N = 1024;
        constexpr float PHI_INV = 0.6180339887498949f; // 1/phi

        float center  = clamp(p.transition_center, 0.15f, 0.75f);
        float width   = clamp(p.transition_width,  0.05f, 0.50f);
        float contrast= clamp(p.density_contrast,  1.0f,  5.0f);
        float fib_b   = clamp(p.fibonacci_blend,   0.0f,  1.0f);
        float tail    = clamp(p.tail_rush,          0.0f,  0.8f);

        // --- Step 1: Complexity-weighted density at fine resolution ---
        float density[FINE_N];
        float density_sum = 0.0f;

        for (int i = 0; i < FINE_N; ++i) {
            float sigma = 1.0f - (float)i / (float)(FINE_N - 1);
            float dist = (sigma - center) / std::max(width, EPS);
            float w = 1.0f + (contrast - 1.0f) * std::exp(-0.5f * dist * dist);

            // Tail rush
            float threshold = center - width;
            if (sigma < threshold) {
                float tail_factor = 1.0f - tail * (1.0f - sigma / std::max(threshold, EPS));
                tail_factor = clamp(tail_factor, 0.2f, 1.0f);
                w *= tail_factor;
            }

            density[i] = w;
            density_sum += w;
        }

        // Build CDF
        float cdf[FINE_N];
        float running = 0.0f;
        for (int i = 0; i < FINE_N; ++i) {
            running += density[i] / density_sum;
            cdf[i] = running;
        }
        cdf[FINE_N - 1] = 1.0f;

        // --- Step 2: CDF inversion to sigma schedule ---
        std::vector<float> sigmas_c(num_steps + 1);
        for (int s = 0; s <= num_steps; ++s) {
            float target = (float)s / std::max(num_steps, 1);
            // Binary search
            int lo = 0, hi = FINE_N - 1;
            while (lo < hi) {
                int mid = (lo + hi) / 2;
                if (cdf[mid] < target) lo = mid + 1; else hi = mid;
            }
            if (lo > 0 && lo < FINE_N) {
                float t_lo = cdf[lo - 1];
                float t_hi = cdf[lo];
                float dt = t_hi - t_lo;
                float frac = (dt > EPS) ? (target - t_lo) / dt : 0.0f;
                sigmas_c[s] = 1.0f - ((float)(lo - 1) + frac) / (float)(FINE_N - 1);
            } else {
                sigmas_c[s] = 1.0f - (float)s / std::max(num_steps, 1);
            }
        }

        // --- Step 3: Fibonacci schedule (if blending) ---
        std::vector<float> sigmas_f;
        if (fib_b > 0.0f) {
            int np = num_steps + 1;
            std::vector<float> pts(np);
            for (int i = 0; i < np; ++i) {
                pts[i] = std::fmod((float)i * PHI_INV, 1.0f);
            }
            std::sort(pts.begin(), pts.end());

            sigmas_f.resize(np);
            for (int i = 0; i < np; ++i) {
                float pulled = pts[i] + 0.3f * std::sin(3.14159265f * pts[i]) * (center - 0.5f);
                pulled = clamp(pulled, 0.0f, 1.0f);
                sigmas_f[i] = 1.0f - pulled;
            }
            std::sort(sigmas_f.begin(), sigmas_f.end(), std::greater<float>());
        }

        // --- Step 4: Blend ---
        std::vector<float> sigmas(num_steps + 1);
        for (int i = 0; i <= num_steps; ++i) {
            if (fib_b > 0.0f && !sigmas_f.empty()) {
                sigmas[i] = (1.0f - fib_b) * sigmas_c[i] + fib_b * sigmas_f[i];
            } else {
                sigmas[i] = sigmas_c[i];
            }
        }

        // Force endpoints
        sigmas[0] = 1.0f;
        sigmas[num_steps] = 0.0f;

        // Monotonic decrease
        for (int i = 1; i <= num_steps; ++i) {
            if (sigmas[i] >= sigmas[i - 1]) {
                sigmas[i] = sigmas[i - 1] - EPS;
            }
        }

        // Shift warp
        if (shift != 1.0f) {
            for (int i = 0; i <= num_steps; ++i) {
                float t = sigmas[i];
                sigmas[i] = shift * t / (1.0f + (shift - 1.0f) * t);
            }
        }

        // Write output (num_steps values)
        for (int i = 0; i < num_steps; ++i) {
            output[i] = sigmas[i];
        }
    }

private:
    static float clamp(float v, float lo, float hi) {
        return v < lo ? lo : (v > hi ? hi : v);
    }
};

} // namespace md
