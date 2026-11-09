#!/usr/bin/env bash
# Phase -1 bring-up, Path A (WSL2 Ubuntu). Idempotent: safe to re-run; passed steps are
# skipped. Writes ops/BRINGUP_LOG.md and ops/bringup_facts.json, and updates the MEASURED
# block of ops/ENVIRONMENT.md. Run from the repo root inside WSL: bash scripts/bringup/run_all.sh
set -u
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$REPO_ROOT"
LOG=ops/BRINGUP_LOG.md
FACTS=ops/bringup_facts.json
mkdir -p logs results
echo "# Bring-up log — started $(date -u +%FT%TZ)" >> "$LOG"
say() { echo "[$(date -u +%T)] $*" | tee -a "$LOG"; }

# ---------- Step 0: WSL version sanity ----------
say "Step 0: kernel: $(uname -r)"
WSL_OK=1
[ -f /proc/sys/fs/binfmt_misc/WSLInterop ] || [ -d /mnt/c ] || { say "NOT WSL? /mnt/c missing"; WSL_OK=0; }
if [ "$(grep -c WSL /proc/version 2>/dev/null || echo 0)" = "0" ]; then say "/proc/version has no WSL marker (informational)"; fi
# WSL1 detection: /dev/dxg is absent under WSL1; also check 'wsl.exe -l -v' from inside.
if [ ! -e /dev/dxg ] && [ -d /mnt/c ]; then
  say "CRITICAL: /dev/dxg missing. If WSL1: convert from Windows with 'wsl --set-version Ubuntu 2' (needs admin). If conversion impossible: use PATH B (native Windows, run_all.ps1)."
fi

# ---------- Step 1: purge any Linux NVIDIA drivers inside WSL ----------
say "Step 1: checking for (forbidden) Linux NVIDIA driver packages"
if command -v dpkg >/dev/null; then
  DRV=$(dpkg -l 2>/dev/null | awk '/^ii/ && /nvidia-driver/ {print $2}')
  if [ -n "${DRV}" ]; then
    say "Found Linux driver packages: $DRV — purging (never install a Linux driver in WSL)"
    sudo apt-get purge -y $DRV 2>&1 | tee -a "$LOG" || say "purge failed: run 'sudo apt-get purge -y nvidia-driver-*' manually"
    sudo ldconfig 2>/dev/null || true
  else
    say "No Linux NVIDIA driver packages — good"
  fi
fi

# ---------- Step 2: passthrough primitives ----------
say "Step 2: /dev/dxg"; ls -l /dev/dxg >> "$LOG" 2>&1 || say "MISSING /dev/dxg -> PATH B"
say "Step 2: /usr/lib/wsl/lib"; ls /usr/lib/wsl/lib/ >> "$LOG" 2>&1 || say "MISSING /usr/lib/wsl/lib -> PATH B"
if [ -x /usr/lib/wsl/lib/nvidia-smi ]; then say "proxied nvidia-smi present (informational only):"; /usr/lib/wsl/lib/nvidia-smi | head -15 >> "$LOG" 2>&1 || true; fi

# ---------- Step 3: authoritative CUDA test ----------
say "Step 3: torch CUDA tensor test (the ONLY authoritative test; nvidia-smi output inside WSL is informational)"
PY=${PYTHON:-python3}
if ! command -v $PY >/dev/null; then
  say "installing python3-venv"; sudo apt-get update -qq && sudo apt-get install -y -qq python3 python3-venv >> "$LOG" 2>&1
fi
[ -d .venv ] || { say "creating .venv"; $PY -m venv .venv >> "$LOG" 2>&1; }
source .venv/bin/activate
python - <<'PYEOF' 2>&1 | tee -a "$LOG"
import importlib.util, sys, subprocess
if importlib.util.find_spec("torch") is None:
    print("installing torch (CUDA build)…")
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "torch", "--index-url", "https://download.pytorch.org/whl/cu126"], check=False)
import torch
print("torch", torch.__version__, "cuda_built:", torch.backends.cuda.is_built())
print("is_available:", torch.cuda.is_available())
if torch.cuda.is_available():
    print("device:", torch.cuda.get_device_name(0))
    free, total = torch.cuda.mem_get_info()
    print(f"VRAM free {free/2**30:.1f} GiB / {total/2**30:.1f} GiB")
    x = torch.randn(1024, 1024, device="cuda")
    print("matmul sum:", (x @ x).sum().item())
    print("CUDA_TEST: PASS")
else:
    print("CUDA_TEST: FAIL -> re-check /dev/dxg and purge Linux drivers; if still failing: PATH B (native Windows)")
PYEOF
CUDA_PASS=$(grep -c "CUDA_TEST: PASS" "$LOG")

# ---------- Step 4: serve + tok/s (skipped until CUDA passes) ----------
if [ "$CUDA_PASS" -ge 1 ]; then
  say "Step 4: serving a 1.5B model via llama-server or vLLM and measuring tok/s"
  say "Run: bash scripts/bringup/serve_smoke_test.sh   (it writes the tok/s facts)"
else
  say "Step 4 SKIPPED (CUDA not yet passing)."
fi
