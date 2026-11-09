# Path B smoke test: serve Qwen2.5-1.5B GGUF via llama-server and measure tok/s.
# Requires a CUDA build of llama.cpp's llama-server on PATH (see ops/RUNBOOK.md).
$ErrorActionPreference = "Stop"
$repo = Split-Path $PSScriptRoot -Parent | Split-Path -Parent
Set-Location $repo
function Say($m) { $l = "[{0}] {1}" -f (Get-Date -Format "u"),$m; Add-Content ops\BRINGUP_LOG.md $l; Write-Host $l }

# llama-server: GGUF weights downloaded by huggingface-cli directly on this PC:
#   $env:HF_ENDPOINT="https://hf-mirror.com"
#   huggingface-cli download Qwen/Qwen2.5-1.5B-Instruct-GGUF qwen2.5-1.5b-instruct-q8_0.gguf --local-dir models\gguf
$gguf = "models\gguf\qwen2.5-1.5b-instruct-q8_0.gguf"
if (-not (Test-Path $gguf)) { Say "GGUF missing: $gguf - download it first"; exit 1 }
$port = 8000
Start-Process -FilePath "llama-server" -ArgumentList "-m",$gguf,"-ngl","99","-c","8192","--port",$port `
  -RedirectStandardOutput logs\llama_smoke.log -RedirectStandardError logs\llama_smoke.err -NoNewWindow
Say "waiting for endpoint…"
$ok = $false
foreach ($i in 1..60) {
  Start-Sleep 5
  try { Invoke-RestMethod "http://127.0.0.1:$port/v1/models" -TimeoutSec 5 | Out-Null; $ok = $true; break } catch {}
}
if (-not $ok) { Say "llama-server did not come up; check logs\llama_smoke.err"; exit 1 }
Say "llama-server up; measuring tok/s"

$body = @{ model="default"; messages=@(@{role="user";content="Write a 300-word essay on tides."});
           max_tokens=512; temperature=0.0 } | ConvertTo-Json -Depth 4
$t0 = Get-Date
$r  = Invoke-RestMethod "http://127.0.0.1:$port/v1/chat/completions" -Method Post -Body $body -ContentType "application/json" -TimeoutSec 600
$dt = ((Get-Date) - $t0).TotalSeconds
Say ("SINGLE: {0} tokens in {1:0.0}s = {2:0.0} tok/s" -f $r.usage.completion_tokens, $dt, ($r.usage.completion_tokens/$dt))
Say ("SMOKE_REPLY: " + ($r.choices[0].message.content.Substring(0, [Math]::Min(200, $r.choices[0].message.content.Length))))
Say "SERVE_TEST: PASS - append tok/s to ops\ENVIRONMENT.md, commit, push."
