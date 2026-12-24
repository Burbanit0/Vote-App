"""Model profiles (S2.3). See api/domain/polity/model_profiles.py."""
from __future__ import annotations

import dataclasses
import json
from pathlib import Path
from typing import Any

import httpx
import pytest

from api.domain.polity import model_profiles, profiles
from api.domain.polity.config import PolityConfigError, load_config, validate_config
from api.domain.polity.llm_behavior_engine import (
    _chamber_chunk_size,
    _dynamic_max_tokens,
    _vote_cast_chunk_size,
    compute_max_tokens,
    thinking_budget_body,
)
from api.domain.polity.llm_client import WIRE_ORDER, VllmJsonClient, wire_grammar
from api.domain.polity.llm_schemas import CANDIDACY_JSON_SCHEMA
from api.domain.polity.model_profiles import (
    QWEN3_8B_AWQ_VLLM,
    QWEN3_8B_OLLAMA,
    ThinkingControl,
    UnknownModelProfileError,
    model_profile,
)


def _llm_config(provider: str = "vllm", model: str = "qwen3:8b", **overrides: Any) -> Any:
    config = load_config()
    return dataclasses.replace(config, llm=dataclasses.replace(config.llm, enabled=True, provider=provider, model=model, **overrides))


@pytest.mark.parametrize(
    ("control", "on", "off"),
    [
        (ThinkingControl("chat_template_kwargs", key="enable_thinking"),
         {"chat_template_kwargs": {"enable_thinking": True}}, {"chat_template_kwargs": {"enable_thinking": False}}),
        (ThinkingControl("chat_template_kwargs", key="thinking"),
         {"chat_template_kwargs": {"thinking": True}}, {"chat_template_kwargs": {"thinking": False}}),
        (ThinkingControl("chat_template_kwargs", key="enable_thinking", effort="medium"),
         {"chat_template_kwargs": {"enable_thinking": True, "reasoning_effort": "medium"}}, {"chat_template_kwargs": {"enable_thinking": False}}),
        (ThinkingControl("reasoning_effort", on="high", off="low"), {"reasoning_effort": "high"}, {"reasoning_effort": "low"}),
        (ThinkingControl("none"), {}, {}),
    ],
)
def test_each_thinking_control_writes_its_own_request_fields(control: ThinkingControl, on: dict[str, Any], off: dict[str, Any]) -> None:
    assert control.request_fields(True) == on
    assert control.request_fields(False) == off


def test_profiles_are_looked_up_by_provider_and_model() -> None:
    assert model_profile("vllm", "qwen3:8b") is QWEN3_8B_AWQ_VLLM
    assert model_profile("ollama", "qwen3:8b") is QWEN3_8B_OLLAMA
    with pytest.raises(UnknownModelProfileError, match="no model profile for 'gemma4:12b' on 'vllm'.*ollama/qwen3:8b.*vllm/qwen3:8b"):
        model_profile("vllm", "gemma4:12b")


def test_the_precision_probe_profile_inherits_everything_but_the_weights() -> None:
    probe = model_profile("vllm", "qwen3:8b-nvfp4a16")
    assert probe.weights == "ELVISIO/Qwen3-8B-NVFP4A16"
    assert not probe.measured and QWEN3_8B_AWQ_VLLM.measured
    assert dataclasses.replace(probe, model=QWEN3_8B_AWQ_VLLM.model, weights=QWEN3_8B_AWQ_VLLM.weights, measured=True) == QWEN3_8B_AWQ_VLLM


@pytest.mark.parametrize(("model", "weights", "family"), [
    ("granite-4.2-8b", "ibm-granite/granite-4.2-8b-nvfp4", "granite"),
    ("gemma-4-12b", "google/gemma-4-12B-it-qat-w4a16-ct", "gemma"),
])
def test_the_s24_candidate_profiles_are_unmeasured_and_inherit_everything_but_their_identity(model: str, weights: str, family: str) -> None:
    candidate = model_profile("vllm", model)
    assert (candidate.weights, candidate.family) == (weights, family)
    assert not candidate.measured
    identity = {"model": QWEN3_8B_AWQ_VLLM.model, "weights": QWEN3_8B_AWQ_VLLM.weights, "family": QWEN3_8B_AWQ_VLLM.family, "measured": True}
    assert dataclasses.replace(candidate, **identity) == QWEN3_8B_AWQ_VLLM


def test_the_h100_probe_profile_differs_from_the_awq_profile_only_in_identity_and_context_limit() -> None:
    probe = model_profile("vllm", "qwen3.8:27b")
    assert (probe.weights, probe.family, probe.context_limit) == ("Qwen/Qwen3.8-27B-FP8", "qwen3", 32768)
    assert not probe.measured
    inherited = {"model": QWEN3_8B_AWQ_VLLM.model, "weights": QWEN3_8B_AWQ_VLLM.weights,
                 "context_limit": QWEN3_8B_AWQ_VLLM.context_limit, "measured": True}
    assert dataclasses.replace(probe, **inherited) == QWEN3_8B_AWQ_VLLM


def test_the_llama_server_profile_sends_its_effort_and_the_limit_under_the_servers_own_name(monkeypatch: pytest.MonkeyPatch) -> None:
    """A run on llama-server sent vLLM's `thinking_token_budget`, which that server ignores: its config.json said 2048,
    the server used another limit."""
    local = model_profile("vllm", "qwen3.8:27b-iq3_s")
    assert local.thinking.request_fields(True) == {"chat_template_kwargs": {"enable_thinking": True, "reasoning_effort": "medium"}}
    config = profiles.flagship_config(
        engine="llm", years=1, population=20, seats=5, seed=1, output_dir=Path("unused"), max_batch_replays=0,
        provider="vllm", workers=1, model="qwen3.8:27b-iq3_s", thinking_token_budget=6144, profile="scenario",
    )
    validate_config(config)
    assert config.llm.thinking_token_budget == 6144
    assert thinking_budget_body(config, "president_turn") == {"thinking_budget_tokens": 6144}
    with pytest.raises(PolityConfigError, match="thinking_token_budget.*positive int"):  # a flag skips the YAML's own check
        validate_config(dataclasses.replace(config, llm=dataclasses.replace(config.llm, thinking_token_budget=0)))
    monkeypatch.delenv("POLITY_LLM_STRUCTURED_OUTPUT", raising=False)
    with pytest.raises(ValueError, match="POLITY_LLM_STRUCTURED_OUTPUT=schema"):  # unconstrained answers, silently
        VllmJsonClient.from_config(config.llm, seed=1, timeout=1.0)
    monkeypatch.setenv("POLITY_LLM_STRUCTURED_OUTPUT", "schema")
    VllmJsonClient.from_config(config.llm, seed=1, timeout=1.0).close()
    on_vllm = dataclasses.replace(config, llm=dataclasses.replace(config.llm, model="qwen3:8b"))
    assert thinking_budget_body(on_vllm, "president_turn") == {"thinking_token_budget": 6144}


def test_an_llm_run_on_an_unprofiled_model_is_refused_by_validate_config() -> None:
    with pytest.raises(PolityConfigError, match="'llm.model' 'gemma4:12b' has no model profile on provider 'vllm'"):
        validate_config(_llm_config(model="gemma4:12b"))
    validate_config(dataclasses.replace(_llm_config(model="gemma4:12b"), llm=dataclasses.replace(_llm_config().llm, enabled=False, model="gemma4:12b")))
    # An unsupported provider is _check_supported's error to raise, with its own message. Its
    # thinking budget is null: a budget is a vLLM request field, refused on any other provider.
    validate_config(_llm_config(provider="api", model="whatever:1", thinking_token_budget=None))


def test_the_engine_reads_chunk_sizes_and_budgets_from_the_runs_profile(monkeypatch: pytest.MonkeyPatch) -> None:
    probe = dataclasses.replace(
        QWEN3_8B_AWQ_VLLM, model="probe:1b", vote_cast_chunk_size=2, chamber_chunk_size=4, context_limit=8192,
    )
    monkeypatch.setitem(model_profiles.PROFILES, ("vllm", "probe:1b"), probe)
    config = _llm_config(model="probe:1b")
    assert (_vote_cast_chunk_size(config), _chamber_chunk_size(config)) == (2, 4)
    assert (_vote_cast_chunk_size(_llm_config()), _chamber_chunk_size(_llm_config())) == (3, 5)
    assert (_vote_cast_chunk_size(_llm_config(provider="ollama")), _chamber_chunk_size(_llm_config(provider="ollama"))) == (1, 1)

    class Probe:
        def count_prompt_tokens(self, **kwargs: Any) -> int:
            return 1000

    budget = _dynamic_max_tokens(Probe(), config, system_prompt="s", user_prompt="u", chunk_size=2, flat_allowance=500)  # type: ignore[arg-type]
    assert budget == 8192 - 1000 - 300
    unprobed = dataclasses.replace(probe, model="flat:1b", probe_token_budget=False)
    monkeypatch.setitem(model_profiles.PROFILES, ("vllm", "flat:1b"), unprobed)
    flat = _dynamic_max_tokens(Probe(), _llm_config(model="flat:1b"), system_prompt="s", user_prompt="u", chunk_size=2, flat_allowance=500)  # type: ignore[arg-type]
    assert flat == compute_max_tokens(2) + 500


def _captured_bodies(client_factory: Any) -> list[dict[str, Any]]:
    bodies: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        bodies.append(json.loads(request.content))
        return httpx.Response(200, json={"choices": [{"finish_reason": "stop", "message": {"content": "{}"}}], "usage": {"prompt_tokens": 9}})

    client = client_factory(httpx.MockTransport(handler))
    client.complete_json(system_prompt="s", user_prompt="u", json_schema={"type": "object"}, max_tokens=64, think=False)
    client.count_prompt_tokens(system_prompt="s", user_prompt="u", think=True)
    return bodies


def test_the_qwen_request_body_is_pinned_byte_for_byte(monkeypatch: pytest.MonkeyPatch) -> None:
    # S2.3's acceptance: Qwen requests unchanged by model profiles. Checked when the change
    # was made against payloads captured from the previous client; pinned here so a later
    # change to the thinking switch cannot drift silently.
    monkeypatch.delenv("POLITY_LLM_STRUCTURED_OUTPUT", raising=False)  # the default route, whatever the shell or an earlier test set
    payloads: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        payloads.append(request.content.decode())
        return httpx.Response(200, json={"choices": [{"finish_reason": "stop", "message": {"content": "{}"}}]})

    client = VllmJsonClient.from_config(_llm_config().llm, seed=42)
    client._client = httpx.Client(transport=httpx.MockTransport(handler))
    client.complete_json(system_prompt="s", user_prompt="u", json_schema=CANDIDACY_JSON_SCHEMA, max_tokens=64, think=True)
    # Since the wire grammar (EXP-032) a configured client sends the schema as its grammar, not as response_format.
    grammar = json.dumps(wire_grammar(CANDIDACY_JSON_SCHEMA, WIRE_ORDER))
    assert payloads == [
        '{"chat_template_kwargs":{"enable_thinking":true},"max_tokens":64,"messages":[{"content":"s","role":"system"},'
        '{"content":"u","role":"user"}],"model":"qwen3:8b","seed":42,"stream":false,'
        '"structured_outputs":{"grammar":' + grammar + '},"temperature":0.0}'
    ]


def test_a_non_qwen_profile_changes_only_the_thinking_fields(monkeypatch: pytest.MonkeyPatch) -> None:
    effort = dataclasses.replace(QWEN3_8B_AWQ_VLLM, model="effort:20b", thinking=ThinkingControl("reasoning_effort", on="high", off="low"))
    silent = dataclasses.replace(QWEN3_8B_AWQ_VLLM, model="plain:12b", thinking=ThinkingControl("none"))
    monkeypatch.setitem(model_profiles.PROFILES, ("vllm", "effort:20b"), effort)
    monkeypatch.setitem(model_profiles.PROFILES, ("vllm", "plain:12b"), silent)

    def client_for(model: str) -> Any:
        return lambda transport: VllmJsonClient(
            "http://vllm.test/v1", model, 0.0, 42, 5.0, transport=transport,
            thinking=model_profile("vllm", model).thinking,
        )

    qwen = _captured_bodies(client_for("qwen3:8b"))
    with_effort = _captured_bodies(client_for("effort:20b"))
    without = _captured_bodies(client_for("plain:12b"))
    assert [b["reasoning_effort"] for b in with_effort] == ["low", "high"]
    assert all("chat_template_kwargs" not in b and "reasoning_effort" not in b for b in without)
    strip = {"chat_template_kwargs", "reasoning_effort", "model"}
    assert [{k: v for k, v in b.items() if k not in strip} for b in with_effort] == [{k: v for k, v in b.items() if k not in strip} for b in qwen]
    assert VllmJsonClient.from_config(_llm_config(model="effort:20b").llm, seed=1)._thinking == effort.thinking


def test_structured_output_env_switch(monkeypatch: pytest.MonkeyPatch) -> None:
    """Default is the grammar route (ADR-041); POLITY_LLM_STRUCTURED_OUTPUT=schema is for llama-server."""
    cfg = _llm_config().llm
    bodies: list[dict[str, object]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        bodies.append(json.loads(request.content))
        return httpx.Response(200, json={"choices": [{"finish_reason": "stop", "message": {"content": "{}"}}]})

    def send(client: VllmJsonClient) -> dict[str, object]:
        client._client = httpx.Client(transport=httpx.MockTransport(handler))
        client.complete_json(system_prompt="s", user_prompt="u", json_schema=CANDIDACY_JSON_SCHEMA, max_tokens=64, think=True)
        return bodies[-1]

    for unset in ("delete", ""):  # an empty value counts as unset
        if unset == "delete":
            monkeypatch.delenv("POLITY_LLM_STRUCTURED_OUTPUT", raising=False)
        else:
            monkeypatch.setenv("POLITY_LLM_STRUCTURED_OUTPUT", "")
        body = send(VllmJsonClient.from_config(cfg, seed=1))
        assert "structured_outputs" in body and "response_format" not in body
    monkeypatch.setenv("POLITY_LLM_STRUCTURED_OUTPUT", "schema")
    body = send(VllmJsonClient.from_config(cfg, seed=1))
    assert "response_format" in body and "structured_outputs" not in body
    monkeypatch.setenv("POLITY_LLM_STRUCTURED_OUTPUT", "nonsense")
    with pytest.raises(ValueError, match="POLITY_LLM_STRUCTURED_OUTPUT"):
        VllmJsonClient.from_config(cfg, seed=1)
