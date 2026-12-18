#!/usr/bin/env python3
"""Read-only hardware diagnostic for the optional Windows GPU runner.

Does not install packages, download model weights, or start generation.
"""
from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
import sys


def command_output(args: list[str]) -> tuple[int, str]:
    try:
        result = subprocess.run(
            args, capture_output=True, text=True, timeout=20, check=False
        )
        return result.returncode, (result.stdout or result.stderr).strip()
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 1, str(exc)




def classify_hardware_headroom(
    available_ram_gb: object,
    free_disk_gb: object,
    nvidia_smi_available: bool,
) -> str:
    """Classify read-only diagnostic headroom; never authorizes model setup."""
    if not isinstance(available_ram_gb, (int, float)) or not isinstance(free_disk_gb, (int, float)):
        return "INCOMPLETE_DIAGNOSTIC"
    if available_ram_gb >= 8 and free_disk_gb >= 40 and nvidia_smi_available:
        return "READ_ONLY_DIAGNOSTIC_READY"
    return "HOLD_FOR_MORE_HEADROOM"


def main() -> int:
    report: dict[str, object] = {
        "platform": platform.platform(),
        "python": sys.version.split()[0],
        "cpu_architecture": platform.machine(),
        "system_ram_gb": None,
        "available_ram_gb": None,
        "hardware_headroom": "NOT_CHECKED",
        "nvidia_smi_available": shutil.which("nvidia-smi") is not None,
        "nvidia_smi": None,
        "torch_available": False,
        "cuda_available": False,
        "cuda_device": None,
        "free_disk_gb": None,
    }

    if os.name == "nt":
        code, output = command_output([
            "powershell", "-NoProfile", "-Command",
            "[math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory / 1GB, 2)"
        ])
        if code == 0:
            try:
                report["system_ram_gb"] = float(output)
            except ValueError:
                report["system_ram_gb"] = output

        code, output = command_output([
            "powershell", "-NoProfile", "-Command",
            "[math]::Round((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory / 1MB, 2)"
        ])
        if code == 0:
            try:
                report["available_ram_gb"] = float(output)
            except ValueError:
                report["available_ram_gb"] = output

    code, output = command_output([
        "nvidia-smi",
        "--query-gpu=name,memory.total,memory.free,driver_version",
        "--format=csv,noheader"
    ])
    if code == 0:
        report["nvidia_smi"] = output

    try:
        import torch  # type: ignore
        report["torch_available"] = True
        report["torch_version"] = torch.__version__
        report["cuda_available"] = bool(torch.cuda.is_available())
        if torch.cuda.is_available():
            report["cuda_device"] = torch.cuda.get_device_name(0)
            report["cuda_vram_gb"] = round(
                torch.cuda.get_device_properties(0).total_memory / (1024 ** 3), 2
            )
    except Exception as exc:  # diagnostic must report, not crash on missing torch
        report["torch_error"] = str(exc)

    try:
        usage = shutil.disk_usage(os.getcwd())
        report["free_disk_gb"] = round(usage.free / (1024 ** 3), 2)
    except OSError as exc:
        report["disk_error"] = str(exc)

    # This is a conservative headroom report, not model approval.
    report["hardware_headroom"] = classify_hardware_headroom(
        report.get("available_ram_gb"),
        report.get("free_disk_gb"),
        bool(report["nvidia_smi_available"]),
    )

    print(json.dumps(report, indent=2))
    if not report["nvidia_smi_available"]:
        print("RESULT: NVIDIA driver tools not found; GPU runner is not ready.")
        return 1
    if report["torch_available"] and not report["cuda_available"]:
        print("RESULT: PyTorch is installed but CUDA is unavailable.")
        return 1
    print("RESULT: Diagnostic completed. Hardware headroom: " + str(report["hardware_headroom"]) + ".")
    print("This is read-only hardware information only; it does not approve a model, installation, or generation.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
