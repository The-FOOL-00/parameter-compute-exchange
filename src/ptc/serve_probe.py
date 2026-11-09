"""Shared-GPU etiquette probe: VRAM availability check before any run.

Usage: python -m src.ptc.serve_probe
Exit code 0 = OK to run (>=70 GiB free), 2 = queue instead, 1 = no GPU visible.
On Path A (WSL) use torch.cuda.mem_get_info(); the Windows-side nvidia-smi is the
cross-check per ops/RUNBOOK.md.
"""
import sys


def probe() -> int:
    try:
        import torch
    except ImportError:
        print("ServeProbe: torch not installed in this environment")
        return 1
    if not torch.cuda.is_available():
        print("ServeProbe: CUDA not available — bring-up incomplete (ops/RUNBOOK.md §0)")
        return 1
    free_b, total_b = torch.cuda.mem_get_info()
    free_gib, total_gib = free_b / 2**30, total_b / 2**30
    print(f"ServeProbe: {free_gib:.1f} GiB free / {total_gib:.1f} GiB total "
          f"on {torch.cuda.get_device_name(0)}")
    if free_gib >= 70:
        print("ServeProbe: OK to run")
        return 0
    print("ServeProbe: <70 GiB free — QUEUE the job, do not start it")
    return 2


if __name__ == "__main__":
    sys.exit(probe())
