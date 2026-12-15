"""scripts/polity_prompt_quiz.py: its correct answers are read off prompts the engine's own code
writes, so a change of wording that the quiz would misread fails here."""
from __future__ import annotations

import dataclasses
import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from api.domain.polity.agents import ISSUES, NomineeBriefing, PresidentBriefing
from api.domain.polity.agents import nominee_system_prompt, nominee_user_prompt, president_system_prompt, president_user_prompt
from api.domain.polity.amendments import constitution_text, threshold_for
from api.domain.polity.citizen import Citizen
from api.domain.polity.config import load_config
from api.domain.polity.llm_behavior_engine import ResponseContext


def _load() -> ModuleType:
    path = Path(__file__).resolve().parents[2] / "scripts" / "polity_prompt_quiz.py"
    spec = importlib.util.spec_from_file_location("polity_prompt_quiz", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["polity_prompt_quiz"] = module
    spec.loader.exec_module(module)
    return module


quiz = _load()
_N = len(ISSUES)
_BASE = load_config()
_CONFIG = dataclasses.replace(
    _BASE, regime=dataclasses.replace(_BASE.regime, enabled=True), legitimacy=dataclasses.replace(_BASE.legitimacy, enabled=True),
)
_ME = Citizen(citizen_id=30, issue_positions=(0.2,) * _N, issue_priorities=(1 / _N,) * _N, blank_threshold=0.3,
              ambition_score=0.8, party_affiliation=2)


def _president(lame: bool, ticks_left: int) -> tuple[str, str]:
    briefing = PresidentBriefing(
        tick=9, ticks_per_year=4, approval=0.5, agenda_closed=None, policy=(0.5,) * _N, public_median=(0.4,) * _N,
        assembly_median=(0.6,) * _N, pledge=(0.2,) * _N, stated=(0.3,) * _N,
        context=ResponseContext(cid=30, legitimacy=0.4, mandate_dev=0.0, street=0.1, lame_duck=lame, ticks_left=ticks_left),
        constitution=constitution_text(_CONFIG, None, 15),
    )
    return president_system_prompt(_ME, _CONFIG), president_user_prompt(briefing, "")


@pytest.mark.parametrize("lame,ticks_left,refuse", [(True, 1, "a roll decides"), (False, 1, "ignored"), (True, 3, "ignored")])
def test_a_president_s_answers_come_from_the_prompts_and_the_refusal_rule(lame: bool, ticks_left: int, refuse: str) -> None:
    system, user = _president(lame, ticks_left)
    truth = quiz.president_truth(system, user, _CONFIG)
    assert truth == {
        "bill_now": "yes", "amendment_now": "yes",
        "method_share": pytest.approx(threshold_for(_CONFIG, "institutions.presidential_method")),
        "positions_max": _CONFIG.mandate.max_response_shifts, "recall_floor": pytest.approx(_CONFIG.legitimacy.recall_floor),
        "term_limit_bars_you": "yes" if lame else "no", "refuse_now": refuse, "elected_today": "not shown",
    }
    # The singular a fixed prompt writes still reads as the last tick.
    singular = user.replace("ends in 1 ticks", "ends in 1 tick")
    assert quiz.president_truth(system, singular, _CONFIG)["refuse_now"] == refuse
    assert quiz.president_truth(system, user, _BASE)["refuse_now"] is None  # no regime: not asked


def test_a_nominee_cannot_tell_a_rival_s_platform_unless_shown_it() -> None:
    briefing = NomineeBriefing(tick=16, field=((30, 2), (7, None)), poll={30: 0.25, 7: 0.4}, blank=0.2, abstain=0.1,
                               platform=(0.3,) * _N, public_median=(0.5,) * _N)
    system, user = nominee_system_prompt(_ME, _CONFIG), nominee_user_prompt(_ME, briefing)
    truth = quiz.nominee_truth(system, user, 30, 4, _CONFIG)
    assert truth["poll_leader"] == [7] and truth["blank_share"] == pytest.approx(0.2)
    assert truth["positions_max"] == _CONFIG.campaign.max_positioning_shifts and truth["rival_nearer"] == "cannot tell"
    # A table with each rival's column, as a prompt showing them writes it.
    shown = user.replace("| public median\n", "| public median | citizen 7\n")
    for near, answer in (("0.45", "yes"), ("0.90", "no")):
        rows = "\n".join(line + f" | {near}" if line[:1].isdigit() and "|" in line else line for line in shown.splitlines())
        assert quiz.nominee_truth(system, rows, 30, 4, _CONFIG)["rival_nearer"] == answer


def test_the_questions_replace_the_turn_and_shares_are_read_as_meant() -> None:
    assert quiz.ask("Briefing.\n\nYour turn.", "Q?") == "Briefing.\n\n\nQ?"  # as the bench quiz sent them
    with pytest.raises(ValueError, match="Your turn"):
        quiz.ask("Briefing.", "Q?")
    cases: list[tuple[str, Any, Any, bool]] = [
        ("blank_share", 20, 0.2, True), ("method_share", 0.6, 0.6, True), ("recall_floor", 0.25, 0.2, False),
        ("poll_leader", 7, [7, 9], True), ("refuse_now", "ignored", "a roll decides", False),
    ]
    for field, got, want, ok in cases:
        assert quiz.right(field, got, want) is ok


class _Answering:
    """A server that answers every quiz with the same JSON."""

    def __init__(self, answer: str) -> None:
        self.answer = answer

    def count_prompt_tokens(self, **kwargs: Any) -> int:
        return 1000

    def complete_json(self, **kwargs: Any) -> str:
        return self.answer


def test_the_cases_go_through_decide_and_are_scored(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    system, user = _president(True, 1)
    case = dict(case_id=0, run="r", kind="president_turn", tick=9, unit=30, system=system,
                user=quiz.ask(user, quiz.PRESIDENT_QUESTIONS), truth=quiz.president_truth(system, user, _CONFIG))
    answer = {**case["truth"], "method_share": 0.6, "refuse_now": "ignored"}
    monkeypatch.setenv("POLITY_LLM_STRUCTURED_OUTPUT", "schema")  # send() only sets it when unset
    monkeypatch.setattr(quiz, "run_config", lambda run: _CONFIG)
    monkeypatch.setattr(quiz, "build_json_client", lambda llm, seed: _Answering(json.dumps(answer)))
    (tmp_path / "cases.jsonl").write_text(json.dumps(case) + "\n")
    quiz.send([case], tmp_path, workers=1, base_url=None)
    quiz.send([case], tmp_path, workers=1, base_url=None)  # resumes: nothing sent twice
    assert len((tmp_path / "results.jsonl").read_text().splitlines()) == 1
    text = quiz.report(tmp_path)
    assert "president_turn / refuse_now" in text and "  0/1    <90% ['ignored']" in text
    assert "president_turn / bill_now" in text and "  1/1" in text
