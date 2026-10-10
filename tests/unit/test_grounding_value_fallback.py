"""When the model cites no line, the evidence lines holding its result's own
values are cited -- still verbatim, still nothing for an ungrounded answer.

Live (PR #10 @ 7e19951, temperature 0): llama3.2:3b answered the tariff lookup
without the "cite" list on both tries and the step was refused with "(no
evidence line was cited)", although the evidence line held every value it
used. A small model that answers correctly but skips the citation protocol
is grounded by the values it returned; a value found nowhere in the evidence
is never cited.
"""
from __future__ import annotations

from agent.swarm.grounding import Chunk, chunk_evidence, parse_reply

SCHEMA = {
    "type": "object",
    "properties": {
        "matched": {"type": "boolean"},
        "row": {"type": "object"},
        "citations": {"type": "array"},
    },
}
EVIDENCE = chunk_evidence([("tariff.txt", "Container type: dry. Dwell hours: 24. Base rate: 10 USD/hr.\n")])


def test_uncited_result_is_grounded_by_the_lines_that_hold_its_values():
    raw = {"result": {"matched": True, "row": {"container_type": "dry", "base_rate_usd_per_hour": 10.0, "currency": "USD"}}}
    result, citations = parse_reply(raw, EVIDENCE, SCHEMA)
    excerpts = [c["excerpt"] for c in citations]
    assert "Container type: dry." in excerpts
    assert "Base rate: 10 USD/hr." in excerpts
    assert "Dwell hours: 24." not in excerpts  # 24 is not a value the result used
    assert all(c["source"] == "tariff.txt" for c in citations)
    assert result["citations"] == citations


def test_a_value_absent_from_the_evidence_is_never_cited():
    raw = {"result": {"matched": True, "row": {"container_type": "reefer", "base_rate_usd_per_hour": 18.5}}}
    _result, citations = parse_reply(raw, EVIDENCE, SCHEMA)
    assert citations == []


def test_numbers_match_as_numbers_and_words_as_whole_words():
    chunks = [Chunk("e.txt", "Rate 100 per hour"), Chunk("e.txt", "drywall store")]
    raw = {"result": {"rate": 10, "kind": "dry"}}
    _result, citations = parse_reply(raw, chunks, {"type": "object", "properties": {}})
    assert citations == []  # 10 is not 100; dry is not drywall


def test_explicit_cites_still_win_over_the_fallback():
    raw = {"result": {"row": {"container_type": "dry"}}, "cite": [1]}
    _result, citations = parse_reply(raw, EVIDENCE, SCHEMA)
    assert [c["excerpt"] for c in citations] == ["Dwell hours: 24."]


def test_booleans_never_select_a_line():
    chunks = [Chunk("e.txt", "True story: nothing matched")]
    _result, citations = parse_reply({"result": {"matched": True}}, chunks, SCHEMA)
    assert citations == []
