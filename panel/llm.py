"""A minimal streaming client for an OpenAI-compatible chat endpoint.

Standard library only, so the device needs no SDK. Works with OpenUI Gateway,
Fireworks, or anything that speaks the same protocol.
"""
from __future__ import annotations

import json
import os
import urllib.request
from dataclasses import dataclass
from typing import Iterator


@dataclass
class Config:
    base_url: str = os.environ.get("OPENUI_BASE_URL", "https://api.openui.com/v1")
    api_key: str = os.environ.get("OPENUI_API_KEY", "")
    model: str = os.environ.get("OPENUI_MODEL", "openui-default")
    timeout: int = 60


def stream_chat(messages: list[dict], config: Config | None = None) -> Iterator[str]:
    """Yield text deltas as they arrive."""
    cfg = config or Config()
    if not cfg.api_key:
        raise RuntimeError("OPENUI_API_KEY is not set")
    body = json.dumps({
        "model": cfg.model,
        "messages": messages,
        "stream": True,
        "temperature": 0.2,
    }).encode()
    req = urllib.request.Request(
        cfg.base_url.rstrip("/") + "/chat/completions",
        data=body,
        headers={
            "Authorization": f"Bearer {cfg.api_key}",
            "Content-Type": "application/json",
            "Accept": "text/event-stream",
        },
    )
    with urllib.request.urlopen(req, timeout=cfg.timeout) as resp:
        for raw in resp:
            line = raw.decode("utf-8", "ignore").strip()
            if not line.startswith("data:"):
                continue
            payload = line[5:].strip()
            if payload == "[DONE]":
                break
            try:
                chunk = json.loads(payload)
            except json.JSONDecodeError:
                continue
            for choice in chunk.get("choices", []):
                delta = choice.get("delta") or {}
                text = delta.get("content")
                if text:
                    yield text


def complete(messages: list[dict], config: Config | None = None) -> str:
    return "".join(stream_chat(messages, config))
