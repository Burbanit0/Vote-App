"""ADR-058: `journal.reasons` adds what each choice was made from to the journal, and nothing else changes."""
from __future__ import annotations

import dataclasses
import json
from collections import Counter
from pathlib import Path
from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st

from api.domain.polity import choice_reasons
from api.domain.polity.ballot_and_aggregation import get_presidential_winner, runoff_choice, runoff_finalists
from api.domain.polity.checkpoint import config_hash
from api.domain.polity.config import PolityConfig
from api.domain.polity.profiles import flagship_config
from api.domain.polity.run_digest import institutional_timeline
from api.domain.polity.run_explorer import _role_in
from api.domain.polity.run_polity_simulation import _note_blocks, _record_count, run_simulation
from api.domain.polity.simple_rules import BLANK_LABEL, CANDIDATE_LABEL_PREFIX, citizen_id_from_label
from api.domain.polity.viz_export import export_institutional
from api.engine.utils import tie_lot
from api.tests.polity_golden import RecordingClient, golden_config
from api.tests.test_polity_accountability import _citizen
from api.tests.test_polity_agents import _AgentFakeClient, _agent_run_config
from api.tests.test_polity_run_simulation import _ElectingFakeLlmClient

Events = list[dict[str, Any]]


def _reasons(config: PolityConfig) -> PolityConfig:
    return dataclasses.replace(config, journal=dataclasses.replace(config.journal, reasons=True))


def _events(journal: Path) -> Events:
    return [json.loads(line) for line in journal.read_text(encoding="utf-8").splitlines()]


def _without_reasons(events: Events) -> Events:
    """The journal as a run with the setting off writes it: the extra event and keys gone, event ids closed up."""
    ids: dict[int, int] = {}
    kept: Events = []
    for event in events:
        if event["event_type"] == "wake_check":
            continue
        ids[event["event_id"]] = len(kept)
        payload = {k: v for k, v in event["payload"].items() if k != "why"}
        if "story_event_id" in payload:
            payload["story_event_id"] = ids[payload["story_event_id"]]
        kept.append({**event, "event_id": len(kept), "payload": payload})
    return kept


def _rule_config(output_dir: Path) -> PolityConfig:
    return flagship_config(
        engine="deterministic", years=30, population=100, seats=15, seed=42, output_dir=output_dir, max_batch_replays=1,
        provider=None, workers=1, profile="scenario",
    )


@pytest.fixture(scope="module")
def rule_runs(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Path]:
    off = run_simulation(_rule_config(tmp_path_factory.mktemp("off")), run_id="run")
    on = run_simulation(_reasons(_rule_config(tmp_path_factory.mktemp("on"))), run_id="run")
    return off, on


def test_off_by_default_and_on_only_adds_to_the_journal(rule_runs: tuple[Path, Path]) -> None:
    off, on = (_events(journal) for journal in rule_runs)
    assert not [e for e in off if e["event_type"] == "wake_check" or "why" in e["payload"]]
    assert _without_reasons(on) == off
    snapshots = [journal.with_name("snapshots.jsonl").read_bytes() for journal in rule_runs]
    assert snapshots[0] == snapshots[1]


def test_the_runner_flag_turns_it_on(tmp_path: Path) -> None:
    config = flagship_config(
        engine="deterministic", years=8, population=100, seats=15, seed=1, output_dir=tmp_path, max_batch_replays=1,
        provider=None, workers=1, profile="scenario", reasons=True,
    )
    assert config.journal.reasons


def test_without_petitions_nobody_is_told_why_they_could_not_sign(tmp_path: Path) -> None:
    config = golden_config(tmp_path, llm=False)
    config = dataclasses.replace(
        config, petition=dataclasses.replace(config.petition, enabled=False),
        pressure_menu=dataclasses.replace(config.pressure_menu, petition_enabled=False),
    )
    checks = _by_type(_events(run_simulation(_reasons(config), run_id="run")), "wake_check")
    assert any(e["payload"]["woken"] for e in checks)
    assert not [e for e in checks if "no_sign" in e["payload"] or "no_launch" in e["payload"]]


def test_the_setting_moves_the_config_hash_only_when_on(tmp_path: Path) -> None:
    config = _rule_config(tmp_path)
    assert not config.journal.reasons
    assert config_hash(_reasons(config)) != config_hash(config)  # a resume cannot drop the notes half way


@pytest.mark.parametrize("mode", ["utility", "llm"])
def test_a_model_run_asks_the_same_things_with_reasons_on(tmp_path: Path, mode: str) -> None:
    runs = []
    for name, adapt in (("off", lambda c: c), ("on", _reasons)):
        client = RecordingClient(_ElectingFakeLlmClient())
        config = golden_config(tmp_path / name, llm=True)
        config = dataclasses.replace(config, vote=dataclasses.replace(config.vote, mode=mode))
        journal = run_simulation(adapt(config), run_id="run", llm_client=client)
        runs.append((client.requests, _events(journal)))
    assert runs[1][0] == runs[0][0]
    assert _without_reasons(runs[1][1]) == runs[0][1]
    why = next(e["payload"]["why"] for e in runs[1][1] if e["event_type"] == "elected" and "why" in e["payload"])
    # a ballot the model cast was not computed from distances, so none are given
    assert why["ballot"] and ("distance" in why) == ("score" in why) == (mode == "utility")


def test_agents_are_not_shown_the_reasons(tmp_path: Path) -> None:
    # the agent's speech carries a digest of its prompt, which holds its memory of the public events
    off, on = (
        _events(run_simulation(adapt(_agent_run_config(tmp_path / name)), run_id="run", llm_client=_AgentFakeClient()))
        for name, adapt in (("off", lambda c: c), ("on", _reasons))
    )
    assert [e for e in on if e["event_type"] == "bill_voted" and "why" in e["payload"]]
    assert _without_reasons(on) == off


def _by_type(events: Events, event_type: str) -> Events:
    found = [e for e in events if e["event_type"] == event_type]
    assert found, event_type
    return found


def _check_wake_values(events: Events, amp: float) -> set[float]:
    """Each recorded number against the outcome it decided; returns anger's scales. 2e-4 is the rounding to 4 places."""
    acts = {(e["tick"], e["citizen_id"]): e["payload"]["act"] for e in _by_type(events, "pressure_action")}
    scales: set[float] = set()
    for e in _by_type(events, "wake_check"):
        p = e["payload"]
        for cid, distance in enumerate(p["distance"]):
            if distance is None:
                continue
            threshold = p["threshold"][cid]
            moved = [term[cid] if isinstance(term, list) else term for term in p["moved"].values()]
            factor = max(1 - amp, min(1 + amp, 1 + sum(moved)))
            assert threshold == pytest.approx(p["base"][cid] * factor, abs=2e-4)
            if cid not in p["woken"]:
                assert distance <= threshold + 2e-4
                continue
            assert distance >= threshold - 2e-4
            scale = p["scale"][cid] if isinstance(p["scale"], list) else p["scale"]
            scales.add(scale)
            bar = p["limit"][cid] * scale
            assert distance <= bar + 2e-4 if acts[e["tick"], cid] == 0 else distance >= bar - 2e-4
    return scales


def test_an_angry_citizen_is_recorded_with_the_scale_that_decided(tmp_path: Path) -> None:
    config = golden_config(tmp_path, llm=False)
    config = dataclasses.replace(config, emotions=dataclasses.replace(config.emotions, enabled=True, mobilization_anger=1.0))
    events = _events(run_simulation(_reasons(config), run_id="run"))
    assert min(_check_wake_values(events, config.awakening.modulation_amplitude)) < 1


def test_every_wake_check_agrees_with_who_acted(rule_runs: tuple[Path, Path]) -> None:
    events = _events(rule_runs[1])
    acted: dict[int, list[int]] = {}
    for e in _by_type(events, "pressure_action"):
        acted.setdefault(e["tick"], []).append(e["citizen_id"])
    seen: set[str] = set()
    for e in _by_type(events, "wake_check"):
        p = e["payload"]
        assert p["woken"] == acted.get(e["tick"], [])
        assert e["citizen_id"] is None and _role_in(e, p["holder"]) is None  # not in the president's record
        for cid, distance in enumerate(p["distance"]):
            assert (distance is None) == (cid == p["holder"])
        if p["woken"]:
            assert [cid for cid, limit in enumerate(p["limit"]) if limit is not None] == p["woken"]
        seen |= set(p["moved"]) | set(p.get("no_sign", {})) | set(p.get("no_launch", {}))
        signed = {s["citizen_id"] for s in events if s["event_type"] == "petition_signed" and s["tick"] == e["tick"]}
        assert not signed & {cid for group in p.get("no_sign", {}).values() for cid in group}
    assert {"election", "events", "disengaged", "no_petition", "already_signed", "open"} <= seen
    _check_wake_values(events, flagship_config(
        engine="deterministic", years=30, population=100, seats=15, seed=42, output_dir=rule_runs[1].parent,
        max_batch_replays=1, provider=None, workers=1, profile="scenario",
    ).awakening.modulation_amplitude)


def test_every_election_can_be_recounted_from_its_notes(rule_runs: tuple[Path, Path]) -> None:
    runoffs = returned = 0
    for e in _by_type(_events(rule_runs[1]), "elected"):
        p, why = e["payload"], e["payload"]["why"]
        ballots = [[("Blank" if c < 0 else f"Cand_{c}") for c in b] for b in why["ballot"] if b is not None]
        assert len(ballots) == 100 - p.get("abstained", 0)
        assert get_presidential_winner(ballots, "two_round") == f"Cand_{e['citizen_id']}"
        causes = p.get("abstained_by", {})
        home = {cause: len(cids) for cause, cids in why["home"].items()}
        assert home.get("disengaged", 0) + home.get("exited", 0) == causes.get("gave_up", 0)
        assert (home.get("away", 0), home.get("indifferent", 0)) == (causes.get("away", 0), causes.get("indifferent", 0))
        assert len(why["limit"]) == len(why["distance"]) == 100
        assert all(len(row) == len(why["candidates"]) for row in why["distance"] if row is not None)
        # every ballot has its distances, and so has who found nobody worth the trip
        assert all(why["distance"][cid] for cid, b in enumerate(why["ballot"]) if b is not None)
        assert all(why["distance"][cid] for cid in why["home"].get("indifferent", []))
        for cid, ballot in enumerate(why["ballot"]):
            if ballot is not None and cid not in why.get("returned", []):  # the Blank stands at -limit among the scores
                blank, scores = ballot.index(-1), dict(zip(why["candidates"], why["score"][cid]))
                assert all(scores[c] >= -why["limit"][cid] - 2e-4 for c in ballot[:blank])
                assert all(scores[c] <= -why["limit"][cid] + 2e-4 for c in ballot[blank + 1:])
        returned += len(why.get("returned", []))
        if "runoff" in why:
            runoffs += 1
            counted = Counter(c for c in why["runoff"]["choice"] if c is not None and c >= 0)
            assert set(counted) <= set(why["runoff"]["finalists"])
            assert counted[e["citizen_id"]] == max(counted.values())
    assert runoffs and returned


def test_every_vote_in_office_adds_up(rule_runs: tuple[Path, Path]) -> None:
    events = _events(rule_runs[1])
    for e in _by_type(events, "confidence_vote_result"):
        p = e["payload"]
        assert (len(p["why"]["keep"]), len(p["why"]["keep"]) + len(p["why"]["remove"])) == (p["keep"], p["ballots"])
    for e in _by_type(events, "bill_voted") + _by_type(events, "budget_voted"):
        parties = e["payload"]["why"]["parties"]
        assert sorted(party for party, _, _, why in parties if why != "not_closer") == sorted(e["payload"]["yes_parties"])
        assert all(new <= quo if why == "closer" else True for _, quo, new, why in parties)
    for e in _by_type(events, "bill_reviewed"):
        members = e["payload"]["why"]["members"]
        assert (sum(yes for _, yes, _, _ in members), len(members)) == (e["payload"]["yes"], e["payload"]["yes"] + e["payload"]["no"])
        assert all(new <= quo if yes else new >= quo for _, yes, quo, new in members)


def test_an_annulled_election_keeps_its_notes(tmp_path: Path) -> None:
    config = golden_config(tmp_path, llm=False)
    config = dataclasses.replace(
        config, institutions=dataclasses.replace(config.institutions, blank_invalidation_threshold=0.0),
    )
    annulled = _by_type(_events(run_simulation(_reasons(config), run_id="run")), "election_invalidated")
    assert all(e["payload"]["why"]["ballot"] for e in annulled)


@pytest.mark.parametrize("changes, cannot_sign, cannot_launch", [
    ({}, "no_petition", None),
    ({"petition_cooldown_until_tick": 9}, "no_petition", "cooldown"),
    ({"petition_open_since_tick": 0}, "closed", "open"),
    ({"petition_open_since_tick": 5}, None, "open"),
    ({"petition_open_since_tick": 5, "petition_signers": frozenset({1})}, "already_signed", "open"),
])
def test_why_a_woken_citizen_could_not_sign_or_launch(
    tmp_path: Path, changes: dict[str, Any], cannot_sign: str | None, cannot_launch: str | None,
) -> None:
    config = golden_config(tmp_path, llm=False)
    config = dataclasses.replace(config, petition=dataclasses.replace(config.petition, petition_lifespan_ticks=4))
    holder, citizen = _citizen(0, [0.5], **changes), _citizen(1, [0.5])
    notes = choice_reasons.WakeNotes()
    _note_blocks(notes, holder, citizen, 5, config, barred=False)
    assert (notes.no_sign[1], notes.no_launch[1]) == (cannot_sign, cannot_launch)
    _note_blocks(notes, holder, citizen, 9, config, barred=True)  # a bar shows only when nothing else stands in the way
    assert notes.no_launch[1] == (cannot_launch if cannot_launch == "open" else "barred")


def test_a_tie_lot_and_its_runoff_are_noted_by_citizen_id(tmp_path: Path) -> None:
    one, two = f"{CANDIDATE_LABEL_PREFIX}1", f"{CANDIDATE_LABEL_PREFIX}2"
    ballots = [[one, BLANK_LABEL, two], [two, BLANK_LABEL, one]]
    with tie_lot.recording() as draws:
        winner = get_presidential_winner(ballots, "two_round")
    why: dict[str, Any] = {"ballot": [[1, -1, 2], [2, -1, 1]]}
    _record_count(why, [_citizen(0, [0.5]), _citizen(1, [0.5])], ballots, draws, golden_config(tmp_path, llm=False))
    assert draws and why["lot"][-1]["picked"] == citizen_id_from_label(str(winner))
    assert sorted(why["runoff"]["finalists"]) == [1, 2] and why["runoff"]["choice"] == [1, 2]


@pytest.mark.parametrize("timeline", [institutional_timeline, export_institutional])
def test_the_digest_and_the_export_leave_the_per_citizen_notes_out(rule_runs: tuple[Path, Path], timeline: Any) -> None:
    off, on = (timeline(_events(journal)) for journal in rule_runs)
    assert [e["payload"] for e in on] == [e["payload"] for e in off]


_LABELS = ["Cand_1", "Cand_2", "Cand_3", "Cand_4", "Blank"]
_BALLOTS = st.lists(st.lists(st.sampled_from(_LABELS), unique=True, max_size=5), min_size=1, max_size=30)


@given(_BALLOTS)
def test_the_journaled_runoff_is_the_one_the_count_held(ballots: list[list[str]]) -> None:
    """runoff_finalists and runoff_choice restate get_two_round_winner's second round; the winner must be theirs."""
    winner = get_presidential_winner(ballots, "two_round")
    finalists = runoff_finalists(ballots)
    if finalists is None:
        assert winner is None or sum(b[:1] == [winner] for b in ballots) > len(ballots) // 2
        return
    counted = Counter(c for c in (runoff_choice(b, finalists) for b in ballots) if c in finalists)
    assert (winner is None) == (not counted)
    if winner is not None:
        assert counted[winner] == max(counted.values())
