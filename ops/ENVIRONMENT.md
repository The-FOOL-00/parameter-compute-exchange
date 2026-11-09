# Environment Record — Phase -1 GPU Bring-Up

**Status: PENDING — this file is FILLED BY THE REMOTE PC**, by running
`scripts/bringup/run_all.sh` (Path A, WSL) or
`powershell -File scripts/bringup/run_all.ps1` (Path B, native Windows). Do not edit by
hand; the scripts append measured facts below the markers.

## Deployment machine

- Host: DESKTOP-7HG45VQ, Windows 10 (10.0.19045), AMD EPYC 7452 (32c/64t), 128 GB RAM
- GPU: 1× NVIDIA A100 80GB PCIe; Windows driver 596.36; CUDA 13.2
- Storage: ~446 GB system + ~10.9 TB data drive (all weights/caches/outputs live there)

## Path decision

<!-- BEGIN:MEASURED -->
- Chosen path: TBD
- CUDA tensor test passed inside compute environment: TBD (date/UTC)
- Backend serving 1.5B model: TBD
- Measured throughput (Qwen2.5-1.5B, temperature 0, batched): TBD tok/s
- Free VRAM probe method: TBD (`torch.cuda.mem_get_info()` / Windows nvidia-smi)
- WSL2 notes: TBD
- Linux NVIDIA packages found/purged: TBD
<!-- END:MEASURED -->

## Phase 1 projected budget (written by cost_estimator once tok/s is measured)

- TBD: projected GPU-hours for Phase 1 pilot (Qwen 1.5B vs 70B reference; AIME + SimpleQA;
  S1/S2; k ≤ 64).
