"""Model profiles (S2.3): what the engine needs to know about a served model --
how to switch its thinking on and off, the context ceiling the server enforces,
and the chunk sizes and thinking budgets measured for it.

Until S2.3 these were module constants selected by `llm.provider == "vllm"`
checks in llm_behavior_engine, and the thinking switch was Qwen's
`chat_template_kwargs.enable_thinking` written into every vLLM request. Adding a
non-Qwen model meant editing the engine; now it means adding a profile.

A profile is keyed by (provider, model), not by model alone: this project serves
different weights under the same `llm.model` tag on purpose (`qwen3:8b` is the
Ollama library GGUF on Ollama and Qwen/Qwen3-8B-AWQ on vLLM, so prompt and
journal bytes stay identical across providers -- docker-compose.llm.yml), and
every value below was measured on one of them, not both.

Values are copied from measurements, never guessed: each profile names the
results docs behind it. A model with no profile is refused at config validation
rather than run on another model's numbers.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any, Literal


@dataclass(frozen=True)
class ThinkingControl:
    """How a request turns a model's reasoning on or off.

    - `chat_template_kwargs`: `{"chat_template_kwargs": {key: on | off}}` -- Qwen3
      (`enable_thinking`), Granite (`thinking`).
    - `reasoning_effort`: a top-level `reasoning_effort` field set to `on` or `off`,
      e.g. "high" / "low", for models whose effort levels have no true "off".
    - `none`: the model has no switch; nothing is sent, and `think` changes nothing.
    """

    field: Literal["chat_template_kwargs", "reasoning_effort", "none"]
    key: str | None = None
    on: Any = True
    off: Any = False
    effort: str | None = None
    """`reasoning_effort`, sent beside a chat template's switch while thinking; None leaves the template's own default,
    which on Qwen3.8 is its highest level, xhigh."""

    def request_fields(self, think: bool) -> dict[str, Any]:
        value = self.on if think else self.off
        if self.field == "chat_template_kwargs":
            effort = {"reasoning_effort": self.effort} if think and self.effort is not None else {}
            return {"chat_template_kwargs": {self.key: value, **effort}}
        if self.field == "reasoning_effort":
            return {"reasoning_effort": value}
        return {}


@dataclass(frozen=True)
class ModelProfile:
    provider: str
    model: str
    """`llm.model`, the name the server serves the weights under."""
    weights: str
    family: str
    thinking: ThinkingControl
    context_limit: int | None
    """prompt + completion tokens the server accepts per request (vLLM's
    --max-model-len); None where the engine never sizes against it."""
    probe_token_budget: bool
    """Whether vote_cast and chamber_deliberation size max_tokens from a
    prompt-token probe against `context_limit` (llm_behavior_engine._dynamic_max_tokens)
    instead of a flat allowance."""
    vote_cast_chunk_size: int
    chamber_chunk_size: int
    vote_think_allowance: int
    chamber_think_allowance: int
    positioning_think_allowance: int
    server: Literal["vllm", "llama-server"] = "vllm"
    """What the vLLM client talks to. llama-server takes the same route but neither vLLM's grammar field nor its budget
    field, and ignores both silently: `budget_field` names its own, and `VllmJsonClient.from_config` refuses the grammar."""
    measured: bool = True
    """False for a probe-only profile that inherits another model's values instead of its own."""

    @property
    def budget_field(self) -> str:
        """The request field that carries `llm.thinking_token_budget`."""
        return LLAMA_SERVER_BUDGET_FIELD if self.server == "llama-server" else "thinking_token_budget"


LLAMA_SERVER_BUDGET_FIELD = "thinking_budget_tokens"


QWEN3_THINKING = ThinkingControl(field="chat_template_kwargs", key="enable_thinking")

QWEN3_8B_AWQ_VLLM = ModelProfile(
    provider="vllm",
    model="qwen3:8b",
    weights="Qwen/Qwen3-8B-AWQ",
    family="qwen3",
    thinking=QWEN3_THINKING,
    # docker-compose.llm.yml's --max-model-len, sized live 2026-09-05.
    context_limit=16384,
    probe_token_budget=True,
    # check_vllm_chunk_size_throughput_results.md (2026-09-08): vote_cast 23/24 correct
    # at chunk 3; chamber_deliberation clean at 5. See llm_behavior_engine's
    # _VOTE_CAST_MAX_CHUNK_SIZE_VLLM / _CHAMBER_MAX_CHUNK_SIZE_VLLM for the full record.
    vote_cast_chunk_size=3,
    chamber_chunk_size=5,
    # Measured on Ollama (2026-08-17/20) and kept for vLLM; see
    # _VOTE_THINK_TOKEN_ALLOWANCE, _CHAMBER_THINK_TOKEN_ALLOWANCE and
    # _POSITIONING_THINK_TOKEN_ALLOWANCE in llm_behavior_engine.
    vote_think_allowance=12000,
    chamber_think_allowance=8000,
    positioning_think_allowance=8000,
)

# The precision probe's checkpoint (docker-compose.llm-nvfp4.yml): the same weights lineage in NVFP4
# instead of AWQ. The probe changes ONE thing, the weight format, so it must send the same requests:
# every other value is the AWQ profile's on purpose. None of them was measured on this checkpoint --
# do not run a simulation on it on these numbers.
QWEN3_8B_NVFP4A16_VLLM = replace(
    QWEN3_8B_AWQ_VLLM,
    model="qwen3:8b-nvfp4a16",
    weights="ELVISIO/Qwen3-8B-NVFP4A16",
    measured=False,
)

# S2.4's first-wave candidates (plan-polity-build-order.md), served by docker-compose.llm-granite.yml and
# docker-compose.llm-gemma4.yml. Like the precision probe they send the AWQ profile's requests: chunk sizes,
# budgets and the thinking switch (both chat templates read `enable_thinking`, checked in their
# chat_template.jinja) are Qwen's, never measured on these weights. Bake-off sessions only -- do not run a
# simulation on these numbers.
GRANITE_4_2_8B_NVFP4_VLLM = replace(
    QWEN3_8B_AWQ_VLLM,
    model="granite-4.2-8b",
    weights="ibm-granite/granite-4.2-8b-nvfp4",
    family="granite",
    measured=False,
)
GEMMA_4_12B_QAT_VLLM = replace(
    QWEN3_8B_AWQ_VLLM,
    model="gemma-4-12b",
    weights="google/gemma-4-12B-it-qat-w4a16-ct",
    family="gemma",
    measured=False,
)

# The H100 probe (docker-compose.llm-h100.yml): Qwen3.8-27B in the official FP8 checkpoint. Its chat template reads
# the same `enable_thinking` switch as Qwen3's (checked in chat_template.jinja, 2026-09-30). It inherits the AWQ
# profile's chunk sizes and budgets, never measured on these weights: bake-off sessions only. The one deliberate
# difference is `context_limit`, which tracks the larger --max-model-len the 80 GB card is served with.
QWEN3_8_27B_FP8_VLLM = replace(
    QWEN3_8B_AWQ_VLLM,
    model="qwen3.8:27b",
    weights="Qwen/Qwen3.8-27B-FP8",
    context_limit=32768,
    measured=False,
)

# The same 27B on the 16 GB card: the IQ3_S GGUF on llama-server, at most 16384 tokens a slot, driven by the vLLM client with
# POLITY_LLM_STRUCTURED_OUTPUT=schema. Two things are this profile's own, both measured on the agents' logged turns
# (OBS-061): the effort, medium, where the template's xhigh default ran 64 of 96 leader turns into an 8192 limit and medium
# none, at 2,265 median tokens against 8,408; and the limit's field name. The limit itself is a run setting:
# pass `--thinking-token-budget 6144`, the one it was run with; the shipped 2048 would cut about half of its leader turns. Chunk sizes and allowances are the 8B's, never measured
# here: run it with the crowd decided by rule (the scenario profile).
QWEN3_8_27B_IQ3_LLAMA_SERVER = replace(
    QWEN3_8B_AWQ_VLLM,
    model="qwen3.8:27b-iq3_s",
    weights="Qwen3.8-27B-IQ3_S-3.23bpw.gguf",
    thinking=replace(QWEN3_THINKING, effort="medium"),
    server="llama-server",
    measured=False,
)

QWEN3_8B_OLLAMA = ModelProfile(
    provider="ollama",
    model="qwen3:8b",
    weights="qwen3:8b (Ollama library GGUF)",
    family="qwen3",
    # The Ollama client switches thinking by endpoint (/v1 vs native /api/chat) and
    # does not send this field; recorded for what the model family's template uses.
    thinking=QWEN3_THINKING,
    context_limit=None,
    probe_token_budget=False,
    # Ollama-era measurements (v6b acceptance, 2026-08-17): vote_cast collapses from
    # chunk 4; chamber_deliberation dropped decisions above 1.
    vote_cast_chunk_size=1,
    chamber_chunk_size=1,
    vote_think_allowance=12000,
    chamber_think_allowance=8000,
    positioning_think_allowance=8000,
)

PROFILES: dict[tuple[str, str], ModelProfile] = {
    (profile.provider, profile.model): profile
    for profile in (
        QWEN3_8B_AWQ_VLLM, QWEN3_8B_NVFP4A16_VLLM, GRANITE_4_2_8B_NVFP4_VLLM, GEMMA_4_12B_QAT_VLLM,
        QWEN3_8_27B_FP8_VLLM, QWEN3_8_27B_IQ3_LLAMA_SERVER, QWEN3_8B_OLLAMA,
    )
}

PROFILED_PROVIDERS = frozenset(provider for provider, _ in PROFILES)


class UnknownModelProfileError(LookupError):
    """No profile for this (provider, model): its chunk sizes and thinking switch are unmeasured."""


def model_profile(provider: str, model: str) -> ModelProfile:
    try:
        return PROFILES[(provider, model)]
    except KeyError:
        known = ", ".join(f"{p}/{m}" for p, m in sorted(PROFILES))
        raise UnknownModelProfileError(
            f"no model profile for {model!r} on {provider!r} (profiles: {known}) -- measure it and add "
            "one to api/domain/polity/model_profiles.py"
        ) from None
