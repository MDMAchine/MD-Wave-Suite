import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest
import torch

REPO_ROOT = Path(__file__).resolve().parent.parent

FORBIDDEN_RE = re.compile(
    r"Standing Wave|PingPong Internal|Omni Core|INTERNAL|[CD]:\\",
    re.IGNORECASE,
)


def _find_cpp_compiler():
    for name in ("g++", "clang++"):
        exe = shutil.which(name)
        if exe:
            return (name, exe)
    cl_exe = shutil.which("cl")
    if cl_exe:
        return ("cl", cl_exe)
    vs_vcvars = Path(
        r"C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars64.bat"
    )
    if vs_vcvars.exists():
        return ("vcvars_cl", str(vs_vcvars))
    return (None, None)


@pytest.mark.parametrize(
    "header_rel",
    [
        "hpp/md_phase_inversion_v1_1.hpp",
        "hpp/md_psychoacoustic_v1_1.hpp",
    ],
)
def test_cpp20_header_compile(header_rel):
    header_path = REPO_ROOT / header_rel
    assert header_path.exists(), f"Missing header: {header_path}"

    kind, tool = _find_cpp_compiler()
    assert kind is not None, "No C++20 compiler (g++, clang++, or MSVC cl.exe) found"

    with tempfile.TemporaryDirectory() as tmpdir:
        tu = Path(tmpdir) / "check.cpp"
        tu.write_text(f'#include "{header_path.as_posix()}"\nint main() {{ return 0; }}\n', encoding="utf-8")

        if kind in ("g++", "clang++"):
            cmd = [tool, "-std=c++20", "-Wall", "-Wextra", "-fsyntax-only", str(tu)]
            proc = subprocess.run(cmd, capture_output=True, text=True)
        elif kind == "cl":
            cmd = [tool, "/nologo", "/std:c++20", "/EHsc", "/Zs", str(tu)]
            proc = subprocess.run(cmd, capture_output=True, text=True)
        else:
            bat = Path(tmpdir) / "run_cl.bat"
            bat.write_text(
                f'@echo off\ncall "{tool}" >nul\ncl /nologo /std:c++20 /EHsc /Zs "{tu}"\n',
                encoding="utf-8",
            )
            proc = subprocess.run([str(bat)], capture_output=True, text=True)

        assert proc.returncode == 0, (
            f"C++20 compile failed for {header_rel}:\n"
            f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        )


def test_comfyui_mappings_and_synthetic_tensors():
    from comfyui import NODE_CLASS_MAPPINGS, NODE_DISPLAY_NAME_MAPPINGS

    assert "MD_Psychoacoustic_Scheduler" in NODE_CLASS_MAPPINGS
    assert "MD_Phase_Inversion_Guider" in NODE_CLASS_MAPPINGS
    assert "MD_Psychoacoustic_Scheduler" in NODE_DISPLAY_NAME_MAPPINGS
    assert "MD_Phase_Inversion_Guider" in NODE_DISPLAY_NAME_MAPPINGS

    sched_cls = NODE_CLASS_MAPPINGS["MD_Psychoacoustic_Scheduler"]
    guider_cls = NODE_CLASS_MAPPINGS["MD_Phase_Inversion_Guider"]

    sched_inputs = sched_cls.INPUT_TYPES()
    guider_inputs = guider_cls.INPUT_TYPES()
    assert "required" in sched_inputs
    assert "required" in guider_inputs
    assert sched_cls.RETURN_TYPES == ("SIGMAS",)
    assert guider_cls.RETURN_TYPES == ("MODEL",)

    # Synthetic model stub for scheduler
    class _DummySampling:
        sigma_max = 1.0
        sigma_min = 0.0

    class _DummyModel:
        def __init__(self):
            self.cfg_fn = None

        def get_model_object(self, key):
            assert key == "model_sampling"
            return _DummySampling()

        def clone(self):
            return _DummyModel()

        def set_model_sampler_cfg_function(self, fn):
            self.cfg_fn = fn

    model = _DummyModel()

    # Run Psychoacoustic Scheduler
    sched = sched_cls()
    (sigmas,) = sched.generate(
        model=model,
        steps=20,
        denoise=1.0,
        transition_center=0.45,
        transition_width=0.35,
        density_contrast=1.5,
        fibonacci_blend=0.2,
        tail_rush=0.15,
    )
    assert isinstance(sigmas, torch.Tensor)
    assert sigmas.shape == (21,)
    assert torch.isfinite(sigmas).all()
    assert float(sigmas[0]) == pytest.approx(1.0, abs=1e-5)
    assert float(sigmas[-1]) == pytest.approx(0.0, abs=1e-5)
    assert (sigmas[:-1] > sigmas[1:]).all(), "Sigmas must strictly decrease"

    # Run Phase Inversion Guider (default even smooth_window=8 and momentum=-0.3)
    guider = guider_cls()
    (wrapped_model,) = guider.apply(
        model=model,
        cancellation_strength=0.4,
        smooth_window=8,
        sigma_focus=0.5,
        sigma_bandwidth=0.3,
        momentum=-0.3,
    )
    assert wrapped_model.cfg_fn is not None

    torch.manual_seed(42)
    cond = torch.randn(1, 4, 64)
    uncond = torch.randn(1, 4, 64)
    out = wrapped_model.cfg_fn(
        {
            "cond_denoised": cond,
            "uncond_denoised": uncond,
            "cond_scale": 6.0,
            "sigma": torch.tensor([0.5]),
        }
    )
    assert out.shape == cond.shape
    assert torch.isfinite(out).all()


@pytest.mark.parametrize(
    "lua_rel,expected_table",
    [
        ("lua/md_psychoacoustic_v1_2.lua", "scheduler = {"),
        ("lua/md_phase_inversion_v1_2.lua", "guidance = {"),
        ("lua/md_psychoacoustic_v1_1.lua", "scheduler = {"),
        ("lua/md_phase_inversion_v1_1.lua", "guidance = {"),
    ],
)
def test_lua_scripts_structure(lua_rel, expected_table):
    path = REPO_ROOT / lua_rel
    assert path.exists(), f"Missing Lua script: {path}"
    text = path.read_text(encoding="utf-8")
    assert expected_table in text
    assert "function " in text
    assert text.count("{") == text.count("}"), f"Unbalanced braces in {lua_rel}"


def test_ip_scrub_and_svg_hygiene():
    scan_paths = [
        REPO_ROOT / "README.md",
        REPO_ROOT / "pyproject.toml",
        REPO_ROOT / "assets" / "md_wave_suite_header_animated.svg",
    ]
    for folder in ("docs", "lua", "hpp", "comfyui"):
        scan_paths.extend(sorted((REPO_ROOT / folder).glob("*")))

    hits = []
    for p in scan_paths:
        if not p.is_file():
            continue
        text = p.read_text(encoding="utf-8", errors="ignore")
        for idx, line in enumerate(text.splitlines(), 1):
            if FORBIDDEN_RE.search(line):
                hits.append(f"{p.relative_to(REPO_ROOT)}:{idx}: {line.strip()}")

    assert not hits, "Forbidden IP/path references found:\n" + "\n".join(hits)

    # Zero em dashes in README and animated SVG
    for rel in ("README.md", "assets/md_wave_suite_header_animated.svg"):
        content = (REPO_ROOT / rel).read_text(encoding="utf-8")
        assert "\u2014" not in content, f"Em dash found in {rel}"
        assert "&#x2014;" not in content, f"HTML em dash found in {rel}"

    # Verify animated SVG uses SMIL and zero JS
    svg = (REPO_ROOT / "assets/md_wave_suite_header_animated.svg").read_text(encoding="utf-8")
    assert 'viewBox="0 0 690 350"' in svg
    assert "<script" not in svg.lower()
    assert "<animate" in svg
    assert "feGaussianBlur" in svg
