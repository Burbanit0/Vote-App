"""The atlas's Flow page (ADR-054, step 2): what api/domain/polity/atlas_flow.py reads from one run,
and the /admin/atlas routes that serve it. The lock in front of them is test_admin_lock.py's."""
from __future__ import annotations

import collections
import json
import re
import shutil
from pathlib import Path
from typing import Any, Iterator

import pytest
from fastapi.testclient import TestClient

from api.core.config import get_settings
from api.domain.polity import atlas_flow_fr
from api.domain.polity.atlas_flow import _QUIET, PHASE_EVENTS, flow_run, page_content, summary
from api.domain.polity.events import EVENT_TYPES
from api.domain.polity.run_polity_simulation import TICK_PHASES
from api.routes import admin

FIXTURE_ROOT = Path(__file__).resolve().parents[2] / "polity_fixtures" / "runs"
FIXTURE_RUN = FIXTURE_ROOT / "explorer-fixture"
PHASE = {phase.__name__: number for number, phase in enumerate(TICK_PHASES, start=1)}


def _lanes() -> Any:
    return admin._tool().load_content()["lanes"]


def test_every_event_type_the_engine_journals_has_a_phase() -> None:
    # A new event class, or a renamed phase, fails here until the page knows where it happens.
    assert set(PHASE_EVENTS) <= set(PHASE)
    listed = {name.split(":")[0] for names in PHASE_EVENTS.values() for name in names}
    assert listed == set(EVENT_TYPES)


def test_the_page_s_content_is_the_atlas_s_with_the_engine_s_own_phases() -> None:
    content = admin._tool().load_content()
    page = page_content(content, "abc123")
    assert page["sha"] == "abc123"
    assert [p["n"] for p in page["phases"]] == list(range(1, len(TICK_PHASES) + 1))
    assert "{phases}" not in json.dumps(page["phases"])
    assert page["at"]["election"] == PHASE["_phase_presidential_election"]
    assert page["at"]["accountability"] == PHASE["_phase_accountability"]
    assert set(page["M"]) == set(content["mechanics"])
    assert all(len(ref) == 3 for mechanic in page["M"].values() for ref in mechanic["refs"])


def test_every_string_the_page_shows_of_the_content_has_its_french() -> None:
    # A changed or new English string in content.json (or a new issue) fails here until content.fr.json follows.
    class Asked(dict[str, str]):
        def __init__(self) -> None:
            super().__init__()
            self.asked: set[str] = set()

        def get(self, key: str, default: Any = None) -> Any:
            self.asked.add(key)
            return default

    asked, content = Asked(), admin._tool().load_content()
    page_content(content, "x", asked)
    # A single word that a reference or a setting gives is a name in the code: it stays.
    code = {text for m in content["mechanics"].values()
            for text in [r.get("label") for r in m.get("refs", [])] + [k[1] for k in m.get("knobs", [])]
            if text and " " not in text}
    french = admin._french()
    assert asked.asked - code - set(french) == set()
    assert set(french) - asked.asked == set()


def test_every_journal_sentence_has_a_french_one() -> None:
    # The quiet types get no sentence on the page.
    kinds = {name.split(":")[0] for names in PHASE_EVENTS.values() for name in names} - _QUIET
    # These are written outside the two tables.
    own = {kind for kind in kinds if kind.startswith("petition_")} | {"bill_proposed", "bill_reviewed", "bill_enacted", "coalition_ruptured", "budget_proposed"}
    assert kinds - own - set(atlas_flow_fr.SENTENCES) - set(atlas_flow_fr.NAMES) == set()
    assert set(atlas_flow_fr.NAMES) <= kinds


@pytest.mark.parametrize("move, said", [("join 2", "rejoindre le parti 2"), ("found 5", "fonder le parti 5"),
                                        ("leave", "quitter"), ("", "aucun")])
def test_a_party_move_is_said_in_french_with_its_party(move: str, said: str) -> None:
    said_of = atlas_flow_fr.summary({"event_type": "forum_post", "citizen_id": 7, "payload": {"party_move": move}})
    assert said_of.endswith(f"mouvement de parti\u00a0: {said}")


@pytest.mark.parametrize("kind, payload, said", [
    ("campaign_run", {"audience": "undecided"}, "auprès des indécis"),
    ("campaign_run", {"audience": "base"}, "auprès de la base du parti"),
    ("campaign_run", {"audience": "base", "citizens": 1}, "1 citoyen touché"),
    ("legislative_result", {"seats": {"0": 2, "1": 1}}, "parti 1 1 siège"),
    ("party_founded", {"party_id": 3, "members": 4}, "4 membres"),
    ("coalition_formed", {"coalition": [0], "rounds_used": 1}, "en 1 tour"),
    ("coalition_formed", {"coalition": [0, 2], "rounds_used": 2}, "en 2 tours"),
    ("constitution_amended", {"version": 2, "article": "a", "old": 0.25, "new": 0.15}, "a 0,25 -> 0,15"),
])
def test_a_french_sentence_agrees_with_what_it_counts_and_names(kind: str, payload: dict[str, Any], said: str) -> None:
    sentence = atlas_flow_fr.summary({"event_type": kind, "citizen_id": 1, "payload": payload})
    assert re.search(re.escape(said) + r"(?!\w)", sentence), sentence


@pytest.mark.parametrize("kind, payload, said", [
    ("bill_proposed", {"bill_id": 1, "proposer": 7, "agenda_setter": "president", "dimensions": [0, 1]},
     "projet de loi 1 proposé par le citoyen 7, président\u00a0: impôts et enjeu 1"),
    ("bill_proposed", {"bill_id": 2, "proposer": 3, "agenda_setter": "government", "dimensions": [0]},
     "projet de loi 2 proposé par le gouvernement, parti 3\u00a0: impôts"),
    ("bill_reviewed", {"bill_id": 1, "yes": 6, "no": 4}, "la chambre examine le projet de loi 1\u00a0: 6 pour / 4 contre"),
    ("bill_enacted", {"bill_id": 1}, "le projet de loi 1 devient loi"),
    ("coalition_ruptured", {"bill_id": 1, "leavers": [2]}, "le parti 2 quitte le gouvernement sur le projet de loi 1"),
    ("coalition_ruptured", {"bill_id": 1, "leavers": [2, 4]}, "les partis 2 et 4 quittent le gouvernement sur le projet de loi 1"),
    ("coalition_ruptured", {"bill_id": 3, "leavers": [2], "budget": True}, "le parti 2 quitte le gouvernement sur le budget 3"),
    ("petition_launched", {"target": 5, "signed_ratio": 0.25}, "pétition lancée contre le citoyen 5\u00a0: 25\u00a0% de signataires"),
    ("budget_voted", {"bill_id": 3, "blocked": True, "yes_seats": 40, "no_seats": 60},
     "budget 3 bloqué\u00a0: 40 pour / 60 contre"),
    ("budget_proposed", {"bill_id": 3, "agenda_setter": "government", "dimensions": [0, 1, 2]},
     "budget 3 proposé par le gouvernement\u00a0: impôts, dépenses publiques et aide sociale"),
    ("budget_proposed", {"bill_id": 4, "agenda_setter": "president", "dimensions": []},
     "budget 4 proposé par le président\u00a0: aucune ligne déplacée"),
    ("a_new_event", {}, "a new event (le citoyen 9)"),
])
def test_the_french_of_the_bills_the_ruptures_and_the_petitions(kind: str, payload: dict[str, Any], said: str) -> None:
    event = {"event_type": kind, "citizen_id": 9, "payload": payload}
    issues = ["impôts"] if kind != "budget_proposed" else ["impôts", "dépenses publiques", "aide sociale"]
    assert atlas_flow_fr.sentence(event, issues) == said


@pytest.mark.parametrize("dimensions, said", [
    ([0, 1, 2], "budget 3 proposed by the president: taxation, public spending and welfare"),
    ([0, 10], "budget 3 proposed by the president: taxation and healthcare"),
    ([], "budget 3 proposed by the president: no line moved"),
])
def test_the_journal_names_the_lines_of_a_budget(dimensions: list[int], said: str) -> None:
    payload = {"bill_id": 3, "agenda_setter": "president", "dimensions": dimensions}
    assert summary({"event_type": "budget_proposed", "citizen_id": 9, "payload": payload}) == said


def test_the_recorded_reasons_reach_the_page_as_they_were_written(tmp_path: Path) -> None:
    wake = {"holder": 0, "distance": [None, 0.4], "woken": [1], "no_sign": {"exited": [1]}}
    ballots, election = {"keep": [1], "remove": []}, {"candidates": [0], "ballot": [None, [0]]}
    bill = {"bill_id": 1, "proposer": 0, "agenda_setter": "president", "dimensions": [0], "status_quo": [0.5], "proposal": [0.6]}
    voted = {"bill_id": 1, "reading": 1, "yes_seats": 1, "no_seats": 0, "yes_parties": [0], "passed": True}
    reviewed = {"bill_id": 1, "yes": 1, "no": 0, "veto": False}
    parties, members = [[0, 0.5, 0.4, "closer"]], [[1, 1, 0.5, 0.4]]

    def journal(reasons: bool) -> list[dict[str, Any]]:
        def why(value: Any) -> dict[str, Any]:
            return {"why": value} if reasons else {}

        return [
            _event(0, "elected", 0, office="president", **why(election)),
            *([_event(0, "wake_check", None, **wake)] if reasons else []),
            _event(1, "confidence_vote_result", 0, office="president", keep=1, ballots=1, retained=True, **why(ballots)),
            _event(2, "bill_proposed", None, **bill),
            _event(2, "bill_voted", None, **voted, **why({"parties": parties})),
            _event(2, "bill_reviewed", None, **reviewed, **why({"members": members})),
        ]

    for name in ("with", "without"):
        (tmp_path / name).mkdir()
    with_, without = (flow_run(_write_run(tmp_path / name, journal(name == "with")), _lanes()) for name in ("with", "without"))
    assert with_["reasons"] == {"wake": {0: wake}, "confidence": {1: ballots}}
    assert with_["elections"][0]["why"] == election
    [_, vote, review] = with_["bills"][0]["st"]
    assert vote[-1] == parties and review[-1] == members
    # A run without the setting is read as it always was: nothing added to its election or its bill's path.
    assert without["reasons"] == {"wake": {}, "confidence": {}} and "why" not in without["elections"][0]
    assert [len(step) for step in without["bills"][0]["st"]] == [2, 9, 6]


def test_the_budget_reaches_the_page_by_quarter_as_it_was_written(tmp_path: Path) -> None:
    opening = {"spending": 1.0, "revenue": 1.0, "interest": 0.0, "debt": 0.0}
    later = {"spending": 1.1, "revenue": 0.9, "interest": 0.1, "debt": 6.0}
    draft = {"bill_id": 1, "agenda_setter": "president", "proposer": 0, "dimensions": [0], "status_quo": [0.5],
             "proposal": [0.4]}
    vote = {"bill_id": 1, "yes_seats": 60, "no_seats": 40, "yes_parties": [0], "passed": 1, "why": {"parties": []}}
    end = {"year": 1, "cause": "bankruptcy", "debt": 6.0, "ceiling": 5.0}
    (tmp_path / "with").mkdir()
    run = flow_run(_write_run(tmp_path / "with", [
        _event(0, "budget_status", None, **opening),
        _event(1, "legislative_result", None, seats={"0": 60, "1": 40}),
        _event(1, "budget_status", None, **opening),
        _event(1, "budget_proposed", 0, **draft),
        _event(1, "budget_voted", None, **vote),
        _event(1, "coalition_ruptured", None, bill_id=1, leavers=[1]),
        _event(1, "coalition_ruptured", None, bill_id=2, leavers=[0]),  # over a bill, not the budget
        _event(2, "budget_status", None, **later),
        _event(2, "society_ended", None, **end),
    ]), _lanes())

    books, last = [1.0, 1.0, 0.0, 0.0], [1.1, 0.9, 0.1, 6.0]
    assert run["budgets"] == {
        0: {"books": books, "before": None},
        1: {"books": books, "before": books, "draft": draft, "vote": {**vote, "seats": [60, 40]}, "left": [1]},
        2: {"books": last, "before": books, "end": end},
    }
    # The journal's sentence says which of the two the coalition broke over, and the page gets the payloads as written.
    assert [row[5] for row in run["ev"] if run["types"][row[1]] == "coalition_ruptured"] == [
        "party 1 leaves the government over budget 1", "party 0 leaves the government over bill 2",
    ]
    (tmp_path / "without").mkdir()
    assert flow_run(_write_run(tmp_path / "without", [_event(0, "elected", 0, office="president")]), _lanes())["budgets"] == {}


def test_the_fixture_run_is_read_whole_and_nothing_is_added() -> None:
    events = [json.loads(line) for line in (FIXTURE_RUN / "events.jsonl").read_text().splitlines()]
    run = flow_run(FIXTURE_RUN, _lanes())

    assert run["n"] == 40 and run["seed"] == 42 and run["model"] == "qwen3:8b"
    assert len(run["ev"]) == len(events)
    assert [row[0] for row in run["ev"]] == [e["tick"] for e in events]
    assert len(run["ticks"]) == run["lastTick"] + 1 == 13
    assert len(run["mech"]) == len(run["types"])
    # Inside a tick the phases only go forward, which is what the page's replay relies on.
    for tick in range(13):
        phases = [row[4] for row in run["ev"] if row[0] == tick]
        assert phases == sorted(phases)
    # One entry per pressure action, and only for citizens the journal says acted.
    acted = collections.Counter(e["tick"] for e in events if e["event_type"] == "pressure_action")
    assert {tick: len(acts) for tick, acts in run["acts"].items()} == dict(acted)
    # A model run's ballots are journaled, so each election carries the first choices.
    assert [e["t"] for e in run["elections"]] == [e["tick"] for e in events if e["event_type"] == "elected"]
    assert all(e["votes"] for e in run["elections"])
    assert run["census"] and all(len(parties) == 40 for _, parties in run["census"])
    assert run["rules"]["signatureShare"] == 0.25 and run["rules"]["floorCallsVote"] is False


# ── a journal written by hand, for the branches the fixture does not take ────


def _event(tick: int, event_type: str, citizen_id: int | None = None, **payload: Any) -> dict[str, Any]:
    return {"run_id": "hand", "tick": tick, "event_type": event_type, "citizen_id": citizen_id, "payload": payload,
            "codebook_version": "", "motif": None, "rationale": None}


def _write_run(tmp_path: Path, events: list[dict[str, Any]], *, torn: str = "", census: int = 4) -> Path:
    run_dir = tmp_path / "hand"
    run_dir.mkdir()
    for i, event in enumerate(events):
        event["event_id"] = i
    (run_dir / "events.jsonl").write_text("".join(json.dumps(e) + "\n" for e in events) + torn)
    (run_dir / "config.json").write_text(json.dumps({
        "run": {"seed": 7, "population_size": 4, "ticks_per_year": 4, "duration_years": 1},
    }))
    rows = [{"citizen_id": i, "tick": 0, "party_affiliation": i % 2} for i in range(census)]
    rows.append({"citizen_id": 0, "tick": 4, "party_affiliation": 1})  # a census still being written
    (run_dir / "snapshots.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    return run_dir


def _president(tick: int = 0) -> list[dict[str, Any]]:
    return [
        _event(tick, "candidacy_declared", 0, party_id=0, path="dominant"),
        _event(tick, "candidacy_declared", 1, path="rupture"),
        _event(tick, "candidacy_declared", 0, path="rupture"),
        _event(tick, "vote_cast", 2, blank=True, ranking=[]),
        _event(tick, "vote_cast", 3, blank=False, ranking=[1, 0]),
        _event(tick, "vote_cast", 1, blank=False, ranking=[0], audit=True),
        _event(tick, "elected", 0, office="president", abstained=1, abstained_by={"away": 1}),
    ]


def test_each_woken_citizen_ends_where_the_journal_says(tmp_path: Path) -> None:
    run = flow_run(_write_run(tmp_path, [
        *_president(),
        _event(0, "pressure_action", 1, act=1),  # a model may choose to sign with no petition: nothing happens
        _event(0, "pressure_action", 3, act=3),  # the street, with no petition open
        _event(1, "pressure_action", 1, act=2),
        _event(1, "petition_launched", 1, signatures=1, signed_ratio=0.25, expires_at_tick=5, target=0),
        _event(1, "pressure_action", 2, act=1),
        _event(1, "petition_signed", 2, signatures=2, signed_ratio=0.5, target=0),
        _event(2, "pressure_action", 1, act=1),  # had already signed
        _event(2, "pressure_action", 3, act=3),  # could sign, took to the street: no reason recorded
        _event(2, "pressure_action", 2, act=0),
        _event(2, "legitimacy_updated", 0, office="president", legitimacy=0.5, approval=0.4, mandate_strength=0.6),
    ]), _lanes())

    # [citizen, the engine's act, where it led (0 put up, 1 signed, 2 launched, 3 street), why not signed]
    assert run["acts"] == {
        0: [[1, 1, 0, 2], [3, 3, 3, 2]],
        1: [[1, 2, 2, 0], [2, 1, 1, 0]],
        2: [[1, 1, 0, 1], [3, 3, 3, 0], [2, 0, 0, 0]],
    }
    assert [(t["h"], t["s0"], t["peak"]) for t in run["ticks"]] == [(0, 0, 0), (0, 0, 2), (0, 2, 2)]
    assert run["ticks"][2]["L"] == 0.5 and run["ticks"][2]["app"] == 0.4 and run["ticks"][2]["L0"] is None
    [election] = run["elections"]
    # Nominees first, then outsiders by number; the nominee who also stood outside is one candidate.
    assert election["c"] == [[0, 0, 0], [1, None, 1]]
    assert election["win"] == 0 and election["away"] == 1 and election["ab"] == {"away": 1}
    assert election["votes"] == {2: -1, 3: 1}  # an audit ballot is not a ballot
    assert run["census"] == [[0, [0, 1, 0, 1]]]  # the half-written tick-4 census is left out


def test_a_confidence_vote_a_recall_and_an_expired_petition_clear_the_office(tmp_path: Path) -> None:
    run = flow_run(_write_run(tmp_path, [
        *_president(),
        _event(0, "petition_launched", 1, signatures=1, signed_ratio=0.25, expires_at_tick=2),
        _event(1, "petition_expired", None, signatures=1, signed_ratio=0.25),
        _event(2, "petition_launched", 2, signatures=1, signed_ratio=0.25, expires_at_tick=9),
        _event(2, "citizen_replaced", 2, party_id=0, circle=1),
        _event(3, "confidence_vote_triggered", 0, office="president", signed_ratio=0.25),
        _event(3, "confidence_vote_result", 0, keep=1, ballots=3, retained=False),
        _event(3, "recalled", 0, office="president", trigger="confidence_vote"),
        _event(3, "pressure_action", 1, act=1),
    ]), _lanes())

    assert [t["s0"] for t in run["ticks"]] == [0, 1, 0, 0]  # the replaced signer is gone too
    assert run["ticks"][3]["v"] == [1, 3, 0] and run["ticks"][3]["cause"] == 1
    assert run["ticks"][3]["h"] == 0  # who was judged, though the office is empty afterwards
    assert run["acts"][3] == [[1, 1, 0, 2]]


def test_a_floor_vote_leaves_the_petition_open_and_a_model_s_reasons_ride_along(tmp_path: Path) -> None:
    said = _event(1, "pressure_action", 3, act=0, ctx={"self_gap": 0.2, "blank_threshold": 0.7}, llm_call_id="x")
    said["rationale"] = "not yet"
    run = flow_run(_write_run(tmp_path, [
        *_president(),
        _event(0, "petition_launched", 1, signatures=1, signed_ratio=0.25, expires_at_tick=9),
        _event(1, "confidence_vote_triggered", 0, office="president", cause="legitimacy_floor"),
        said,
        _event(1, "amendment_vote", 2, article="x", vote="yes"),
        _event(2, "election_no_winner", None, office="president"),
    ]), _lanes())

    assert run["ticks"][1]["cause"] == 2 and run["ticks"][2]["s0"] == 1
    assert run["acts"][1] == [[3, 0, 0, 0, [0.2, 0.7, "not yet"]]]
    assert run["modelMechanics"] == ["pressure"]
    assert run["elections"][-1]["win"] == -1 and run["elections"][-1]["votes"] is None


def test_an_amended_threshold_is_listed_from_its_tick_and_the_founding_one_stays(tmp_path: Path) -> None:
    def amended(tick: int, article: str, old: float, new: float) -> dict[str, Any]:
        return _event(tick, "constitution_amended", None, article=article, old=old, new=new, version=tick, source="vote")

    run = flow_run(_write_run(tmp_path, [
        *_president(),
        amended(1, "petition.signature_threshold", 0.25, 0.15),
        amended(1, "institutions.assembly_seats", 100, 40),
        amended(2, "legitimacy.recall_floor", 0.2, 0.3),
    ]), _lanes())

    assert run["amended"] == [[1, "signatureShare", 0.15], [1, "assemblySeats", 40], [2, "floor", 0.3]]
    assert run["rules"]["signatureShare"] == 0.25 and run["rules"]["floor"] == 0.2


def test_an_entry_that_names_nobody_changes_nothing(tmp_path: Path) -> None:
    run = flow_run(_write_run(tmp_path, [
        *_president(),
        _event(0, "petition_launched", 1, signatures=1, signed_ratio=0.25, expires_at_tick=9),
        _event(1, "elected", 3, office="another office"),
        _event(1, "petition_signed", None, signatures=1, signed_ratio=0.25),
        _event(1, "citizen_replaced", None, party_id=0, circle=1),
        _event(1, "pressure_action", None, act=1),
    ]), _lanes())
    assert [(t["h"], t["s0"]) for t in run["ticks"]] == [(0, 0), (0, 1)] and run["acts"] == {}


@pytest.mark.parametrize("outcome", ["election_no_winner", "election_invalidated"])
def test_an_election_that_elects_nobody_leaves_the_office_empty(tmp_path: Path, outcome: str) -> None:
    run = flow_run(_write_run(tmp_path, [
        *_president(),
        _event(0, "petition_launched", 1, signatures=1, signed_ratio=0.25, expires_at_tick=9),
        _event(1, outcome, None, office="president"),
    ]), _lanes())
    assert [(t["h"], t["s0"]) for t in run["ticks"]] == [(0, 0), (-1, 1)]
    assert run["elections"][-1]["win"] == -1


def test_a_stakeholder_s_acts_stay_in_the_stakeholders_phase(tmp_path: Path) -> None:
    # As the engine writes them (ADR-047): the president's turn, then each stakeholder's acts and turn.
    run = flow_run(_write_run(tmp_path, [
        _event(1, "amendment_proposed", 0, article="x", old=1, by="president"),
        _event(1, "candidacy_declared", 1, path="independent"),
        _event(1, "stakeholder_turn", 1),
        _event(1, "amendment_proposed", 2, article="y", old=1, by="citizen"),
        _event(1, "party_founded", 2, party_id=5, members=2),
        _event(1, "stakeholder_turn", 2),
        _event(1, "legitimacy_updated", 0, office="president", legitimacy=0.5, mandate_strength=0.6),
    ]), _lanes())
    leaders, stakeholders, accountability = (PHASE[f"_phase_{n}"] for n in ("leaders", "stakeholders", "accountability"))
    assert [row[4] for row in run["ev"]] == [leaders, *[stakeholders] * 5, accountability]
    assert run["ev"][1][3] == 1  # an outsider


def test_an_event_listed_only_earlier_never_sends_the_replay_backwards(tmp_path: Path) -> None:
    run = flow_run(_write_run(tmp_path, [
        _event(0, "opinion_dynamics_step", None, mean_shift=0.1),
        _event(0, "elected", 0, office="president"),
    ]), _lanes())
    assert [row[4] for row in run["ev"]] == [PHASE["_phase_opinion_dynamics"]] * 2


def test_a_bill_keeps_its_path_and_the_events_the_log_skips_have_no_sentence(tmp_path: Path) -> None:
    seats = {"seats": {"0": 3, "2": 2}}
    run = flow_run(_write_run(tmp_path, [
        _event(0, "legislative_result", None, **seats),
        _event(0, "legitimacy_updated", 0, office="president", legitimacy=0.9, mandate_strength=0.6),
        _event(1, "bill_proposed", None, bill_id=1, agenda_setter="government", proposer=0, dimensions=[0],
               status_quo=[0.5], proposal=[0.7]),
        _event(1, "bill_voted", None, bill_id=1, reading=1, yes_seats=3, no_seats=2, yes_parties=[0], passed=True),
        _event(1, "bill_reviewed", None, bill_id=1, yes=5, no=8, veto=True, returns_at_tick=2),
        _event(2, "bill_blocked", None, bill_id=1),
        _event(2, "coalition_ruptured", None, bill_id=1, leavers=[2]),
        _event(3, "bill_proposed", None, bill_id=2, agenda_setter="president", proposer=3, dimensions=[0, 99],
               status_quo=[0.5, 0.1], proposal=[0.4, 0.2]),
        _event(3, "bill_enacted", None, bill_id=2, old_values=[0.5, 0.1]),
        _event(3, "coalition_ruptured", None, bill_id=2, leavers=[0, 2]),
    ]), _lanes())

    first, second = run["bills"]
    assert first["gov"] == 1 and first["ch"] == [[0, 0.5, 0.7]]
    assert [step[1] for step in first["st"]] == ["proposed", "voted", "reviewed", "blocked", "ruptured"]
    assert first["st"][1][7] == [3, 0, 2]  # the seats at the vote, by party
    assert [step[1] for step in second["st"]] == ["proposed", "enacted", "ruptured"]
    sentences = {(row[1], row[0]): row[5] if len(row) > 5 else None for row in run["ev"]}
    text = lambda kind, tick: sentences[(run["types"].index(kind), tick)]  # noqa: E731
    assert text("legitimacy_updated", 0) is None
    assert text("bill_proposed", 1).startswith("bill 1 proposed by the government, party 0: ")
    assert "citizen 3, the president" in text("bill_proposed", 3) and "issue 99" in text("bill_proposed", 3)
    assert text("bill_reviewed", 1) == "chamber reviews bill 1: 5 yes / 8 no"
    assert text("coalition_ruptured", 2) == "party 2 leaves the government over bill 1"
    assert text("coalition_ruptured", 3) == "parties 0 and 2 leave the government over bill 2"
    assert [row[6] for row in run["ev"] if len(row) > 6] == [1, 1, 1, 1, 1, 2, 2, 2]


def test_a_run_still_being_written_or_ended_early_says_so(tmp_path: Path) -> None:
    run = flow_run(_write_run(tmp_path, [
        _event(0, "society_ended", None, year=0, cause="bankruptcy", debt=2.0, ceiling=1.5),
    ], torn='{"tick": 1, "event_ty'), _lanes())
    assert run["lastTick"] == 0 and run["ended"] == {"year": 0, "cause": "bankruptcy"}
    assert run["model"] is None


@pytest.mark.parametrize(("event_type", "payload", "text"), [
    ("campaign_run", {"issue": 1, "audience": "base", "citizens": 4},
     "nominee 2 campaigns on issue 1 to the base (4 citizens moved)"),
    ("party_repositioned", {"party_id": 1, "shift": 0.0, "rule": "hold", "share": 0.3},
     "party 1 kept its platform (hold, poll share 0.30)"),
    ("forum_post", {"party_move": "join", "shift_issue": 2}, "citizen 2 posts; party move: join; mind shifts on issue 2"),
])
def test_a_sentence_names_what_was_done(event_type: str, payload: dict[str, Any], text: str) -> None:
    assert summary({"event_type": event_type, "citizen_id": 2, "payload": payload}) == text


# ── the routes ───────────────────────────────────────────────────────────────


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    """The admin app as this computer reaches it, on the committed fixture run."""
    monkeypatch.setenv("POLITY_RUN_ROOTS", f"fixture={FIXTURE_ROOT}")
    get_settings.cache_clear()
    admin._index.cache_clear()
    with TestClient(admin.admin_app, base_url="http://localhost:4434", client=("127.0.0.1", 5000)) as served:
        yield served
    get_settings.cache_clear()
    admin._index.cache_clear()


def test_the_page_and_everything_it_loads_come_from_this_server(client: TestClient) -> None:
    page = client.get("/atlas")
    assert page.status_code == 200 and "<title>Engine atlas</title>" in page.text
    assert "makeFlow" in client.get("/atlas/flow.js").text
    assert "votelab_lang" in client.get("/atlas/i18n.js").text
    faces = client.get("/atlas/fonts.css")
    fonts = re.findall(r"url\([\"']?([^\"')]+)", faces.text)
    assert fonts and all(client.get(f"/atlas/{font}").status_code == 200 for font in fonts)
    # No other site: the page is for a computer that may be offline, and tells nobody it was opened.
    old = client.get("/atlas/old/")
    assert old.status_code == 200 and "fonts.googleapis" not in old.text
    for text in (page.text, faces.text):
        assert not re.search(r"(src=|url\(|@import\s|<link[^>]*href=)[\"']?https?:", text)


def test_the_data_the_runs_and_one_run(client: TestClient) -> None:
    assert client.get("/atlas/data").json()["phases"][0]["n"] == 1
    [listed] = client.get("/atlas/runs").json()
    assert listed["path"] == "explorer-fixture" and listed["seed"] == 42

    run = client.get(f"/atlas/run/{listed['key']}").json()
    assert run["key"] == listed["key"] and run["n"] == 40 and run["path"] == "explorer-fixture"
    assert client.get(f"/atlas/old/run?k={listed['key']}").json()["meta"]["ticks"] == 12
    assert client.get("/atlas/old/runs").json()[0]["key"] == listed["key"]


def test_the_data_and_a_run_in_french_when_the_page_asks(client: TestClient) -> None:
    english, french = (client.get(f"/atlas/data?lang={lang}").json() for lang in ("en", "fr"))
    assert english["phases"][4]["name"] == "Presidential election" and french["phases"][4]["name"] == "Élection présidentielle"
    assert french["issues"][0] == ["fiscalité", "impôts bas", "impôts élevés"]
    assert french["M"]["petitions"]["name"] == "Pétitions, votes de confiance et rappel"

    [listed] = client.get("/atlas/runs").json()
    runs = {lang: client.get(f"/atlas/run/{listed['key']}?lang={lang}").json() for lang in ("en", "fr")}
    sentences = {lang: [row[5] for row in run["ev"] if len(row) > 5] for lang, run in runs.items()}
    assert len(sentences["fr"]) == len(sentences["en"]) > 0
    assert any(s.startswith("le citoyen ") and " est élu président" in s for s in sentences["fr"])
    assert not [s for s in sentences["fr"] if re.search(r"\b(the|citizen|party|bill)\b", s)]
    assert client.get("/atlas/data?lang=de").status_code == 422


@pytest.mark.parametrize("path", [
    "/atlas/run/0123456789abcdef",  # no such key
    "/atlas/run/..%2F..%2Fetc",
    "/atlas/old/run?k=0123456789abcdef",
    "/atlas/old/run",
    "/atlas/fonts/%2e%2e/index.html",
])
def test_only_listed_runs_can_be_read(client: TestClient, path: str) -> None:
    assert client.get(path).status_code == 404


def test_a_run_that_reaches_outside_its_root_is_not_served(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    secret = tmp_path / "secret.json"
    secret.write_text("{}")
    root = tmp_path / "runs"
    shutil.copytree(FIXTURE_RUN, root / "linked")
    (root / "linked" / "config.json").unlink()
    (root / "linked" / "config.json").symlink_to(secret)
    monkeypatch.setenv("POLITY_RUN_ROOTS", f"hand={root}")
    get_settings.cache_clear()
    admin._index.cache_clear()
    try:
        with TestClient(admin.admin_app, base_url="http://localhost:4434", client=("127.0.0.1", 5000)) as served:
            assert served.get("/atlas/runs").json() == []
    finally:
        get_settings.cache_clear()
        admin._index.cache_clear()


def test_the_data_is_behind_the_lock_too() -> None:
    with TestClient(admin.admin_app, base_url="http://localhost:4434", client=("192.168.1.18", 5000)) as remote:
        for path in ("/atlas/data", "/atlas/runs", "/atlas/fonts.css", "/atlas/old/", "/atlas/flow.js", "/atlas/i18n.js"):
            assert remote.get(path).status_code == 404
