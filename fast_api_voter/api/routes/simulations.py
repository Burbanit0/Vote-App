"""
api/routes/simulations.py — the /api/v2/simulations/* family.

Workers live in api/domain/simulations/{advanced,compare}.py; PR 2 deleted the
rest of this router (the legacy /simulations form family, what-if, compare,
strategic-impact …) when nothing called them any more.

    GET  /api/v2/simulations/manipulability  Gibbard-Satterthwaite index
    POST /api/v2/simulations/vote-steps      Per-step ballot-counting animation
    POST /api/v2/simulations/monte-carlo     Repeated-run aggregate
"""
from __future__ import annotations

from typing import Annotated, Any, Dict, Optional

from fastapi import APIRouter, Query
from pydantic import Field

from api.core.worker_dispatch import run_passthrough, run_typed


from api.domain.simulations.advanced import (
    _monte_carlo_worker,
)
from api.domain.simulations.compare import (
    _manipulability_worker,
    _vote_steps_worker,
)
from api.schemas.common import WORKER_ERROR_RESPONSES
from api.schemas.simulations import (
    ManipulabilityResponse,
    MonteCarloRequest,
    MonteCarloResponse,
    VoteStepsRequest,
    VoteStepsResponse,
)


router = APIRouter(
    prefix="/api/v2/simulations",
    tags=["simulations"],
    # See election.py's router for why 400/500/503 apply to every route here.
    # This router also used to declare 404, for a real-election lookup in
    # api/domain/simulations/advanced.py that PR 2 deleted with the endpoint
    # it served; no worker here returns one now.
    responses=WORKER_ERROR_RESPONSES,
)

#: One map coordinate.
_Axis = Annotated[float, Field(ge=-1, le=1)]


# ── simulation_compare (Phase 4.5.a.7) ──────────────────────────────────────


@router.get("/manipulability", response_model=ManipulabilityResponse, summary="Gibbard-Satterthwaite manipulability index")
async def manipulability(
    num_candidates: int = 4,
    num_voters: int = 500,
    num_trials: Annotated[int, Query(description="Voters tried in each election (10 to 50).")] = 10,
    ideology: str = "random",
    methods: str = "all",
    seed: Annotated[Optional[int], Query(ge=0, description="Same seed, same figures.")] = None,
    candidate_x: Annotated[Optional[list[_Axis]], Query(min_length=2, max_length=8)] = None,
    candidate_y: Annotated[Optional[list[_Axis]], Query(min_length=2, max_length=8)] = None,
) -> Dict[str, Any]:
    """Share of tried voters found able to gain by swapping two neighbouring candidates in
    their ranking (first four places) or moving one candidate to the top or the bottom, one
    voter at a time: a lower estimate for them, averaged over many drawn elections.

    Voters are drawn around the map (`ideology`: centrist, polarized, anything else,
    left_skewed and right_skewed included, a wide cloud) and rank candidates by distance;
    candidate_x and candidate_y place the candidates and set their number. num_voters is
    held to 50..500. The number of elections (`num_elections`, 5 to 300) falls as the request
    grows. Each result has the average, its 95 % half-width (`margin`), and a `group`:
    every method of a group differs from every method of a lower one, and
    no ranking is to be read inside a group."""
    return await run_passthrough(_manipulability_worker, {
        "num_candidates": num_candidates,
        "num_voters": num_voters,
        "num_trials": num_trials,
        "ideology": ideology,
        "methods": methods,
        "seed": seed,
        "candidate_x": candidate_x,
        "candidate_y": candidate_y,
    })


@router.post("/vote-steps", response_model=VoteStepsResponse, summary="Step-by-step ballot-counting animation data")
async def vote_steps(request: VoteStepsRequest) -> VoteStepsResponse:
    return await run_typed(_vote_steps_worker, request, VoteStepsResponse)


# ── simulation_advanced (Phase 4.5.a.8) ─────────────────────────────────────


@router.post("/monte-carlo", response_model=MonteCarloResponse, summary="Aggregate Monte Carlo over N runs (sync variant)")
async def monte_carlo(request: MonteCarloRequest) -> MonteCarloResponse:
    return await run_typed(_monte_carlo_worker, request, MonteCarloResponse)


