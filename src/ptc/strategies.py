"""S1–S4 test-time-compute strategies, expressed against per-query token budgets.

Compute accounting (the paper's currency): every sample's completion_tokens and
wall seconds are recorded; per-decode FLOPs ≈ 2 × active_params × tokens.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from .client import ChatClient, CompletionResult
from .extract import extract, majority_vote, answers_equal


@dataclass
class SampleRecord:
    """One generation attempt. Serialized per-item in raw JSONL."""
    sample_idx: int
    text: str
    answer: Optional[str]
    completion_tokens: int
    wall_seconds: float
    verified: Optional[bool] = None
    round_idx: int = 0


def s1_self_consistency(
    client: ChatClient, messages: list[dict], *, k: int, family: str,
    temperature: float = 0.7, max_tokens: int = 2048, seed: int = 0,
) -> list[SampleRecord]:
    """Sample k completions; majority-vote happens at analysis time, votes recorded."""
    records: list[SampleRecord] = []
    for i in range(k):
        temp = 0.0 if k == 1 else temperature
        r: CompletionResult = client.chat(
            messages, max_tokens=max_tokens, temperature=temp,
            seed=seed * 100003 + i,
        )
        records.append(SampleRecord(sample_idx=i, text=r.text,
                                    answer=extract(r.text, family),
                                    completion_tokens=r.completion_tokens,
                                    wall_seconds=r.wall_seconds))
    return records


def s2_best_of_n(
    client: ChatClient, messages: list[dict], *, n: int, family: str,
    verifier, temperature: float = 0.7, max_tokens: int = 2048, seed: int = 0,
) -> list[SampleRecord]:
    """Verifier-guided best-of-N: sample one at a time, stop at the first verified
    solution (budget honest: no tokens spent past success). For code use
    execution-based verification; for math, exact-match on the extracted answer.
    All attempted samples are recorded for honest token accounting.
    """
    records: list[SampleRecord] = []
    for i in range(n):
        r: CompletionResult = client.chat(
            messages, max_tokens=max_tokens, temperature=temperature,
            seed=seed * 100003 + i,
        )
        rec = SampleRecord(sample_idx=i, text=r.text,
                          answer=extract(r.text, family),
                          completion_tokens=r.completion_tokens,
                          wall_seconds=r.wall_seconds)
        rec.verified = bool(verifier(rec.answer, rec)) if rec.answer is not None else False
        records.append(rec)
        if rec.verified:
            break
    return records


def s3_self_refine(
    client: ChatClient, messages: list[dict], *, rounds: int, family: str,
    verifier, temperature: float = 0.0, max_tokens: int = 2048, seed: int = 0,
) -> list[SampleRecord]:
    """Answer → critique → revise, ≤ r rounds, early stop on verifier success."""
    records: list[SampleRecord] = []
    convo = list(messages)
    r = client.chat(convo, max_tokens=max_tokens, temperature=temperature, seed=seed)
    rec = SampleRecord(sample_idx=0, text=r.text, answer=extract(r.text, family),
                       completion_tokens=r.completion_tokens, wall_seconds=r.wall_seconds, round_idx=0)
    rec.verified = bool(verifier(rec.answer, rec)) if rec.answer is not None else False
    records.append(rec)
    for rnd in range(1, rounds):
        if records[-1].verified:
            break
        convo = convo + [{"role": "assistant", "content": records[-1].text},
                         {"role": "user", "content":
                          "Critique your answer, then give a revised final answer."}]
        r = client.chat(convo, max_tokens=max_tokens, temperature=temperature, seed=seed + rnd)
        rec = SampleRecord(sample_idx=len(records), text=r.text, answer=extract(r.text, family),
                           completion_tokens=r.completion_tokens, wall_seconds=r.wall_seconds, round_idx=rnd)
        rec.verified = bool(verifier(rec.answer, rec)) if rec.answer is not None else False
        records.append(rec)
    return records


def s4_budget_forcing(
    client: ChatClient, messages: list[dict], *, thinking_tokens: int, family: str,
    max_tokens: int, seed: int = 0, template: str | None = None,
) -> list[SampleRecord]:
    """Extended reasoning / budget forcing: vary the max thinking budget and measure
    accuracy vs realized generated tokens. Works via max_tokens + a model-appropriate
    reasoning directive (template)."""
    msg = list(messages)
    if template:
        msg = msg + [{"role": "system", "content": template.format(tokens=thinking_tokens)}]
    r = client.chat(msg, max_tokens=max_tokens, temperature=0.6, seed=seed)
    return [SampleRecord(sample_idx=0, text=r.text, answer=extract(r.text, family),
                         completion_tokens=r.completion_tokens, wall_seconds=r.wall_seconds)]


def record_score(records: list[SampleRecord], gold: str, strategy: str, n_total: int):
    """Score a cell after all sampling: (correct:int, tokens:int, wall:float).

    S1: majority vote across ALL samples (even when resumption added them in pieces).
    S2: first verified sample if any, else last answer; tokens = verified-so-far
    samples' tokens (budget honesty for best-of-N).
    """
    answered = [r for r in records if r.answer is not None]
    if strategy == "s1":
        vote = majority_vote([r.answer for r in answered])
        return (1 if answers_equal(vote, gold) else 0,
                sum(r.completion_tokens for r in records),
                sum(r.wall_seconds for r in records))
    if strategy in ("s2", "s3"):
        for r in records:
            if r.verified:
                return 1, sum(x.completion_tokens for x in records[: r.sample_idx + 1]), \
                    sum(x.wall_seconds for x in records[: r.sample_idx + 1])
        last = records[-1] if records else None
        if last is None:
            return 0, 0, 0.0
        return (1 if answers_equal(last.answer, gold) else 0,
                sum(r.completion_tokens for r in records),
                sum(r.wall_seconds for r in records))
    if strategy == "s4":
        return (1 if answers_equal(records[0].answer, gold) else 0,
                records[0].completion_tokens, records[0].wall_seconds)
    raise ValueError(f"unknown strategy {strategy}")


def flops(active_params: float, tokens: int) -> float:
    """Per-decode forward FLOPs ≈ 2 × active-params × generated-tokens."""
    return 2.0 * active_params * tokens
