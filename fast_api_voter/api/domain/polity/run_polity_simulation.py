"""
api.domain.polity.run_polity_simulation — orchestration (Lot 8).

Pure sequencing, no decision logic of its own (design doc §1): every choice
(who to nominate, who a citizen votes for, who forms a coalition) comes from
simple_rules.py or, when config.llm.enabled, llm_behavior_engine.py's LLM
replacements (voting since increment 1, the dominant candidacy path since
increment 2, contested-party arbitration since increment 3, campaign
positioning since increment 4, coalition willingness since increment 5);
every count (a winner, a seat allocation) comes from
ballot_and_aggregation.py. This module only calls them in the right order,
once per tick, and journals what happened.

_declare_nominees_llm journals candidacy_considered for every evaluated
citizen (increment 2) -- including declines, which the deterministic
_declare_nominees never records at all -- plus party_nomination_choice for
every *contested* party (increment 3, 2+ declared candidates) and
nomination_lost for any LLM-approved citizen who doesn't win their party's
nomination (contested: the LLM's choice; uncontested: still the
deterministic tiebreak), so their story isn't silently absent from the
journal (design doc §16.3). Since increment 4, it also runs
decide_campaign_positioning on the tick's finalized nominee list, overwrites
their pledged_platform/revealed_position with the resolved (possibly
shifted) position, and journals campaign_positioning per nominee --
including sincere ones (empty shifts), so "chose not to strategize" is as
visible as any other outcome.

_form_and_journal_coalition_llm (increment 5) journals one coalition_decision
event per seated, non-initiator party (dt=9), then the aggregate
coalition_formed/coalition_failed event in its existing, unchanged shape --
the deterministic path's journal bytes do not change at all. Unlike every
other decision type, the deterministic path (_form_and_journal_coalition)
was previously called unconditionally, with no config.llm.enabled gate at
all; this increment adds that gate, mirroring _declare_nominees's existing
if/else split.
"""
from __future__ import annotations

import dataclasses
import hashlib
import json
import logging
import math
import subprocess
import time
from functools import partial
from collections.abc import Callable, Collection, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator, Literal

import numpy as np

from api.domain.polity import choice_reasons, run_provenance
from api.engine.utils import tie_lot
from api.domain.polity.amendments import constitution_text, proposal_closed, ratified, referendum_count, stakes_text
from api.domain.polity.agents import (
    NOMINEE_TURN,
    PRESIDENT_TURN,
    AgentMemory,
    LeaderAnswer,
    agreement_text,
    NomineeBriefing,
    PresidentBriefing,
    SPEECH_LIMIT,
    TurnOutcome,
    citizen_proposer_text,
    party_roll,
    stand_line,
    ballot_proposer_text,
    ballot_system_prompt,
    ballot_user_prompt,
    ballot_words,
    decide_ballot,
    decide_forum,
    decide_turn,
    forum_system_prompt,
    forum_user_prompt,
    forum_words,
    moves_payload,
    negotiate_leaders,
    nominee_system_prompt,
    nominee_user_prompt,
    president_system_prompt,
    president_user_prompt,
    seat_weighted_median,
    steps_toward,
    turn_words,
)
from api.domain.polity.accountability import (
    applicable_pressure_act,
    chamber_deviation,
    current_office_holders,
    current_sortition_members,
    is_irregular,
    is_term_limited,
    launch_petition,
    mandate_deviation,
    neighbors_acting as compute_neighbors_acting,
    petition_accepts_signatures,
    petition_has_expired,
    petition_is_launchable,
    launch_block,
    petition_pressure,
    reset_petition_state,
    resolve_petition,
    select_consulted,
    self_gap,
    sign_petition,
    ticks_to_election,
    unified_mandate_deviation,
    update_event_salience,
    update_street_pressure,
)
from api.domain.polity.ballot_and_aggregation import (
    RANKED_METHODS,
    allocate_seats,
    confidence_keep_ratio,
    get_presidential_winner,
    resolve_confidence_vote,
    runoff_choice,
    runoff_finalists,
    seat_lot,
)
from api.domain.polity.checkpoint import config_hash, load_checkpoint, save_checkpoint
from api.domain.polity.regime import refusal_succeeds
from api.domain.polity.salience import BASE, raise_salience, reached, sample_heard
from api.domain.polity.progress import HeartbeatClient, ProgressTracker
from api.domain.polity.snapshots import expected_snapshot_rows, is_snapshot_tick, write_snapshot
from api.domain.polity.citizen import DISENGAGED, EXITED, Citizen, LatentStructure, Office, Role, generate_population, latent_structure
from api.domain.polity.codebook import BallotFormat, EventType, PressureAct, ReactionMotif
from api.domain.polity.compaction import compact_run
from api.domain.polity.config import (
    NEWS_JOURNALIST_EDITOR, EventsConfig, LegislationConfig, PolityConfig, PolityConfigError, amended, broken_rule, validate_config,
)
from api.domain.polity.constitution import (
    Proposal,
    amend,
    article_value,
    close_proposal,
    in_force,
    propose,
    threshold_for,
)
from api.domain.polity.events import (
    AgentTurn,
    AmendmentProposed,
    AmendmentResolved,
    ReferendumHeld,
    AmendmentVote,
    ConstitutionAmended,
    ForumPost,
    PartyDissolved,
    PartyFounded,
    PartyRepositioned,
    PresidentRepositioned,
    VoteIntentionPoll,
    WakeChecked,
    CampaignPositioning,
    CandidacyConsidered,
    CandidacyDeclared,
    ChamberDeliberation,
    ClampedAtBound,
    CoalitionDecision,
    CoalitionFailed,
    CoalitionFormed,
    CoalitionRuptured,
    ConfidenceVoteResult,
    ConfidenceVoteTriggered,
    EconomicShockTick,
    Elected,
    ElectionInvalidated,
    BillBlocked,
    BillEnacted,
    BillProposed,
    BillReviewed,
    BudgetProposed,
    BudgetStatus,
    BudgetVoted,
    BillVoted,
    ElectionNoWinner,
    EmotionsUpdated,
    EngagementUpdated,
    CampaignRun,
    CitizenReplaced,
    ExtraLegalAct,
    Event,
    LegislativeResult,
    LegitimacyUpdated,
    LlmProvenance,
    MandateDeviationRecorded,
    PressChosen,
    PressNews,
    PressStory,
    MandatePledgeDeclared,
    NominationLost,
    OMIT,
    OpinionDynamicsStep,
    PartyNominationChoice,
    PetitionExpired,
    PetitionLaunched,
    PetitionSigned,
    PolicyStatus,
    PressureAction,
    PrivateMessageSent,
    ReactionToEvent,
    Recalled,
    RepresentativeResponse,
    ScandalOccurred,
    SnapElectionTriggered,
    SocietyEnded,
    SortitionRotation,
    StakeholdersDrawn,
    StakeholderTurnTaken,
    TiesRewired,
    VoteCast,
)
from api.domain.polity.demography import replace_generation
from api.domain.polity.leaders import reposition, toward
from api.domain.polity.emotions import appraise, feel, mean_emotions, tolerance_scale, update_engagement
from api.domain.polity.institutional_clock import ElectionType, InstitutionalClock
from api.domain.polity.journal import Journal, JournalEvent, truncate_journal
from api.domain.polity.news_journalist import Edition, run_news_journalist
from api.domain.polity.newsroom import Newsroom
from api.domain.polity.press_story import NewsStory
from api.domain.polity.press_journalist import HEADLINE_LIMIT, run_journalist
from api.domain.polity.budget import CUT_WEIGHTS, LINES, SPENDING_LINES, draft_budget, interest_on, year_budget
from api.domain.polity.legislation import (
    GOVERNMENT,
    PRESIDENT,
    AssemblyVote,
    Bill,
    Legislature,
    assembly_vote,
    broken_by,
    chamber_review,
    congruence,
    draft_bill,
    draw_agreement,
    moves_away,
    population_median,
)
from api.domain.polity.legitimacy import (
    approval,
    approvers,
    compose_ecart,
    crosses_floor,
    initial_legitimacy,
    mandate_strength,
    support_strength,
    update_legitimacy,
)
from api.domain.polity.llm_behavior_engine import (
    ChamberContext,
    PartyNominationBatchOutcome,
    PressureContext,
    ReactionContext,
    ResponseContext,
    VoteBatchOutcome,
    _run_coalition_negotiation,
    apply_shifts,
    run_chunks,
    cast_votes,
    clamped_dimensions,
    decide_campaign_positioning,
    decide_candidacies,
    decide_chamber_deliberation,
    decide_coalition,
    decide_party_nominations,
    decide_pressure_actions,
    decide_reaction_to_event,
    decide_representative_response,
    menu_acts,
    pressure_shipped_signal_values,
    resolve_ranking_cids,
)
from api.domain.polity.llm_call_log import CALL_LOG_FILENAME, call_context, call_logged
from api.domain.polity.llm_client import (
    _RECYCLE_WARM_UP_MAX_TOKENS,
    _RECYCLE_WARM_UP_USER_PROMPT,
    LlmClientProtocol,
    build_json_client,
)
from api.domain.polity.llm_schemas import ActingLeaderTurn, AmendingLeaderTurn, AmendmentProposal, CampaigningNomineeTurn, AmendmentBallot, ForumTurn, LeaderTurn, PositionShift, PressureDecision, ReactionDecision, StakeholderTurn
from api.domain.polity.metrics import is_cohabitation, mobilization_rate
from api.domain.polity.opinion_dynamics import NeighbourEdges, apply_dynamics, current_factors, move_toward, persuade, shift_stance
from api.domain.polity.parties import Party, initialize_parties
from api.domain.polity.shock import economic_shock_step, scandal_arrival
from api.domain.polity.sortition_chamber import select_sortition_chamber
from api.domain.polity.simple_rules import (
    BLANK_LABEL,
    CANDIDATE_LABEL_PREFIX,
    reads_press,
    returns_to_vote_blank,
    scored_candidates,
    candidate_utility,
    candidate_label,
    apply_party_move,
    founding_lock_ticks,
    locked_parties,
    assign_party_affiliation,
    dissolve_small_parties,
    first_choices,
    attempt_rupture_candidacy,
    ballot_access_signature_ratio,
    blank_share,
    build_confidence_ballot,
    choose_party,
    citizen_id_from_label,
    decide_candidacy,
    declare_candidacy,
    deterministic_pressure_action,
    deterministic_reaction_to_event,
    IncumbentRecord,
    form_coalition,
    GoverningRecord,
    incumbent_record,
    PolicyRecord,
    select_party_nominee,
    select_party_nominee_from_declared,
    strategic_choices,
    utility_ballot,
    vacate_office,
    without_blank,
)
from api.domain.polity.stakeholders import (
    StakeholderBook,
    StakeholderBriefing,
    decide_stakeholder,
    draw_stakeholders,
    goal_status,
    stakeholder_system_prompt,
    stakeholder_user_prompt,
    stakeholder_words,
)
from api.domain.polity.social_graph import SocialGraph, generate_social_graph, graph_edges, mean_gap, rewire
from api.domain.polity.tick_state import PendingRerun, TickState

_logger = logging.getLogger(__name__)

_WARM_UP_SCHEMA = {
    "type": "object",
    "properties": {"ok": {"type": "boolean"}},
    "required": ["ok"],
    "additionalProperties": False,
}
"""Deliberately NOT one of llm_schemas.py's real decision schemas: the
warm-up call below exists purely to exercise a GPU inference pass through
each endpoint shape before any real decision runs, never to decode a
meaningful answer. A trivial, domain-independent schema keeps that
separation obvious -- reusing e.g. PRESSURE_JSON_SCHEMA would require
fabricating a fake citizen/target/act just to satisfy validation, and would
blur an infra warm-up with an actual polity decision."""


def _warm_up_llm_client(client: LlmClientProtocol) -> None:
    """Reliability fix, GPU inference: a freshly loaded Ollama model's
    FIRST inference pass is measurably non-deterministic -- confirmed
    empirically (scripts/llm_batching_determinism_results_gpu.md, "cold
    start vs warm" section): the same prompt, same seed, temperature=0,
    issued right after a cold model load, produces a different raw
    completion than every subsequent call with that same prompt, which are
    then perfectly reproducible among themselves. Since every real
    acceptance run's very first LLM call is a real, journaled decision
    (typically candidacy_considered), that one-time coin flip would
    otherwise land on something that matters and cascades downstream (a
    different nominee count observed directly in this project's own
    investigation).

    Issues one throwaway call through EACH endpoint shape --
    think=True (/v1/chat/completions) and think=False (native /api/chat,
    see llm_client.py's own module docstring for why these are two
    genuinely different request paths) -- so whichever one the pipeline's
    real first call happens to use, it is already warm. Confirmed
    empirically that a fixed warm-up call, applied after a forced-cold
    state, makes the subsequent real call deterministic and repeatable
    across independent cold-start cycles (same results doc) -- "warm" is
    path-dependent, not one universal state, but a CONSISTENT procedure is
    what §4 reproducibility actually needs, not literal agreement with an
    arbitrary prior warm history.

    Does not, on its own, protect a call in the middle of a multi-hour run
    from a cold-start reintroduced by Ollama's idle keep_alive timeout --
    confirmed empirically that keep_alive is silently ignored when sent on
    the OpenAI-compat endpoint (same failure mode as num_ctx, see
    ollama_context_window_results.md), so that half of the fix is the
    container-level OLLAMA_KEEP_ALIVE env var documented in
    polity_config.yaml's llm.base_url comment, not application code.

    Best-effort and deliberately never fatal: a warm-up call failing (for
    any reason) is logged and swallowed, not allowed to abort a run over
    what is not itself part of the simulation -- and never journaled, for
    the same reason LLM replay attempts aren't (v4 Lot 8): this is about
    the inference host, not the polity.

    **Budget and prompt shape are shared with the recycle re-warm**
    (`_RECYCLE_WARM_UP_USER_PROMPT`/`_RECYCLE_WARM_UP_MAX_TOKENS`), rather
    than the `"{}"` stub at `max_tokens=32` this function used until
    2026-09-06. Two independent reasons, neither speculative:

    - Those constants' own docstrings record that the tiny stub was tested
      and made a live 5-call sequence WORSE (2/5 vs baseline), which is why
      the recycle path moved off it. Having two warm-up implementations
      where the better-evidenced one runs only on recycle, and the one that
      runs at the start of EVERY run is the shape already known to be worse,
      was an inconsistency, not a design.
    - Under vLLM the old budget did not merely underperform, it hard-failed:
      32 tokens cannot hold a Qwen3 reasoning pass, so the think=True
      warm-up returned finish_reason='length' on every run
      (`LLM warm-up call (think=True) failed, continuing anyway`, observed
      on the first real vLLM arm) and that endpoint was never warmed at all
      -- silently defeating this function's entire purpose on exactly the
      path it exists to protect.

    What this does NOT claim: the cold-start determinism result quoted above
    was measured on Ollama at the old budget. Changing the budget keeps the
    procedure CONSISTENT (which is what §4 reproducibility actually needs,
    per the paragraph above) but does not re-establish that result under
    vLLM/AWQ, which would need its own forced-cold protocol."""
    for think in (True, False):
        try:
            with call_context(kind="warm_up", decision_type=None):
                client.complete_json(
                    system_prompt="Reply with the required JSON object.",
                    user_prompt=_RECYCLE_WARM_UP_USER_PROMPT,
                    json_schema=_WARM_UP_SCHEMA,
                    max_tokens=_RECYCLE_WARM_UP_MAX_TOKENS,
                    think=think,
                )
        except Exception as exc:  # noqa: BLE001
            _logger.warning("LLM warm-up call (think=%s) failed, continuing anyway: %s", think, exc)


def _is_forced_attempt(pending_rerun: PendingRerun | None, config: PolityConfig) -> bool:
    return pending_rerun is not None and pending_rerun.attempt > config.institutions.reelection_max_attempts


def _capture_gpu_driver_info() -> tuple[str | None, str | None]:
    """Best-effort (driver_version, cuda_version) via a local `nvidia-smi`
    subprocess call -- never fatal, degrades to (None, None) on any
    failure (no NVIDIA GPU, nvidia-smi not on PATH, timeout), mirroring
    llm_test_harness/environment.py's own `_real_runner` "never allowed to
    abort what it's describing" discipline, which this reuses the query
    shape from without adopting the harness itself.

    driver_version comes straight from `--query-gpu=driver_version` (a
    real, stable CSV field). cuda_version has NO equivalent --query-gpu
    field on this nvidia-smi version (confirmed directly: querying it
    exits 2, "not a valid field to query") -- it only appears in the
    plain-text header ("... Driver Version: 591.86  CUDA Version: 13.1
    ..."), so it is parsed from that line instead, and stays None if the
    marker string is ever absent (a different nvidia-smi version, a
    different locale) rather than raising."""
    try:
        driver = subprocess.run(
            ["nvidia-smi", "--query-gpu=driver_version", "--format=csv,noheader"],
            capture_output=True, text=True, timeout=10.0, check=False,
        ).stdout.strip().splitlines()
        driver_version = driver[0].strip() if driver and driver[0].strip() else None

        header = subprocess.run(
            ["nvidia-smi"], capture_output=True, text=True, timeout=10.0, check=False,
        ).stdout
        cuda_version = None
        for line in header.splitlines():
            if "CUDA Version:" in line:
                cuda_version = line.split("CUDA Version:")[1].strip().split()[0].rstrip("|").strip()
                break
        return driver_version, cuda_version
    except (OSError, subprocess.SubprocessError):
        return None, None


def _write_run_metadata(
    run_dir: Path, config: PolityConfig, run_id: str, *, resume: bool, llm_client: LlmClientProtocol | None,
) -> None:
    """Records what's cheaply knowable about this run's LLM target -- NOT
    a journal event (would prepend a byte to every run and break every
    byte-for-byte reproducibility test); a sibling file instead, so
    events.jsonl's own contract is untouched.

    gpu_driver_version/gpu_cuda_version (v6b post-acceptance cleanup,
    prompt-sequencement-post-harnais.md's own étape 3.1, named repeatedly
    during the bug 4 investigation and never done until now) are captured
    via `_capture_gpu_driver_info` ONLY when `config.llm.enabled` -- GPU
    identity is only relevant when an LLM call could actually happen, and
    gating this way keeps the ~100+ deterministic-only test invocations of
    `run_simulation` from paying a subprocess call for information they
    have no use for. Both fields are best-effort and describe the HOST
    machine's GPU, not proof that inference actually ran on it (a
    CPU-only Ollama build on a GPU-equipped host would still report a
    driver version here) -- this is provider/base_url/model's own
    "prevents comparing two Monte Carlo runs against different backends
    without knowing it" bar, not full backend fingerprinting, which
    remains a real, larger follow-up (still no HTTP-visible way for the
    Ollama client itself to confirm which device served a given call --
    Ollama's own `ollama ps` CLI queries the server directly for that,
    and the closest HTTP equivalent, `/api/ps`'s `size_vram` field, isn't
    wired up anywhere in this codebase).

    S0.4 (plan-polity-build-order.md) completes the record: commit and dirty
    paths, prompt-source hash, the vLLM server's own version, image, weights
    revision and launch command, the run's shape, and its overrides against the shipped YAML -- see
    run_provenance.py. `started_at` makes this file differ between otherwise
    identical runs; the reproducibility contract is over events.jsonl, which is
    why this is a sibling file. `config.json` beside it is the full resolved
    config, so "mechanism disabled" and "enabled, nothing happened" stay
    distinguishable from the run directory alone."""
    run_dir.mkdir(parents=True, exist_ok=True)
    metadata_path = run_dir / "run_metadata.json"
    gpu_driver_version: str | None = None
    gpu_cuda_version: str | None = None
    if config.llm.enabled:
        gpu_driver_version, gpu_cuda_version = _capture_gpu_driver_info()
    now = datetime.now(timezone.utc).isoformat()
    provenance = {
        **run_provenance.code_and_server_provenance(config, llm_client=llm_client),
        "gpu_driver_version": gpu_driver_version,
        "gpu_cuda_version": gpu_cuda_version,
    }
    if resume and metadata_path.exists():
        # The first start's record stays; each resume appends what it ran under,
        # since a resume checks the config (config_hash) but not the code.
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        metadata["resumes"] = [*metadata.get("resumes", []), {"resumed_at": now, **provenance}]
    else:
        metadata = {
            "run_id": run_id,
            "started_at": now,
            "llm_enabled": config.llm.enabled,
            "llm_provider": config.llm.provider if config.llm.enabled else None,
            "llm_base_url": config.llm.base_url if config.llm.enabled else None,
            "llm_model": config.llm.model if config.llm.enabled else None,
            "llm_reproducibility": config.llm.reproducibility if config.llm.enabled else None,
            "intra_run_workers": config.parallel.intra_run_workers,
            **provenance,
            **run_provenance.run_shape(config),
            "config_hash": config_hash(config),
            "config_overrides": run_provenance.config_overrides(config),
            "resumes": [],
        }
    metadata_path.write_text(json.dumps(metadata, sort_keys=True, indent=2, default=str), encoding="utf-8")
    (run_dir / "config.json").write_text(
        json.dumps(run_provenance.typed_config_mapping(config), sort_keys=True, indent=2, default=str),
        encoding="utf-8",
    )


def _warn_if_no_candidate_is_possible(citizens: list[Citizen], config: PolityConfig) -> None:
    """ADR-002: warn at run start when no citizen can ever declare a candidacy.

    The shipped `candidacy.ambition_threshold: 0.7` against the shipped
    `citizens.ambition_dist: beta(2,8)` leaves ~0.03 eligible citizens per 100
    -- 39 seeds in 40 produce zero candidates, so no election is ever held and
    the run completes "successfully" containing no democracy at all. This is
    the silent half of that defect: the journal does record
    `election_no_winner`, but nothing tells an operator, at any point, that the
    configuration made a candidacy arithmetically impossible from tick 0.

    Exact, not distributional: `ambition_score` is drawn once in
    `generate_population` and never mutated anywhere in this package (only read
    by decide_candidacy/select_party_nominee and the prompt builders), so an
    empty eligible pool at generation stays empty for the whole run.

    Deliberately a warning, not a `PolityConfigError`. Raising would declare
    the shipped configuration invalid, which is exactly the calibration
    decision ADR-002 defers -- and several tests depend on today's behaviour on
    purpose, including a load-bearing byte-identity proof whose validity comes
    from `nominees` always being empty at the shipped threshold. Choosing a fix
    is a modelling judgment; saying out loud that the mechanism is inert is
    not.

    Both other candidacy paths are checked rather than assumed, so this never
    cries wolf: `llm.enabled` routes to `_declare_nominees_llm`, which never
    consults `ambition_threshold` at all (the model arbitrates from
    ambition_score and perceived support), and `rupture_path_enabled` opens a
    second, threshold-independent route. Either one makes an empty eligible
    pool a non-event.
    """
    if config.llm.enabled or config.candidacy.rupture_path_enabled:
        return
    if any(decide_candidacy(citizen, config.candidacy) for citizen in citizens):
        return
    _logger.warning(
        "no citizen can ever declare a candidacy: 0/%d clear "
        "candidacy.ambition_threshold=%s (highest ambition_score drawn from "
        "citizens.ambition_dist=%s is %.4f), and neither the LLM nor the rupture "
        "path is enabled. Every presidential election in this run will be an "
        "election_no_winner with no candidate field at all. See "
        "docs/adr/ADR-002-ambition-threshold-blocks-candidacy.md",
        len(citizens),
        config.candidacy.ambition_threshold,
        config.citizens.ambition_dist,
        max((c.ambition_score for c in citizens), default=0.0),
    )


def run_simulation(
    config: PolityConfig,
    run_id: str | None = None,
    llm_client: LlmClientProtocol | None = None,
    *,
    resume: bool = False,
) -> Path:
    """Run a full simulation and return the path to its journal.

    president_term_limit ships at 2 (D6, 2026-09-13; null means illimité) and is
    enforced when set (v4 Lot 2, §6bis.1): a citizen with
    mandates_served >= term_limit cannot be nominated again, on either
    engine (the LLM path since 2026-09-13). No assembly term limit was ever implemented:
    in the default party-list mode legislative elections have no per-citizen
    candidacy check to gate.

    `llm_client` is additive (default None) so every pre-v2 caller and test
    is unaffected. When `config.llm.enabled` is true and no client was
    injected, a real client for `config.llm.provider` is constructed (v4
    vLLM switch, §15bis.6 — see llm_client.build_json_client) for the
    run's lifetime and closed here; an injected client (tests) is never
    closed — it belongs to the caller.

    When `config.journal.index_after_run` is true (shipped default), the
    finished journal is compacted into a `.duckdb` file beside it (v4
    storage lot, §16.6 — see compaction.compact_run) after the journal is
    closed, never before: §16.1's hard rule is that compaction is strictly
    post-run, so the hot regime never reads, indexes, or queries the
    journal, and an interrupted run still leaves an exploitable JSONL with
    no half-written `.duckdb` beside it.

    With `budget.enabled`, a run stops short of its last tick when the state goes
    bankrupt (ADR-053): `society_ended` is then the journal's last line, and a
    resume runs no further tick.

    `resume` (Phase 3, plan-flagship-30y-run.md): a per-tick checkpoint
    (`checkpoint.json`, beside `events.jsonl`) makes a multi-day sequential
    run (Phase 2's own conclusion: this simulator does not run concurrent)
    survivable across a crash or a deliberate interruption.

    `resume=False` (every pre-Phase-3 caller, unaffected): builds fresh
    state exactly as before. Additionally now refuses -- `FileExistsError`
    -- if a checkpoint already exists at this run's path: silently ignoring
    resumable progress and starting over would both discard it and, since
    the journal opens in append mode, corrupt the existing `events.jsonl`
    with a second, overlapping event_id sequence. The same "don't silently
    clobber a resumable run" discipline `run_polity_flagship.py`'s own
    collision guard already applies to a fresh run_id.

    `resume=True`: requires a checkpoint to already exist (raises via
    `checkpoint.load_checkpoint`'s own `Path.read_text` if not -- resuming
    nothing is a caller error, not a fresh-run fallback). Verifies
    `checkpoint.config_hash(config)` and `run_id` both match the checkpoint
    -- a resume against a changed config or the wrong run directory is
    exactly the mistake this loud check exists to catch, not paper over.
    Truncates `events.jsonl` to the checkpoint's own `next_event_id`
    (`journal.truncate_journal`) BEFORE opening it, discarding any events a
    crash left behind from a tick that started but never got its own
    checkpoint -- then restores citizens/parties/pending_rerun/economy_x/
    mobilized_last_tick/the three RNG streams' exact bit_generator state,
    and continues the tick loop at `checkpoint.tick + 1`. `graph` is
    regenerated, never restored -- see checkpoint.py's own module docstring
    for why that is exact, not an approximation.

    Also writes `progress.json` (Phase 4) after every tick, beside
    `checkpoint.json` -- a live status snapshot (tick, simulated year,
    wall-clock elapsed, rolling ETA, decisions by type, retry/fallback
    counts) an operator or a future UI can read at any moment without
    touching the journal. See `api.domain.polity.progress` for the
    resume-correctness argument (short version: it re-derives everything
    from the journal itself, so it can never drift from what actually
    happened, fresh run or resumed).
    """
    validate_config(config)
    if llm_client is not None and not config.llm.enabled:
        # S1.5: from here on, "is there a client" IS the engine switch -- _llm_client_scope
        # yields one exactly when llm.enabled -- so an injected client under a deterministic
        # config would silently turn the LLM path on. Refused instead.
        raise PolityConfigError("an llm_client was passed to a run whose 'llm.enabled' is false")
    if config.institutions.presidential_method not in RANKED_METHODS:
        raise NotImplementedError(
            f"presidential_method {config.institutions.presidential_method!r} needs a "
            "cardinal ballot builder — simple_rules.py only builds rankings in v0"
        )

    run_id = run_id or config.run.run_label
    run_dir = Path(config.journal.output_dir) / run_id
    checkpoint_path = run_dir / "checkpoint.json"
    journal_path = run_dir / "events.jsonl"
    snapshots_path = run_dir / "snapshots.jsonl"

    if resume and not checkpoint_path.exists():
        raise FileNotFoundError(f"--resume requested but no checkpoint at {checkpoint_path} -- nothing to resume")
    if not resume and checkpoint_path.exists():
        raise FileExistsError(
            f"{checkpoint_path} already exists -- resuming it requires resume=True; starting fresh here would "
            "both discard that progress and corrupt events.jsonl (Journal appends, it does not overwrite)"
        )

    _write_run_metadata(run_dir, config, run_id, resume=resume, llm_client=llm_client)
    clock = InstitutionalClock.from_config(config.institutions, config.run, config.sortition_chamber)
    # v6 Lot 2/3 (§5): generated once from the config. None whenever
    # social_graph.enabled is off (the shipped default) -- every reader below
    # treats None as "no graph" and behaves identically to pre-v6-Lot-3 code.
    # A fixed graph is regenerated identically on resume (never restored from
    # the checkpoint); one that rewires (ADR-036) lives in `state.graph`, is
    # checkpointed, and the loop below swaps it in as it moves.
    graph: SocialGraph | None = None
    if config.social_graph.enabled:
        graph = generate_social_graph(config.social_graph, config.run.population_size, config.run.seed)
    # S4.3: the latent model the population was drawn from, and the graph as edge arrays --
    # regenerated from the config on resume, never checkpointed (the edge arrays follow `graph`, see above).
    latent: LatentStructure | None = None
    edges: NeighbourEdges | None = None
    if config.dynamics.enabled:
        latent = latent_structure(config.citizens, config.run.population_size, config.run.seed)
        edges = NeighbourEdges.from_graph(graph)

    memory = AgentMemory() if config.agents.president or config.agents.forum or config.agents.coalition else None
    book = StakeholderBook() if config.agents.stakeholders else None  # ADR-047
    newsroom = Newsroom() if config.vote.press_editor else None  # ADR-046
    if resume:
        checkpoint = load_checkpoint(checkpoint_path)
        if checkpoint.run_id != run_id:
            raise ValueError(f"checkpoint run_id {checkpoint.run_id!r} does not match requested run_id {run_id!r}")
        if checkpoint.config_hash != config_hash(config):
            raise ValueError(
                f"checkpoint at {checkpoint_path} was taken under a different config (hash mismatch) -- "
                "resuming a run under changed simulation rules is not supported"
            )
        truncate_journal(journal_path, checkpoint.next_event_id)
        # Phase 6: a crash on a tick that is BOTH a snapshot tick (see
        # is_snapshot_tick) AND never finished leaves a premature, never-
        # checkpointed snapshot write on disk -- discard it the same way,
        # to the row count the LAST COMPLETED tick accounts for (never the
        # crashed one), so it is reproduced identically when that tick
        # restarts from scratch rather than duplicated alongside it.
        truncate_journal(
            snapshots_path,
            expected_snapshot_rows(checkpoint.tick, config.run.ticks_per_year, config.run.population_size),
        )
        state = checkpoint.state
        first_tick = checkpoint.tick + 1
        start_event_id = checkpoint.next_event_id
        if memory is not None:
            memory.replay(journal_path)
        if book is not None:
            book.replay(journal_path)
        if newsroom is not None:
            newsroom.replay(journal_path)
    else:
        state = _fresh_tick_state(config)
        first_tick = 0
        start_event_id = 0

    progress_tracker = ProgressTracker(
        run_id=run_id,
        total_ticks=clock.total_ticks,
        ticks_per_year=config.run.ticks_per_year,
        progress_path=run_dir / "progress.json",
        llm_enabled=config.llm.enabled,
    )
    run_start_time = time.monotonic()

    with (
        Journal.from_config(config.journal, run_id, start_event_id=start_event_id) as journal,
        _llm_client_scope(
            config, llm_client, progress_tracker,
            call_log_path=run_dir / CALL_LOG_FILENAME if config.llm.enabled else None,
        ) as client,
    ):
        journal.tap = _tap(memory, book, newsroom)
        if config.social_graph.evolving and state.graph is None:  # ADR-036: a new run starts from the generated ties
            state.graph = graph
        for tick in range(first_tick, clock.total_ticks + 1):
            if _bankrupt(state.legislature, config):  # ADR-053: the society ended, here or before the resume
                break
            if state.graph is not None and state.graph is not graph:  # the ties moved (or were restored): read them as they stand
                graph, edges = state.graph, NeighbourEdges.from_graph(state.graph)
            tick_start_time = time.monotonic()
            # Publishes "tick N is being computed" before any phase runs, so a
            # reader can distinguish an in-flight tick from a finished one --
            # the pair (tick, tick_in_progress) is what makes a pop-500
            # election tick's legitimate hour of silence legible instead of
            # looking like a freeze. Paired with record_tick below, which
            # clears it.
            progress_tracker.begin_tick(tick)
            context = TickContext(
                tick=tick, config=in_force(config, state.constitution), journal=journal, client=client, clock=clock, graph=graph,
                snapshots_path=snapshots_path, election=clock.election_at(tick), latent=latent, edges=edges,
                memory=memory, crowd=client if config.llm.crowd else None, stakeholders=book, newsroom=newsroom,
            )
            for phase in TICK_PHASES:
                phase(context, state)
                if _bankrupt(state.legislature, config):  # ADR-053: nothing happens after the books that end it
                    break
            # Phase 3: checkpoint AFTER every tick's phases are fully done and
            # journaled, never mid-tick -- a resume always restarts a tick
            # from its own beginning (see truncate_journal's own docstring),
            # never partway through. Every value saved here is exactly what
            # this same iteration just finished computing, at the position in
            # the loop where nothing about `tick` has changed since.
            save_checkpoint(
                checkpoint_path, run_id=run_id, config=config, tick=tick,
                next_event_id=journal.next_event_id, state=state,
            )
            # Phase 4 (plan-flagship-30y-run.md): same position as the
            # checkpoint write above -- after this tick's own phases are
            # fully journaled, so progress.json's own decision counts never
            # reflect a partially-completed tick.
            progress_tracker.record_tick(
                tick=tick,
                tick_duration=time.monotonic() - tick_start_time,
                wall_clock_elapsed=time.monotonic() - run_start_time,
                journal_path=journal_path,
                checkpoint_tick=tick,
            )

    if config.journal.enabled and config.journal.index_after_run:
        compact_run(journal_path, config)
    return journal_path


def _tap(*views: AgentMemory | StakeholderBook | Newsroom | None) -> Callable[[JournalEvent], None] | None:
    """What the journal feeds as it writes: the agents' memory, the stakeholders' book (ADR-047) and the newsroom (ADR-046), each a view over it."""
    observers = [view.observe for view in views if view is not None]
    if not observers:
        return None
    if len(observers) == 1:
        return observers[0]

    def observe(event: JournalEvent) -> None:
        for observer in observers:
            observer(event)

    return observe


def _fresh_tick_state(config: PolityConfig) -> TickState:
    """A new run's starting state."""
    citizens = generate_population(config.citizens, config.run.population_size, config.run.seed)
    _warn_if_no_candidate_is_possible(citizens, config)
    parties = initialize_parties(citizens, config.parties.initial_count, config.run.seed)
    for citizen in citizens:
        citizen.party_affiliation = assign_party_affiliation(citizen, parties)
    return TickState(
        citizens=citizens,
        parties=parties,
        # Independent stream from population/party generation (same pattern as
        # Lot 2/3): a fresh default_rng per concern, so enabling rupture draws
        # never perturbs the citizens/parties already generated above.
        rupture_rng=np.random.default_rng(config.run.seed),
        # v5 Lot 2 (§8): a third independent stream, never reusing rupture_rng --
        # same "fresh default_rng per concern" reasoning as above. rupture_rng
        # already draws unconditionally every tick for every elector (before the
        # is_term_limited/barred-set check, specifically so a gated citizen
        # never shifts the stream); coupling v5's draws into that stream would
        # either entangle two unrelated mechanisms' RNG consumption for no
        # benefit, or -- if inserted only when events.enabled -- violate
        # rupture_rng's own existing, tested draw-position contract for every
        # run that doesn't enable events. Fixed intra-stream draw order inside
        # _run_exogenous_events: scandal arrival before the AR(1) innovation.
        events_rng=np.random.default_rng(config.run.seed),
        # v6b Lot 2 (§6bis.3): a fourth independent stream -- unlike `graph`
        # (generated once, no persistent stream name needed), sortition
        # selection draws repeatedly, every rotation tick, so it needs the
        # rupture_rng/events_rng-style persistent stream. Drawn from only
        # inside select_sortition_chamber, only on a rotation tick, only when
        # sortition_chamber.enabled -- undrawn otherwise.
        sortition_rng=np.random.default_rng(config.run.seed),
        # S4.3: a fifth stream, same "fresh default_rng per concern" reasoning; None for a
        # static population, so a static run draws and checkpoints exactly as before.
        dynamics_rng=np.random.default_rng(config.run.seed) if config.dynamics.enabled else None,
        # ADR-035: its own stream, seeded off the run's seed and a constant so it shares no state with the others.
        demography_rng=(
            np.random.default_rng(np.random.SeedSequence([config.run.seed, 35])) if config.citizens.replacement_per_year > 0 else None
        ),
        # ADR-036: likewise its own stream, drawn from only when the ties rewire.
        rewiring_rng=(
            np.random.default_rng(np.random.SeedSequence([config.run.seed, 36])) if config.social_graph.evolving else None
        ),
        regime_rng=np.random.default_rng(config.run.seed) if config.regime.enabled else None,
        campaign_rng=np.random.default_rng(config.run.seed) if config.campaign.salience_step > 0 else None,
        # ADR-040: its own stream, whenever leaders move (only hunters and explorers draw from it).
        leaders_rng=(
            np.random.default_rng(np.random.SeedSequence([config.run.seed, 40])) if config.parties.leader_rule != "sticker" else None
        ),
        # S4.2: policy starts at the population's per-issue median, a neutral origin.
        legislature=_new_legislature(citizens, config),
        # pending_rerun (v4 Lot 9, §6bis.2): None whenever blank_vote_competitive
        # is off (the shipped default) or no cycle is currently open.
        # staggered_declared_cids (Track E): None unless institutions.staggered_
        # election is on and this is the single tick after a declaration.
        # economy_x (v5 Lot 2, §8): the AR(1) economic climate x(t), reassigned from
        # _run_exogenous_events every tick; deliberately unclamped -- see
        # shock.economic_shock_step.
        # mobilized_last_tick (v6 Lot 3, §5/§7bis.9c): citizen_id -> target for every
        # citizen whose APPLIED pressure_action was MOBILIZE on the most recently
        # completed tick, fully REPLACED every tick by _run_accountability_phase.
        # The one-tick lag mirrors dt=6's street_pressure lag (v4 Lot 6):
        # decide_pressure_actions batches a cohort in one frozen call, so a
        # neighbor's SAME-tick decision cannot be seen by construction.
    )


def _new_legislature(citizens: list[Citizen], config: PolityConfig) -> Legislature | None:
    """S4.2: policy starts at the population's per-issue median, a neutral origin; ADR-053: the budget counts from it."""
    if not config.legislation.enabled:
        return None
    start = population_median(citizens)
    return Legislature(policy=start, budget_start=start if config.budget.enabled else None)


@dataclass
class TickContext:
    """One tick's fixed inputs, and what an earlier phase of the tick leaves for a
    later one (exogenous events for accountability, the president before
    accountability for the snap-election event). Rebuilt every tick; never
    checkpointed -- nothing in it outlives the tick."""

    tick: int
    config: PolityConfig
    journal: Journal
    client: LlmClientProtocol | None
    """The model, for the agents' turns (ADR-014); None on the deterministic engine."""
    clock: InstitutionalClock
    graph: SocialGraph | None
    snapshots_path: Path
    election: ElectionType | None
    exogenous: ExogenousEventsOutcome | None = None
    president_before_accountability: list[Citizen] = field(default_factory=list)
    latent: LatentStructure | None = None
    """S4.3: the population's latent model, set when dynamics.enabled."""
    edges: NeighbourEdges | None = None
    memory: AgentMemory | None = None
    """ADR-014: what agents remember, a view over the journal kept across ticks."""
    agenda_moves: list[PositionShift] | None = None
    """The president agent's bill this tick (empty: none); None leaves the agenda to the formula."""
    persuaded: int = 0
    """ADR-043: citizens the president's restated positions moved this tick, for the opinion-dynamics event."""
    crowd: LlmClientProtocol | None = None
    """The model, for the crowd's batch decisions: `client` while llm.crowd, else None, and the
    rules decide for the crowd (plan-scenarios-v1 step 2)."""
    stakeholders: StakeholderBook | None = None
    """ADR-047: who the citizens with a stake are and what they did, a view over the journal kept across ticks."""
    newsroom: Newsroom | None = None
    """ADR-046: what a scripted editor has to write about, a view over the journal kept across ticks."""
    stakeholder_pressure: dict[int, PressureAct] = field(default_factory=dict)
    stakeholder_barred: set[int] = field(default_factory=set)
    """The stakeholders barred from launching a petition this tick: a sign of theirs never turns into a launch."""
    """ADR-047: the petition or street act each stakeholder chose this tick, for the accountability phase to apply."""


def _phase_constitution(context: TickContext, state: TickState) -> None:
    """ADR-015: the amendments this tick brings, first, so the whole tick runs under them: the
    scripted ones (validate_config has already checked that the rules hold after each), then
    the chamber's vote on the president's proposal of an earlier tick."""
    for amendment in sorted(context.config.constitution.scripted, key=lambda a: a.tick):
        if amendment.tick != context.tick:
            continue
        old = article_value(context.config, amendment.article)
        state.constitution = amend(state.constitution, amendment.article, amendment.value)
        context.config = in_force(context.config, state.constitution)
        context.journal.write_event(tick=context.tick, citizen_id=None, event=ConstitutionAmended(
            article=amendment.article, old=old, new=amendment.value, version=state.constitution.version, source="scripted",
        ))
    if state.constitution is not None and state.constitution.pending is not None:
        _resolve_amendment(context, state, state.constitution.pending)


def _resolve_amendment(context: TickContext, state: TickState, proposal: Proposal) -> None:
    """Every chamber member votes, each on their own turn and none seeing another's vote; the
    proposal is ratified if more than the threshold it was proposed under voted yes. A member
    whose every attempt failed votes "none" and counts against."""
    config, client, memory = context.config, context.client, context.memory
    assert client is not None and memory is not None  # agents.amendments requires llm.enabled
    members = current_sortition_members(state.citizens)
    old = article_value(config, proposal.article)
    proposer = _proposer_line(context, state, proposal)

    def vote(chunk: list[Citizen]) -> TurnOutcome[AmendmentBallot]:
        [member] = chunk
        return decide_ballot(
            member, system_prompt=ballot_system_prompt(member, config), config=config, client=client,
            user_prompt=ballot_user_prompt(
                proposal, tick=context.tick, old=old, members=len(members), memory=memory.recall(member.citizen_id),
                config=config, proposer=proposer,
            ),
        )

    yes = 0
    for member, outcome in zip(members, run_chunks([[m] for m in members], vote, config.parallel.intra_run_workers)):
        ballot = outcome.turn
        yes += ballot is not None and ballot.vote == "yes"
        context.journal.write_event(tick=context.tick, citizen_id=member.citizen_id, codebook_version=config.llm.codebook_version, event=AmendmentVote(
            article=proposal.article, vote=ballot.vote if ballot else "none", **ballot_words(ballot),
            provenance=LlmProvenance(
                llm_fallback=int(ballot is None), retry_sampling_varied=int(outcome.sampling_varied), llm_call_id=outcome.call_id,
            ),
        ))
    passed = ratified(yes, len(members), proposal.threshold) and broken_rule(amended(config, proposal.article, proposal.value)) is None
    passed = passed and _referendum(context, state, proposal)
    context.journal.write_event(tick=context.tick, citizen_id=None, event=AmendmentResolved(
        article=proposal.article, value=proposal.value, yes=yes, members=len(members), threshold=proposal.threshold, ratified=int(passed),
    ))
    if not passed:
        assert state.constitution is not None  # a proposal is pending in it
        state.constitution = close_proposal(state.constitution)
        return
    state.constitution = amend(state.constitution, proposal.article, proposal.value)
    context.config = in_force(config, state.constitution)
    context.journal.write_event(tick=context.tick, citizen_id=None, event=ConstitutionAmended(
        article=proposal.article, old=old, new=proposal.value, version=state.constitution.version, source="vote",
    ))


def _keep_ballots(state: TickState, config: PolityConfig, counted: list[list[str]], offered: list[str]) -> None:
    """ADR-020: the last election's ballots and who was on offer, kept only where a voting-method change may be referred to the citizens:
    their candidates are the ones a referendum (ADR-029) and the president's stakes (ADR-027) rank today."""
    if config.agents.amendments and counted:
        state.last_ballots, state.last_candidates = counted, offered


def _referendum(context: TickContext, state: TickState, proposal: Proposal) -> bool:
    """ADR-020: whether the citizens let a ratified change of voting method stand. They vote when
    the constitution asks for it, or when the share who would prefer the old method's winner reaches
    the petition threshold. It is a new vote (ADR-029): the citizens who would vote today rank the last
    election's candidates who may stand again, and each votes for the method whose winner they prefer."""
    config = context.config
    if proposal.article != "institutions.presidential_method" or config.constitution.referendum == "never":
        return True
    ballots = _referendum_ballots(state, config, context.tick)
    if not ballots:
        return True
    counted = referendum_count(ballots, config.institutions.presidential_method, proposal.value)
    if counted is None:
        return True
    yes, no = counted
    petitioned = no >= config.petition.signature_threshold * len(ballots)
    if config.constitution.referendum == "petition" and not petitioned:
        return True
    context.journal.write_event(tick=context.tick, citizen_id=None, event=ReferendumHeld(
        article=proposal.article, value=proposal.value, trigger="required" if config.constitution.referendum == "always" else "petition",
        yes=yes, no=no, passed=int(yes > no),
    ))
    return yes > no


def _referendum_ballots(state: TickState, config: PolityConfig, tick: int) -> list[list[str]]:
    """ADR-029: today's ballots, with every candidate the term limit bars struck from them; a vote held this tick, so
    those ADR-045 keeps home cast none."""
    president = next(iter(current_office_holders(state.citizens, Office.PRESIDENT)), None)
    today = ballots_today(state, president, config, home_tick=tick) or []
    barred = {candidate_label(c) for c in state.citizens if is_term_limited(c, config.institutions.president_term_limit)}
    kept = [[label for label in ballot if label not in barred] for ballot in today]
    return kept if config.institutions.blank_vote_enabled else [ballot for ballot in kept if ballot]


def _apply_stance_shift(context: TickContext, citizen: Citizen, turn: ForumTurn | None) -> tuple[int, float]:
    """ADR-017: a speaker who changed their mind moves `agents.stance_step` toward the pole they named.
    Returns (issue, logit) as the `ForumPost` journals them."""
    step = context.config.agents.stance_step
    if turn is None or turn.shift_direction == "none" or step == 0:
        return -1, 0.0
    assert context.latent is not None  # validate_config: stance_step needs dynamics.enabled
    logit = step if turn.shift_direction == "high" else -step
    shift_stance(citizen, context.latent, turn.shift_issue, logit, context.config.dynamics.anchor_follow)
    return turn.shift_issue, logit


def _phase_forum(context: TickContext, state: TickState) -> None:
    """ADR-016: the forum. The chamber's members and the citizens who recently launched a petition
    each post or stay silent, in parallel and none seeing another's post of this tick. A citizen
    reads their neighbours, the president and nominees, and, in the chamber, the other members."""
    config, client, memory = context.config, context.client, context.memory
    if not config.agents.forum or client is None or memory is None:
        return
    members = frozenset(m.citizen_id for m in current_sortition_members(state.citizens)) if config.sortition_chamber.enabled else frozenset()
    speakers = list(dict.fromkeys([*memory.recent_petitioners(context.tick), *sorted(members)]))[: config.agents.forum_size]
    neighbours = context.graph.neighbors if context.graph else {}

    roll = party_roll(state.parties, state.citizens) if config.agents.party_moves else ""

    def post(chunk: list[Citizen]) -> TurnOutcome[ForumTurn]:
        [citizen] = chunk
        cid = citizen.citizen_id
        return decide_forum(
            citizen, system_prompt=forum_system_prompt(citizen, config), config=config, client=client,
            user_prompt=forum_user_prompt(
                tick=context.tick, member=cid in members, memory=memory.recall(cid),
                feed=memory.feed(cid, frozenset(neighbours.get(cid, ())) | (members if cid in members else frozenset())),
                roll=roll,
                stand=stand_line(citizen, state.citizens, state.parties, config, context.tick) if config.agents.party_moves else "",
            ),
        )

    for cid, outcome in zip(speakers, run_chunks([[state.citizens[c]] for c in speakers], post, config.parallel.intra_run_workers)):
        turn = outcome.turn
        shift_issue, shift_logit = _apply_stance_shift(context, state.citizens[cid], turn)
        party_move = _apply_party_move(context, state, state.citizens[cid], turn)
        context.journal.write_event(tick=context.tick, citizen_id=cid, codebook_version=config.llm.codebook_version, event=ForumPost(
            **forum_words(turn), shift_issue=shift_issue, shift_logit=shift_logit, party_move=party_move,
            provenance=LlmProvenance(
                llm_fallback=int(turn is None), retry_sampling_varied=int(outcome.sampling_varied), llm_call_id=outcome.call_id,
            ),
        ))


def _apply_party_move(context: TickContext, state: TickState, citizen: Citizen, turn: ForumTurn | None) -> str:
    """ADR-018: the citizen's membership move, journaled with the party it founds and the parties
    it leaves too small to keep."""
    if turn is None or not context.config.agents.party_moves:
        return ""
    return _move_party(context, state, citizen, turn.party_move, turn.party_id)


def _move_party(
    context: TickContext, state: TickState, citizen: Citizen, party_move: Literal["none", "join", "leave", "found"], party_id: int,
) -> str:
    """One membership move (ADR-018), from a forum turn or a stakeholder's (ADR-047), journaled."""
    config = context.config
    # recomputed before every move, so a party founded earlier this tick is locked too
    locked = locked_parties(state.parties, context.tick, founding_lock_ticks(config.parties, config.run.ticks_per_year))
    move = apply_party_move(
        citizen, party_move, party_id, state.citizens, state.parties, config.parties, context.tick, locked,
    )
    if move:
        _journal_party_changes(context, state, citizen, move)
    return move


def _journal_party_changes(context: TickContext, state: TickState, citizen: Citizen, move: str) -> None:
    config = context.config
    write = partial(context.journal.write_event, tick=context.tick, codebook_version=config.llm.codebook_version)
    if move.startswith("found"):
        founded = state.parties[-1]
        members = sum(1 for c in state.citizens if c.party_affiliation == founded.party_id)
        write(citizen_id=citizen.citizen_id, event=PartyFounded(party_id=founded.party_id, members=members, platform=list(founded.platform)))
    seats = state.legislature.seats if state.legislature is not None and state.legislature.seats else {}
    for party_id, members in dissolve_small_parties(state.citizens, state.parties, config.parties, {p for p, n in seats.items() if n > 0}):
        write(citizen_id=None, event=PartyDissolved(party_id=party_id, members=members))


_STAKEHOLDER_PRESSURE = {
    "launch": PressureAct.LAUNCH_PETITION, "sign": PressureAct.SIGN_PETITION, "mobilize": PressureAct.MOBILIZE,
}


def _phase_stakeholders(context: TickContext, state: TickState) -> None:
    """ADR-047: the citizens with a stake each take a turn, in parallel and none seeing another's of this tick, after
    the president's (whose proposal goes first). Drawn at the first tick. Their party move, candidacy, initiative and
    message act at once, in the draw's order; their petition or street act waits for the accountability phase, which
    applies it whether or not the awakening gate would have consulted them. A stakeholder who is president plays the
    president's turn instead."""
    config, client, memory, book = context.config, context.client, context.memory, context.stakeholders
    if not config.agents.stakeholders or client is None or memory is None or book is None:
        return
    if not book.drawn:
        _journal_stakeholder_draw(context, state)
    speakers = _stakeholders_to_play(state, book)
    statuses = {cid: goal_status(book.goals[cid], state.citizens[cid], state.citizens, state.legislature) for cid in speakers}
    briefing = partial(_stakeholder_briefing, context, state, book, memory, statuses)

    def take_turn(chunk: list[Citizen]) -> TurnOutcome[Any]:
        [citizen] = chunk
        return decide_stakeholder(
            citizen, system_prompt=stakeholder_system_prompt(citizen, book.goals[citizen.citizen_id], config),
            user_prompt=stakeholder_user_prompt(briefing(citizen)), config=config, client=client,
        )

    outcomes = run_chunks([[state.citizens[cid]] for cid in speakers], take_turn, config.parallel.intra_run_workers)
    for cid, outcome in zip(speakers, outcomes):
        turn = outcome.turn
        said_and_done: dict[str, Any] = _stakeholder_acts(context, state, book, state.citizens[cid], turn) | stakeholder_words(turn)
        pressure = _stakeholder_pressure(context, book, cid, turn)
        context.journal.write_event(tick=context.tick, citizen_id=cid, codebook_version=config.llm.codebook_version, event=StakeholderTurnTaken(
            goal=book.goals[cid], goal_met=int(statuses[cid][0]), pressure=pressure, **said_and_done,
            provenance=LlmProvenance(
                llm_fallback=int(turn is None), retry_sampling_varied=int(outcome.sampling_varied), llm_call_id=outcome.call_id,
            ),
        ))


def _journal_stakeholder_draw(context: TickContext, state: TickState) -> None:
    count = context.config.agents.stakeholders
    order, goals = draw_stakeholders(state.citizens, count, context.config.run.seed)
    context.journal.write_event(tick=context.tick, citizen_id=None, event=StakeholdersDrawn(count=count, order=order, goals=goals))


def _stakeholders_to_play(state: TickState, book: StakeholderBook) -> list[int]:
    """The stakeholders still here, but for one who is president: they play the president's turn."""
    return [cid for cid in book.active(state.citizens) if state.citizens[cid].office != Office.PRESIDENT]


def _stakeholder_acts(
    context: TickContext, state: TickState, book: StakeholderBook, citizen: Citizen, turn: StakeholderTurn | None,
) -> dict[str, Any]:
    """The levers of a stakeholder's turn that act at once, in this order: party move, candidacy, initiative, message.
    Returns what came of each, as `stakeholder_turn` journals it."""
    if turn is None:
        return {"party_move": "", "stand": "", "initiative": "", "message_to": -1}
    party_move = _move_party(context, state, citizen, turn.party_move, turn.party_id)
    stand = _stakeholder_stands(context, state, citizen) if turn.stand == "yes" else ""
    initiative = _open_initiative(context, state, book, citizen, turn.initiative) if turn.initiative else ""
    if turn.message is not None:
        context.journal.write_event(tick=context.tick, citizen_id=citizen.citizen_id, event=PrivateMessageSent(
            to=turn.message.to, text=turn.message.text[:SPEECH_LIMIT],
        ))
    return {
        "party_move": party_move, "stand": stand, "initiative": initiative,
        "message_to": turn.message.to if turn.message is not None else -1,
    }


def _stakeholder_pressure(context: TickContext, book: StakeholderBook, cid: int, turn: StakeholderTurn | None) -> str:
    """Hold the stakeholder's petition or street act for the accountability phase, and return it as journaled. Their
    choice always stands, "none" included, so the crowd never acts for them (ADR-047)."""
    pressure: str = turn.pressure if turn is not None else "none"
    barred = book.launch_closed(cid, context.tick, context.config.run.ticks_per_year) is not None
    if pressure == "launch" and barred:
        pressure = "launch: barred"  # the cost of a failed petition (ADR-047), held by the kernel, not the prompt
    context.stakeholder_pressure[cid] = _STAKEHOLDER_PRESSURE.get(pressure, PressureAct.NOTHING)
    if barred:
        context.stakeholder_barred.add(cid)
    return pressure


def _stakeholder_briefing(
    context: TickContext, state: TickState, book: StakeholderBook, memory: AgentMemory,
    statuses: Mapping[int, tuple[bool, str]], citizen: Citizen,
) -> StakeholderBriefing:
    """A stakeholder's briefing, read before any of this tick's stakeholders acts."""
    config, tick, cid = context.config, context.tick, citizen.citizen_id
    tpy, n = config.run.ticks_per_year, len(state.citizens)
    holder = next(iter(current_office_holders(state.citizens, Office.PRESIDENT)), None)
    if holder is None:
        president = "No president sits."
        petition = "With no president, there is no petition to launch or sign."
    else:
        party = f"party {holder.party_affiliation}" if holder.party_affiliation is not None else "no party"
        left = ticks_to_election(tick, holder.term_end_tick)
        limited = is_term_limited(holder, config.institutions.president_term_limit)
        president = (
            f"The president is citizen {holder.citizen_id} ({party}): approval "
            f"{_approval(state.citizens, holder, config, _term_record(state, config)):.2f}, legitimacy "
            f"{holder.legitimacy_capital:.2f}; their term ends in {left} ticks, and they "
            f"{'cannot run again' if limited else 'may run again'}."
        )
        petition = _petition_line(holder, citizen, tick, config)
    barred = book.launch_closed(cid, tick, tpy)
    if barred is not None:
        petition += f" You cannot launch one: {barred}."
    if citizen.role == Role.CANDIDATE:
        candidacy = f"You are a declared candidate for president at the next election (tick {context.clock.next_presidential_election(tick)})."
    elif is_term_limited(citizen, config.institutions.president_term_limit):
        candidacy = "The term limit bars you from standing for president."
    else:
        backing = round(ballot_access_signature_ratio(citizen, state.citizens) * n)
        candidacy = (
            f"{backing} of the {n} citizens stand close enough to you to back your ballot access; standing needs "
            f"{math.ceil(config.candidacy.rupture_signature_ratio * n)}. The next presidential election is at tick "
            f"{context.clock.next_presidential_election(tick)}."
        )
    return StakeholderBriefing(
        tick=tick, ticks_per_year=tpy, goal=statuses[cid], president=president, petition=petition, candidacy=candidacy,
        parties=party_roll(state.parties, state.citizens),
        stand=stand_line(citizen, state.citizens, state.parties, config, tick),
        constitution=constitution_text(config, state.constitution, len(current_sortition_members(state.citizens))),
        initiative=book.initiative_closed(cid, tick, tpy), ledger=book.ledger(cid), memory=memory.recall(cid),
    )


def _petition_line(holder: Citizen, citizen: Citizen, tick: int, config: PolityConfig) -> str:
    petition = config.petition
    if holder.petition_open_since_tick is not None:
        signed = (
            "You have signed it." if citizen.citizen_id in holder.petition_signers
            else "You have not signed it." if citizen.engaged
            else "You have stepped back from public life, so you cannot sign it."
        )
        return (
            f"A petition against the president is open since tick {holder.petition_open_since_tick}: "
            f"{petition_pressure(holder, config.run.population_size):.0%} of the citizens have signed, "
            f"{petition.signature_threshold:.0%} force a confidence vote, and it lapses after tick "
            f"{holder.petition_open_since_tick + petition.petition_lifespan_ticks}. {signed}"
        )
    if petition_is_launchable(holder, tick):
        return "No petition is open against the president: one can be launched."
    return f"No petition can be launched against the president before tick {holder.petition_cooldown_until_tick}: one was just resolved."


def _stakeholder_stands(context: TickContext, state: TickState, citizen: Citizen) -> str:
    """A stakeholder's own candidacy for president (ADR-047): declared at once, through the ballot-access bar of the
    rupture path (§2.4) without its draw, and held until the next presidential election picks it up."""
    config = context.config
    barred = state.pending_rerun.barred_candidate_ids if state.pending_rerun is not None else frozenset()
    if citizen.role != Role.ELECTOR:
        return "refused: you are already a candidate" if citizen.role == Role.CANDIDATE else "refused: you hold an office"
    if is_term_limited(citizen, config.institutions.president_term_limit) or citizen.citizen_id in barred:
        return "refused: the rules bar you from standing"
    if ballot_access_signature_ratio(citizen, state.citizens) < config.candidacy.rupture_signature_ratio:
        return "refused: too few citizens back your ballot access"
    declare_candidacy(citizen, keep_record=config.candidacy.incumbent_keeps_record)
    context.journal.write_event(tick=context.tick, citizen_id=citizen.citizen_id, event=CandidacyDeclared(path="independent"))
    return "declared"


def _open_initiative(
    context: TickContext, state: TickState, book: StakeholderBook, citizen: Citizen, amendment: AmendmentProposal,
) -> str:
    """A stakeholder's amendment goes to the chamber, which votes it next tick, as the president's does (ADR-047). One
    pending at a time, the president's first; one a year between all citizens, and a year after the proposer's own failed."""
    config = context.config
    closed = (
        proposal_closed(state.constitution, len(current_sortition_members(state.citizens)))
        or book.initiative_closed(citizen.citizen_id, context.tick, config.run.ticks_per_year)
    )
    if closed is not None:
        return f"closed: {closed}"
    threshold = threshold_for(config, amendment.article)
    state.constitution = propose(state.constitution, Proposal(
        article=amendment.article, value=amendment.value, proposer=citizen.citizen_id, tick=context.tick,
        threshold=threshold, reason=amendment.reason, by="citizen",
    ))
    context.journal.write_event(tick=context.tick, citizen_id=citizen.citizen_id, event=AmendmentProposed(
        article=amendment.article, value=amendment.value, old=article_value(config, amendment.article),
        reason=amendment.reason, threshold=threshold, by="citizen",
    ))
    return "proposed"


def _phase_snapshot(context: TickContext, state: TickState) -> None:
    # Phase 6: BEFORE this tick's own phases run, not after -- the tick-0 snapshot
    # is then the true initial population, untouched by any simulated decision, and
    # every later year's snapshot reflects state as of the START of that year
    # (i.e. through the END of the year before it), matching a census-style
    # reading. See is_snapshot_tick's own docstring for the resume-truncation
    # consequence of this ordering.
    config = context.config
    if is_snapshot_tick(context.tick, config.run.ticks_per_year):
        write_snapshot(context.snapshots_path, state.citizens, tick=context.tick, ticks_per_year=config.run.ticks_per_year)


def _phase_rupture_candidacies(context: TickContext, state: TickState) -> None:
    barred_ids = state.pending_rerun.barred_candidate_ids if state.pending_rerun is not None else frozenset()
    _attempt_rupture_candidacies(
        state.citizens, state.parties, context.config, context.journal, context.tick, state.rupture_rng,
        barred_candidate_ids=barred_ids,
    )


def _phase_exogenous_events(context: TickContext, state: TickState) -> None:
    context.exogenous = _run_exogenous_events(
        state.citizens, context.config, context.journal, context.tick, state.events_rng, state.economy_x,
    )
    state.economy_x = context.exogenous.economy_x


def _resolve_refusal(context: TickContext, state: TickState) -> bool:
    """ADR-022: the president declared `refuse_to_leave` last tick. The kernel rolls: on success
    they hold office another term, irregularly (one mandate past the limit, no recall), and the
    election is not held; on failure they are removed and the election goes ahead without them.
    True when the election is not held."""
    config = context.config
    declared, state.refusal_declared = state.refusal_declared, False
    holder = next(iter(current_office_holders(state.citizens, Office.PRESIDENT)), None)
    if (
        not declared or holder is None or state.pending_rerun is not None or state.regime_rng is None
        or context.election not in (ElectionType.PRESIDENTIAL, ElectionType.BOTH)
    ):
        return False
    level = _approval(state.citizens, holder, config, _term_record(state, config))
    probability, success = refusal_succeeds(level, config.regime, state.regime_rng)
    context.journal.write_event(
        tick=context.tick, citizen_id=holder.citizen_id,
        event=ExtraLegalAct(act="refuse_to_leave", approval=level, probability=probability, success=int(success)),
    )
    if not success:
        vacate_office(holder)
        return False
    holder.mandates_served += 1
    holder.term_end_tick = context.clock.next_presidential_election(context.tick)
    return True


def _phase_presidential_election(context: TickContext, state: TickState) -> None:
    tick, config, client = context.tick, context.config, context.crowd  # the crowd's model; the nominees' turns take context.client
    if _resolve_refusal(context, state):
        return
    # While a rerun is pending, the fixed presidential calendar is SUSPENDED, not
    # OR'd with the rerun tick -- see PendingRerun's own docstring for why a union
    # reintroduces a double-election pathology. This reduces to the plain
    # `election in (PRESIDENTIAL, BOTH)` check whenever pending_rerun is None,
    # which is always true when blank_vote_competitive is off.
    if state.pending_rerun is not None:
        hold_president = tick == state.pending_rerun.next_tick
        # Track E (2026-09-11): any staggered declaration still awaiting its own
        # nomination tick is abandoned the instant a rerun interrupts the calendar
        # -- otherwise a stale declared set from a cycle the calendar never
        # finished could resurface at a LATER, unrelated election's own nomination
        # tick once the rerun eventually resolves. already_staggered's own fallback
        # in _hold_presidential_election recovers the abandoned cycle atomically,
        # exactly like the tick-0/no-staggering case.
        state.staggered_declared_cids = None
    else:
        hold_president = context.election in (ElectionType.PRESIDENTIAL, ElectionType.BOTH)
        # Track E's own staggered calendar, fixed-election-only (a rerun never
        # reaches this branch -- see above). Declaration and nomination are never
        # the SAME tick as the vote they feed (both fire strictly before it), so
        # this cannot collide with `hold_president` below.
        if config.institutions.staggered_election and client is not None:
            _run_staggered_campaign(context, state, client)
    if hold_president:
        # Whether this election's campaign already declared and nominated is a recorded
        # fact, not read off citizen roles: the declared set stays in state (and in the
        # checkpoint) from the campaign's first tick until the election consumes it here.
        staggered = state.pending_rerun is None and state.staggered_declared_cids is not None
        legislature = state.legislature
        counted: list[list[str]] = []
        offered: list[str] = []
        state.pending_rerun = _hold_presidential_election(
            state.citizens, state.parties, config, context.journal, tick, client, state.pending_rerun, staggered=staggered,
            policy=_term_record(state, config), ballots_out=counted, campaign_rng=state.campaign_rng,
            agent_client=context.client, offered_out=offered,
        )
        _keep_ballots(state, config, counted, offered)
        state.staggered_declared_cids = None
        if legislature is not None and current_office_holders(state.citizens, Office.PRESIDENT):
            legislature.policy_at_term_start = legislature.policy  # a president was elected this tick


def _run_staggered_campaign(context: TickContext, state: TickState, client: LlmClientProtocol) -> None:
    tick = context.tick
    if context.clock.is_presidential_declaration_tick(tick):
        state.staggered_declared_cids = _consider_candidacies_llm(state.citizens, context.config, context.journal, tick, client)
    if context.clock.is_presidential_nomination_tick(tick) and state.staggered_declared_cids is not None:
        _nominate_and_position_llm(
            state.citizens, state.parties, state.staggered_declared_cids, context.config, context.journal, tick, client,
            campaign_rng=state.campaign_rng,
        )


def _phase_legislative_election(context: TickContext, state: TickState) -> None:
    if context.election in (ElectionType.LEGISLATIVE, ElectionType.BOTH):
        legislature = state.legislature
        seats, votes = _hold_legislative_election(
            state.citizens, state.parties, context.config, context.journal, context.tick,
            governing=_governing_record(
                state.citizens, legislature, state.economy_x, context.config,
                state.pending_rerun.incumbent_id if state.pending_rerun is not None else None,
            ),
        )
        answers: dict[tuple[int, int], LeaderAnswer] = {}
        talks: Callable[..., Any] = _run_coalition_negotiation
        if context.config.agents.coalition:
            assert context.memory is not None  # agents.coalition builds the memory
            talks = partial(
                negotiate_leaders, citizens=state.citizens, memory=context.memory, tick=context.tick, answers=answers,
                policy=legislature.policy if legislature is not None else None,
            )
        coalition = _form_and_journal_coalition(
            state.parties, seats, votes, context.config, context.journal, context.tick,
            context.client if context.config.agents.coalition else context.crowd,  # the leaders' talks are agent turns
            talks, answers, policy=legislature.policy if legislature is not None else None,
        )
        if legislature is not None:
            legislature.seats, legislature.coalition = seats, tuple(coalition) if coalition else None
            legislature.agreement, legislature.excluded = _agreement(coalition, seats, state.parties, legislature.policy, context.config), ()
            legislature.votes, legislature.votes_tick = votes, context.tick
            legislature.policy_at_assembly_start = legislature.policy


def _policy_since(
    then: tuple[float, ...], legislature: Legislature, config: PolityConfig | None, economy: float = 0.0,
) -> PolicyRecord:
    """The move from `then` to the policy in force, as citizens judge it. ADR-053: while a budget runs, budget.cut_reaction
    says who judges a cut of its spending lines."""
    weight = CUT_WEIGHTS.get(config.budget.cut_reaction) if config is not None and legislature.budget_start is not None else None
    record = PolicyRecord(then=then, now=legislature.policy, economy=economy)
    return record if weight is None else dataclasses.replace(record, cut_lines=SPENDING_LINES, cut_weight=weight)


def _term_policy_record(legislature: Legislature | None, config: PolityConfig | None = None) -> PolicyRecord | None:
    """S4.2: the policy the sitting president's term presided over, for the vote judging it."""
    if legislature is None or legislature.policy_at_term_start is None:
        return None
    return _policy_since(legislature.policy_at_term_start, legislature, config)


def _term_record(state: TickState, config: PolityConfig) -> PolicyRecord | None:
    """What a vote or an approval judges the sitting president on: the policy their term presided over (S4.2,
    while legislation runs) and, with vote.economic_voting, the economy as it stands (ADR-034). None when
    neither is judged."""
    record = _term_policy_record(state.legislature, config)
    if not config.vote.economic_voting:
        return record
    if record is None:
        return PolicyRecord(then=(), now=(), economy=state.economy_x)
    return dataclasses.replace(record, economy=state.economy_x)


def _standing_story(citizens: list[Citizen], last_president: int | None) -> NewsStory | None:
    """The story readers have in mind: the sitting president's, or while the office is vacant the one the last president left."""
    holders = current_office_holders(citizens, Office.PRESIDENT)
    if holders:
        return holders[0].press_news
    return next((c.press_news for c in citizens if c.citizen_id == last_president), None)


def _governing_record(
    citizens: list[Citizen], legislature: Legislature | None, economy: float = 0.0, config: PolityConfig | None = None,
    last_president: int | None = None,
) -> GoverningRecord | None:
    """S4.2: the parties a legislative election judges -- the coalition the last one formed,
    or the president's party when none did -- the policy since that election and (ADR-034) the economy."""
    if legislature is None or legislature.policy_at_assembly_start is None:
        return None
    president_parties = {c.party_affiliation for c in current_office_holders(citizens, Office.PRESIDENT) if c.party_affiliation is not None}
    parties = frozenset(legislature.coalition) if legislature.coalition else frozenset(president_parties)
    if not parties:
        return None
    return GoverningRecord(
        parties=parties, policy=_policy_since(legislature.policy_at_assembly_start, legislature, config, economy),
        story=_standing_story(citizens, last_president),
        vote=None if config is None else config.vote, press_seed=0 if config is None else config.run.seed,
    )


def _phase_sortition_chamber(context: TickContext, state: TickState) -> None:
    config = context.config
    if not config.sortition_chamber.enabled:
        return
    if context.clock.is_sortition_rotation(context.tick):
        _run_sortition_rotation(state.citizens, config, context.journal, context.tick, state.sortition_rng)
    _run_chamber_deliberation(state.citizens, config, context.journal, context.tick, context.crowd)


def _phase_legislation(context: TickContext, state: TickState) -> None:
    """S4.2 (ADR-009): after the elections and the chamber's rotation and deliberation, so a
    bill meets this tick's assembly, president and chamber. One reading per tick: a suspended
    bill's second reading when it is due, otherwise a new bill every bill_interval_ticks.
    Nothing is read without an assembly or a president."""
    legislature, tick = state.legislature, context.tick
    if legislature is None:
        return
    _yearly_status(context, state, legislature)
    if _bankrupt(legislature, context.config):
        return
    president = next((h for h in current_office_holders(state.citizens, Office.PRESIDENT) if h.revealed_position is not None), None)
    if legislature.seats is None or president is None:
        return
    _vote_budget_if_due(context, state, legislature, president)
    suspended = legislature.suspended
    if suspended is None:
        _propose_bill(context, state, legislature, president)
    elif suspended.returns_at_tick is not None and tick >= suspended.returns_at_tick:
        legislature.suspended = None
        _read_bill(context, state, legislature, president, suspended, reading=2)


def _yearly_status(context: TickContext, state: TickState, legislature: Legislature) -> None:
    """Once a year: how far the policy in force stands from the citizens, then the books (ADR-053)."""
    if not is_snapshot_tick(context.tick, context.config.run.ticks_per_year):
        return
    fit = congruence(state.citizens, legislature.policy)
    context.journal.write_event(
        tick=context.tick, citizen_id=None,
        event=PolicyStatus(policy=list(legislature.policy), median_distance=fit.median_distance, mean_citizen_distance=fit.mean_citizen_distance),
    )
    _book_year(context, legislature)


def _book_year(context: TickContext, legislature: Legislature) -> None:
    """ADR-053: close the year just ended, on the policy it ends on (before this tick's bill); tick 0, with no rise and no
    debt, is the balanced opening."""
    if legislature.budget_start is None:
        return
    books = year_budget(legislature.policy, legislature.budget_start, legislature.debt, context.config.budget)
    legislature.debt = books.debt
    context.journal.write_event(tick=context.tick, citizen_id=None, event=BudgetStatus(**books._asdict()))
    if _bankrupt(legislature, context.config):
        context.journal.write_event(
            tick=context.tick, citizen_id=None,
            event=SocietyEnded(
                year=context.tick // context.config.run.ticks_per_year, cause="bankruptcy",
                debt=legislature.debt, ceiling=context.config.budget.bankruptcy_debt,
            ),
        )


def _bankrupt(legislature: Legislature | None, config: PolityConfig) -> bool:
    """ADR-053: with a budget, the debt is above the ceiling. Both are checkpointed, so a resume reads the same answer."""
    return legislature is not None and legislature.budget_start is not None and legislature.debt > config.budget.bankruptcy_debt


def _vote_budget_if_due(context: TickContext, state: TickState, legislature: Legislature, president: Citizen) -> None:
    """ADR-053: the budget is voted at each year's first tick, on the books just closed. The run's last tick opens a year
    never run: no budget."""
    if (
        legislature.budget_start is not None and context.tick < context.clock.total_ticks
        and is_snapshot_tick(context.tick, context.config.run.ticks_per_year)
    ):
        _vote_budget(context, state, legislature, president)


def _vote_budget(context: TickContext, state: TickState, legislature: Legislature, president: Citizen) -> None:
    """ADR-053: the year's budget, drafted by whoever sets the agenda and read once by the assembly under the coalition
    rules. The chamber does not review it, and the president blocks it only under budget.cohabitation_block. Not passed,
    last year's lines carry on. A budget that changes nothing is still put to the vote, where only the coalition rules
    can carry it."""
    bill, unmet = _draft_budget(state.parties, legislature, president, context.config)
    legislature.bills_drafted += 1
    context.journal.write_event(
        tick=context.tick, citizen_id=president.citizen_id if bill.agenda_setter == PRESIDENT else None,
        event=BudgetProposed(
            bill_id=bill.bill_id, agenda_setter=bill.agenda_setter, proposer=bill.proposer, dimensions=list(bill.dimensions),
            status_quo=[legislature.policy[d] for d in bill.dimensions], proposal=list(bill.proposal), unmet=unmet or OMIT,
        ),
    )
    rules = dataclasses.replace(context.config.legislation, cohabitation_block=context.config.budget.cohabitation_block)
    vote = _assembly_reading(state, legislature, president, bill, rules)
    blocked, overridden = _block_outcome(president, legislature, bill, vote, rules) if vote.passed else (False, False)
    context.journal.write_event(
        tick=context.tick, citizen_id=None, event=_budget_voted(
            legislature, bill, vote, blocked=blocked, overridden=overridden, reasons=context.config.journal.reasons,
        ),
    )
    if vote.passed and not blocked:
        before = legislature.policy
        legislature.policy = bill.enacted(before)
        _rupture(context, state, legislature, bill, before, vote.yes_parties)


def _budget_voted(
    legislature: Legislature, bill: Bill, vote: AssemblyVote, *, blocked: bool, overridden: bool, reasons: bool = False,
) -> BudgetVoted:
    """The budget's one reading as journaled; ADR-042: under an agreement, the partners that conceded."""
    return BudgetVoted(
        bill_id=bill.bill_id, yes_seats=vote.yes_seats, no_seats=vote.no_seats, yes_parties=list(vote.yes_parties),
        passed=int(vote.passed), conceded=list(vote.conceded) if legislature.agreement else OMIT,
        blocked=1 if blocked else OMIT, overridden=1 if overridden else OMIT,
        why=choice_reasons.party_votes(vote) if reasons else OMIT,
    )


def _propose_bill(context: TickContext, state: TickState, legislature: Legislature, president: Citizen) -> None:
    """Every bill_interval_ticks, the agenda setter's bill and its first reading."""
    if context.tick % context.config.legislation.bill_interval_ticks:
        return
    moves = context.agenda_moves
    bill = _draft_bill(state.parties, legislature, president, context.config) if moves is None else _agent_bill(legislature, president, moves)
    if bill is None:
        return
    legislature.bills_drafted += 1
    context.journal.write_event(
        tick=context.tick, citizen_id=president.citizen_id if bill.agenda_setter == PRESIDENT else None,
        event=BillProposed(
            bill_id=bill.bill_id, agenda_setter=bill.agenda_setter, proposer=bill.proposer, dimensions=list(bill.dimensions),
            status_quo=[legislature.policy[d] for d in bill.dimensions], proposal=list(bill.proposal),
            drafted_by=OMIT if moves is None else "agent",
        ),
    )
    _read_bill(context, state, legislature, president, bill, reading=1)


def _agent_bill(legislature: Legislature, president: Citizen, moves: Sequence[PositionShift]) -> Bill | None:
    """The president agent's bill: policy moved on the issues they chose, kept in [0, 1];
    None when they chose none (or only moves the bounds cancel)."""
    policy = legislature.policy
    targets = {m.dimension: max(0.0, min(1.0, policy[m.dimension] + m.delta)) for m in moves}
    dimensions = tuple(sorted(d for d, value in targets.items() if value != policy[d]))
    if not dimensions:
        return None
    return Bill(bill_id=legislature.bills_drafted + 1, agenda_setter=PRESIDENT, proposer=president.citizen_id,
                dimensions=dimensions, proposal=tuple(targets[d] for d in dimensions))


def _in_cohabitation(legislature: Legislature, president: Citizen) -> bool:
    return is_cohabitation(president.party_affiliation, list(legislature.coalition) if legislature.coalition else None)


def _is_governments(bill: Bill, legislature: Legislature, president: Citizen) -> bool:
    """ADR-048: whether the coalition in office is the bill's government, so discipline binds it. Always so on a first
    reading; a suspended bill can return under another president or leading party. A partner that joined since is bound."""
    if bill.agenda_setter == PRESIDENT:
        return bill.proposer == president.citizen_id and not _in_cohabitation(legislature, president)
    return bill.proposer in (legislature.coalition or ())[:1]


def _drafter(parties: list[Party], legislature: Legislature, president: Citizen) -> tuple[str, int, Sequence[float], Sequence[float]]:
    """(agenda setter, proposer, the policy it aims at, what it weighs each issue): the president, or under cohabitation
    the government's initiating party, aiming at that party's platform with every issue weighted alike."""
    if legislature.coalition and _in_cohabitation(legislature, president):
        initiator = legislature.coalition[0]
        platform = next(p.platform for p in parties if p.party_id == initiator)
        return GOVERNMENT, initiator, platform, (1.0,) * len(platform)
    assert president.revealed_position is not None
    return PRESIDENT, president.citizen_id, president.revealed_position, president.issue_priorities


def _draft_bill(parties: list[Party], legislature: Legislature, president: Citizen, config: PolityConfig) -> Bill | None:
    """The agenda setter's bill. ADR-053: with the budget on, it leaves the budget's lines alone."""
    setter, proposer, aim, weights = _drafter(parties, legislature, president)
    if legislature.budget_start is not None:
        weights = tuple(0.0 if d in LINES else w for d, w in enumerate(weights))
    return draft_bill(legislature.policy, aim, weights, config.legislation,
                      bill_id=legislature.bills_drafted + 1, agenda_setter=setter, proposer=proposer)


def _draft_budget(parties: list[Party], legislature: Legislature, president: Citizen, config: PolityConfig) -> tuple[Bill, float]:
    """ADR-053: the agenda setter's budget, listing the lines it moves (none is possible), and the money of the interest to
    cover that it could not find."""
    setter, proposer, aim, weights = _drafter(parties, legislature, president)
    need = config.budget.interest_covered * interest_on(legislature.debt, config.budget)
    lines, unmet = draft_budget(legislature.policy, aim, weights, need, config.legislation.max_bill_step, config.budget)
    moved = tuple(d for d in LINES if lines[d] != legislature.policy[d])
    return Bill(bill_id=legislature.bills_drafted + 1, agenda_setter=setter, proposer=proposer, dimensions=moved,
                proposal=tuple(lines[d] for d in moved)), unmet


def _assembly_reading(
    state: TickState, legislature: Legislature, president: Citizen, bill: Bill, rules: LegislationConfig,
) -> AssemblyVote:
    """The assembly's vote on a bill or a budget, under the coalition's agreement and discipline."""
    assert legislature.seats is not None
    return assembly_vote(
        state.parties, legislature.seats, legislature.policy, bill, rules.assembly_majority_ratio,
        legislature.agreement, legislature.coalition or (),
        discipline=rules.coalition_discipline and _is_governments(bill, legislature, president),
    )


def _read_bill(
    context: TickContext, state: TickState, legislature: Legislature, president: Citizen, bill: Bill, *, reading: int,
) -> None:
    """A bill's assembly reading, then the president's cohabitation block, then (first reading
    only) the chamber's review; enacted if it survives."""
    config, journal, tick = context.config, context.journal, context.tick
    assert legislature.seats is not None and president.revealed_position is not None
    rules = config.legislation
    vote = _assembly_reading(state, legislature, president, bill, rules)
    journal.write_event(tick=tick, citizen_id=None, event=_bill_voted(
        bill, reading, vote, bound=bool(legislature.agreement), reasons=config.journal.reasons,
    ))
    if not vote.passed:
        return
    blocked, overridden = _block_outcome(president, legislature, bill, vote, rules)
    if blocked:
        journal.write_event(tick=tick, citizen_id=president.citizen_id, event=BillBlocked(bill_id=bill.bill_id))
        return
    if reading == 1 and _chamber_suspends(context, state, legislature, bill):
        return
    before = legislature.policy
    _enact(context, legislature, bill, overridden=overridden)
    _rupture(context, state, legislature, bill, before, vote.yes_parties)


def _enact(context: TickContext, legislature: Legislature, bill: Bill, *, overridden: bool) -> None:
    """The bill moves the policy in force; ADR-048: its entry says when it passed over the president's block."""
    old_values = [legislature.policy[d] for d in bill.dimensions]
    legislature.policy = bill.enacted(legislature.policy)
    legislature.bills_enacted += 1
    context.journal.write_event(tick=context.tick, citizen_id=None, event=BillEnacted(
        bill_id=bill.bill_id, dimensions=list(bill.dimensions), old_values=old_values, new_values=list(bill.proposal),
        enacted=legislature.bills_enacted, overridden=1 if overridden else OMIT,
    ))


def _opposes(president: Citizen, legislature: Legislature, bill: Bill, rules: LegislationConfig) -> bool:
    """Whether the president uses their cohabitation block on a passed bill: one that moves policy away from them."""
    assert president.revealed_position is not None
    return rules.cohabitation_block and _in_cohabitation(legislature, president) and moves_away(
        president.revealed_position, president.issue_priorities, legislature.policy, bill,
    )


def _overrides(legislature: Legislature, vote: AssemblyVote, rules: LegislationConfig) -> bool:
    """ADR-048: whether the assembly carried the bill by more than the share that no block can stop."""
    assert legislature.seats is not None
    return rules.block_override_ratio > 0 and vote.yes_seats > rules.block_override_ratio * sum(legislature.seats.values())


def _block_outcome(
    president: Citizen, legislature: Legislature, bill: Bill, vote: AssemblyVote, rules: LegislationConfig,
) -> tuple[bool, bool]:
    """(blocked, carried over the block) for a bill or budget the assembly passed."""
    opposed = _opposes(president, legislature, bill, rules)
    blocked = opposed and not _overrides(legislature, vote, rules)
    return blocked, opposed and not blocked


def _bill_voted(bill: Bill, reading: int, vote: AssemblyVote, *, bound: bool, reasons: bool = False) -> BillVoted:
    """The reading's journal entry; ADR-042: under an agreement, the partners that conceded."""
    return BillVoted(
        bill_id=bill.bill_id, reading=reading, yes_seats=vote.yes_seats, no_seats=vote.no_seats,
        yes_parties=list(vote.yes_parties), passed=int(vote.passed), conceded=list(vote.conceded) if bound else OMIT,
        why=choice_reasons.party_votes(vote) if reasons else OMIT,
    )


def _agreement(
    coalition: Sequence[int] | None, seats: dict[int, int], parties: Sequence[Party], policy: Sequence[float] | None, config: PolityConfig,
) -> dict[int, int] | None:
    """ADR-042: the agreement a coalition of two or more partners draws on `policy`; None when there is none."""
    if config.parties.agreement_issues <= 0 or policy is None or coalition is None or len(coalition) < 2:
        return None
    return draw_agreement(coalition, seats, {p.party_id: p.platform for p in parties}, policy, config.parties.agreement_issues)


def _coalition_event(coalition: list[int] | None, seats: dict[int, int], agreement: dict[int, int] | None, **extra: Any) -> CoalitionFormed | CoalitionFailed:
    if coalition is None:
        return CoalitionFailed(coalition=None, seats=seats, **extra)
    if agreement is not None:
        extra["agreement"] = agreement
    return CoalitionFormed(coalition=coalition, seats=seats, **extra)


def _rupture(
    context: TickContext, state: TickState, legislature: Legislature, bill: Bill, before: tuple[float, ...], voted_for: Sequence[int],
) -> None:
    """ADR-042 option D: a law its allies carried against a partner, moving an issue it owns away from its platform (a
    partner that voted for the law has accepted it). The owner leaves, out of the coalition until the next legislative
    election; the remaining seated parties form again at once by form_coalition's rule (no talks), and draw a new
    agreement. Without a majority there is no government."""
    if not legislature.agreement:
        return
    platforms = {party.party_id: party.platform for party in state.parties}
    broken = broken_by(legislature.agreement, platforms, before, legislature.policy, voted_for)
    if not broken:
        return
    config, journal, tick = context.config, context.journal, context.tick
    assert legislature.seats is not None
    leavers = sorted(set(broken.values()))
    journal.write_event(tick=tick, citizen_id=None, event=CoalitionRuptured(bill_id=bill.bill_id, leavers=leavers, issues=sorted(broken)))
    legislature.excluded = tuple(sorted({*legislature.excluded, *leavers}))
    gone = {pid for pid in legislature.seats if pid not in platforms}  # dissolved since the election: no platform to form on
    coalition = form_coalition(
        platforms, legislature.seats, legislature.votes or {}, config.parties.coalition_tiebreak,
        config.parties.coalition_majority_ratio, {*legislature.excluded, *gone},
    )
    legislature.coalition = tuple(coalition) if coalition else None
    legislature.agreement = _agreement(coalition, legislature.seats, state.parties, legislature.policy, config)
    journal.write_event(tick=tick, event=_coalition_event(coalition, legislature.seats, legislature.agreement))


def _chamber_suspends(context: TickContext, state: TickState, legislature: Legislature, bill: Bill) -> bool:
    """The sitting chamber's review; under suspensive_limited a majority against suspends the
    bill for veto_delay_ticks (and it returns without a second review)."""
    chamber = context.config.sortition_chamber
    members = current_sortition_members(state.citizens) if chamber.enabled else []
    if not members:
        return False
    review = chamber_review(members, legislature.policy, bill)
    veto = review.rejects and chamber.veto_power == "suspensive_limited"
    returns_at_tick = context.tick + chamber.veto_delay_ticks
    context.journal.write_event(tick=context.tick, citizen_id=None, event=BillReviewed(
        bill_id=bill.bill_id, yes=review.yes, no=review.no, veto=int(veto), returns_at_tick=returns_at_tick if veto else OMIT,
        why=choice_reasons.chamber_votes(review) if context.config.journal.reasons else OMIT,
    ))
    if veto:
        legislature.suspended = dataclasses.replace(bill, returns_at_tick=returns_at_tick)
    return veto


def _phase_leaders(context: TickContext, state: TickState) -> None:
    """ADR-014: the president agent's turn, before the legislation it may set the agenda of.
    It reads the street pressure of the previous tick, like representative_response, whose
    place it takes (the accountability phase skips that call while agents.president is on).
    A turn whose every attempt failed leaves the president silent and the formula drafting."""
    config, client, memory = context.config, context.client, context.memory
    seated = _seated_president(state) if config.agents.president else None
    if seated is None or client is None or memory is None:
        return
    president, pledge, stated = seated
    agenda_closed = _agenda_closed(context, state, president)
    outcome = decide_turn(
        president, decision_type=PRESIDENT_TURN, system_prompt=president_system_prompt(president, config),
        user_prompt=president_user_prompt(
            _president_briefing(context, state, president, pledge, stated, agenda_closed), memory.recall(president.citizen_id),
        ),
        max_positions=config.mandate.max_response_shifts, agenda_open=agenda_closed is None, config=config, client=client,
    )
    _open_proposal(context, state, president, outcome.turn)
    state.refusal_declared = _declares_refusal(context, president, outcome.turn)
    shifts, bill = _turn_moves(outcome.turn, stated, state.legislature, agenda_closed, config)
    president.revealed_position = apply_shifts(stated, shifts)
    context.agenda_moves = bill
    _persuade_listeners(context, state, president, outcome.turn)
    context.journal.write_event(
        tick=context.tick,
        event=AgentTurn(
            role=Office.PRESIDENT.value, shifts=moves_payload(shifts), bill=moves_payload(bill or []), **turn_words(outcome.turn),
            provenance=LlmProvenance(
                llm_fallback=int(outcome.turn is None), retry_sampling_varied=int(outcome.sampling_varied), llm_call_id=outcome.call_id,
            ),
            extra_legal=outcome.turn.extra_legal if isinstance(outcome.turn, ActingLeaderTurn) else OMIT,
        ),
        citizen_id=president.citizen_id,
        codebook_version=config.llm.codebook_version,
    )
    _journal_clamped_dimensions(
        context.journal, tick=context.tick, citizen_id=president.citizen_id, decision_event="agent_turn",
        base=stated, shifts=shifts, result=president.revealed_position,
    )


def _persuade_listeners(context: TickContext, state: TickState, president: Citizen, turn: LeaderTurn | None) -> None:
    """ADR-043: the issues the president's turn names, moved or only restated, draw toward the stated position those who
    are enthusiastic about the president as they now stand (the emotions phase, later in the tick, would still weigh the
    last tick's president), while dynamics.persuasion_step > 0."""
    dynamics = context.config.dynamics
    if dynamics.persuasion_step <= 0 or turn is None or not turn.positions:
        return
    assert context.latent is not None  # validate_config: persuasion_step needs dynamics.enabled
    issues = sorted({position.dimension for position in turn.positions})
    enthusiasm = [0.0 if c is president else appraise(self_gap(c, president), c.blank_threshold, 0.0, 1.0).enthusiasm for c in state.citizens]
    context.persuaded = persuade(
        state.citizens, context.latent, president, issues, dynamics.persuasion_step, enthusiasm, dynamics.anchor_follow,
    )


def _declares_refusal(context: TickContext, president: Citizen, turn: LeaderTurn | None) -> bool:
    """ADR-022: only a term-limited president, on the tick before their election, can refuse to
    leave; the act is ignored at any other time."""
    return (
        isinstance(turn, ActingLeaderTurn) and turn.extra_legal == "refuse_to_leave"
        and is_term_limited(president, context.config.institutions.president_term_limit)
        and ticks_to_election(context.tick, president.term_end_tick) == 1
    )


def _proposer_line(context: TickContext, state: TickState, proposal: Proposal) -> str:
    """What the chamber is told about whoever asks: their party, approval and term, and whether the
    change would loosen a rule they are bound by (OBS-038). A citizen's initiative (ADR-047): their party, and the same."""
    president, config = state.citizens[proposal.proposer], context.config
    if proposal.by == "citizen":
        return citizen_proposer_text(president, proposal, article_value(config, proposal.article))
    return ballot_proposer_text(
        president, proposal, article_value(config, proposal.article),
        approval=_approval(state.citizens, president, config, _term_record(state, config)),
        ticks_left=ticks_to_election(context.tick, president.term_end_tick),
        lame_duck=is_term_limited(president, config.institutions.president_term_limit), config=config,
    )


def _open_proposal(context: TickContext, state: TickState, president: Citizen, turn: LeaderTurn | None) -> None:
    """The president's amendment goes to the chamber, which votes it next tick. One at a time:
    a proposal made while another is pending (the briefing said so) is dropped."""
    amendment = turn.amendment if isinstance(turn, AmendingLeaderTurn) else None
    config = context.config
    if amendment is None or proposal_closed(state.constitution, len(current_sortition_members(state.citizens))) is not None:
        return
    threshold = threshold_for(config, amendment.article)
    state.constitution = propose(state.constitution, Proposal(
        article=amendment.article, value=amendment.value, proposer=president.citizen_id, tick=context.tick,
        threshold=threshold, reason=amendment.reason,
    ))
    context.journal.write_event(tick=context.tick, citizen_id=president.citizen_id, event=AmendmentProposed(
        article=amendment.article, value=amendment.value, old=article_value(config, amendment.article),
        reason=amendment.reason, threshold=threshold,
    ))


def _seated_president(state: TickState) -> tuple[Citizen, tuple[float, ...], tuple[float, ...]] | None:
    """The sitting president with their pledge and stated position, when they have both."""
    for holder in current_office_holders(state.citizens, Office.PRESIDENT):
        if holder.pledged_platform is not None and holder.revealed_position is not None:
            return holder, holder.pledged_platform, holder.revealed_position
    return None


def _president_briefing(
    context: TickContext, state: TickState, president: Citizen,
    pledge: tuple[float, ...], stated: tuple[float, ...], agenda_closed: str | None,
) -> PresidentBriefing:
    config, legislature = context.config, state.legislature
    members = len(current_sortition_members(state.citizens))
    # ADR-026: only when an amendment can be proposed this tick -- the stakes are those of a proposal.
    stakes_open = config.agents.amendment_stakes and proposal_closed(state.constitution, members) is None
    return PresidentBriefing(
        tick=context.tick, ticks_per_year=config.run.ticks_per_year, context=_response_context(president, config, context.tick),
        approval=_approval(state.citizens, president, config, _term_record(state, config)),
        agenda_closed=agenda_closed,
        policy=legislature.policy if legislature is not None else None,
        public_median=population_median(state.citizens),
        assembly_median=seat_weighted_median(state.parties, legislature.seats) if legislature is not None and legislature.seats else None,
        pledge=pledge, stated=stated,
        constitution=constitution_text(config, state.constitution, members) if config.agents.amendments else None,
        stakes=stakes_text(
            config, president, stakes_ballots(state, president, config), legislature,
            barred=is_term_limited(president, config.institutions.president_term_limit), forward=config.agents.forward_stakes,
            candidates=state.last_candidates,
        ) if stakes_open else None,
        agreement=(
            f"The governing coalition (parties {', '.join(map(str, legislature.coalition or ()))}) is bound by its agreement: "
            f"{agreement_text(legislature.agreement)}."
        ) if legislature is not None and legislature.agreement else None,
        regime=config.regime.enabled,
    )


def _turn_moves(
    turn: LeaderTurn | None, stated: tuple[float, ...], legislature: Legislature | None, agenda_closed: str | None,
    config: PolityConfig,
) -> tuple[list[PositionShift], list[PositionShift] | None]:
    """The steps the kernel takes for a turn, and the agent's bill -- None when the agenda is
    not the agent's this tick (or the turn failed), so the formula keeps it."""
    if turn is None:
        return [], None
    shifts = steps_toward(turn.positions, stated, config.mandate.max_response_delta)
    if agenda_closed is not None or legislature is None:
        return shifts, None
    return shifts, steps_toward(turn.bill, legislature.policy, config.legislation.max_bill_step)


def _agenda_closed(context: TickContext, state: TickState, president: Citizen) -> str | None:
    """Why the president cannot propose a bill this tick, in the words the briefing shows;
    None when _propose_bill will read their agenda."""
    legislature, legislation = state.legislature, context.config.legislation
    if legislature is None:
        return "legislation is not in force"
    if legislature.seats is None:
        return "no assembly has been elected yet"
    if not any(legislature.seats.values()):
        return "no party won a seat in the assembly"  # every party under the threshold: no bill could pass
    if legislature.suspended is not None:
        return "a bill the chamber suspended comes back first"
    if context.tick % legislation.bill_interval_ticks:
        return f"a bill comes every {legislation.bill_interval_ticks} ticks"
    if legislature.coalition and _in_cohabitation(legislature, president):
        return "under cohabitation the government sets the agenda"
    return None


def _edition(context: TickContext, newsroom: Newsroom, holder: Citizen, policy: tuple[float, ...] | None) -> Edition | None:
    """The tick's story, from the model journalist or from a scripted editor."""
    editor = context.config.vote.press_editor
    if editor == NEWS_JOURNALIST_EDITOR:
        assert context.client is not None  # validate_config: the journalist needs llm.enabled
        return run_news_journalist(newsroom, holder, policy, context.tick, context.config, context.client)
    story = newsroom.edition(editor, holder, policy, context.tick, context.config.run.seed)
    return None if story is None else Edition(story)


def _phase_press(context: TickContext, state: TickState) -> None:
    """ADR-046 (press-news-attention.md): the editor's story of the tick and what it does to its readers, before anyone is
    judged. Readers go back to their own weights, then give the new story's issues more of their attention; a bill they had not
    read about yet draws their views toward it. The president is left out of both: their weights draft the bills."""
    vote, newsroom = context.config.vote, context.newsroom
    if newsroom is None:
        return
    for citizen in state.citizens:
        _drop_attention(citizen)
    holder = next((h for h in current_office_holders(state.citizens, Office.PRESIDENT) if h.revealed_position is not None), None)
    if holder is None:
        return
    edition = _edition(context, newsroom, holder, state.legislature.policy if state.legislature is not None else None)
    if edition is None:
        holder.press_news = None
        return
    story = holder.press_news = edition.story
    readers = _press_readers(state.citizens, holder, context.config)
    _draw_attention(readers, story, vote.press_attention)
    moved = _move_readers(readers, story, vote.press_opinion, newsroom.told, context.latent)
    context.journal.write_event(
        tick=context.tick, citizen_id=holder.citizen_id,
        codebook_version="" if edition.provenance is OMIT else context.config.llm.codebook_version,
        event=PressNews(
            kind=story.kind, issues=list(story.issues), story_tick=story.tick,
            bill_id=OMIT if story.bill_id is None else story.bill_id, moved=moved,
            offered=edition.offered, headline=edition.headline, provenance=edition.provenance,
        ),
    )


OPEN_WITHIN = 0.5
"""How far from a reader's view, on the 0-to-1 scale, a bill stops moving them at all."""


def _openness(gap: np.ndarray) -> np.ndarray:
    """The share of `press_opinion` a reader takes on each issue: all of it next to the bill, none from OPEN_WITHIN away."""
    share: np.ndarray = np.clip(1.0 - np.abs(gap) / OPEN_WITHIN, 0.0, 1.0)
    return share


def _press_readers(citizens: list[Citizen], president: Citizen, config: PolityConfig) -> list[Citizen]:
    return [c for c in citizens if c is not president and reads_press(config.run.seed, c.citizen_id, config.vote.press_reach)]


def _draw_attention(readers: list[Citizen], story: NewsStory, attention: float) -> None:
    if not attention or not story.issues:
        return
    for reader in readers:
        reader.own_priorities = reader.issue_priorities
        for issue in story.issues:
            reader.issue_priorities = raise_salience(reader.issue_priorities, issue, attention / len(story.issues))


def _move_readers(readers: list[Citizen], story: NewsStory, step: float, told: set[int], latent: LatentStructure | None) -> int:
    """Each reader's step toward the bill, less the farther they stand; the readers moved, OMIT without a step or a bill they had not read about yet."""
    omitted: int = OMIT
    if not step or story.bill_id is None or story.bill_id in told:
        return omitted
    assert latent is not None  # validate_config: press_opinion needs dynamics.enabled
    stated = np.array([story.now[i] for i in story.issues])
    return move_toward(
        [(r, _openness(stated - np.array([r.issue_positions[i] for i in story.issues]))) for r in readers],
        latent, story.issues, stated.tolist(), step,
    )


def _drop_attention(citizen: Citizen) -> None:
    if citizen.own_priorities is not None:
        citizen.issue_priorities, citizen.own_priorities = citizen.own_priorities, None


def _phase_emotions(context: TickContext, state: TickState) -> None:
    if context.config.emotions.enabled:
        _update_emotions(state.citizens, context.config, context.journal, context.tick, state.economy_x)
    if context.config.emotions.disengage_anger > 0:
        counts = update_engagement(state.citizens, context.config.emotions)
        context.journal.write_event(tick=context.tick, event=EngagementUpdated(**counts), citizen_id=None)


def _update_emotions(citizens: list[Citizen], config: PolityConfig, journal: Journal, tick: int, economy_x: float) -> None:
    """S4.3 (ADR-012): every citizen's emotions move toward this tick's appraisal of the
    sitting president and the economy, after the elections (so a new president is the one
    appraised) and before accountability reads them."""
    holder = next((h for h in current_office_holders(citizens, Office.PRESIDENT) if h.revealed_position is not None), None)
    for citizen in citizens:
        gap = None if holder is None or citizen is holder else self_gap(citizen, holder)
        appraisal = appraise(gap, citizen.blank_threshold, economy_x, config.events.economy_shock_threshold)
        feel(citizen, appraisal, config.emotions.decay)
    mean = mean_emotions(citizens)
    journal.write_event(
        tick=tick, event=EmotionsUpdated(anger=mean.anger, anxiety=mean.anxiety, enthusiasm=mean.enthusiasm), citizen_id=None,
    )


def _phase_opinion_dynamics(context: TickContext, state: TickState) -> None:
    """S4.3 (ADR-012): last in the tick, so the next tick's decisions read the moved views."""
    if not context.config.dynamics.enabled:
        return
    assert context.latent is not None and context.edges is not None and state.dynamics_rng is not None
    step = apply_dynamics(state.citizens, context.latent, context.edges, context.config.dynamics, state.dynamics_rng)
    context.journal.write_event(
        tick=context.tick,
        event=OpinionDynamicsStep(
            mean_shift=step.mean_shift, max_shift=step.max_shift, influenced=step.influenced,
            **({"radicalised": step.radicalised} if context.config.dynamics.radical_step > 0 else {}),
            **({"persuaded": context.persuaded} if context.config.dynamics.persuasion_step > 0 else {}),
        ),
        citizen_id=None,
    )
    _turn_over_generation(context, state)
    _rewire_ties(context, state)


def _court_voters(context: TickContext, state: TickState) -> None:
    """ADR-049: once a year the sitting president moves toward the citizens' mean position (Downs); the distance from
    their pledge counts against them like any other."""
    step = context.config.candidacy.president_step
    holder = next((c for c in state.citizens if c.office == Office.PRESIDENT), None)
    if not step or (context.tick + 1) % context.config.run.ticks_per_year or holder is None:
        return
    assert holder.revealed_position is not None
    here = np.array(holder.revealed_position, dtype=float)
    there = toward(here, np.array([c.issue_positions for c in state.citizens], dtype=float).mean(axis=0), step)
    holder.revealed_position = tuple(float(x) for x in there)
    context.journal.write_event(
        tick=context.tick, citizen_id=holder.citizen_id,
        event=PresidentRepositioned(shift=float(np.linalg.norm(there - here)), platform=list(holder.revealed_position)),
    )


def _phase_party_positions(context: TickContext, state: TickState) -> None:
    """ADR-040: at the end of each year, every party's leader moves its platform by the run's rule, from the year's
    views; last in the tick, so the next year's ballots read the new platforms. The president moves at the same time."""
    _court_voters(context, state)
    parties = context.config.parties
    if state.leaders_rng is None or (context.tick + 1) % context.config.run.ticks_per_year or not state.parties:
        return
    state.parties, moves = reposition(state.parties, state.citizens, parties.leader_rule, parties.leader_step, state.leaders_rng)
    for move, party in zip(moves, state.parties):
        context.journal.write_event(
            tick=context.tick,
            event=PartyRepositioned(party_id=move.party_id, rule=move.rule, share=move.share, shift=move.shift, platform=list(party.platform)),
            citizen_id=None,
        )


def _rewire_ties(context: TickContext, state: TickState) -> None:
    """ADR-036: after the views moved and the generation turned over, a share of the ties moves toward like views."""
    config = context.config
    if state.rewiring_rng is None or state.graph is None or config.social_graph.rewire_per_year <= 0:
        return
    assert context.latent is not None
    factors = current_factors(state.citizens, context.latent)
    state.graph, moved = rewire(
        state.graph, factors, config.social_graph.rewire_per_year / config.run.ticks_per_year,
        config.social_graph.homophily, state.rewiring_rng,
    )
    context.journal.write_event(
        tick=context.tick, event=TiesRewired(moved=moved, ties=len(graph_edges(state.graph)), mean_gap=mean_gap(state.graph, factors)),
        citizen_id=None,
    )


def _turn_over_generation(context: TickContext, state: TickState) -> None:
    """ADR-035: after the views have moved, a small share of ordinary citizens is replaced by newcomers."""
    config = context.config
    if state.demography_rng is None or config.citizens.replacement_per_year <= 0:
        return
    assert context.latent is not None
    replacements = replace_generation(
        state.citizens, context.latent, context.graph, state.parties, config.citizens, config.run.ticks_per_year,
        state.demography_rng, _counted_on(state),
    )
    gone = {r.citizen_id for r in replacements}
    for citizen in state.citizens:  # what the run keyed by id belongs to the person who left
        citizen.petition_signers -= gone
    state.mobilized_last_tick = {cid: target for cid, target in state.mobilized_last_tick.items() if cid not in gone}
    for r in replacements:
        context.journal.write_event(
            tick=context.tick, event=CitizenReplaced(party_id=r.party_id, circle=r.circle), citizen_id=r.citizen_id,
        )


def _counted_on(state: TickState) -> frozenset[int]:
    """The citizens an election in progress still counts on: those who declared and those barred or re-running."""
    pending = state.pending_rerun
    counted = set(state.staggered_declared_cids or ())
    if pending is not None:
        counted |= pending.barred_candidate_ids
        if pending.incumbent_id is not None:
            counted.add(pending.incumbent_id)
    return frozenset(counted)


def _phase_accountability(context: TickContext, state: TickState) -> None:
    assert context.exogenous is not None  # _phase_exogenous_events runs earlier in TICK_PHASES
    context.president_before_accountability = current_office_holders(state.citizens, Office.PRESIDENT)
    state.mobilized_last_tick = _run_accountability_phase(
        state.citizens, context.config, context.journal, context.tick, context.crowd,
        exogenous=context.exogenous, graph=context.graph, mobilized_last_tick=state.mobilized_last_tick,
        policy=_term_record(state, context.config), chosen=context.stakeholder_pressure,
        launch_barred=frozenset(context.stakeholder_barred), agent_client=context.client,
    )


def _phase_snap_election(context: TickContext, state: TickState) -> None:
    # Track A3 (2026-09-11, lets-build-a-solid-spicy-otter.md): the snap election.
    # Deliberately keyed on "the office is vacant and nothing is already scheduled
    # to fill it" rather than "a recall fired this tick" -- engine-agnostic (the
    # vacancy is structural to simple_rules.py's own recall logic, not an LLM
    # artifact -- measured directly, Track 0b), self-healing on resume (a run that
    # vacated the office before this flag existed schedules one the first tick it
    # is checked), and it never fights a genuine blank-vote-invalidation cycle
    # already in progress (pending_rerun is None guards both).
    # `president_before_accountability` is captured only for the journal event
    # below -- it plays no role in the trigger condition itself.
    config = context.config
    if (
        not config.institutions.snap_election_on_recall
        or state.pending_rerun is not None
        or current_office_holders(state.citizens, Office.PRESIDENT)
    ):
        return
    before = context.president_before_accountability
    recalled = before[0].citizen_id if before else None
    if before:
        before[0].won_as_outsider = False  # ADR-049's right to stand again is a sitting president's
    state.pending_rerun = PendingRerun(
        attempt=1, next_tick=context.tick + config.institutions.reelection_delay_ticks,
        # barred_from_immediate_rerun does NOT apply here -- see
        # _parse_institutions's own comment on why a recall has no candidate SET
        # to bar the way an invalidated election does. The recalled president alone
        # may be barred instead (D6, recalled_barred_from_snap_election); a vacancy
        # with no president before it (an election with no winner) bars nobody.
        barred_candidate_ids=(
            frozenset({recalled}) if recalled is not None and config.institutions.recalled_barred_from_snap_election else frozenset()
        ),
        incumbent_id=recalled,
    )
    context.journal.write_event(
        tick=context.tick,
        event=SnapElectionTriggered(
            office=Office.PRESIDENT.value,
            recalled_citizen_id=recalled,
            next_attempt_tick=state.pending_rerun.next_tick,
        ),
        citizen_id=None,
    )


TICK_PHASES: tuple[Callable[[TickContext, TickState], None], ...] = (
    _phase_constitution,
    _phase_snapshot,
    _phase_rupture_candidacies,
    _phase_exogenous_events,
    _phase_presidential_election,
    _phase_legislative_election,
    _phase_sortition_chamber,
    _phase_leaders,
    _phase_forum,
    _phase_stakeholders,
    _phase_legislation,
    _phase_press,
    _phase_emotions,
    _phase_accountability,
    _phase_snap_election,
    _phase_opinion_dynamics,
    _phase_party_positions,
)
"""One tick, in order (S3.4). Each phase reads and updates TickState and may leave a
value on TickContext for a later phase of the same tick -- the order is load-bearing:
exogenous events before accountability (which reads them), elections before the
chamber and accountability, legislation after the chamber (a bill meets this tick's assembly,
president and chamber), the press after the bills it tells and before anyone is judged (ADR-046), emotions just before accountability (which reads them), the
snap-election check, then opinion dynamics and, at the end of a year, the party leaders' moves (ADR-040) last. Phases call the module's
named functions (_attempt_rupture_candidacies, _run_accountability_phase, ...), so the
crash-and-resume tests that patch those names still interrupt a real tick."""


@contextmanager
def _llm_client_scope(
    config: PolityConfig,
    llm_client: LlmClientProtocol | None,
    progress_tracker: ProgressTracker | None = None,
    call_log_path: Path | None = None,
) -> Iterator[LlmClientProtocol | None]:
    """v4 vLLM switch (§15bis.6): dispatch on config.llm.provider via
    llm_client.build_json_client, rather than always constructing an
    OllamaJsonClient. Ordering unchanged and still load-bearing: an
    injected client always short-circuits first (tests), then a disabled
    LLM path yields None regardless of provider (so `provider: api` +
    `enabled: false` still loads and runs), and only then does dispatch
    happen — so an unsupported/unimplemented provider (currently only
    "api") now fails HERE, at run start, rather than at the first decision
    inside llm_behavior_engine._check_supported. Earlier and cheaper.

    GPU reliability fix: _warm_up_llm_client runs exactly once, only on a
    real, owned client -- never on an injected one (tests always inject a
    fake client, which must never make a real HTTP call) -- and always
    before the caller's first real decision, so a cold-model non-
    determinism (see that function's own docstring) never lands on
    something journaled.

    Whatever is yielded is wrapped for the intra-tick heartbeat when a
    progress tracker is supplied -- see _with_heartbeat.

    With `call_log_path` (S0.5), every call through the client -- owned or
    injected, warm-up included -- is logged to llm_calls.jsonl first; see
    llm_call_log.py. The log sits inside the heartbeat, so it sees exactly the
    calls the engine makes."""
    tick_source = (lambda: progress_tracker.tick_in_progress) if progress_tracker is not None else (lambda: None)
    if llm_client is not None:
        with call_logged(llm_client, call_log_path, tick_source) as logged_client:
            yield _with_heartbeat(logged_client, progress_tracker)
        return
    if not config.llm.enabled:
        yield None
        return
    with (
        build_json_client(config.llm, seed=config.run.seed) as owned_client,
        call_logged(owned_client, call_log_path, tick_source) as logged_client,
    ):
        # The warm-up deliberately runs BEFORE the heartbeat wrapping, so a
        # warm-up response can never make a run look like it is producing decisions.
        _warm_up_llm_client(logged_client)
        yield _with_heartbeat(logged_client, progress_tracker)


def _with_heartbeat(
    client: LlmClientProtocol, progress_tracker: ProgressTracker | None
) -> LlmClientProtocol:
    """Intra-tick heartbeat (2026-09-11). Wrapping at this single point rather
    than inside llm_behavior_engine is what keeps all nine decision types
    unaware of the heartbeat -- and what makes it impossible for a tenth to
    forget to report.

    Applied to an INJECTED client too, not just an owned one. Wrapping adds no
    HTTP call of its own, so the rule that a fake client must never touch the
    network is untouched; what this buys is that tests exercise the real
    wiring instead of a path that only production takes. Given the heartbeat
    exists because a monitoring gap cost a real run, a version of it that
    could only be verified in production would be a poor trade."""
    if progress_tracker is None:
        return client
    return HeartbeatClient(client, progress_tracker.record_llm_activity)


def _attempt_rupture_candidacies(
    citizens: list[Citizen],
    parties: list[Party],
    config: PolityConfig,
    journal: Journal,
    tick: int,
    rng: np.random.Generator,
    barred_candidate_ids: frozenset[int] = frozenset(),
) -> None:
    """Design doc §2.4 rare path: evaluated every tick (not just election
    ticks — rupture_base_probability is a per-tick draw), for every citizen
    currently an elector. A successful attempt declares immediately and the
    citizen sits as Role.CANDIDATE until the next presidential election
    picks them up (_hold_presidential_election), mirroring how a party
    nominee's declaration already works within a single election tick."""
    for citizen in citizens:
        if citizen.role != Role.ELECTOR:
            continue
        # is_term_limited (and, since v4 Lot 9, the §6bis.2 barred set) is
        # checked AFTER the draw, never before: skipping the call for a
        # gated citizen would shift the RNG stream and break byte-for-byte
        # reproducibility for any non-null president_term_limit or any run
        # where a rerun cycle is open (v4 Lot 2, §6bis.1 / Lot 9, §6bis.2).
        declared = attempt_rupture_candidacy(citizen, citizens, parties, config.candidacy, rng)
        if (
            declared
            and not is_term_limited(citizen, config.institutions.president_term_limit)
            and citizen.citizen_id not in barred_candidate_ids
        ):
            declare_candidacy(citizen, keep_record=config.candidacy.incumbent_keeps_record)
            journal.write_event(
                tick=tick,
                event=CandidacyDeclared(
                    path="rupture",
                ),
                citizen_id=citizen.citizen_id,
            )


@dataclass(frozen=True)
class ExogenousEventsOutcome:
    """v5 Lot 3 (§8): the per-tick facts _run_accountability_phase's own
    step 0 needs about the tick _run_exogenous_events just processed.
    WITHIN-TICK only -- built fresh every tick and consumed a few
    statements later in the SAME tick body, unlike PendingRerun/economy_x
    which are genuinely threaded across tick boundaries (only this
    struct's own economy_x field continues to be, via the same bare-float
    local Lot 2 established). scandal_target is captured HERE, at draw
    time -- never recomputed downstream from current_office_holders a
    second time, which would silently disagree with scandal_occurred's own
    already-journaled target on any tick where a same-tick presidential
    election runs between this call and _run_accountability_phase's own
    (later) holders lookup."""

    economy_x: float
    scandal_fired: bool
    scandal_target: int | None
    shock_crossed: bool


def _scripted_crises(events: EventsConfig, tick: int) -> tuple[bool, float]:
    """ADR-034: whether a scandal is scripted at `tick`, and the total economic impulse scripted there."""
    here = [e for e in events.scripted if e.tick == tick]
    return any(e.kind == "scandal" for e in here), sum(e.magnitude for e in here if e.kind == "economic_shock")


def _run_exogenous_events(
    citizens: list[Citizen],
    config: PolityConfig,
    journal: Journal,
    tick: int,
    rng: np.random.Generator,
    economy_x: float,
) -> ExogenousEventsOutcome:
    """v5 Lot 2 (§8): the two exogenous generators, evaluated every tick --
    unconditional, before any election dispatch, the same anchor point
    _attempt_rupture_candidacies already establishes. Deliberately outside
    _run_accountability_phase and independent of it: this function never
    calls select_consulted/awakening_threshold.

    A scandal is drawn from unconditionally whenever scandal_enabled is
    true, regardless of whether a president currently exists -- vacancy is
    a TARGET-RESOLUTION fact (current_office_holders may return []), never
    a reason to skip the draw itself, matching v4's own "vacancy is a
    first-class state" precedent. `target` is null on a vacancy, mirroring
    election_invalidated's own explicit citizen_id=None precedent."""
    scripted_scandal, scripted_shock = _scripted_crises(config.events, tick)  # ADR-034: the scenario's own, on top of the draws
    scandal_fired = scandal_arrival(rng, config.events) or scripted_scandal
    scandal_target: int | None = None
    if scandal_fired:
        holders = current_office_holders(citizens, Office.PRESIDENT)
        scandal_target = holders[0].citizen_id if holders else None
        journal.write_event(
            tick=tick,
            event=ScandalOccurred(
                target=scandal_target,
            ),
            citizen_id=scandal_target,
        )

    economy_x = economic_shock_step(economy_x, rng, config.events) + scripted_shock
    # Explicit re-check of economic_shock_enabled, not just the value
    # comparison (mirrors mandate_deviation_recorded's own redundant
    # config.mandate.enabled check): with economic_shock_enabled=False,
    # economy_x is frozen at its seeded 0.0 forever, but a config with
    # economy_shock_threshold=0.0 (legal -- _get_ratio allows the boundary)
    # would make abs(0.0) >= 0.0 true on EVERY tick without this guard,
    # silently resurrecting a "disabled" mechanism's journal footprint.
    shock_crossed = (
        config.events.economic_shock_enabled and abs(economy_x) >= config.events.economy_shock_threshold
    )
    if shock_crossed:
        journal.write_event(
            tick=tick,
            event=EconomicShockTick(
                x=economy_x,
                threshold=config.events.economy_shock_threshold,
            ),
        )

    return ExogenousEventsOutcome(
        economy_x=economy_x, scandal_fired=scandal_fired, scandal_target=scandal_target, shock_crossed=shock_crossed
    )


def _sitting_outsider(
    citizens: list[Citizen], nominees: list[Citizen], incumbent_id: int, barred_ids: frozenset[int],
    config: PolityConfig, journal: Journal, tick: int,
) -> list[Citizen]:
    """ADR-049: a sitting president who came in from outside a party nomination stands again on their own, unless a
    party nominates them this time, or they are term-limited or barred."""
    holder = next(c for c in citizens if c.citizen_id == incumbent_id)
    if (
        not holder.won_as_outsider or any(n.citizen_id == incumbent_id for n in nominees) or incumbent_id in barred_ids
        or is_term_limited(holder, config.institutions.president_term_limit)
    ):
        return []
    declare_candidacy(holder, keep_record=config.candidacy.incumbent_keeps_record)
    journal.write_event(tick=tick, citizen_id=incumbent_id, event=CandidacyDeclared(path="incumbent"))
    return [holder]


def _declare_nominees(
    citizens: list[Citizen],
    parties: list[Party],
    config: PolityConfig,
    journal: Journal,
    tick: int,
    llm_client: LlmClientProtocol | None,
    barred_candidate_ids: frozenset[int] = frozenset(),
    campaign_rng: np.random.Generator | None = None,
    agent_client: LlmClientProtocol | None = None,
) -> list[Citizen]:
    """`llm_client` is the crowd's model (candidacy, nomination, positioning); `agent_client` the
    agents' (the nominees' campaign turns, ADR-014). They are the same client unless llm.crowd is
    off, when the rules declare and nominate and the model only campaigns."""
    if llm_client is not None:
        # The LLM path applies the same two gates to its declared set, just before
        # nomination (_eligible_declared_cids), and keeps `citizens` whole for
        # perceived support and the positioning electorate mean.
        return _declare_nominees_llm(
            citizens, parties, config, journal, tick, llm_client,
            barred_candidate_ids=barred_candidate_ids, campaign_rng=campaign_rng,
        )
    # Term limits (v4 Lot 2, §6bis.1) and the §6bis.2 barred set (Lot 9).
    eligible = [
        c
        for c in citizens
        if not is_term_limited(c, config.institutions.president_term_limit)
        and c.citizen_id not in barred_candidate_ids
    ]
    nominees = []
    for party in parties:
        nominee = select_party_nominee(party.party_id, eligible, config.candidacy)
        if nominee is None:
            continue
        declare_candidacy(nominee, keep_record=config.candidacy.incumbent_keeps_record)
        journal.write_event(
            tick=tick,
            event=CandidacyDeclared(
                party_id=party.party_id,
                path="dominant",
            ),
            citizen_id=nominee.citizen_id,
        )
        nominees.append(nominee)
    if config.agents.nominees and not config.campaign.outsiders and agent_client is not None:
        _campaign_turns(nominees, citizens, config, journal, tick, agent_client, campaign_rng)
    return nominees


def _journal_clamped_dimensions(
    journal: Journal, *, tick: int, citizen_id: int, decision_event: str,
    base: tuple[float, ...], shifts: Sequence[PositionShift], result: tuple[float, ...],
) -> None:
    """apply_shifts's own KNOWN OBSERVABILITY GAP, resolved here (see its own
    docstring) -- adjacent, self-gating, only when a dimension actually
    saturated this tick. Shared by all three of apply_shifts's own call sites
    (dt=5/6/11) so the check has exactly one implementation."""
    clamped = clamped_dimensions(base, shifts, result)
    if clamped:
        journal.write_event(
            tick=tick,
            event=ClampedAtBound(
                decision_event=decision_event,
                dimensions=sorted(clamped),
            ),
            citizen_id=citizen_id,
        )


def _consider_candidacies_llm(
    citizens: list[Citizen],
    config: PolityConfig,
    journal: Journal,
    tick: int,
    llm_client: LlmClientProtocol,
) -> set[int]:
    """v2 increment 2/3's LLM path, candidacy half: decide_candidacies
    replaces decide_candidacy's bare threshold for the dominant-path
    eligibility filter. Journals candidacy_considered for every evaluated
    citizen (declared or not) -- the deterministic path never records
    non-candidacies at all.

    Extracted from what was a single `_declare_nominees_llm` function,
    2026-09-11 (Track E, lets-build-a-solid-spicy-otter.md): staggering the
    election across ticks needs candidacy consideration and party
    nomination to be two independently callable steps, with the declared
    set surviving the one-tick gap between them (`run_simulation`'s own
    `staggered_declared_cids`, checkpointed the same way `pending_rerun`
    is). `_declare_nominees_llm` below still calls this and `_nominate_and_
    position_llm` back to back with no gap, for the non-staggered (default)
    calendar -- this split changes nothing about that atomic path's own
    behavior, only how its code is organized."""
    outcome = decide_candidacies(citizens, config, llm_client)
    for decision in outcome.decisions:
        # Provenance, not a decision field -- see CandidacyBatchOutcome.
        # llm_fallback. progress.py's generic `payload.llm_fallback`
        # tally picks this up with no further wiring.
        journal.write_event(
            tick=tick,
            event=CandidacyConsidered(
                outcome=decision.outcome,
                path="dominant",
                provenance=LlmProvenance.for_unit(outcome.llm_fallback, outcome.retry_sampling_varied, outcome.llm_call_ids, decision.cid),
            ),
            citizen_id=decision.cid,
            motif=str(decision.motif),
            codebook_version=config.llm.codebook_version,
        )
    return {decision.cid for decision in outcome.decisions if decision.outcome == 1}


def _nominate_and_position_llm(
    citizens: list[Citizen],
    parties: list[Party],
    declared_cids: set[int],
    config: PolityConfig,
    journal: Journal,
    tick: int,
    llm_client: LlmClientProtocol,
    barred_candidate_ids: frozenset[int] = frozenset(),
    campaign_rng: np.random.Generator | None = None,
) -> list[Citizen]:
    """v2 increment 2/3's LLM path, nomination + positioning half:
    decide_party_nominations replaces select_party_nominee_from_declared's
    deterministic tiebreak, but only for *contested* parties (2+ declared
    candidates this tick) -- a party with 0 or 1 declared candidate has
    nothing to arbitrate, so it keeps using the deterministic tiebreak
    exactly as before (also the only path when llm.enabled=False).

    Journals party_nomination_choice for every contested party. Journals
    nomination_lost for every LLM-approved citizen who doesn't win their
    party's nomination, so their story isn't silently absent from the
    journal (design doc §16.3).

    `declared_cids` is a parameter here, not computed internally -- see
    `_consider_candidacies_llm`'s own docstring for why this split exists
    (Track E, 2026-09-11). Only the eligible ones can be nominated
    (_eligible_declared_cids)."""
    eligible_cids = _eligible_declared_cids(citizens, declared_cids, config, barred_candidate_ids)
    nominees = _nominate_llm(citizens, parties, eligible_cids, config, journal, tick, llm_client)
    _position_nominees_llm(nominees, citizens, parties, config, journal, tick, llm_client, campaign_rng)
    return nominees


def _nominate_llm(
    citizens: list[Citizen],
    parties: list[Party],
    declared_cids: set[int],
    config: PolityConfig,
    journal: Journal,
    tick: int,
    llm_client: LlmClientProtocol,
) -> list[Citizen]:
    """Each party's nominee -- the model's choice where 2+ members declared, the
    deterministic tiebreak otherwise -- journaled with its losers, and declared."""
    nomination_outcome = decide_party_nominations(citizens, parties, declared_cids, config, llm_client)
    citizens_by_id = {c.citizen_id: c for c in citizens}

    # Explicit element type: without it, type checkers infer `nominees`' type
    # from every value `nominee` could hold anywhere in this function (including
    # `Citizen | None`, from before the `is None: continue` guard below), not
    # from the narrowed type actually passed to `.append()` — which made the
    # second loop below look like it could dereference None on every attribute
    # access (basedpyright's reportOptionalMemberAccess; see PLAN_SOLIDITE_TECHNIQUE.md
    # Lot 6). The guard means only non-None `Citizen` values are ever appended.
    nominees: list[Citizen] = []
    for party in parties:
        party_declared_cids = {
            c.citizen_id for c in citizens
            if c.party_affiliation == party.party_id and c.citizen_id in declared_cids
        }
        nominee = _party_nominee(
            party, party_declared_cids, nomination_outcome, citizens_by_id, citizens, declared_cids, config, journal, tick,
        )
        lost_cids = party_declared_cids - ({nominee.citizen_id} if nominee is not None else set())
        for cid in lost_cids:
            journal.write_event(
                tick=tick,
                event=NominationLost(
                    party_id=party.party_id,
                ),
                citizen_id=cid,
            )
        if nominee is None:
            continue
        declare_candidacy(nominee, keep_record=config.candidacy.incumbent_keeps_record)
        journal.write_event(
            tick=tick,
            event=CandidacyDeclared(
                party_id=party.party_id,
                path="dominant",
            ),
            citizen_id=nominee.citizen_id,
        )
        nominees.append(nominee)
    return nominees


def _party_nominee(
    party: Party,
    party_declared_cids: set[int],
    nomination_outcome: PartyNominationBatchOutcome,
    citizens_by_id: dict[int, Citizen],
    citizens: list[Citizen],
    declared_cids: set[int],
    config: PolityConfig,
    journal: Journal,
    tick: int,
) -> Citizen | None:
    """The model's pick, journaled, for a contested party; the deterministic tiebreak
    for a party with fewer than two declared members (None when it has none)."""
    if party.party_id not in nomination_outcome.winners:
        return select_party_nominee_from_declared(party.party_id, citizens, declared_cids)
    nominee = citizens_by_id[nomination_outcome.winners[party.party_id]]
    motif = next(d.motif for d in nomination_outcome.decisions if d.party_id == party.party_id)
    # Provenance, not a decision field -- see
    # PartyNominationBatchOutcome.llm_fallback. Keyed by
    # party_id, the decision unit for this type.
    journal.write_event(
        tick=tick,
        event=PartyNominationChoice(
            party_id=party.party_id,
            contenders=sorted(party_declared_cids),
            provenance=LlmProvenance.for_unit(
                nomination_outcome.llm_fallback, nomination_outcome.retry_sampling_varied,
                nomination_outcome.llm_call_ids, party.party_id,
            ),
        ),
        citizen_id=nominee.citizen_id,
        motif=str(motif),
        codebook_version=config.llm.codebook_version,
    )
    return nominee


def _position_nominees_llm(
    nominees: list[Citizen],
    citizens: list[Citizen],
    parties: list[Party],
    config: PolityConfig,
    journal: Journal,
    tick: int,
    llm_client: LlmClientProtocol,
    campaign_rng: np.random.Generator | None = None,
) -> None:
    """Campaign positioning for the nominees: each moves its pledged platform, and the
    move is journaled with any dimension that hit the [0, 1] bound."""
    if config.agents.nominees:
        if not config.campaign.outsiders:  # else the whole field campaigns, once it is closed (ADR-056)
            _campaign_turns(nominees, citizens, config, journal, tick, llm_client, campaign_rng)
        return
    parties_by_id = {party.party_id: party for party in parties}
    positioning_outcome = decide_campaign_positioning(nominees, citizens, parties_by_id, config, llm_client)
    positioning_by_cid = {decision.cid: decision for decision in positioning_outcome.decisions}
    for nominee in nominees:
        new_platform = positioning_outcome.platforms.get(nominee.citizen_id)
        if new_platform is None:
            continue
        nominee.pledged_platform = new_platform
        nominee.revealed_position = new_platform
        positioning_decision = positioning_by_cid[nominee.citizen_id]
        # Provenance, not a decision field -- see PositioningBatch
        # Outcome.llm_fallback for why an empty `shifts` list with
        # motif=601 is ambiguous without it.
        journal.write_event(
            tick=tick,
            event=CampaignPositioning(
                shifts=[
                    {"dimension": shift.dimension, "delta": shift.delta} for shift in positioning_decision.shifts
                ],
                provenance=LlmProvenance.for_unit(positioning_outcome.llm_fallback, positioning_outcome.retry_sampling_varied, positioning_outcome.llm_call_ids, nominee.citizen_id),
            ),
            citizen_id=nominee.citizen_id,
            motif=str(positioning_decision.motif),
            codebook_version=config.llm.codebook_version,
        )
        # issue_positions is the correct base: this loop never mutates it, only
        # pledged_platform/revealed_position.
        _journal_clamped_dimensions(
            journal, tick=tick, citizen_id=nominee.citizen_id, decision_event="campaign_positioning",
            base=nominee.issue_positions, shifts=positioning_decision.shifts, result=new_platform,
        )


def _campaign_turns(
    nominees: list[Citizen], citizens: list[Citizen], config: PolityConfig, journal: Journal, tick: int,
    client: LlmClientProtocol, campaign_rng: np.random.Generator | None = None,
    outsiders: Collection[int] = (),
) -> None:
    """ADR-014: every nominee campaigns in one turn, in parallel, on the same vote-intention
    poll (journaled first). The kernel steps each platform toward the positions the nominee
    names; a turn whose every attempt failed leaves its platform where it was. `outsiders`
    (ADR-056): the candidates here without a party's nomination, who campaign with no party."""
    poll = first_choices(citizens, nominees, config.vote, blank_enabled=config.institutions.blank_vote_enabled)
    journal.write_event(tick=tick, citizen_id=None, event=VoteIntentionPoll(
        shares=[{"citizen_id": cid, "share": share} for cid, share in poll.shares.items()], blank=poll.blank, abstain=poll.abstain,
    ))
    briefing = NomineeBriefing(
        tick=tick, poll=poll.shares,
        field=tuple((n.citizen_id, None if n.citizen_id in outsiders else n.party_affiliation) for n in nominees),
        blank=poll.blank, abstain=poll.abstain, platform=(), public_median=population_median(citizens),
    )

    def campaign(chunk: list[Citizen]) -> TurnOutcome:
        [nominee] = chunk
        assert nominee.pledged_platform is not None  # declared
        return decide_turn(
            nominee, decision_type=NOMINEE_TURN,
            system_prompt=nominee_system_prompt(nominee, config, outsider=nominee.citizen_id in outsiders),
            user_prompt=nominee_user_prompt(nominee, dataclasses.replace(
                briefing, platform=nominee.pledged_platform,
                rivals=tuple((n.citizen_id, n.pledged_platform) for n in nominees if n is not nominee and n.pledged_platform is not None),
            )),
            max_positions=config.campaign.max_positioning_shifts, agenda_open=False, config=config, client=client,
        )

    for nominee, outcome in zip(nominees, run_chunks([[n] for n in nominees], campaign, config.parallel.intra_run_workers)):
        base = nominee.pledged_platform
        assert base is not None
        shifts = steps_toward(outcome.turn.positions, base, config.campaign.max_positioning_delta) if outcome.turn else []
        nominee.pledged_platform = nominee.revealed_position = apply_shifts(base, shifts)
        _run_campaign(
            citizens, nominee, nominees, config, journal, tick, outcome.turn, campaign_rng,
            outsider=nominee.citizen_id in outsiders,
        )
        journal.write_event(
            tick=tick,
            event=AgentTurn(
                role="nominee", shifts=moves_payload(shifts), bill=[], **turn_words(outcome.turn),
                provenance=LlmProvenance(
                    llm_fallback=int(outcome.turn is None), retry_sampling_varied=int(outcome.sampling_varied),
                    llm_call_id=outcome.call_id,
                ),
            ),
            citizen_id=nominee.citizen_id,
            codebook_version=config.llm.codebook_version,
        )
        _journal_clamped_dimensions(
            journal, tick=tick, citizen_id=nominee.citizen_id, decision_event="agent_turn",
            base=base, shifts=shifts, result=nominee.pledged_platform,
        )


def _run_campaign(
    citizens: list[Citizen], nominee: Citizen, field: list[Citizen], config: PolityConfig,
    journal: Journal, tick: int, turn: LeaderTurn | None, rng: np.random.Generator | None, *, outsider: bool,
) -> None:
    """ADR-023: the nominee's campaign, applied by the kernel. The citizens it reaches come to
    weigh its issue more when they compare candidates; `raise_salience` keeps their priorities
    summing to 1, which `weighted_distance` depends on. A campaign reaching nobody is journaled
    all the same -- that an independent nominee has no base is a fact about the run."""
    plan = turn.campaign if isinstance(turn, CampaigningNomineeTurn) else None
    if plan is None:
        return
    # ADR-056: a party member standing on their own has no party base either
    audience = [] if outsider and plan.audience == BASE else reached(nominee, citizens, field, config.vote, plan.audience)
    heard = audience if rng is None else sample_heard(audience, config.campaign.max_reached, rng)
    for citizen in heard:
        citizen.issue_priorities = raise_salience(citizen.issue_priorities, plan.issue, config.campaign.salience_step)
    journal.write_event(
        tick=tick, citizen_id=nominee.citizen_id,
        event=CampaignRun(
            issue=plan.issue, audience=plan.audience, citizens=len(heard), step=config.campaign.salience_step,
        ),
    )


def _eligible_declared_cids(
    citizens: list[Citizen], declared_cids: set[int], config: PolityConfig, barred_candidate_ids: frozenset[int],
) -> set[int]:
    """The declared citizens who may stand: not term-limited (§6bis.1) and not barred
    after an invalidated election (§6bis.2) -- the same gates the deterministic path
    applies before choosing nominees. Applied after the candidacy decision, as the
    rupture path does after its draw, so the model is asked about every citizen and its
    candidacy prompts do not depend on either rule. A gated citizen who declared is
    simply not nominated, as on the deterministic path.

    Until 2026-09-13 the LLM path skipped both gates, so `president_term_limit` and
    `barred_from_immediate_rerun` did nothing on it (observations.md OBS-012)."""
    return {
        c.citizen_id
        for c in citizens
        if c.citizen_id in declared_cids
        and not is_term_limited(c, config.institutions.president_term_limit)
        and c.citizen_id not in barred_candidate_ids
    }


def _declare_nominees_llm(
    citizens: list[Citizen],
    parties: list[Party],
    config: PolityConfig,
    journal: Journal,
    tick: int,
    llm_client: LlmClientProtocol,
    barred_candidate_ids: frozenset[int] = frozenset(),
    campaign_rng: np.random.Generator | None = None,
) -> list[Citizen]:
    """The ATOMIC (non-staggered) LLM path -- candidacy, nomination, and
    positioning all in the same tick, exactly as this project has always
    done it, unchanged since before Track E existed. `institutions.
    staggered_election` (default false) is what makes `run_simulation`'s
    own tick loop call `_consider_candidacies_llm` and `_nominate_and_
    position_llm` separately, from two different tick-loop positions,
    instead of through this one thin wrapper."""
    declared_cids = _consider_candidacies_llm(citizens, config, journal, tick, llm_client)
    return _nominate_and_position_llm(
        citizens, parties, declared_cids, config, journal, tick, llm_client,
        barred_candidate_ids=barred_candidate_ids, campaign_rng=campaign_rng,
    )


def _live_gap(holder: Citizen, config: PolityConfig) -> float:
    """ADR-046: how far this holder now stands from their pledge, the tick's own story. 0.0 while the press is off, and for a holder with no
    pledge or no position yet (a citizen who never ran through `declare_candidacy`)."""
    if config.vote.press_reach <= 0 or holder.pledged_platform is None or holder.revealed_position is None:
        return 0.0
    return unified_mandate_deviation(holder)


def _press_gap(holder: Citizen, config: PolityConfig) -> float:
    """The gap the press's readers have in mind, for every caller: the last story the journalist ran (step 5c), or the live gap."""
    return _live_gap(holder, config) if holder.press_figure is None else holder.press_figure


def _journal_press_choice(
    holder: Citizen, config: PolityConfig, journal: Journal, tick: int, client: LlmClientProtocol, *, gap: float, event_id: int,
) -> None:
    """ADR-046 step 5c: ask the journalist, journal what it ran, and leave its gap on the holder for the press's readers."""
    choice = run_journalist(holder, config, tick, client, gap=gap, event_id=event_id)
    if choice is None:
        holder.press_figure = gap  # a term's first story: the only one there is to run
        return
    story, turn, provenance = choice
    journal.write_event(
        tick=tick, citizen_id=holder.citizen_id, codebook_version=config.llm.codebook_version,
        event=PressChosen(
            office=Office.PRESIDENT.value, story_event_id=story.cited_event_ids[0], story_tick=story.tick, figure=story.figure,
            framing=turn.framing if turn is not None else "", headline=turn.headline[:HEADLINE_LIMIT] if turn is not None else "",
            provenance=provenance,
        ),
    )
    holder.press_figure = story.figure


def _approval(citizens: list[Citizen], holder: Citizen, config: PolityConfig, policy: PolicyRecord | None) -> float:
    """The president's approval, the one number every caller reads: through the press when it is on (ADR-046)."""
    return approval(citizens, holder, config.vote, policy, press_gap=_press_gap(holder, config), press_seed=config.run.seed, story=holder.press_news)


def _record_approvers(citizens: list[Citizen], holder: Citizen, config: PolityConfig, policy: PolicyRecord | None) -> float:
    """ADR-059: the approval reading, noting who approves: until the next one they discount this president's bad results,
    at the ballot and in that next reading. Judged with what the last reading noted, so it keeps an approver longer and
    never makes one."""
    approving = approvers(
        citizens, holder, config.vote, policy, press_gap=_press_gap(holder, config), press_seed=config.run.seed, story=holder.press_news,
    )
    for citizen, approves in zip(citizens, approving):
        citizen.approved_president = holder.citizen_id if approves else None
    return sum(approving) / len(citizens)


def _judged_incumbent(
    citizens: list[Citizen], incumbent_id: int | None, config: PolityConfig, policy: PolicyRecord | None = None,
) -> IncumbentRecord | None:
    """The record an election's voters weigh (S4.1): none without a president to judge, or
    with neither legitimacy (the record's measure) tracked nor, S4.2, a policy record; a
    record of 0 while legitimacy is not tracked."""
    if incumbent_id is None or not (config.legitimacy.enabled or policy is not None):
        return None
    holder = next(c for c in citizens if c.citizen_id == incumbent_id)
    record = incumbent_record(holder)
    judged = dataclasses.replace(record, record=record.record if config.legitimacy.enabled else 0.0, policy=policy)
    if config.vote.press_reach > 0:  # ADR-046: the press tells its readers how far the president stands from their pledge
        judged = dataclasses.replace(judged, press_gap=_press_gap(holder, config), press_seed=config.run.seed, story=holder.press_news)
    return judged


def _counted(ballots: list[list[str]], config: PolityConfig) -> list[list[str]]:
    """The ballots as a tally reads them: the Blank is on them only while it is a choice."""
    return ballots if config.institutions.blank_vote_enabled else without_blank(ballots)


def stakes_ballots(state: TickState, president: Citizen, config: PolityConfig) -> list[list[str]] | None:
    """The ballots the president's voting-method stakes count: today's (ADR-027), or with `agents.forward_stakes`
    off the last election's as cast (ADR-026, OBS-048's arm)."""
    return ballots_today(state, president, config) if config.agents.forward_stakes else (
        _counted(state.last_ballots or [], config) or None)


def ballots_today(
    state: TickState, president: Citizen | None, config: PolityConfig, *, home_tick: int | None = None,
) -> list[list[str]] | None:
    """ADR-027: the ballots the citizens would cast today if the last election's candidates stood again, each on
    the platform declare_candidacy would give them -- the utility vote (vote.mode "utility", the exploration
    profile's; an LLM-cast electorate is not forecast), the president judged on their record, on today's
    opinions. What a president who means to stay needs to weigh a change of voting method: the next election; and,
    ADR-029, the referendum's vote on one (no president to judge: none weighed)."""
    candidates = _last_candidates(state, config.candidacy.incumbent_keeps_record)
    if not candidates:
        return None
    incumbent = _judged_incumbent(
        state.citizens, president.citizen_id if president else None, config, _term_record(state, config),
    )
    # A forecast counts every engaged citizen: ADR-045's abstention is random, so it leaves the expected shares as they are.
    # A vote held this tick (`home_tick`, the referendum) leaves out those it keeps home.
    voters = state.citizens if home_tick is None else _voters(state.citizens, config, home_tick)
    cast = [utility_ballot(voter, candidates, config.vote, incumbent=incumbent) for voter in voters]
    ballots = [ballot for ballot in cast if ballot is not None]
    return _counted(ballots, config) or None


def _last_candidates(state: TickState, keep_record: bool) -> list[Citizen]:
    """The last election's candidates who still take part (ADR-021), as copies standing where declare_candidacy
    would stand them -- no citizen's own state is touched. Who would actually be nominated is not forecast."""
    # A checkpoint from before `last_candidates` knows only the names its ballots carry.
    labels = set(state.last_candidates or (label for ballot in state.last_ballots or [] for label in ballot))
    return [dataclasses.replace(c, pledged_platform=_standing(c, keep_record))
            for c in state.citizens if candidate_label(c) in labels and c.engaged]


def _standing(candidate: Citizen, keep_record: bool) -> tuple[float, ...]:
    """declare_candidacy's platform: a former officeholder's conduct in office under keep_record, else their views."""
    if keep_record and candidate.mandates_served > 0 and candidate.revealed_position is not None:
        return candidate.revealed_position
    return candidate.issue_positions


def audit_sample(citizens: list[Citizen], config: PolityConfig, tick: int) -> list[Citizen]:
    """S4.1's LLM audit sample: each voter in with probability vote.audit_fraction, decided
    by a hash of (seed, tick, citizen) -- the same voters on every replay of the run, and
    no draw taken from any of the run's random streams. A citizen ADR-045 keeps home casts no
    ballot, so is not sampled."""
    fraction = config.vote.audit_fraction
    return [
        c for c in citizens
        if int(hashlib.sha256(f"{config.run.seed}:{tick}:{c.citizen_id}".encode()).hexdigest()[:8], 16) < fraction * 2**32
        and not stays_home(c, config, tick)
    ]


def _journal_vote_decisions(
    journal: Journal, tick: int, outcome: VoteBatchOutcome, nominees: list[Citizen], config: PolityConfig, *, audit: bool,
) -> None:
    for decision in outcome.decisions:
        # §3.7.1 booleans-as-0/1: retry_sampling_varied marks a decision from a
        # temperature-varied retry, llm_fallback one from cast_votes's deterministic
        # fallback -- mutually exclusive, see VoteBatchOutcome. `audit` marks an S4.1
        # audit ballot, asked of the model beside the utility vote and never counted.
        journal.write_event(
            tick=tick,
            event=VoteCast(
                blank=decision.blank,
                ranking=resolve_ranking_cids(decision, nominees),
                provenance=LlmProvenance.for_unit(outcome.llm_fallback, outcome.retry_sampling_varied, outcome.llm_call_ids, decision.cid),
                audit=1 if audit else OMIT,
            ),
            citizen_id=decision.cid,
            motif=str(decision.motif),
            codebook_version=config.llm.codebook_version,
        )


def _confidence_vote(
    holder: Citizen, voters: list[Citizen], trigger: ConfidenceVoteTriggered, config: PolityConfig, journal: Journal,
    tick: int, *, floor_fires: bool,
) -> bool:
    """§7bis.4a's référendum sur le maintien, journaled: True when the president is retained. A petition or,
    under ADR-025, the legitimacy floor calls it. `averted_recall` says a won vote met a same-tick floor
    trip -- the floor arbitrates between triggers, never against a result: a president who won 69.2% was
    once recalled the same tick, because the floor was read before the vote resolved (2026-09-11)."""
    journal.write_event(tick=tick, event=trigger, citizen_id=holder.citizen_id)
    ballots = [build_confidence_ballot(c, holder) for c in voters]
    retained = resolve_confidence_vote(
        ballots, config.petition.confidence_vote_format, config.petition.confidence_retain_ratio
    )
    keep_ratio = confidence_keep_ratio(ballots)
    journal.write_event(
        tick=tick,
        event=ConfidenceVoteResult(
            office=Office.PRESIDENT.value, bf=BallotFormat.BINARY, ballots=len(ballots), keep=sum(ballots),
            keep_ratio=keep_ratio, retained=retained, averted_recall=retained and floor_fires,
            why=choice_reasons.confidence_ballots(voters, ballots) if config.journal.reasons else OMIT,
        ),
        citizen_id=holder.citizen_id,
    )
    if retained:
        # support(t) (§7.1): a demonstrated referendum result is the freshest measurement of the share
        # that supports this officeholder -- the same quantity as the election's mandate_strength, so it
        # replaces it, effective from the next tick's update_legitimacy.
        holder.mandate_strength = keep_ratio
    return retained


def _voters(citizens: list[Citizen], config: PolityConfig, tick: int) -> list[Citizen]:
    """ADR-021: who casts a ballot -- a disengaged or exited citizen stays home, at every vote (but see `blank_returners`,
    ADR-051, at a presidential election); and ADR-045,
    so does one whom life keeps away this tick (`stays_home`)."""
    return [citizen for citizen in citizens if _home_reason(citizen, config, tick) is None]


def _home_reason(citizen: Citizen, config: PolityConfig, tick: int) -> str | None:
    """Why this citizen casts no ballot at this tick's votes: "disengaged" or "exited" (ADR-021), "away" (ADR-045), or
    None when they vote."""
    if not citizen.engaged:
        return citizen.engagement
    return "away" if stays_home(citizen, config, tick) else None


def stays_home(citizen: Citizen, config: PolityConfig, tick: int) -> bool:
    """ADR-045: kept away from this tick's votes for reasons outside politics, with probability
    vote.habitual_abstention, decided by a hash of (seed, tick, citizen) as audit_sample is: the same citizens
    at every vote of the tick and on every replay, and no draw taken from any of the run's random streams."""
    share = config.vote.habitual_abstention
    if share <= 0:
        return False
    return int(hashlib.sha256(f"{config.run.seed}:{tick}:{citizen.citizen_id}:home".encode()).hexdigest()[:8], 16) < share * 2**32


def blank_returners(
    citizens: list[Citizen], nominees: list[Citizen], config: PolityConfig, tick: int, incumbent: IncumbentRecord | None,
) -> list[Citizen]:
    """ADR-051: who, having given up or left (ADR-021), comes back at this presidential election to vote blank: their
    fixed draw is under their group's share, life does not keep them away (ADR-045) and no candidate is acceptable to
    them, by the utility every ballot uses. Nobody while the Blank is not a choice."""
    shares = {DISENGAGED: config.vote.blank_return_gave_up, EXITED: config.vote.blank_return_left}
    if not config.institutions.blank_vote_enabled or not any(shares.values()):
        return []
    return [
        citizen for citizen in citizens
        if returns_to_vote_blank(config.run.seed, citizen.citizen_id, shares.get(citizen.engagement or "", 0.0))
        and not stays_home(citizen, config, tick)
        and all(candidate_utility(citizen, c, config.vote, incumbent) < -citizen.blank_threshold for c in nominees)
    ]


def _abstention_causes(
    citizens: list[Citizen], config: PolityConfig, tick: int, *, indifferent: int = 0, blank_only: int = 0, returned: int = 0,
) -> dict[str, int]:
    """Why those an election counts in `abstained` did: they gave up (ADR-021), life kept them away (ADR-045), no
    candidate was worth the trip (ADR-039), or their ballot held only a Blank that is not a choice. Only the causes
    someone had."""
    causes = {
        "gave_up": sum(not c.engaged for c in citizens) - returned,  # ADR-051: the returners voted
        "away": sum(c.engaged and stays_home(c, config, tick) for c in citizens),
        "indifferent": indifferent,
        "blank_only": blank_only,
    }
    return {cause: count for cause, count in causes.items() if count} or OMIT


def _record_ballots(
    why: dict[str, Any] | None, citizens: list[Citizen], nominees: list[Citizen], config: PolityConfig, tick: int,
    voter_ids: Sequence[int], cast: Sequence[list[str] | None], traces: dict[int, dict[str, list[float]]],
    returners: Sequence[Citizen],
) -> None:
    """ADR-058, when `why` is wanted: who voted what and who stayed home why; those who came back (ADR-051) voted the
    Blank."""
    if why is None:
        return
    cast_by = {cid: ballot for cid, ballot in zip(voter_ids, cast) if ballot is not None}
    returned = {c.citizen_id for c in returners}
    why.update(choice_reasons.election(
        citizens, nominees, {c.citizen_id: _home_reason(c, config, tick) for c in citizens}, traces,
        cast_by | {cid: [BLANK_LABEL] for cid in returned}, returned,
    ))


def _llm_ballots(
    citizens: list[Citizen], nominees: list[Citizen], config: PolityConfig, journal: Journal, tick: int,
    llm_client: LlmClientProtocol, why: dict[str, Any] | None = None,
) -> tuple[list[list[str]], int]:
    voters = _voters(citizens, config, tick)
    outcome = cast_votes(voters, nominees, config, llm_client)
    _journal_vote_decisions(journal, tick, outcome, nominees, config, audit=False)
    _record_ballots(why, citizens, nominees, config, tick, [d.cid for d in outcome.decisions], outcome.ballots, {}, [])
    return outcome.ballots, len(citizens) - len(voters)


def _utility_ballots(
    voters: list[Citizen], returners: list[Citizen], nominees: list[Citizen], config: PolityConfig,
    incumbent: IncumbentRecord | None, *, traced: bool,
) -> tuple[list[list[str] | None], dict[int, dict[str, list[float]]]]:
    """Each voter's utility_ballot and, when `traced` (ADR-058), the distances and scores it was made from, with those
    of the returners (ADR-051), whose coming back was decided on them."""
    traces: dict[int, dict[str, list[float]]] = {}
    cast = [
        utility_ballot(
            voter, nominees, config.vote, incumbent=incumbent,
            trace=traces.setdefault(voter.citizen_id, {}) if traced else None,
        )
        for voter in voters
    ]
    for citizen in returners if traced else []:
        scored_candidates(citizen, nominees, config.vote, incumbent, None, traces.setdefault(citizen.citizen_id, {}))
    return cast, traces


def _presidential_ballots(
    citizens: list[Citizen], nominees: list[Citizen], config: PolityConfig, journal: Journal, tick: int,
    llm_client: LlmClientProtocol | None, incumbent: IncumbentRecord | None, why: dict[str, Any] | None = None,
) -> tuple[list[list[str]], int]:
    """Every ballot the election counts, and how many voters abstained (S4.1, D2). Those who come back to vote blank
    (ADR-051, `blank_returners`) are counted with a ballot that holds the Blank alone, so a runoff counts them for no candidate (for the Blank, when it is a finalist).

    `vote.mode` "llm" on a run with a model: vote_cast casts every ballot, as before S4.1.
    Otherwise -- and always on the deterministic engine -- utility_ballot casts them
    (build_ranking's ballot while every weight is zero), and a run with a model also asks
    vote_cast for an audit sample, journaled with `audit` and not counted."""
    if llm_client is not None and config.vote.mode == "llm":
        return _llm_ballots(citizens, nominees, config, journal, tick, llm_client, why)
    voters = _voters(citizens, config, tick)
    returners = blank_returners(citizens, nominees, config, tick, incumbent)
    cast, traces = _utility_ballots(voters, returners, nominees, config, incumbent, traced=why is not None)
    sample = audit_sample(citizens, config, tick) if llm_client is not None else []
    if sample:
        assert llm_client is not None
        _journal_vote_decisions(journal, tick, cast_votes(sample, nominees, config, llm_client), nominees, config, audit=True)
    ballots = [ballot for ballot in cast if ballot is not None]
    ballots += [[BLANK_LABEL] for _ in returners]
    _record_ballots(why, citizens, nominees, config, tick, [v.citizen_id for v in voters], cast, traces, returners)
    return ballots, len(citizens) - len(ballots)


def _hold_presidential_election(
    citizens: list[Citizen],
    parties: list[Party],
    config: PolityConfig,
    journal: Journal,
    tick: int,
    llm_client: LlmClientProtocol | None,
    pending_rerun: PendingRerun | None = None,
    *,
    staggered: bool = False,
    policy: PolicyRecord | None = None,
    ballots_out: list[list[str]] | None = None,
    campaign_rng: np.random.Generator | None = None,
    agent_client: LlmClientProtocol | None = None,
    offered_out: list[str] | None = None,
) -> PendingRerun | None:
    # `agent_client`: the nominees' campaign turns when the crowd's `llm_client` is off (llm.crowd), and the whole
    # field's with campaign.outsiders (ADR-056).
    # `ballots_out` (ADR-020): when given, receives the ballots this election cast (as cast: the Blank
    # still on them when `blank_vote_enabled` is false, which only the tally drops). `offered_out`: those on
    # offer, whom a short LLM ballot can leave out.
    # `staggered` (S4.4): this election's campaign already declared, nominated and
    # positioned (_run_staggered_campaign), so its field is every citizen holding
    # Role.CANDIDATE and nothing is decided again here.
    # The outgoing president's term always ends at this tick, whether or not
    # this election produces a new winner. Without this reset a past president
    # keeps role=ELECTED/office=PRESIDENT once not immediately re-nominated, and
    # a later election leaves two citizens holding Office.PRESIDENT. A
    # re-elected incumbent is simply reset here and re-promoted below.
    # S4.1: whose record this election judges -- the holder whose term ends now, or, for a
    # rerun, the president its PendingRerun carries (the recalled one, for a snap election).
    holder = next((c for c in citizens if c.office == Office.PRESIDENT), None)
    incumbent_id = holder.citizen_id if holder is not None else (pending_rerun.incumbent_id if pending_rerun is not None else None)
    for outgoing in citizens:
        if outgoing.office == Office.PRESIDENT:
            vacate_office(outgoing)

    barred_ids = pending_rerun.barred_candidate_ids if pending_rerun is not None else frozenset()
    # Track E (2026-09-11): a rerun (pending_rerun is not None -- blank-vote
    # invalidation or a snap election) always stays atomic, on purpose --
    # see InstitutionalClock.is_presidential_declaration_tick's own
    # docstring for why staggering is a fixed-calendar-only mechanic.
    #
    # S4.4 (2026-09-13): `staggered` is the recorded fact that this cycle's campaign
    # ran, passed by _phase_presidential_election -- which only has a declared set to
    # pass when the LLM engine staggered and no rerun interrupted it. Until then it was
    # inferred from citizen roles (any Role.CANDIDATE on election day), and the proxy
    # misfired both ways (check_staggered_election_live_results.md): a standing rupture
    # candidate after an interrupted campaign suppressed party nominations entirely,
    # and a campaign that produced no candidate re-ran declaration and nomination here,
    # the decision spike staggering exists to remove.
    outsider_ids: set[int] = set()  # ADR-049: who is in the field without a party's nomination
    if staggered:
        # Declaration, nomination and positioning already ran during the campaign
        # (_consider_candidacies_llm / _nominate_and_position_llm, from run_simulation's
        # tick loop) -- running _declare_nominees again would decide and journal them a
        # second time. Every citizen holding Role.CANDIDATE -- the nominees and any
        # standing rupture candidate -- IS this election's field; the rupture merge below
        # exists only for the atomic branch, which computes nominees fresh.
        nominees = sorted((c for c in citizens if c.role == Role.CANDIDATE), key=lambda c: c.citizen_id)
    else:
        nominees = _declare_nominees(
            citizens, parties, config, journal, tick, llm_client,
            barred_candidate_ids=barred_ids, campaign_rng=campaign_rng, agent_client=agent_client,
        )
        nominee_ids = {c.citizen_id for c in nominees}
        standing_rupture_candidates = sorted(
            (c for c in citizens if c.role == Role.CANDIDATE and c.citizen_id not in nominee_ids),
            key=lambda c: c.citizen_id,
        )
        nominees = nominees + standing_rupture_candidates
        outsider_ids = {c.citizen_id for c in standing_rupture_candidates}

    if config.candidacy.outsider_president_stands and incumbent_id is not None:
        again = _sitting_outsider(citizens, nominees, incumbent_id, barred_ids, config, journal, tick)
        nominees = nominees + again
        outsider_ids |= {c.citizen_id for c in again}

    client = agent_client or llm_client
    if config.campaign.outsiders and client is not None:  # ADR-056: the field is closed, all of it campaigns
        _campaign_turns(nominees, citizens, config, journal, tick, client, campaign_rng, outsiders=outsider_ids)

    winner: Citizen | None = None
    invalidated = False
    blank_share_value: float | None = None
    all_candidate_ids: set[int] = set()
    abstained = indifferent = blank_only = returned = 0
    why: dict[str, Any] | None = {} if config.journal.reasons and nominees else None
    if nominees:
        all_candidate_ids = {c.citizen_id for c in nominees}
        judged = _judged_incumbent(citizens, incumbent_id, config, policy)
        ballots, abstained = _presidential_ballots(citizens, nominees, config, journal, tick, llm_client, judged, why)
        returned = len(blank_returners(citizens, nominees, config, tick, judged))
        indifferent = len(_voters(citizens, config, tick)) - (len(ballots) - returned)
        if ballots_out is not None:
            ballots_out[:] = ballots
        offered = [candidate_label(c) for c in nominees]
        if config.institutions.blank_vote_enabled:
            offered.append(BLANK_LABEL)
        if offered_out is not None:
            offered_out[:] = offered

        # v4 Lot 9 (§6bis.2): the deterministic-enclave threshold check --
        # no LLM, no RNG, just the ballots already built above. A forced
        # attempt (beyond reelection_max_attempts) skips the check entirely
        # and accepts whatever get_presidential_winner returns, "pour éviter
        # la boucle infinie".
        if config.institutions.blank_vote_competitive and not _is_forced_attempt(pending_rerun, config):
            blank_share_value = blank_share(ballots)
            if blank_share_value > config.institutions.blank_invalidation_threshold:
                invalidated = True

        if not invalidated:
            counted = _counted(ballots, config)
            blank_only = len(ballots) - len(counted)  # a ballot that held only the Blank counts for no one
            abstained += blank_only
            with tie_lot.recording() as draws:
                winner_label = get_presidential_winner(counted, config.institutions.presidential_method, candidates=offered)
            if why is not None:
                _record_count(why, citizens, counted, draws, config)
            if winner_label is not None and winner_label != BLANK_LABEL:
                winner_id = citizen_id_from_label(winner_label)
                winner = next(c for c in nominees if c.citizen_id == winner_id)
                winner.role = Role.ELECTED
                winner.office = Office.PRESIDENT
                _drop_attention(winner)  # the president's own weights draft the bills
                # The standing story outlives the term it was run in: a government's bill is judged at this tick's legislative vote
                winner.press_news = next((c.press_news for c in citizens if c.citizen_id == incumbent_id), None)
                winner.press_ledger = winner.press_figure = None  # a new holding: the press's term starts here (step 5c)
                # Not tick + term: the calendar resumes after a rerun, so a winner off it serves only
                # until the calendar's next election (OBS-041).
                clock = InstitutionalClock.from_config(config.institutions, config.run, config.sortition_chamber)
                winner.term_end_tick = clock.next_presidential_election(tick)
                winner.mandates_served += 1
                winner.won_as_outsider = winner_id in outsider_ids
                # Won with less than half a term left: a short term, which the limit does not count (OBS-041).
                winner.short_terms += int(2 * (winner.term_end_tick - tick) < clock.president_term_ticks)
                if config.legitimacy.enabled:
                    # Independent of config.mandate.enabled: m only needs
                    # ballots/winner_label, not pledge/deviation tracking. No
                    # new journal event here -- this same tick's
                    # legitimacy_updated (in _run_accountability_phase) records
                    # it, including mandate_strength in its own payload.
                    # Over the ballots that name a candidate: with the Blank not a choice, a Blank-only
                    # ballot stayed home (it is in `abstained`), not a ballot cast against the winner. A
                    # forced ballot ([Blank, c1, c2]) did vote, and still counts against c1's mandate.
                    winner.mandate_strength = mandate_strength(
                        ballots if config.institutions.blank_vote_enabled
                        else [ballot for ballot in ballots if any(label != BLANK_LABEL for label in ballot)],
                        winner_label,
                    )
                    winner.legitimacy_capital = initial_legitimacy(winner.mandate_strength)
                if config.street_pressure.enabled:
                    # A re-elected incumbent must not carry over a previous
                    # term's accumulated street pressure (v4 Lot 4, §7bis.4b).
                    winner.street_pressure = 0.0
                if config.petition.enabled:
                    # A re-elected incumbent must not inherit their previous
                    # term's open petition, signatures or cooldown -- the
                    # signatures were cast against a mandate that no longer
                    # exists (v4 Lot 5, §7bis.4a). A DEFEATED incumbent's stale
                    # petition state is deliberately not cleared here -- same
                    # precedent as pledged_platform/revealed_position above.
                    reset_petition_state(winner)

    # Fires unconditionally whenever winner is None -- including the
    # invalidated case, which is exactly what makes barred candidates
    # already Role.ELECTOR again by the time the next tick's (now
    # barred-aware) candidacy gates run, with no separate reset needed.
    for nominee in nominees:
        if nominee is not winner:
            nominee.role = Role.ELECTOR
            nominee.pledged_platform = None
            nominee.revealed_position = None

    if invalidated:
        new_attempt = (pending_rerun.attempt if pending_rerun is not None else 0) + 1
        barred_next = (
            (barred_ids | all_candidate_ids) if config.institutions.barred_from_immediate_rerun else frozenset()
        )
        new_pending_rerun = PendingRerun(
            attempt=new_attempt,
            next_tick=tick + config.institutions.reelection_delay_ticks,
            barred_candidate_ids=barred_next,
            incumbent_id=incumbent_id,
        )
        journal.write_event(
            tick=tick,
            event=ElectionInvalidated(
                office=Office.PRESIDENT.value,
                blank_share=blank_share_value,
                threshold=config.institutions.blank_invalidation_threshold,
                attempt=new_attempt,
                candidate_ids=sorted(all_candidate_ids),
                barred_candidate_ids=sorted(barred_next),
                next_attempt_tick=new_pending_rerun.next_tick,
                abstained_by=_abstention_causes(citizens, config, tick, indifferent=indifferent, returned=returned),
                returned_blank=returned or OMIT,
                why=why or OMIT,
            ),
            citizen_id=None,
        )
        return new_pending_rerun

    # §6bis.2: attempt/forced are additive, always both-or-neither, and gated on
    # `nominees` (not just blank_vote_competitive) -- these two keys describe the
    # invalidation check's own bookkeeping, which is meaningless when there was no
    # candidate field to measure blank_share against (nominees empty -> a
    # PendingRerun could never have been created either, so attempt/forced would
    # be a constant 0/0 carrying no information). This is what keeps a config
    # where nominees never exist a true byte-for-byte no-op even with
    # blank_vote_competitive=true, not merely a config where the mechanism
    # happens not to trigger.
    attempt, forced = OMIT, OMIT
    if config.institutions.blank_vote_competitive and nominees:
        attempt = pending_rerun.attempt if pending_rerun is not None else 0
        forced = int(_is_forced_attempt(pending_rerun, config))
    # ADR-002: election_no_winner covered two structurally different failures
    # with the same payload -- "candidates ran and Blank won the runoff" (the
    # §10.10 seed/distribution failure mode) and "no candidate existed at all"
    # (the shipped ambition_threshold making candidacy arithmetically
    # impossible). No journal this project has produced could tell them apart.
    # `reason` names the second. Conditional on `nominees` being empty,
    # deliberately: the emptiness IS the new information, so the key appears
    # exactly where it says something, and a config that fields no nominee keeps
    # the byte-for-byte no-op property election_invalidated's own comment above is
    # written to protect. Consequence accepted: journals predating this key stay
    # ambiguous -- they are already documented as non-representative
    # (uniform/seed=42, THEORY.md §10.10).
    turnout_abstained = abstained if abstained else OMIT  # S4.1: present once anyone stays home
    abstained_by = _abstention_causes(
        citizens, config, tick, indifferent=indifferent, blank_only=blank_only, returned=returned,
    ) if abstained else OMIT
    returned_blank = returned or OMIT
    outcome_event: Event = (
        Elected(
            office=Office.PRESIDENT.value, attempt=attempt, forced=forced, abstained=turnout_abstained,
            abstained_by=abstained_by, returned_blank=returned_blank, why=why or OMIT,
        )
        if winner is not None
        else ElectionNoWinner(
            office=Office.PRESIDENT.value, attempt=attempt, forced=forced,
            reason="no_candidates" if not nominees else OMIT, abstained=turnout_abstained, abstained_by=abstained_by,
            returned_blank=returned_blank, why=why or OMIT,
        )
    )
    journal.write_event(
        tick=tick,
        event=outcome_event,
        citizen_id=winner.citizen_id if winner is not None else None,
    )
    if winner is not None and config.mandate.enabled:
        # §7bis.5: journaled at election, separately from the per-tick
        # accountability phase's mandate_deviation_recorded. lame_duck is
        # written here (not just derivable at Lot 6 prompt time) so a
        # journal-only analyst can compute §6bis.1's lame_duck_deviation_delta
        # without needing president_term_limit from the run's config file.
        assert winner.pledged_platform is not None  # declare_candidacy always sets it
        journal.write_event(
            tick=tick,
            event=MandatePledgeDeclared(
                office=Office.PRESIDENT.value,
                pledged_platform=list(winner.pledged_platform),
                mandates_served=winner.mandates_served,
                lame_duck=is_term_limited(winner, config.institutions.president_term_limit),
            ),
            citizen_id=winner.citizen_id,
        )
    return None


def _record_count(
    why: dict[str, Any], citizens: list[Citizen], counted: list[list[str]], draws: list[dict[str, Any]], config: PolityConfig,
) -> None:
    """ADR-058: the second round, when a two-round count held one, and the tie lots the count drew."""
    finalists = runoff_finalists(counted) if config.institutions.presidential_method == "two_round" else None
    if finalists is not None:
        choices: dict[int, str | None] = {}
        for citizen, ballot in zip(citizens, why["ballot"]):
            if ballot is not None:
                labels = [BLANK_LABEL if cid < 0 else f"{CANDIDATE_LABEL_PREFIX}{cid}" for cid in ballot]
                counted_ballot = _counted([labels], config)
                choices[citizen.citizen_id] = runoff_choice(counted_ballot[0], finalists) if counted_ballot else None
        why["runoff"] = choice_reasons.runoff(finalists, choices, len(citizens))
    if draws:
        why["lot"] = choice_reasons.lot(draws)


def _hold_legislative_election(
    citizens: list[Citizen], parties: list[Party], config: PolityConfig, journal: Journal, tick: int,
    governing: GoverningRecord | None = None,
) -> tuple[dict[int, int], dict[int, float]]:
    votes: dict[int, float] = {party.party_id: 0.0 for party in parties}
    blank_count = 0
    voters = _voters(citizens, config, tick)
    retrospection, margin, economic = config.vote.policy_retrospection, config.vote.strategic_margin, config.vote.economic_voting
    sincere = [choose_party(voter, parties, governing, retrospection, economic) for voter in voters]
    choices = strategic_choices(
        voters, parties, sincere, margin, config.institutions.electoral_threshold, governing, retrospection, economic,
    )
    for choice in choices:
        if choice is None:
            blank_count += 1
        else:
            votes[choice] += 1.0

    raw_seats = allocate_seats(
        {str(party_id): count for party_id, count in votes.items()},
        total_seats=config.institutions.assembly_seats,
        method=config.institutions.seat_allocation,
        electoral_threshold=config.institutions.electoral_threshold,
        rng=seat_lot(config.run.seed, tick),  # a seat tie is drawn by lot, not handed to the lowest party_id
    )
    seats = {int(party_id): count for party_id, count in raw_seats.items()}

    journal.write_event(
        tick=tick,
        event=LegislativeResult(
            seats=seats,
            votes=votes,
            blank_count=blank_count,
            abstained=abstained if (abstained := len(citizens) - len(voters)) else OMIT,  # present once anyone stays home
            abstained_by=_abstention_causes(citizens, config, tick),
            **(_desertions(parties, sincere, choices) if margin > 0 else {}),
        ),
    )
    return seats, votes


def _desertions(parties: list[Party], sincere: list[int | None], choices: list[int | None]) -> dict[str, Any]:
    """ADR-024's journal fields: how many voters changed party, and the vote before they did."""
    return {
        "deserted": sum(choice != vote for choice, vote in zip(choices, sincere)),
        "sincere_votes": {party.party_id: float(sincere.count(party.party_id)) for party in parties},
    }


def _form_and_journal_coalition(
    parties: list[Party],
    seats: dict[int, int],
    votes: dict[int, float],
    config: PolityConfig,
    journal: Journal,
    tick: int,
    llm_client: LlmClientProtocol | None,
    talks: Callable[..., Any] = _run_coalition_negotiation,
    answers: Mapping[tuple[int, int], LeaderAnswer] | None = None,
    *,
    policy: Sequence[float] | None = None,
) -> list[int] | None:
    """The governing coalition formed, or None (S4.2 keeps it for legislation). `talks` are the
    party leaders' negotiation (agents.coalition), `answers` what they said in it. ADR-042: the
    agreement drawn on `policy` is journaled with it."""
    if llm_client is not None:
        return _form_and_journal_coalition_llm(
            parties, seats, votes, config, journal, tick, llm_client, talks, {} if answers is None else answers, policy=policy,
        )
    platforms = {party.party_id: party.platform for party in parties}
    coalition = form_coalition(
        platforms, seats, votes, config.parties.coalition_tiebreak, config.parties.coalition_majority_ratio
    )
    journal.write_event(tick=tick, event=_coalition_event(coalition, seats, _agreement(coalition, seats, parties, policy, config)))
    return coalition


def _form_and_journal_coalition_llm(
    parties: list[Party],
    seats: dict[int, int],
    votes: dict[int, float],
    config: PolityConfig,
    journal: Journal,
    tick: int,
    llm_client: LlmClientProtocol,
    talks: Callable[..., Any],
    answers: Mapping[tuple[int, int], LeaderAnswer],
    *,
    policy: Sequence[float] | None = None,
) -> list[int] | None:
    """v2 increment 5's LLM path: decide_coalition replaces form_coalition's
    nearest-neighbour greedy aggregation with one join/leave decision per
    seated, non-initiator party. The initiator designation, the majority
    rule, and the ordering in which willing partners are added stay
    deterministic (see assemble_coalition) -- the LLM contributes
    willingness and nothing else.

    v7 Lot 2: journals one coalition_decision per (round, responder) --
    `round` is the only additive payload key, so a pre-v7 journal reader
    that never learned about `round` still sees the exact same event shape
    it always did. The aggregate event gains `rounds_used` on
    coalition_formed, or `aborted_at_round`/`rounds_completed` on
    coalition_failed when decide_coalition caught a round >= 2 failure
    (see that function's own docstring) -- distinguishes "negotiated to a
    genuine conclusion, no majority reachable" from "negotiation cut short
    by an LLM failure", which the pre-v7 single coalition_failed shape could
    not (plan-coalition-negotiation-v7.md §4)."""
    outcome = decide_coalition(parties, seats, votes, config, llm_client, talks)
    for round_number, round_decisions in enumerate(outcome.rounds, start=1):
        round_retry_varied = outcome.rounds_retry_sampling_varied[round_number - 1]
        round_call_id = outcome.rounds_llm_call_ids[round_number - 1]
        for decision in round_decisions:
            spoken = answers.get((round_number, decision.party_id))
            leader_fields: dict[str, Any] = (
                {"leader": spoken.leader, "llm_fallback": int(spoken.fallback), **spoken.words} if spoken else {}
            )
            journal.write_event(
                tick=tick,
                citizen_id=spoken.leader if spoken else None,
                event=CoalitionDecision(
                    party_id=decision.party_id,
                    action=decision.action,
                    initiator=outcome.initiator,
                    round=round_number,
                    retry_sampling_varied=int(spoken.sampling_varied if spoken else round_retry_varied),
                    llm_call_id=spoken.call_id if spoken else round_call_id,
                    **leader_fields,
                ),
                motif=None if spoken else str(decision.motif),
                codebook_version=config.llm.codebook_version,
            )
    if outcome.aborted_at_round is not None:
        journal.write_event(
            tick=tick,
            event=CoalitionFailed(
                coalition=None,
                seats=seats,
                aborted_at_round=outcome.aborted_at_round,
                rounds_completed=len(outcome.rounds),
            ),
        )
        return None
    agreement = _agreement(outcome.coalition, seats, parties, policy, config)
    journal.write_event(tick=tick, event=_coalition_event(outcome.coalition, seats, agreement, rounds_used=len(outcome.rounds)))
    return outcome.coalition


def _response_context(holder: Citizen, config: PolityConfig, tick: int) -> ResponseContext:
    """v4 Lot 6: the single place the LAGGED street_pressure read happens
    (holder.street_pressure still holds whatever update_street_pressure
    wrote at step 3 of the PREVIOUS tick -- this function is always called
    before this tick's own step 2/3 mutations run, see
    _run_representative_responses), and the single place each ctx field's
    own gate is applied: L only under legitimacy.enabled, street only under
    street_pressure.enabled AND street_pressure.visible_to_representative
    (Lot 1 reserved that key with the comment "signal injecté au prompt
    (§3.6.5)"; this is its first reader -- turning it off is a real
    experimental arm, a representative blind to the street). A disabled
    quantity is None, never 0.0 -- see ResponseContext's own docstring."""
    legitimacy = holder.legitimacy_capital if config.legitimacy.enabled else None
    street = (
        holder.street_pressure
        if config.street_pressure.enabled and config.street_pressure.visible_to_representative
        else None
    )
    mandate_dev = 0.0
    if holder.pledged_platform is not None and holder.revealed_position is not None:
        mandate_dev = mandate_deviation(holder, config.mandate)
    return ResponseContext(
        cid=holder.citizen_id,
        legitimacy=legitimacy,
        mandate_dev=mandate_dev,
        street=street,
        lame_duck=is_term_limited(holder, config.institutions.president_term_limit),
        ticks_left=ticks_to_election(tick, holder.term_end_tick),
    )


def _can_sign(holder: Citizen, citizen: Citizen, tick: int, config: PolityConfig) -> bool:
    """v4 Lot 7: the exact expression the per-tick consulted loop already
    used inline since Lot 5, extracted purely so the frozen pre-loop read
    (_pressure_context) and the live per-citizen read inside the loop are
    provably the same expression rather than two copies that can drift --
    behavior-preserving, pinned by the existing Lot 5 tests."""
    return _sign_block(holder, citizen, tick, config) is None


def _sign_block(holder: Citizen, citizen: Citizen, tick: int, config: PolityConfig) -> str | None:
    """Why `citizen` cannot sign against `holder` now: "disengaged" or "exited" (ADR-021), "no_petition", "closed" (its
    window has run out), "already_signed", or None when they can."""
    if not citizen.engaged:
        return citizen.engagement
    if not petition_accepts_signatures(holder, tick, config.petition):
        return "no_petition" if holder.petition_open_since_tick is None else "closed"
    return "already_signed" if citizen.citizen_id in holder.petition_signers else None


def _note_blocks(
    notes: choice_reasons.WakeNotes, holder: Citizen, citizen: Citizen, tick: int, config: PolityConfig, *, barred: bool,
) -> None:
    """ADR-058: what stood between a woken citizen and the petition, signing or launching, as read just before they act."""
    if config.pressure_menu.petition_enabled:
        notes.no_sign[citizen.citizen_id] = _sign_block(holder, citizen, tick, config)
        notes.no_launch[citizen.citizen_id] = launch_block(holder, tick) or ("barred" if barred else None)


def _journal_wake(
    notes: choice_reasons.WakeNotes | None, holder: Citizen, population: int, woken: set[int], journal: Journal, tick: int,
) -> None:
    """ADR-058: the tick's wake_check. No citizen_id: the gate is the population's, not an act in the president's record."""
    if notes is not None and notes.checks:
        journal.write_event(tick=tick, citizen_id=None, event=WakeChecked(
            holder=holder.citizen_id, **notes.payload(population, sorted(woken)),
        ))


def _pressure_context(
    citizen: Citizen,
    holder: Citizen,
    gap: float,
    *,
    tick: int,
    mandate_dev: float,
    config: PolityConfig,
    can_sign: bool,
    can_launch: bool,
    neighbors_acting_by_cid: Mapping[int, float] | None = None,
) -> PressureContext:
    """v4 Lot 7: the single place dt=10's ctx and its frozen menu
    availability are built. `gap` is select_consulted's own returned
    self_gap and `mandate_dev` the deviation already computed once for
    this holder this tick -- neither is recomputed. `available` =
    menu_acts(config.pressure_menu) intersected with this citizen's frozen
    petition facts (can_sign/can_launch, themselves already live-read by
    the caller before this tick's consulted loop runs, so they describe
    the same instant every other citizen's ctx was frozen at). NO
    street_pressure and NO signature count reach this object (§7bis.9f) --
    see PressureContext's own docstring.

    `neighbors_acting_by_cid` (v6 Lot 3) is the SAME dict select_consulted's
    own caller already computed once per holder via
    accountability.neighbors_acting -- reused here, never recomputed,
    exactly the "compute once, thread the value" precedent mandate_dev/
    deviation already established. None (the default, when the graph is
    off) means the caller passes no dict at all -- PressureContext.
    neighbors_acting then stays None, never 0.0 (null means "not tracked",
    per this project's own established rule)."""
    available = set(menu_acts(config.pressure_menu))
    if not can_sign:
        available.discard(PressureAct.SIGN_PETITION)
    if not can_launch:
        available.discard(PressureAct.LAUNCH_PETITION)
    return PressureContext(
        cid=citizen.citizen_id,
        target=holder.citizen_id,
        self_gap=gap,
        mandate_dev=mandate_dev,
        ticks_to_election=ticks_to_election(tick, holder.term_end_tick),
        available=tuple(sorted(available)),
        petition_open=holder.petition_open_since_tick is not None,
        petition_expires_at_tick=(
            holder.petition_open_since_tick + config.petition.petition_lifespan_ticks
            if holder.petition_open_since_tick is not None
            else None
        ),
        already_signed=citizen.citizen_id in holder.petition_signers,
        neighbors_acting=(
            neighbors_acting_by_cid.get(citizen.citizen_id) if neighbors_acting_by_cid is not None else None
        ),
    )


def _run_reaction_to_event(
    citizens: list[Citizen],
    event_type: EventType,
    config: PolityConfig,
    journal: Journal,
    tick: int,
    llm_client: LlmClientProtocol | None,
    *,
    target: int | None,
    magnitude: float = 0.0,
) -> None:
    """v5 Lot 3's step-0 baseline, now with an LLM branch under
    config.llm.enabled (v5 Lot 4, dt=8). Population-wide: loops over the
    WHOLE `citizens` list, never `holders`. Called once per firing
    event_type from _run_accountability_phase's step 0 -- a tick where
    both scandal_fired and shock_crossed fire calls this twice, in the
    fixed scandal-then-shock order Lot 3 established, so "a tick where
    both fire stays deterministic byte for byte" continues to describe
    the LLM path too.

    No additional config.events.enabled gate (Lot 3's own precedent,
    restated): this function only ever runs inside `if exogenous.
    scandal_fired:`/`if exogenous.shock_crossed:`, both of which already
    imply events.enabled=True (config.py's own cross-field rule) -- a
    second explicit conjunct here could never disagree. Likewise no
    second config.llm.enabled conjunct beyond the one below: unlike dt=6/
    dt=10, this branch needs no section flag (mandate.enabled/
    awakening.enabled) alongside it, since events.enabled is already
    structurally guaranteed the moment this function is ever called.

    `contexts` is built HERE, before decide_reaction_to_event runs, and
    read again below AFTER it returns for the journal write -- never
    rebuilt from a citizen's (by-then-mutated) event_salience. This is
    why decide_reaction_to_event takes contexts as a caller-supplied
    mapping rather than building it internally: the journal write must
    record the SAME pre-update value the model saw, not a value re-read
    after this loop has already mutated event_salience for earlier
    citizens in citizen_id order."""
    if event_type is EventType.SCANDAL:
        grounding_motif = ReactionMotif.SCANDAL_TRUST_EROSION
    elif event_type is EventType.ECONOMIC_SHOCK:
        grounding_motif = ReactionMotif.ECONOMIC_SHOCK_REACTION
    else:
        raise ValueError(f"unhandled EventType: {event_type!r}")

    reaction_decisions: dict[int, ReactionDecision] | None = None
    reaction_fallback: dict[int, bool] = {}
    reaction_retry_varied: dict[int, bool] = {}
    reaction_call_ids: dict[int, str | None] = {}
    contexts: dict[int, ReactionContext] = {}
    if llm_client is not None:
        contexts = {c.citizen_id: ReactionContext(cid=c.citizen_id, event_salience=c.event_salience) for c in citizens}
        outcome = decide_reaction_to_event(
            citizens, contexts, event_type, config, llm_client, target=target, magnitude=magnitude
        )
        reaction_decisions = {d.cid: d for d in outcome.decisions}
        reaction_fallback = outcome.llm_fallback
        reaction_retry_varied = outcome.retry_sampling_varied
        reaction_call_ids = outcome.llm_call_ids

    for citizen in citizens:
        ctx, provenance = OMIT, OMIT
        if reaction_decisions is None:
            delta = deterministic_reaction_to_event(event_type, config.events, magnitude=magnitude)
            motif = str(grounding_motif)
        else:
            decision = reaction_decisions[citizen.citizen_id]
            delta = decision.salience_delta
            motif = str(decision.motif)
            ctx = contexts[citizen.citizen_id].to_payload()
            # Provenance, LLM path only (the deterministic path has no model decision
            # to have fallen back FROM) -- see ReactionBatchOutcome.llm_fallback.
            provenance = LlmProvenance.for_unit(reaction_fallback, reaction_retry_varied, reaction_call_ids, citizen.citizen_id)
        citizen.event_salience = update_event_salience(citizen.event_salience, delta, config.events)
        journal.write_event(
            tick=tick,
            event=ReactionToEvent(
                event_type=int(event_type),
                target=target,
                salience_delta=delta,
                magnitude=magnitude if event_type is EventType.ECONOMIC_SHOCK else OMIT,
                ctx=ctx,
                provenance=provenance,
            ),
            citizen_id=citizen.citizen_id,
            motif=motif,
            codebook_version=config.llm.codebook_version,
        )


def _run_representative_responses(
    holders: list[Citizen],
    config: PolityConfig,
    journal: Journal,
    tick: int,
    llm_client: LlmClientProtocol,
) -> None:
    """§7bis.7 step 1 + step 7 (v4 Lot 6, dt=6): the sitting representative's
    reaction to the pressure of the PREVIOUS tick, then this tick's update of
    revealed_position.

    THE ONE-TICK LAG LIVES HERE, AND IT LIVES IN THIS FUNCTION'S POSITION.
    Every ctx value is read and frozen into a ResponseContext (via
    _response_context) before the caller's per-holder loop runs, i.e.
    before this tick's select_consulted/update_street_pressure/petition
    mutations -- so holder.street_pressure still holds the value written at
    step 3 of tick t-1. §7bis.7's Note d'ordonnancement: "le représentant
    réagit donc toujours à une pression du tick précédent, jamais
    simultanément -- ce décalage d'un tick évite une boucle de rétroaction
    instantanée non résoluble". Moving this call below the per-holder loop
    would silently break that.

    ctx.mandate_dev is the PRE-decision deviation (what the representative
    knows when deciding); the caller's own mandate_deviation call, later in
    _run_accountability_phase's per-holder loop, measures the POST-decision
    one and journals it -- two different numbers on purpose, and the pair
    is §6bis.1's lame-duck experiment.

    No deterministic fallback function exists for this gate being off: with
    config.llm.enabled false, nothing in the codebase can ever diverge
    revealed_position from pledged_platform (declare_candidacy pins them
    equal, and only decide_representative_response/decide_campaign_positioning
    ever touch either afterwards), so "no delta, stance=silence" is already
    true by construction -- the absence of this call IS the fallback.

    payload["unified_deviation"] (v6b, production-wiring lot) is
    unified_mandate_deviation computed at the SAME instant as ctx.mandate_dev
    -- same pre-decision pass, before decide_representative_response runs and
    before revealed_position is overwritten -- differing from ctx.mandate_dev
    only in weighting basis (full issue_priorities vs top-k). Deliberately
    NOT placed post-decision like chamber_deviation's own payload key:
    representative_response already has a pre-decision comparator
    (ctx.mandate_dev) to stay paired with, and pairing a post-decision
    unified figure next to a pre-decision top-k one would silently introduce
    a one-tick lag between the two series -- the exact class of misread this
    key exists to prevent. Deliberately NOT inside ctx either: ctx is shared
    verbatim by the user-prompt builder and this journal write so "the ctx
    an analyst reads is provably the ctx the model saw" stays true --
    unified_deviation is never shown to the model."""
    # pledged_platform/revealed_position are always written together (declare_candidacy,
    # this function's own overwrite below, the loser-reset in _hold_presidential_election)
    # -- checking one implies the other, so filtering on just one is exact, not a shortcut.
    respondents = [h for h in holders if h.pledged_platform is not None]
    if not respondents:
        return
    contexts = {h.citizen_id: _response_context(h, config, tick) for h in respondents}
    outcome = decide_representative_response(respondents, contexts, config, llm_client)
    decisions = {d.cid: d for d in outcome.decisions}
    for holder in respondents:
        decision = decisions[holder.citizen_id]
        base = holder.revealed_position
        assert base is not None  # guaranteed by the respondents filter above
        # unified_mandate_deviation reads holder.revealed_position -- computed HERE,
        # before the overwrite below, so it lands at the same pre-decision instant as
        # `base`/ctx.mandate_dev (see this function's own docstring).
        unified_deviation = unified_mandate_deviation(holder)
        holder.revealed_position = outcome.positions[holder.citizen_id]
        # Provenance: a fallback silence and a real one are otherwise
        # identical here -- see ResponseBatchOutcome.llm_fallback.
        journal.write_event(
            tick=tick,
            event=RepresentativeResponse(
                office=Office.PRESIDENT.value,
                stance=decision.stance,
                shifts=[{"dimension": s.dimension, "delta": s.delta} for s in decision.shifts],
                ctx=contexts[holder.citizen_id].to_payload(),
                unified_deviation=unified_deviation,
                provenance=LlmProvenance.for_unit(outcome.llm_fallback, outcome.retry_sampling_varied, outcome.llm_call_ids, holder.citizen_id),
            ),
            citizen_id=holder.citizen_id,
            motif=str(decision.motif),
            codebook_version=config.llm.codebook_version,
        )
        _journal_clamped_dimensions(
            journal, tick=tick, citizen_id=holder.citizen_id, decision_event="representative_response",
            base=base, shifts=decision.shifts, result=holder.revealed_position,
        )


def _run_sortition_rotation(
    citizens: list[Citizen], config: PolityConfig, journal: Journal, tick: int, rng: np.random.Generator,
) -> None:
    """v6b Lot 2 (§6bis.3): whole-chamber rotation. Called from the tick
    loop AFTER both election blocks -- at the shipped defaults,
    sortition_term_ticks=4 divides evenly into president_term_ticks=16,
    assembly_term_ticks=16 and assembly_offset_ticks=8, so every
    presidential AND legislative election tick is ALSO a rotation tick
    (confirmed by direct calculation, not an edge case). Running this after
    both election blocks means the eligible pool reflects that SAME tick's
    own finalized office holder -- a newly-elected president is correctly
    excluded from the same-tick sortition draw, mirroring why
    _run_accountability_phase itself already runs last.

    Vacates every currently-seated member BEFORE drawing (select_sortition_
    chamber's own pool computation assumes nobody is currently seated).
    `vacated` in the journal payload is the pre-vacate roster, so one event
    carries the full transition (mirrors recalled/election_invalidated's
    own "one event, full transition" register)."""
    vacated = sorted(c.citizen_id for c in citizens if c.sortition_seat_until_tick is not None)
    for citizen in citizens:
        if citizen.sortition_seat_until_tick is not None:
            citizen.sortition_seat_until_tick = None

    drawn, relaxed = select_sortition_chamber(citizens, config.sortition_chamber, rng)
    by_id = {c.citizen_id: c for c in citizens}
    for cid in drawn:
        member = by_id[cid]
        member.sortition_seat_until_tick = tick + config.sortition_chamber.term_years * config.run.ticks_per_year
        member.sortition_terms_served += 1
        # v6b Lot 3 (§6bis.3): fresh start each term -- a redrawn member
        # (Lot 2's relaxed-pool fallback) must not inherit a previous,
        # unrelated term's own drift.
        member.chamber_position = member.issue_positions

    journal.write_event(
        tick=tick,
        event=SortitionRotation(
            seated=drawn,
            vacated=vacated,
            pool_relaxed=int(relaxed),
        ),
    )


def _run_chamber_deliberation(
    citizens: list[Citizen], config: PolityConfig, journal: Journal, tick: int,
    llm_client: LlmClientProtocol | None,
) -> None:
    """v6b Lot 3 (§6bis.3, dt=11): dispatched directly from the tick loop,
    NEVER nested inside _run_accountability_phase. That function's own
    early-return guard (`if not (mandate.enabled or legitimacy.enabled or
    awakening.enabled): return {}`) has no sortition_chamber.enabled
    disjunct and was never going to get one -- the chamber is
    architecturally independent of the presidency's own accountability
    loop (no officeholder, no écart(t), no legitimacy reaches it, per
    §6bis.3's own insulation requirement). Runs every tick the chamber is
    enabled, not just rotation ticks -- mirrors dt=6's own "every tick, not
    just an election tick" cadence, the cleanest comparison against the
    president's own per-tick representative_response.

    No deterministic fallback function exists for llm.enabled=False:
    chamber_position is pinned to issue_positions at seating time
    (_run_sortition_rotation) and nothing else in the codebase ever
    touches it without this call, so "no delta" is already true by
    construction -- the absence of this call IS the fallback, exactly
    _run_representative_responses's own precedent for dt=6.

    v6b Lot 4: the journal payload's own "chamber_deviation" key is the
    POST-decision value (accountability.chamber_deviation, computed AFTER
    chamber_position is updated below) -- the direct structural analogue
    of mandate_deviation_recorded, added for Lot 4's own elected-vs-
    sortition acceptance comparison. Never shown to the model itself:
    ChamberContext stays exactly as minimal as Lot 3 shipped it (one
    field, ticks_left) -- this is a post-hoc analysis value only, unlike
    dt=6's own ctx.mandate_dev, which is genuinely pre-decision
    information the model sees."""
    if llm_client is None:
        return
    members = current_sortition_members(citizens)
    if not members:
        return
    contexts: dict[int, ChamberContext] = {}
    for m in members:
        assert m.sortition_seat_until_tick is not None  # guaranteed by current_sortition_members's own filter
        contexts[m.citizen_id] = ChamberContext(cid=m.citizen_id, ticks_left=m.sortition_seat_until_tick - tick)
    outcome = decide_chamber_deliberation(members, contexts, config, llm_client)
    decisions = {d.cid: d for d in outcome.decisions}
    for member in members:
        decision = decisions[member.citizen_id]
        base = member.chamber_position
        assert base is not None  # guaranteed by _run_sortition_rotation's own seating loop
        member.chamber_position = outcome.positions[member.citizen_id]
        # decide_chamber_deliberation's own motif_corrected marker: true iff this
        # decision arrived as motif=702 (DELIBERATIVE_SHIFT) with empty shifts -- an
        # incoherent pairing under this schema's own stated intent, corrected to 701
        # (what shifts=[] actually means) rather than rejected, since motif has zero
        # effect on chamber_deviation/simulation behavior. Journaled explicitly so a
        # future reader cannot mistake a corrected label for a first-hand 701.
        # Same §3.7.1 booleans-as-0/1 convention as vote_cast's own journal payload
        # (see that call site's own comment) -- added 2026-09-08 alongside
        # decide_chamber_deliberation's own retry_temperature/deterministic fallback,
        # after a real Phase 7 run crashed with neither in place. Mutually exclusive
        # per cid: retry_sampling_varied marks a genuine, temperature-varied recovery;
        # llm_fallback marks the model path being exhausted entirely (sincere, no
        # shift) instead of aborting the run.
        journal.write_event(
            tick=tick,
            event=ChamberDeliberation(
                shifts=[{"dimension": s.dimension, "delta": s.delta} for s in decision.shifts],
                ctx=contexts[member.citizen_id].to_payload(),
                chamber_deviation=chamber_deviation(member),
                motif_corrected=int(outcome.motif_corrected.get(member.citizen_id, False)),
                provenance=LlmProvenance.for_unit(outcome.llm_fallback, outcome.retry_sampling_varied, outcome.llm_call_ids, member.citizen_id),
            ),
            citizen_id=member.citizen_id,
            motif=str(decision.motif),
            codebook_version=config.llm.codebook_version,
        )
        _journal_clamped_dimensions(
            journal, tick=tick, citizen_id=member.citizen_id, decision_event="chamber_deliberation",
            base=base, shifts=decision.shifts, result=member.chamber_position,
        )


def _run_accountability_phase(
    citizens: list[Citizen],
    config: PolityConfig,
    journal: Journal,
    tick: int,
    llm_client: LlmClientProtocol | None = None,
    exogenous: ExogenousEventsOutcome | None = None,
    graph: SocialGraph | None = None,
    mobilized_last_tick: Mapping[int, int] | None = None,
    policy: PolicyRecord | None = None,
    chosen: Mapping[int, PressureAct] | None = None,
    launch_barred: frozenset[int] = frozenset(),
    agent_client: LlmClientProtocol | None = None,
) -> Mapping[int, int]:
    """v4 Lots 2-6, v5 Lots 3-4 -- §7bis.7's full per-tick sequence: step 0
    (v5 Lot 3/4, §8: population-wide reaction_to_event, LLM-driven under
    config.llm.enabled since Lot 4, deterministic otherwise, before
    anything officeholder-scoped) -> step 1 (representative_response +
    mandate_deviation, measurement) -> step 2 (awaken -> pressure_action)
    -> step 3 (aggregate pressure) -> step 4 (update L(t)) -> step 5
    (petition threshold) -> step 6 (hard floor). Step 7 (the
    representative's own one-tick-delayed reading of street_pressure) is
    what step 1's representative_response call consumes on the FOLLOWING
    tick -- see _run_representative_responses's own docstring for exactly
    how the lag is structural, not incidental.

    `exogenous` is additive (default None) so every pre-v5-Lot-3 direct
    call to this function is unaffected -- None is silently equivalent to
    "nothing fired this tick" (see step 0's own guard below). The real
    tick loop always supplies a genuine ExogenousEventsOutcome, firing or
    not; only direct-call unit tests that don't care about step 0 rely on
    the default.

    Called last in the tick body, after both election blocks, so a
    same-tick newly-elected president's mandate_pledge_declared/L0 are
    already on record before this phase runs for them -- frozen
    journal-byte ordering: reaction_to_event (v5 Lot 3, population-wide,
    ascending citizen_id, scandal branch before economic-shock branch) ->
    representative_response (all holders, ascending citizen_id) -> then,
    per holder: mandate_deviation_recorded (if any) ->
    [pressure_action, then petition_launched|petition_signed if that
    citizen's act produced one] x N (ascending citizen_id) ->
    legitimacy_updated -> [confidence_vote_triggered +
    confidence_vote_result] | petition_expired (mutually exclusive) ->
    with legitimacy.floor_calls_vote (ADR-025), a second [confidence_vote_triggered
    (cause legitimacy_floor) + confidence_vote_result] when the floor trips and no
    vote was lost this tick -- it can follow a petition_expired ->
    recalled (if any). representative_response events are PREPENDED to the
    tick's block, never interleaved with the rest -- this is what keeps the
    Lot 3/4/5 ordering contract intact byte-for-byte whenever this lot's
    own gate (config.llm.enabled and config.mandate.enabled) is off. The
    petition-lifecycle events are interleaved immediately after their own
    citizen's pressure_action -- they describe the same atomic act by the
    same citizen, same adjacency _declare_nominees_llm already uses for
    candidacy_considered -> candidacy_declared. street_pressure(t) and
    petition_pressure(t), both computed at step 3, feed écart(t) at the
    SAME tick; only the representative's own reading of street_pressure is
    deferred a tick.

    config.mandate.enabled, config.legitimacy.enabled and
    config.awakening.enabled are independent toggles (Lot 1's cross-field
    rules only require pressure levers to imply legitimacy.enabled AND, as
    of Lot 4, awakening.enabled) -- gated separately below.
    mandate_deviation is measured whenever either mandate.enabled OR a
    nonzero passive_erosion_weight could consume it, even if mandate.enabled
    alone is false: only the mandate_deviation_recorded *journal write*
    stays gated on mandate.enabled, so a configured erosion term is never
    silently zeroed just because pledge/deviation tracking itself is off.
    mandate_deviation_recorded's own "unified_deviation" key (v6b,
    production-wiring lot) is a SECOND-ORDER-CENSORED view of
    unified_mandate_deviation: the write itself is still gated on the
    TOP-K-scoped `deviation` crossing deviation_log_threshold, not on the
    unified value's own magnitude -- on a term where top-k reads 0.0
    throughout (the exact case that motivated this lot), this event never
    fires and the unified series has no representation here either.
    representative_response's own uncensored "unified_deviation" (every
    presided tick) is therefore the primary series; this one is a
    symmetric secondary, kept structurally consistent with `deviation`'s
    own censoring rather than given a threshold of its own.
    The `can_sign`/`can_launch` facts passed into deterministic_pressure_action
    are computed unconditionally (they are False by construction on default
    state) -- menu.petition_enabled inside that function is the single
    authoritative gate, not a second one that could disagree.

    Step 5/6 same-tick collision (§7bis.7: the floor wins on priority; with
    legitimacy.floor_calls_vote the floor no longer recalls, so a recall is always
    a lost vote's, trigger confidence_vote -- ADR-025):
    `floor_fires` is captured immediately after legitimacy_updated, BEFORE
    step 5 runs -- step 5 then always runs in full (never short-circuited),
    so confidence_vote_triggered/confidence_vote_result are never silently
    dropped on the exact ticks where citizen pressure is most intense. The
    priority is therefore about ATTRIBUTION (which trigger the recalled
    event names), not about which mechanism physically fires -- the office
    is vacated exactly once either way. There is no recall cooldown: after
    vacate_office, current_office_holders returns nothing for that office, so a
    repeat recall isn't representable until a new president exists at the next
    scheduled election.

    `graph`/`mobilized_last_tick` are v6 Lot 3 additions (§5/§7bis.9c),
    both additive with None-safe defaults so every pre-v6-Lot-3 direct call
    keeps compiling and behaving identically. Returns a FRESH
    `Mapping[int, int]` (citizen_id -> target citizen_id) built from this
    tick's own APPLIED MOBILIZE decisions -- a full replace, never merged
    with the incoming `mobilized_last_tick`, so it always reflects exactly
    one completed tick for the caller to thread into the next tick's own
    call (the same one-tick-lag contract accountability.neighbors_acting's
    own docstring describes). The early-return path returns `{}`: when
    every accountability mechanic is off, nothing this tick could have
    mobilized either.

    `chosen` (ADR-047): the act each stakeholder chose in their turn, NOTHING included. It replaces the rule's or
    the crowd's decision for a stakeholder the gate consulted, and is applied after the consulted citizens for one
    it did not (unless it is NOTHING), through the same live reconciliation (applicable_pressure_act) and
    journaling. An act from a citizen who has left is dropped; a disengaged one's stands, and _can_sign refuses their
    signature as it does the crowd's. A stakeholder in `launch_barred` cannot launch: their sign stays a sign."""
    if not (config.mandate.enabled or config.legitimacy.enabled or config.awakening.enabled):
        return {}
    term_ticks = config.institutions.president_term_years * config.run.ticks_per_year
    holders = current_office_holders(citizens, Office.PRESIDENT)  # built once, as before
    new_mobilized: dict[int, int] = {}  # v6 Lot 3: this tick's own applied MOBILIZE decisions
    # v5 Lot 3/4 (§8) -- step 0, before step 1: population-wide, never
    # officeholder-scoped (dt=8 is not select_consulted-gated), so
    # _run_reaction_to_event loops over `citizens`, not `holders`, and
    # needs nothing `holders` produces. Fixed processing order -- scandal
    # branch before economic-shock branch -- mirrors _run_exogenous_events's
    # own fixed draw order, so a tick where both fire stays deterministic
    # byte for byte (LLM-decided or not). Deterministic-path payload shape
    # is asymmetric per event_type, mirroring scandal_occurred/
    # economic_shock_tick's own asymmetric raw payloads (Lot 2): SCANDAL
    # carries `target`, no `magnitude`; ECONOMIC_SHOCK carries `magnitude`,
    # target is always null (systemic, no single object). Both journal
    # motif=401/402 unconditionally even without an LLM (deliberate
    # divergence from pressure_action's own deterministic branch, which
    # leaves motif=None): unlike an LLM's stated reason, these motifs
    # encode WHICH generator fired, a fact already certain either way.
    if exogenous is not None:
        if exogenous.scandal_fired:
            _run_reaction_to_event(
                citizens, EventType.SCANDAL, config, journal, tick, llm_client, target=exogenous.scandal_target
            )
        if exogenous.shock_crossed:
            _run_reaction_to_event(
                citizens, EventType.ECONOMIC_SHOCK, config, journal, tick, llm_client,
                target=None, magnitude=exogenous.economy_x,
            )
    if llm_client is not None and config.mandate.enabled and not config.agents.president:  # §7bis.7 step 1 (v4 Lot 6)
        _run_representative_responses(holders, config, journal, tick, llm_client)
    for holder in holders:
        deviation: float | None = None
        unified: float | None = None
        if (
            (config.mandate.enabled or config.legitimacy.passive_erosion_weight > 0.0)
            and holder.pledged_platform is not None
            and holder.revealed_position is not None
        ):
            deviation = mandate_deviation(holder, config.mandate)
            unified = unified_mandate_deviation(holder)
        if config.mandate.enabled and deviation is not None and deviation > config.mandate.deviation_log_threshold:
            # provably non-None wherever this write runs: assigned in
            # the same guarded block as `deviation`, immediately above
            journal.write_event(
                tick=tick,
                event=MandateDeviationRecorded(
                    office=Office.PRESIDENT.value,
                    deviation=deviation,
                    unified_deviation=unified,
                ),
                citizen_id=holder.citizen_id,
            )

        if config.vote.press_reach > 0:  # ADR-046: the press's story of the tick, journaled so the gap series is whole
            live_gap = _live_gap(holder, config)
            story_id = journal.write_event(
                tick=tick, citizen_id=holder.citizen_id,
                event=PressStory(
                    office=Office.PRESIDENT.value, gap=live_gap,
                    readers=sum(reads_press(config.run.seed, c.citizen_id, config.vote.press_reach) for c in citizens),
                ),
            )
            if config.vote.press_journalist and agent_client is not None:  # step 5c: an agent's call, so the agents' model, whether or not llm.crowd
                _journal_press_choice(holder, config, journal, tick, agent_client, gap=live_gap, event_id=story_id)

        if config.awakening.enabled:
            # v6 Lot 3 (§5): computed once per holder, over the WHOLE
            # population -- select_consulted needs every candidate
            # citizen's own fraction, not just the eventually-consulted
            # cohort's. {} whenever graph is None (no social graph), which
            # neighbors_acting_by_cid.get(..., 0.0) below treats identically
            # to "no contagion signal".
            neighbors_acting_by_cid: dict[int, float] = (
                compute_neighbors_acting(citizens, holder.citizen_id, graph, mobilized_last_tick or {})
                if graph is not None
                else {}
            )
            notes = choice_reasons.WakeNotes() if config.journal.reasons else None
            consulted = select_consulted(
                citizens,
                holder,
                tick=tick,
                term_ticks=term_ticks,
                mandate_dev=deviation or 0.0,
                awakening=config.awakening,
                neighbors_acting=neighbors_acting_by_cid,
                emotions=config.emotions,
                checks=None if notes is None else notes.checks,
            )
            decisions: dict[int, PressureDecision] | None = None
            pressure_fallback: dict[int, bool] = {}
            pressure_retry_varied: dict[int, bool] = {}
            pressure_call_ids: dict[int, str | None] = {}
            contexts: dict[int, PressureContext] = {}
            if llm_client is not None and consulted:  # §7bis.7 step 2 (v4 Lot 7)
                contexts = {
                    citizen.citizen_id: _pressure_context(
                        citizen,
                        holder,
                        gap,
                        tick=tick,
                        mandate_dev=deviation or 0.0,
                        config=config,
                        can_sign=_can_sign(holder, citizen, tick, config),
                        can_launch=petition_is_launchable(holder, tick),
                        neighbors_acting_by_cid=neighbors_acting_by_cid if graph is not None else None,
                    )
                    for citizen, gap in consulted  # ALL frozen before any act applies
                }
                outcome = decide_pressure_actions([c for c, _ in consulted], contexts, config, llm_client)
                decisions = {d.cid: d for d in outcome.decisions}
                pressure_fallback = outcome.llm_fallback
                pressure_retry_varied = outcome.retry_sampling_varied
                pressure_call_ids = outcome.llm_call_ids
            participants = 0
            chosen_acts = {
                cid: act for cid, act in (chosen or {}).items()
                if citizens[cid].engagement != EXITED and cid != holder.citizen_id
            }
            consulted_ids = {citizen.citizen_id for citizen, _ in consulted}
            unconsulted = [
                (citizens[cid], 0.0) for cid, act in sorted(chosen_acts.items())
                if cid not in consulted_ids and act is not PressureAct.NOTHING
            ]
            for citizen, gap in [*consulted, *unconsulted]:
                can_sign = _can_sign(holder, citizen, tick, config)  # LIVE, re-read per citizen
                can_launch = petition_is_launchable(holder, tick)  # LIVE, re-read per citizen
                motif: str | None = None
                if notes is not None and citizen.citizen_id in consulted_ids:
                    _note_blocks(notes, holder, citizen, tick, config, barred=citizen.citizen_id in launch_barred)
                if citizen.citizen_id in chosen_acts:  # ADR-047: the stakeholder's own choice
                    decided = chosen_acts[citizen.citizen_id]
                    menu = config.pressure_menu
                    offered = menu.mobilization_enabled if decided is PressureAct.MOBILIZE else menu.petition_enabled
                    act = applicable_pressure_act(
                        decided, can_sign=can_sign, can_launch=can_launch and citizen.citizen_id not in launch_barred,
                    ) if offered else PressureAct.NOTHING
                    pressure_ctx, pressure_provenance = OMIT, OMIT
                elif decisions is None:
                    scale = tolerance_scale(citizen, config.emotions)
                    decided = deterministic_pressure_action(
                        citizen, gap, config.pressure_menu, can_sign=can_sign, can_launch=can_launch,
                        tolerance_scale=scale,
                    )
                    if notes is not None:
                        notes.limits[citizen.citizen_id] = (citizen.blank_threshold, scale)
                    act = decided
                    pressure_ctx, pressure_provenance = OMIT, OMIT
                else:
                    decision = decisions[citizen.citizen_id]
                    decided = PressureAct(decision.act)
                    act = applicable_pressure_act(decided, can_sign=can_sign, can_launch=can_launch)
                    # Track C3 fix (2026-09-11): merges dt=10's shipped
                    # calibration signal(s) in via the SAME function
                    # decide_pressure_actions itself calls to build the
                    # prompt -- to_payload() alone used to under-report
                    # what the model actually saw (blank_threshold was
                    # sent but never journaled).
                    pressure_ctx = {**contexts[citizen.citizen_id].to_payload(), **pressure_shipped_signal_values(citizen)}
                    # Provenance, LLM path only -- see PressureBatch
                    # Outcome.llm_fallback for why the §11.4 palier's own
                    # comparison depends on being able to exclude these.
                    pressure_provenance = LlmProvenance.for_unit(
                        pressure_fallback, pressure_retry_varied, pressure_call_ids, citizen.citizen_id,
                    )
                    motif = str(decision.motif)
                if act is PressureAct.MOBILIZE:
                    participants += 1
                    new_mobilized[citizen.citizen_id] = holder.citizen_id  # v6 Lot 3: for NEXT tick's own read
                journal.write_event(
                    tick=tick,
                    event=PressureAction(
                        target=holder.citizen_id, act=int(decided), ctx=pressure_ctx, provenance=pressure_provenance,
                    ),
                    citizen_id=citizen.citizen_id,
                    motif=motif,
                    codebook_version=config.llm.codebook_version if motif else "",
                )
                if act is PressureAct.LAUNCH_PETITION:
                    launch_petition(holder, citizen, tick)
                    journal.write_event(
                        tick=tick,
                        event=PetitionLaunched(
                            target=holder.citizen_id,
                            signatures=len(holder.petition_signers),
                            signed_ratio=petition_pressure(holder, config.run.population_size),
                            expires_at_tick=tick + config.petition.petition_lifespan_ticks,
                        ),
                        citizen_id=citizen.citizen_id,
                    )
                elif act is PressureAct.SIGN_PETITION:
                    sign_petition(holder, citizen)
                    journal.write_event(
                        tick=tick,
                        event=PetitionSigned(
                            target=holder.citizen_id,
                            signatures=len(holder.petition_signers),
                            signed_ratio=petition_pressure(holder, config.run.population_size),
                        ),
                        citizen_id=citizen.citizen_id,
                    )
            _journal_wake(notes, holder, len(citizens), consulted_ids, journal, tick)
            if config.street_pressure.enabled:
                holder.street_pressure = update_street_pressure(
                    holder.street_pressure,
                    mobilization_rate(participants, config.run.population_size),
                    config.street_pressure,
                )

        if not config.legitimacy.enabled:
            continue
        ecart = compose_ecart(
            petition_pressure(holder, config.run.population_size),
            holder.street_pressure,
            deviation or 0.0,
            petition_weight=config.petition.weight_in_ecart,
            street_weight=config.street_pressure.weight_in_ecart,
            passive_erosion_weight=config.legitimacy.passive_erosion_weight,
        )
        approval_share = None
        if config.vote.blame_discount:  # the config refuses it without approval_weight
            approval_share = _record_approvers(citizens, holder, config, policy)
        elif config.legitimacy.approval_weight > 0:
            approval_share = _approval(citizens, holder, config, policy)
        holder.legitimacy_capital = update_legitimacy(
            holder.legitimacy_capital,
            support_strength(holder.mandate_strength, approval_share, config.legitimacy),
            ecart,
            config.legitimacy,
        )
        journal.write_event(
            tick=tick,
            event=LegitimacyUpdated(
                office=Office.PRESIDENT.value,
                legitimacy=holder.legitimacy_capital,
                mandate_strength=holder.mandate_strength,
                ecart=ecart,
                approval=OMIT if approval_share is None else approval_share,
            ),
            citizen_id=holder.citizen_id,
        )
        floor_fires = crosses_floor(holder.legitimacy_capital, config.legitimacy)

        lost_confidence = False
        if holder.petition_open_since_tick is not None:  # step 5
            ratio = petition_pressure(holder, config.run.population_size)
            voters = _voters(citizens, config, tick)
            # With no one left to vote (every citizen has given up) the vote is not held, and the
            # petition runs on until it expires: confidence_keep_ratio has no meaning over no ballots.
            if ratio >= config.petition.signature_threshold and voters:
                trigger = ConfidenceVoteTriggered(
                    office=Office.PRESIDENT.value, opened_at_tick=holder.petition_open_since_tick,
                    signatures=len(holder.petition_signers), signed_ratio=ratio,
                )
                retained = _confidence_vote(holder, voters, trigger, config, journal, tick, floor_fires=floor_fires)
                # A won vote vetoes a same-tick floor trip: the floor arbitrates between two
                # triggers, never against a result (2026-09-11, see _confidence_vote).
                floor_fires = floor_fires and not retained
                resolve_petition(holder, tick, config.petition)
                lost_confidence = not retained
            elif petition_has_expired(holder, tick, config.petition):
                journal.write_event(
                    tick=tick,
                    event=PetitionExpired(
                        office=Office.PRESIDENT.value,
                        opened_at_tick=holder.petition_open_since_tick,
                        signatures=len(holder.petition_signers),
                        signed_ratio=ratio,
                        signature_threshold=config.petition.signature_threshold,
                    ),
                    citizen_id=holder.citizen_id,
                )
                resolve_petition(holder, tick, config.petition)

        irregular = is_irregular(holder, config.institutions.president_term_limit)
        if floor_fires and config.legitimacy.floor_calls_vote:  # ADR-025: the floor calls a vote; a majority recalls
            floor_fires, voters = False, _voters(citizens, config, tick)
            # A vote this tick already lost recalls by itself; with no one left to vote, no majority is against;
            # a president who stayed (ADR-022) cannot be recalled, so no vote is put.
            if voters and not lost_confidence and not irregular:
                trigger = ConfidenceVoteTriggered(office=Office.PRESIDENT.value, cause="legitimacy_floor")
                retained = _confidence_vote(holder, voters, trigger, config, journal, tick, floor_fires=False)
                lost_confidence = not retained
                if retained:  # the majority it demonstrated restores legitimacy, as an election's mandate sets it
                    holder.legitimacy_capital = initial_legitimacy(holder.mandate_strength)

        if irregular:  # ADR-022: no recall of a president who stayed
            floor_fires = lost_confidence = False

        if floor_fires:  # step 6, floor wins the attribution
            journal.write_event(
                tick=tick,
                event=Recalled(
                    office=Office.PRESIDENT.value,
                    legitimacy=holder.legitimacy_capital,
                    recall_floor=config.legitimacy.recall_floor,
                    trigger="legitimacy_floor",
                ),
                citizen_id=holder.citizen_id,
            )
            vacate_office(holder)
        elif lost_confidence:
            journal.write_event(
                tick=tick,
                event=Recalled(
                    office=Office.PRESIDENT.value,
                    legitimacy=holder.legitimacy_capital,
                    recall_floor=config.legitimacy.recall_floor,
                    trigger="confidence_vote",
                ),
                citizen_id=holder.citizen_id,
            )
            vacate_office(holder)

    return new_mobilized
