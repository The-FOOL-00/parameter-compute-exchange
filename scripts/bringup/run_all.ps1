# Phase -1 bring-up, Path B (native Windows). Idempotent. Run from repo root:
#   powershell -ExecutionPolicy Bypass -File scripts/bringup/run_all.ps1
$ErrorActionPreference = "Continue"
$repo = Split-Path $PSScriptRoot -Parent | Split-Path -Parent
Set-Location $repo
"logPath=ops/BRINGUP_LOG.md" | Out-Null
function Say($m) {
  $line = "[{0}] {1}" -f (Get-Date -Format "u"), $m
  Add-Content -Path "ops\BRINGUP_LOG.md" -Value $line
  Write-Host $line
}
Say "=== Bring-up (native Windows, Path B) started ==="

# ---- Step 1: GPU visible on Windows side ----
$smi = Get-Command nvidia-smi -ErrorAction SilentlyContinue
if (-not $smi) { $smi = Get-Item "C:\Windows\System32\nvidia-smi.exe" -ErrorAction SilentlyContinue }
if ($smi) { Say "nvidia-smi (Windows side):"; & $smi.Source | Select-Object -First 12 | ForEach-Object { Add-Content "ops\BRINGUP_LOG.md" $_; Write-Host $_ } }
else { Say "nvidia-smi not found on PATH — check driver install; continuing to torch test which is authoritative" }

# ---- Step 2: python + torch CUDA test ----
$py = Get-Command python -ErrorAction SilentlyContinue
if (-not $py) { Say "python not found — install Python 3.11+ (winget install Python.Python.3.12) then re-run"; exit 1 }
Say "python: $(& python --version)"
$test = @"
import importlib.util, sys, subprocess
if importlib.util.find_spec('torch') is None:
    subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', 'torch',
                    '--index-url', 'https://download.pytorch.org/whl/cu126'])
import torch
print('torch', torch.__version__, 'cuda_built:', torch.backends.cuda.is_built())
print('is_available:', torch.cuda.is_available())
if torch.cuda.is_available():
    print('device:', torch.cuda.get_device_name(0))
    free, total = torch.cuda.mem_get_info()
    print(f'VRAM free {free/2**30:.1f} GiB / {total/2**30:.1f} GiB')
    x = torch.randn(1024, 1024, device='cuda')
    print('matmul sum:', (x @ x).sum().item())
    print('CUDA_TEST: PASS')
else:
    print('CUDA_TEST: FAIL — install CUDA-capable driver / check GPU')
"@
$tmp = New-TemporaryFile; Set-Content -Path $tmp -Value $test -Encoding UTF8
python $tmp.FullName 2>&1 | ForEach-Object { Add-Content "ops\BRINGUP_LOG.md" $_; Write-Host $_ }

# ---- Step 3: llama-server smoke test ----
Say "Step 3 (serve): run scripts/bringup/serve_smoke_test.ps1 to serve Qwen2.5-1.5B GGUF and measure tok/s."
Say "=== Bring-up finished; paste PASS/FAIL + tok/s into ops/ENVIRONMENT.md MEASURED block, commit, push ==="
