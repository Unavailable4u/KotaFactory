"""LiteLLM callback: one line of metadata per upstream attempt, never prompts, never keys.

Loaded by the proxy through `litellm_settings.callbacks: kota_usage.handler`.
Writes to the file named by the environment variable KOTA_PROXY_USAGE_LOG
(run_proxy.py sets it to $KOTA_RUNS/<RUN_LABEL>/proxy-usage.jsonl).

Fields: ts (UTC), model (public name that was tried), deployment (provider-index, not the key),
status (ok or error), prompt_tokens, completion_tokens, latency_ms, finish (on ok: the provider's finish
reason), tool_calls (on ok: how many the answer held), http (status code on error),
error (exception class name on error). A request that falls back shows as one or more error lines
followed by one ok line under another model name.
"""
from __future__ import annotations

import datetime as dt
import json
import os

from litellm.integrations.custom_logger import CustomLogger


def _fields(kwargs, start_time, end_time) -> dict:
    slo = kwargs.get("standard_logging_object") or {}
    params = kwargs.get("litellm_params") or {}
    info = params.get("model_info") or {}
    dep_id = str(info.get("id") or slo.get("model_id") or "")
    deployment, _, _ = dep_id.partition("@")
    model = slo.get("model_group") or (params.get("metadata") or {}).get("model_group") or kwargs.get("model") or ""
    try:
        latency = int((end_time - start_time).total_seconds() * 1000)
    except Exception:  # noqa: BLE001 - logging must never break a request
        latency = None
    return {
        "ts": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "model": model,
        "deployment": deployment,
        "prompt_tokens": slo.get("prompt_tokens"),
        "completion_tokens": slo.get("completion_tokens"),
        "latency_ms": latency,
    }


def _finish(response_obj) -> dict:
    """How the model ended its answer. A provider's own reason (such as MALFORMED_FUNCTION_CALL, which
    LiteLLM renames to "stop") wins over the translated one. A name and a count only, never content."""
    try:
        choice = response_obj.choices[0]
        extra = getattr(choice, "provider_specific_fields", None) or {}
        return {
            "finish": extra.get("native_finish_reason") or choice.finish_reason,
            "tool_calls": len(choice.message.tool_calls or []),
        }
    except Exception:  # noqa: BLE001 - logging must never break a request
        return {}


class KotaUsage(CustomLogger):
    def _write(self, row: dict) -> None:
        path = os.environ.get("KOTA_PROXY_USAGE_LOG")
        if not path:
            return
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
            try:
                os.write(fd, (json.dumps(row, separators=(",", ":")) + "\n").encode())
            finally:
                os.close(fd)
        except Exception:  # noqa: BLE001 - never fail a request because of the log
            pass

    async def async_log_success_event(self, kwargs, response_obj, start_time, end_time):
        row = _fields(kwargs, start_time, end_time)
        row["status"] = "ok"
        row.update(_finish(response_obj))
        if row["prompt_tokens"] is None:
            usage = getattr(response_obj, "usage", None)
            row["prompt_tokens"] = getattr(usage, "prompt_tokens", None)
            row["completion_tokens"] = getattr(usage, "completion_tokens", None)
        self._write(row)

    async def async_log_failure_event(self, kwargs, response_obj, start_time, end_time):
        row = _fields(kwargs, start_time, end_time)
        row["status"] = "error"
        exc = kwargs.get("exception")
        row["http"] = getattr(exc, "status_code", None)
        row["error"] = type(exc).__name__ if exc is not None else None
        self._write(row)


handler = KotaUsage()
