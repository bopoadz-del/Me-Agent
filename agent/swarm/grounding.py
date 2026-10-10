"""Evidence grounding: citations are chosen by the model, worded by the evidence.

The model never writes an excerpt. Evidence is split into numbered chunks, the
model answers with the numbers of the chunks it used, and every citation's
excerpt is copied from the chunk itself. A citation is therefore verbatim
evidence by construction; a number that names no chunk is dropped.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

_SENTENCE_END = re.compile(r"(?<=[.!?;])\s+")
_DROP_KEYS = ("cite", "citations", "confidence")


@dataclass(frozen=True)
class Chunk:
    source: str
    text: str


def chunk_evidence(documents: list[tuple[str, str]]) -> list[Chunk]:
    """Split each (source, text) into line/sentence chunks, each a verbatim substring."""
    chunks: list[Chunk] = []
    for source, text in documents:
        for line in text.splitlines():
            for piece in _SENTENCE_END.split(line):
                piece = piece.strip()
                if piece:
                    chunks.append(Chunk(source, piece))
    return chunks


def build_prompt(
    task: str,
    chunks: list[Chunk],
    upstream: dict[str, Any],
    output_schema: dict[str, Any],
    feedback: str = "",
) -> str:
    lines = [task, "", "Evidence (cite by number):"]
    if chunks:
        lines.extend(f"[{i}] {c.text}" for i, c in enumerate(chunks))
    else:
        lines.append("(none attached)")
    if upstream:
        lines += ["", "Results from earlier steps:", json.dumps(upstream, sort_keys=True)]
    lines += [
        "",
        'Reply with one JSON object: {"result": <object matching the output schema>, '
        '"cite": [<numbers of every evidence line you used>]}',
        "Output schema: " + json.dumps(output_schema, sort_keys=True),
    ]
    if feedback:
        lines += ["", "Your previous reply was rejected: " + feedback]
    return "\n".join(lines)


def _cited_indices(raw: dict[str, Any], chunks: list[Chunk]) -> list[int]:
    indices: list[int] = []

    def add(i: int) -> None:
        if 0 <= i < len(chunks) and i not in indices:
            indices.append(i)

    cite = raw.get("cite")
    if isinstance(cite, (int, str)):
        cite = [cite]
    if isinstance(cite, list):
        for item in cite:
            if isinstance(item, bool):
                continue
            if isinstance(item, int):
                add(item)
            elif isinstance(item, str) and item.strip().strip("[]").isdigit():
                add(int(item.strip().strip("[]")))
    # Excerpts quoted by the model only select chunks; the chunk supplies the words.
    quoted = raw.get("citations")
    if isinstance(quoted, list):
        for item in quoted:
            text = item.get("excerpt") if isinstance(item, dict) else item
            if not isinstance(text, str) or not text.strip():
                continue
            needle = text.strip()
            for i, chunk in enumerate(chunks):
                if needle in chunk.text or chunk.text in needle:
                    add(i)
    return indices



_NUMBER = re.compile(r"-?\d+(?:\.\d+)?")


def _scalars(value: Any) -> list[Any]:
    if isinstance(value, bool) or value is None:
        return []
    if isinstance(value, (int, float, str)):
        return [value]
    if isinstance(value, dict):
        return [s for v in value.values() for s in _scalars(v)]
    if isinstance(value, list):
        return [s for v in value for s in _scalars(v)]
    return []


def _holds(chunk: str, value: Any) -> bool:
    if isinstance(value, str):
        word = value.strip()
        if len(word) < 2:
            return False
        return re.search(rf"(?<!\w){re.escape(word)}(?!\w)", chunk, re.IGNORECASE) is not None
    return any(float(n) == float(value) for n in _NUMBER.findall(chunk))


def _value_grounded_indices(result: dict[str, Any], chunks: list[Chunk]) -> list[int]:
    """When the model cites no line, the lines holding the result's own values.

    A small model can answer correctly yet skip the "cite" list (live: the
    tariff lookup on llama3.2:3b at temperature 0). Each result value -- a
    number equal as a number, a string as a whole word -- selects the evidence
    lines that contain it; the excerpt is still the line itself, so it stays
    verbatim, and a value found nowhere in the evidence selects nothing."""
    values = _scalars({k: v for k, v in result.items() if k not in _DROP_KEYS})
    return [i for i, chunk in enumerate(chunks) if any(_holds(chunk.text, v) for v in values)]

def parse_reply(
    raw: dict[str, Any], chunks: list[Chunk], output_schema: dict[str, Any]
) -> tuple[dict[str, Any], list[dict[str, str]]]:
    """Return (result, citations) from a model reply."""
    if isinstance(raw.get("result"), dict):
        result = dict(raw["result"])
    else:
        result = {k: v for k, v in raw.items() if k not in _DROP_KEYS}
    indices = _cited_indices(raw, chunks) or _value_grounded_indices(result, chunks)
    citations = [
        {"source": chunks[i].source, "excerpt": chunks[i].text}
        for i in indices
    ]
    properties = output_schema.get("properties") if isinstance(output_schema, dict) else None
    if isinstance(properties, dict) and "citations" in properties:
        # A block whose output declares citations gets the grounded ones, never
        # the model's own wording.
        result["citations"] = citations
    else:
        result.pop("citations", None)
    return result, citations
