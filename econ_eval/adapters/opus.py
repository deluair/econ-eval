"""Claude Opus 4.8 via the Claude Code CLI in headless print mode.

The CLI emits `--output-format json` as a JSON array of stream events; the
final element with type=="result" carries the answer text and usage. Note:
the reported input_tokens include the full Claude Code harness context (tools,
skills, memory), so Opus token/cost figures are an upper bound and are NOT
directly comparable to GLM's bare API-call tokens. See README cost caveat.
"""
from __future__ import annotations

import json
import subprocess
import time
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from econ_eval.models import Completion

MODEL = "claude-opus-4-8"
RETRIES = 3


def _parse(stdout: str) -> tuple[str, dict, bool]:
    env = json.loads(stdout)
    if isinstance(env, dict):
        u = env.get("usage", {}) or {}
        is_err = bool(env.get("is_error")) or env.get("subtype") == "error"
        return env.get("result", ""), u, is_err
    # array of stream events
    result_el = next(
        (e for e in reversed(env) if isinstance(e, dict) and e.get("type") == "result"),
        None,
    )
    if result_el is not None:
        is_err = bool(result_el.get("is_error")) or result_el.get("subtype") == "error"
        return result_el.get("result", ""), (result_el.get("usage", {}) or {}), is_err
    asst = [e for e in env if isinstance(e, dict) and e.get("type") == "assistant"]
    if asst:
        msg = asst[-1].get("message", {})
        text = "".join(
            b.get("text", "") for b in msg.get("content", []) if b.get("type") == "text"
        )
        return text, (msg.get("usage", {}) or {}), False
    return "", {}, False


class OpusAdapter:
    def __init__(self, cli: str = "claude", timeout_s: int = 300,
                 name: str = "opus", model: str = MODEL) -> None:
        self.cli = cli
        self.timeout_s = timeout_s
        self.name = name
        self.model = model

    def run(self, prompt: str) -> Completion:
        from econ_eval.models import Completion

        t0 = time.monotonic()
        err = ""
        text, usage = "", {}
        # The CLI intermittently exits non-zero or returns an exit-0 is_error envelope
        # under rate limits or concurrent invocation; retry with backoff before failing.
        for attempt in range(RETRIES):
            try:
                proc = subprocess.run(
                    [self.cli, "-p", prompt, "--output-format", "json", "--model", self.model],
                    check=False,
                    capture_output=True,
                    text=True,
                    timeout=self.timeout_s,
                )
            except subprocess.TimeoutExpired:
                err = f"timed out after {self.timeout_s} s"
            else:
                if proc.returncode == 0:
                    try:
                        text, usage, is_err = _parse(proc.stdout)
                    except json.JSONDecodeError as exc:
                        err = f"invalid JSON from claude CLI: {exc}"
                    else:
                        if not is_err:
                            break
                        err = f"claude CLI api_error envelope: {text[:300]}"
                else:
                    err = f"claude CLI failed ({proc.returncode}): {proc.stderr[:500]}"
            if attempt == RETRIES - 1:
                raise RuntimeError(err)
            time.sleep(10 * (attempt + 1))
        latency = time.monotonic() - t0
        return Completion(
            text=text,
            tokens_in=int(usage.get("input_tokens", 0)),
            tokens_out=int(usage.get("output_tokens", 0)),
            latency_s=latency,
            model=self.model,
            raw={"usage": usage},
        )


def JudgeAdapter() -> OpusAdapter:
    """Opus 5 as judge, same CLI subscription path as the opus contestant."""
    return OpusAdapter(name="judge", model="claude-opus-5", timeout_s=600)
