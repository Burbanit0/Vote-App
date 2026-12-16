"""S4.3 (docs/adr/ADR-012-dynamic-citizens.md): citizens' views move between ticks.

Friedkin-Johnsen with bounded confidence, on the two latent factors a factor_structure
population's issue positions are built from (citizen.LatentStructure). One update, for
every citizen i with factors f_i, initial factors a_i and social-graph neighbours N(i):

    B_i  = { j in N(i) : |f_j - f_i| <= confidence_bound }
    m_i  = mean of f_j over B_i, or f_i when B_i is empty
    f_i' = (1 - susceptibility) a_i + susceptibility (f_i + influence_step (m_i - f_i))
           + drift_std e_i,   e_i ~ N(0, I)

then every issue position is recomputed from the factors, loadings and residuals, so the
issues keep the correlation they were drawn with. With susceptibility 1, influence_step 0
and drift_std 0 the factors do not move at all (property-tested): the neutral settings.
The innovation is drawn on every update whatever drift_std is, so the stream's position
never depends on the settings.

`update_latent_factors` is pure; `apply_dynamics` reads the factors off the citizens and
writes the moved factors and positions back.
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from api.domain.polity.citizen import Citizen, LatentStructure, Office
from api.domain.polity.config import DynamicsConfig
from api.domain.polity.social_graph import SocialGraph


@dataclass(frozen=True)
class NeighbourEdges:
    """The social graph as arrays of directed edges, each tie in both directions."""

    source: np.ndarray
    target: np.ndarray

    @classmethod
    def from_graph(cls, graph: SocialGraph | None) -> NeighbourEdges:
        pairs = sorted((cid, neighbour) for cid, neighbours in (graph.neighbors.items() if graph else ()) for neighbour in neighbours)
        edges = np.array(pairs, dtype=np.int64).reshape(-1, 2)
        return cls(source=edges[:, 0], target=edges[:, 1])


@dataclass(frozen=True)
class DynamicsStep:
    factors: np.ndarray
    """The moved factors, (population_size, 2)."""
    mean_shift: float
    """Mean distance a citizen's factors moved."""
    max_shift: float
    influenced: int
    """Citizens with at least one neighbour within the confidence bound."""
    radicalised: int = 0
    """Citizens ADR-033's push moved this update."""


PUSH_COUNTED = 0.01
"""A citizen counts as pushed (`radicalised`) when anger x salience reaches this share of the step: anger is an
exponential blend that never reaches exactly 0, and a push of 1e-9 is not a radicalised citizen."""


@dataclass(frozen=True)
class Mood:
    """What ADR-033 reads off the citizens: each one's anger and the salience a shock left them, in citizen
    order, and the factors of the president they are angry at (None: no president, nobody is pushed)."""

    anger: np.ndarray
    salience: np.ndarray
    president: np.ndarray | None


def update_latent_factors(
    factors: np.ndarray, anchors: np.ndarray, edges: NeighbourEdges, config: DynamicsConfig, rng: np.random.Generator,
    mood: Mood | None = None,
) -> DynamicsStep:
    """One Friedkin-Johnsen update with bounded confidence (see the module docstring), and with a `mood`
    ADR-033's two couplings: anger narrows a citizen's confidence bound, and an angry citizen the shock
    reached steps away from the president. With radical_step and anger_narrows_bound at 0 the mood is
    never read, so the neutral settings stay exactly neutral."""
    innovation = rng.normal(0.0, 1.0, size=factors.shape)
    toward = factors[edges.target] - factors[edges.source]
    bound = np.full(len(factors), config.confidence_bound)
    if mood is not None and config.anger_narrows_bound > 0:
        bound = bound * (1.0 - config.anger_narrows_bound * mood.anger)
    within = np.linalg.norm(toward, axis=1) <= bound[edges.source]
    counts = np.bincount(edges.source[within], minlength=len(factors))
    sums = np.zeros_like(factors)
    np.add.at(sums, edges.source[within], toward[within])
    pull = sums / np.maximum(counts, 1)[:, None]  # m_i - f_i; zero where nobody is within the bound
    step = config.influence_step * pull
    pushed = 0
    if mood is not None and mood.president is not None and config.radical_step > 0:
        away = factors - mood.president
        distance = np.linalg.norm(away, axis=1, keepdims=True)
        direction = np.divide(away, distance, out=np.zeros_like(away), where=distance > 0)
        push = config.radical_step * (mood.anger * mood.salience)[:, None] * direction
        step = step + push
        pushed = int((np.linalg.norm(push, axis=1) > PUSH_COUNTED * config.radical_step).sum())
    s = config.susceptibility
    moved = (1.0 - s) * anchors + s * (factors + step) + config.drift_std * innovation
    shifts = np.linalg.norm(moved - factors, axis=1)
    return DynamicsStep(
        factors=moved, mean_shift=float(shifts.mean()) if len(shifts) else 0.0,
        max_shift=float(shifts.max()) if len(shifts) else 0.0, influenced=int((counts > 0).sum()), radicalised=pushed,
    )


def current_factors(citizens: Sequence[Citizen], structure: LatentStructure) -> np.ndarray:
    """Every citizen's factors, row i for citizen_id i: where they have moved to, or their
    initial factors before the first update."""
    return np.array([
        citizen.latent_factors if citizen.latent_factors is not None else structure.anchors[citizen.citizen_id]
        for citizen in citizens
    ], dtype=float).reshape(-1, structure.anchors.shape[1])


def shift_stance(citizen: Citizen, structure: LatentStructure, issue: int, logit: float, anchor_follow: float = 0.0) -> None:
    """ADR-017: move one citizen `logit` (signed, toward the issue's high pole) on one issue, along that
    issue's loading, so the issues that load with it move too; the dynamics then pull them back.
    ADR-032 D: with `anchor_follow` > 0 the citizen's anchor moves that share of the same step, so part of
    the stance stays (the citizen's own anchor starts as the structure's, or a newcomer's, ADR-035)."""
    loading = structure.loadings[issue]
    step = logit * loading / float(loading @ loading)
    factors = current_factors([citizen], structure) + step
    citizen.latent_factors = tuple(float(x) for x in factors[0])
    citizen.issue_positions = tuple(float(x) for x in structure.positions(factors, [citizen.citizen_id])[0])
    if anchor_follow > 0:
        anchor = np.array(citizen.anchor_factors if citizen.anchor_factors is not None else structure.anchors[citizen.citizen_id])
        citizen.anchor_factors = tuple(float(x) for x in anchor + anchor_follow * step)


_LOGIT_EDGE = 1e-6
"""A stated position of exactly 0 or 1 (apply_shifts clamps there) is read as this far inside, so its logit is finite."""


def _logit(p: float) -> float:
    p = min(max(p, _LOGIT_EDGE), 1.0 - _LOGIT_EDGE)
    return float(np.log(p / (1.0 - p)))


def persuade(
    citizens: Sequence[Citizen], structure: LatentStructure, speaker: Citizen, issues: Sequence[int], step: float,
    anchor_follow: float = 0.0,
) -> int:
    """ADR-043 option C: on each issue the speaker restated, every other citizen closes `step` x their enthusiasm
    of the logit gap between their view and the speaker's stated position, through `shift_stance` (the issues that
    load with it move too). With `step` <= 1 nobody goes past the stated position. Returns the citizens moved by a
    counted amount: enthusiasm reaching PUSH_COUNTED, the share of the step `radicalised` counts by."""
    assert speaker.revealed_position is not None
    moved: set[int] = set()
    for issue in issues:
        stated = _logit(speaker.revealed_position[issue])
        for citizen in citizens:
            enthusiasm = citizen.enthusiasm or 0.0
            if citizen is speaker or enthusiasm <= 0.0:
                continue
            shift_stance(citizen, structure, issue, step * enthusiasm * (stated - _logit(citizen.issue_positions[issue])), anchor_follow)
            if enthusiasm >= PUSH_COUNTED:
                moved.add(citizen.citizen_id)
    return len(moved)


def _anchors(citizens: Sequence[Citizen], structure: LatentStructure) -> np.ndarray:
    """Every citizen's anchor, row i for citizen_id i: the structure's, except where a citizen carries their own
    (a newcomer's, ADR-035)."""
    if not any(c.anchor_factors is not None for c in citizens):
        return structure.anchors
    anchors = structure.anchors.copy()
    for i, citizen in enumerate(citizens):
        if citizen.anchor_factors is not None:
            anchors[i] = citizen.anchor_factors
    return anchors


def _mood(citizens: Sequence[Citizen], factors: np.ndarray) -> Mood:
    """Each citizen's anger (0 where untracked) and shock salience, and the factors of the president they are
    angry at: the one the emotions phase appraises (emotions._update_emotions), the sitting president with a
    revealed position, so the push and the anger agree on who that is."""
    president = next((i for i, c in enumerate(citizens) if c.office == Office.PRESIDENT and c.revealed_position is not None), None)
    return Mood(
        anger=np.array([c.anger or 0.0 for c in citizens], dtype=float),
        salience=np.array([c.event_salience for c in citizens], dtype=float),
        president=None if president is None else factors[president],
    )


def apply_dynamics(
    citizens: Sequence[Citizen], structure: LatentStructure, edges: NeighbourEdges, config: DynamicsConfig,
    rng: np.random.Generator,
) -> DynamicsStep:
    """Move every citizen's factors one update and recompute their issue positions."""
    if [c.citizen_id for c in citizens] != list(range(len(citizens))):
        raise ValueError("apply_dynamics needs the whole population, ordered by citizen_id")
    factors = current_factors(citizens, structure)
    moody = config.radical_step > 0 or config.anger_narrows_bound > 0  # else the mood is never read: do not build it
    step = update_latent_factors(factors, _anchors(citizens, structure), edges, config, rng, mood=_mood(citizens, factors) if moody else None)
    positions = structure.positions(step.factors)
    for citizen, moved, issue_positions in zip(citizens, step.factors, positions):
        citizen.latent_factors = tuple(float(x) for x in moved)
        citizen.issue_positions = tuple(float(x) for x in issue_positions)
    return step
