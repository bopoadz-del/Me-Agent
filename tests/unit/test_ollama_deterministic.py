"""Grounded extraction is deterministic: every call samples at temperature 0
with a fixed seed.

Live (PR #10 head 93df503, spec 11.4 step 7): the same commit passed the live
E2E on one CI run (37249938043) and failed it on the other (37249934773). The
stack, auth, block load and the no-evidence refusal were identical; only the
evidence mission differed -- llama3.2:3b answered port_terminal_tariffs_lookup
with matched=false, no row, no citations, on all three generate calls. The
client sent no `options`, so Ollama sampled at its default temperature (0.8)
with a random seed: a grounded lookup that passes about half the time.
"""
from __future__ import annotations

import json

import httpx
import pytest

from common.models.llm_client import OllamaClient


@pytest.fixture
def bodies(monkeypatch):
    seen: list = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(json.loads(request.content.decode()))
        return httpx.Response(200, json={"response": json.dumps({"ok": True})})

    real_client = httpx.Client

    def fake_client(*args, **kwargs):
        kwargs["transport"] = httpx.MockTransport(handler)
        return real_client(*args, **kwargs)

    monkeypatch.setattr(httpx, "Client", fake_client)
    monkeypatch.delenv("OLLAMA_API_KEY", raising=False)
    return seen


def test_every_call_samples_at_temperature_zero(bodies):
    OllamaClient().generate(prompt="p", system="s")
    assert bodies[0]["options"]["temperature"] == 0


def test_every_call_uses_the_same_seed(bodies):
    OllamaClient().generate(prompt="p", system="s")
    OllamaClient().generate(prompt="p", system="s")
    seeds = [b["options"]["seed"] for b in bodies]
    assert isinstance(seeds[0], int) and seeds[0] == seeds[1]
