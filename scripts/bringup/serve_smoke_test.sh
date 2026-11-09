#!/usr/bin/env bash
# Serve-smoke test (Path A). Requires CUDA_TEST: PASS first. Serves Qwen2.5-1.5B-Instruct
# (bf16 via vLLM, fallback llama-server GGUF) with memory utilization capped at 0.80,
# hits the OpenAI-compatible endpoint, measures tok/s, appends facts to ops/.
set -u
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
LOG=ops/BRINGUP_LOG.md
say() { echo "[$(date -u +%T)] $*" | tee -a "$LOG"; }

# Evidence-based env facts probe (no shell nvidia-smi needed)
source .venv/bin/activate 2>/dev/null || true
python -c "
import torch; free,total=torch.cuda.mem_get_info(); print(f'VRAM free {free/2**30:.1f} GiB / {total/2**30:.1f} GiB')" | tee -a "$LOG"

MODEL=${MODEL:-Qwen/Qwen2.5-1.5B-Instruct}
PORT=${PORT:-8000}
say "attempting vLLM serve $MODEL (gpu-mem-util 0.80, port $PORT)"
pkill -f "vllm serve" 2>/dev/null; sleep 2
mkdir -p logs
nohup python -m vllm.entrypoints.openai.api_server --model "$MODEL" \
  --gpu-memory-utilization 0.80 --max-model-len 8192 --port "$PORT" \
  > logs/vllm_smoke.log 2>&1 &
VPID=$!
say "vllm pid $VPID; waiting for /v1/models (up to 10 min)"
ok=""
for i in $(seq 1 120); do
  sleep 5
  if curl -s "http://127.0.0.1:$PORT/v1/models" >/dev/null 2>&1; then ok=vllm; break; fi
  if ! kill -0 $VPID 2>/dev/null; then say "vllm died — see logs/vllm_smoke.log"; break; fi
done

if [ -z "$ok" ]; then
  say "vLLM unavailable/unstable → falling back to llama-server (GGUF)."
  say "Fetch GGUF: HF_ENDPOINT=https://hf-mirror.com huggingface-cli download Qwen/Qwen2.5-1.5B-Instruct-GGUF qwen2.5-1.5b-instruct-q8_0.gguf --local-dir models/gguf"
  # llama-server must be on PATH (llama.cpp CUDA build); if missing, build per RUNBOOK.
  GGUF=${GGUF:-models/gguf/qwen2.5-1.5b-instruct-q8_0.gguf}
  if [ ! -f "$GGUF" ]; then say "GGUF not found at $GGUF — download it, then re-run."; exit 1; fi
  pkill -f llama-server 2>/dev/null; sleep 2
  nohup llama-server -m "$GGUF" -ngl 99 -c 8192 --port "$PORT" \
    > logs/llama_smoke.log 2>&1 &
  LPID=$!
  for i in $(seq 1 60); do sleep 5; curl -s "http://127.0.0.1:$PORT/v1/models" >/dev/null 2>&1 && { ok=llama; break; }; done
  say "backend=$ok pid=$LPID"
fi

if [ -z "$ok" ]; then say "NO BACKEND CAME UP - see logs/vllm_smoke.log logs/llama_smoke.log"; exit 1; fi
say "backend=$ok is serving on port $PORT"

# tok/s measurement: timed completions
python - "$PORT" <<'PYEOF' 2>&1 | tee -a ops/BRINGUP_LOG.md
import json, sys, time, urllib.request
port = sys.argv[1]
def chat(prompt, max_tokens=512, temperature=0.0):
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/v1/chat/completions",
        data=json.dumps({"model": "default",
                         "messages": [{"role": "user", "content": prompt}],
                         "max_tokens": max_tokens, "temperature": temperature,
                         "stream": False}).encode(),
        headers={"Content-Type": "application/json"})
    t0 = time.perf_counter()
    r = json.load(urllib.request.urlopen(req, timeout=600))
    dt = time.perf_counter() - t0
    ct = r["usage"]["completion_tokens"]
    return ct, dt, r["choices"][0]["message"]["content"]

ct, dt, txt = chat("Write a 300-word essay on tides.")
print(f"SMOKE_REPLY: {txt[:200]!r}")
print(f"SINGLE: {ct} completion tokens in {dt:.1f}s = {ct/dt:.1f} tok/s")
tot_ct = tot_dt = 0
for i in range(8):
    ct, dt, _ = chat(f"Explain concept number {i} in physics in 200 words.")
    tot_ct += ct; tot_dt += dt
print(f"BATCHED-SEQUENTIAL x8: {tot_ct} tokens in {tot_dt:.1f}s = {tot_ct/tot_dt:.1f} tok/s")
print("SERVE_TEST: PASS")
PYEOF

say "PORT and backend recorded; append tok/s to ops/ENVIRONMENT.md MEASURED block and commit."
