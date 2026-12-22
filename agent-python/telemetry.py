"""Bounded, content-free telemetry for the local presentation panel."""
import contextvars
import secrets
import threading
import time
from collections import deque
from datetime import datetime, timezone

_active = contextvars.ContextVar("active_execution", default=None)


def best_effort(method):
    def run(*args, **kwargs):
        try:
            return method(*args, **kwargs)
        except Exception:
            return None
    return run


class Telemetry:
    def __init__(self, limit=500):
        self.items = deque(maxlen=limit)
        self.lock = threading.Lock()

    @best_effort
    def begin(self, flow):
        item = {"id": secrets.token_hex(16), "flow": flow,
                "started_at": datetime.now(timezone.utc).isoformat(),
                "duration_ms": None, "status": "running", "steps": [],
                "input_tokens": None, "output_tokens": None}
        item["_start"] = time.monotonic()
        with self.lock:
            self.items.append(item)
        return item

    @best_effort
    def step(self, item, kind, name, start, status="success", model=None,
             input_tokens=None, output_tokens=None, error_code=None):
        if item is None:
            return
        step = {"kind": kind, "name": name, "offset_ms": round((start-item["_start"])*1000, 2),
                "duration_ms": round((time.monotonic()-start)*1000, 2), "status": status}
        if model:
            step["model"] = model
        if input_tokens is not None:
            step["input_tokens"] = input_tokens
        if output_tokens is not None:
            step["output_tokens"] = output_tokens
        if error_code:
            step["error_code"] = error_code
        with self.lock:
            item["steps"].append(step)
            if kind == "openai":
                if input_tokens is not None:
                    item["input_tokens"] = (item["input_tokens"] or 0) + input_tokens
                if output_tokens is not None:
                    item["output_tokens"] = (item["output_tokens"] or 0) + output_tokens
                if status == "fallback":
                    item["status"] = "fallback"

    @best_effort
    def finish(self, item, status):
        with self.lock:
            item["duration_ms"] = round((time.monotonic()-item["_start"])*1000, 2)
            if item["status"] != "fallback" or status == "error":
                item["status"] = status

    @staticmethod
    def public(item):
        return {key: value for key, value in item.items() if not key.startswith("_")}

    def list(self, flow=None, status=None, limit=50, offset=0):
        with self.lock:
            rows = [self.public(item) for item in reversed(self.items)
                    if (not flow or item["flow"] == flow) and (not status or item["status"] == status)]
        return {"total": len(rows), "items": [dict(row, steps=None) for row in rows[offset:offset+limit]]}

    def detail(self, item_id):
        with self.lock:
            return next((self.public(item) for item in self.items if item["id"] == item_id), None)

    def summary(self):
        with self.lock:
            rows = [self.public(item) for item in self.items]
        flows = {}
        for flow in ("chat", "recommendation", "dispute_prepare", "dispute_confirm"):
            subset = [row for row in rows if row["flow"] == flow]
            finished = [row["duration_ms"] for row in subset if row["duration_ms"] is not None]
            flows[flow] = {"count": len(subset), "errors": sum(row["status"] == "error" for row in subset),
                           "fallbacks": sum(row["status"] == "fallback" for row in subset),
                           "average_ms": round(sum(finished)/len(finished), 2) if finished else None,
                           "input_tokens": sum(row["input_tokens"] or 0 for row in subset),
                           "output_tokens": sum(row["output_tokens"] or 0 for row in subset),
                           "token_calls": sum(row["input_tokens"] is not None for row in subset)}
        return {"total": len(rows), "flows": flows}


telemetry = Telemetry()


def activate(item):
    return _active.set(item)


def reset(token):
    _active.reset(token)


def current():
    return _active.get()


def operation_id():
    item = current()
    return item["id"] if item else secrets.token_hex(16)


@best_effort
def bind_operation(value):
    item = current()
    if item is not None:
        with telemetry.lock:
            item['operation_id'] = value
