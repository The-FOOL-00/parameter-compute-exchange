"""OpenAI-compatible chat client with an injectable transport.

The same client talks to vLLM and llama-server; the backend is pure config.
The transport is injectable so unit tests never open a socket.
"""
from __future__ import annotations

import json
import time
import urllib.request
from dataclasses import dataclass, field
from typing import Callable, Optional


@dataclass
class CompletionResult:
    text: str
    completion_tokens: int
    prompt_tokens: int
    wall_seconds: float


@dataclass
class ChatClient:
    base_url: str
    model: str
    api_key: str = "EMPTY"
    timeout_s: float = 600.0
    transport: Optional[Callable[[str, bytes, dict], dict]] = None
    retries: int = 5
    stats: dict = field(default_factory=lambda: {"n_calls": 0, "completion_tokens": 0})

    def _post(self, path: str, payload: dict) -> dict:
        body = json.dumps(payload).encode()
        headers = {"Content-Type": "application/json", "Authorization": f"Bearer {self.api_key}"}
        if self.transport is not None:
            return self.transport(self.base_url.rstrip("/") + path, body, headers)
        req = urllib.request.Request(self.base_url.rstrip("/") + path, data=body,
                                     headers=headers, method="POST")
        last_err = None
        for attempt in range(self.retries):
            try:
                with urllib.request.urlopen(req, timeout=self.timeout_s) as resp:
                    return json.loads(resp.read().decode())
            except Exception as err:  # noqa: BLE001 - deliberate broad retry
                last_err = err
                time.sleep(min(2**attempt, 60))
        raise RuntimeError(f"endpoint request failed after {self.retries} retries: {last_err}")

    def chat(
        self,
        messages: list[dict],
        max_tokens: int = 2048,
        temperature: float = 0.0,
        top_p: float = 1.0,
        seed: Optional[int] = None,
        stop: Optional[list[str]] = None,
    ) -> CompletionResult:
        payload: dict = {
            "model": self.model,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "top_p": top_p,
            "stream": False,
        }
        if seed is not None:
            payload["seed"] = seed
        if stop:
            payload["stop"] = stop
        t0 = time.perf_counter()
        r = self._post("/v1/chat/completions", payload)
        dt = time.perf_counter() - t0
        usage = r.get("usage", {})
        ct = int(usage.get("completion_tokens", -1))
        text = r["choices"][0]["message"]["content"] or ""
        self.stats["n_calls"] += 1
        self.stats["completion_tokens"] += max(ct, 0)
        return CompletionResult(text=text, completion_tokens=ct,
                                prompt_tokens=int(usage.get("prompt_tokens", -1)), wall_seconds=dt)

    def health(self) -> bool:
        """True if the server answers /v1/models."""
        req = urllib.request.Request(self.base_url.rstrip("/") + "/v1/models",
                                     headers={"Authorization": f"Bearer {self.api_key}"})
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                return resp.status == 200
        except Exception:
            return False
