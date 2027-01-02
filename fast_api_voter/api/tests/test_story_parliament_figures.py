"""The parliament stories' figures, checked on the backend that computes them (PLAN_BEYOND_CI W1.3).

The guided stories' copy states seat counts and shares for three parliament stories (seuil,
structures, diviseur). Their seats are allocated here, by /api/v2/election/assembly, so the
client-side claim table (voter-app/src/lib/storyClaims.ts) cannot check them. The request is
the one the browser sends, the client's own voters included: story_parliament_request.json,
written from voter-app/src/lib/stories.ts by voter-app/src/services/__tests__/shownVoters.test.ts
(regenerate it with `npx vitest run shownVoters -u`). Each beat changes only the assembly settings.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

REQUEST = json.loads((Path(__file__).parent / "story_parliament_request.json").read_text())


def _assembly(client: Any, **beat: Any) -> dict[str, Any]:
    body = {**REQUEST, "structure": "pr", "seats": 100, "threshold": 0.05,
            "apportionment": "dhondt", "strategic_desertion": False, **beat}
    response = client.post("/api/v2/election/assembly", json=body)
    assert response.status_code == 200, response.text
    result = response.json()
    result["by_name"] = {p["name"]: p for p in result["parties"]}
    return result


def _pct(share: float) -> int:
    return round(100 * share)


def test_seuil_the_threshold_removes_a_party_then_moves_its_votes(client: Any) -> None:
    pur = _assembly(client, threshold=0.0)
    # "the Sovereignists -- 4.1 % of the vote -- take 4 seats"
    assert pur["by_name"]["Souverainistes"]["seats"] == 4
    assert round(100 * pur["by_name"]["Souverainistes"]["vote_share"], 1) == 4.1
    barre = _assembly(client, threshold=0.05)
    # "the Sovereignists drop to zero seats. Their 4.1 % becomes wasted votes"
    assert barre["by_name"]["Souverainistes"]["seats"] == 0
    assert round(100 * barre["wasted_vote_share"], 1) == 4.1
    desertion = _assembly(client, threshold=0.05, strategic_desertion=True)
    # "the Right, which climbs from 22 % to 26 %" (21.6 % and 25.5 %)
    assert barre["by_name"]["Droite"]["vote_share"] == 0.216
    assert desertion["by_name"]["Droite"]["vote_share"] == 0.255


def test_structures_one_vote_three_parliaments(client: Any) -> None:
    pr = _assembly(client, structure="pr")
    fptp = _assembly(client, structure="fptp")
    mmp = _assembly(client, structure="mmp")
    # "The Gallagher index ... is very low" under PR
    assert pr["gallagher_index"] < 0.05
    # "each party above the 5 % threshold gets roughly its vote share; the Sovereignists, on 4.1 %,
    # get no seat"
    assert pr["by_name"]["Souverainistes"]["seats"] == 0
    assert round(100 * pr["by_name"]["Souverainistes"]["vote_share"], 1) == 4.1
    for name in ("Gauche", "Verts", "Centre", "Droite"):
        party = pr["by_name"][name]
        assert party["vote_share"] > 0.05 and abs(party["seat_share"] - party["vote_share"]) < 0.02
    # "the Centre, on 36 % of the vote, takes 42 % of the seats, while the Greens -- on 18.5 % -- fall
    # to 8 %" (35.5 % on screen for the Centre)
    assert fptp["by_name"]["Centre"]["vote_share"] == 0.355
    assert _pct(fptp["by_name"]["Centre"]["seat_share"]) == 42
    assert fptp["by_name"]["Verts"]["vote_share"] == 0.185
    assert _pct(fptp["by_name"]["Verts"]["seat_share"]) == 8
    # "winning only 8 of the 100 districts"
    assert fptp["by_name"]["Verts"]["seats"] == 8 and fptp["assembly_size"] == 100
    # "Nearly a third of all votes now count for nothing"
    assert 0.28 <= fptp["wasted_vote_share"] < 1 / 3
    # MMP "restore[s] the proportions"
    assert mmp["gallagher_index"] < 0.05


@pytest.mark.parametrize(("apportionment", "centre", "souverainistes"), [("dhondt", 8, 0), ("sainte_lague", 7, 1)])
def test_diviseur_only_the_rounding_formula_changes(client: Any, apportionment: str, centre: int, souverainistes: int) -> None:
    # "A 21-seat assembly, no threshold ... the Centre takes 8 seats and the Sovereignists none" /
    # "Sainte-Lague: the Centre falls back to 7 seats and the Sovereignists gain 1"
    result = _assembly(client, seats=21, threshold=0.0, apportionment=apportionment)
    assert result["by_name"]["Centre"]["seats"] == centre
    assert result["by_name"]["Souverainistes"]["seats"] == souverainistes
