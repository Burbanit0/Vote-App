"""Tests for Phase 4.5.a.7 — simulation_compare on FastAPI (/api/v2/simulations)."""

import pytest

import api.domain.simulations.compare as compare_module
import api.engine.utils.gibbard_satterthwaite as gibbard

CANDS = ["Alice", "Bob", "Charlie"]


class TestManipulability:
    @pytest.fixture(autouse=True)
    def _few_elections(self, monkeypatch):
        monkeypatch.setattr(compare_module, "_MAX_ELECTIONS", 20)

    def test_happy_path(self, client):
        r = client.get("/api/v2/simulations/manipulability",
                       params={"num_candidates": 3, "num_voters": 60, "num_trials": 10})
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["num_candidates"] == 3
        assert body["num_elections"] == 20
        assert isinstance(body["results"], list) and body["results"]
        for m in body["results"]:
            assert m["num_sampled"] == 200
            assert m["group"] >= 1 and m["margin"] >= 0
            assert 0 <= m["num_elections_with_gain"] <= 20

    def test_specific_methods(self, client):
        r = client.get("/api/v2/simulations/manipulability",
                       params={"num_voters": 60, "num_trials": 10, "methods": "plurality,borda"})
        assert r.status_code == 200, r.text
        assert {m["method"] for m in r.json()["results"]} == {"plurality", "borda"}

    def test_the_figure_is_the_average_of_the_elections(self, client, monkeypatch):
        rates = {}
        real = compare_module._groups
        monkeypatch.setattr(compare_module, "_groups", lambda r: rates.update(r) or real(r))
        r = client.get("/api/v2/simulations/manipulability",
                       params={"num_candidates": 3, "num_voters": 60, "seed": 3})
        assert r.status_code == 200, r.text
        for m in r.json()["results"]:
            per_election = rates[m["method"]]
            assert len(per_election) == 20
            assert m["manipulability_rate"] == round(sum(per_election) / 20, 2)
            assert m["num_elections_with_gain"] == sum(x > 0 for x in per_election)
        # The elections differ: the same one 20 times would give one value per method.
        assert any(len(set(v)) > 1 for v in rates.values())

    def test_a_method_named_twice_is_counted_once(self, client):
        r = client.get("/api/v2/simulations/manipulability",
                       params={"num_voters": 60, "methods": "borda,borda", "seed": 1})
        assert r.status_code == 200, r.text
        assert [(m["method"], m["num_sampled"]) for m in r.json()["results"]] == [("borda", 200)]

    def test_an_unknown_method_comes_last_and_has_no_group(self, client):
        r = client.get("/api/v2/simulations/manipulability",
                       params={"num_voters": 60, "methods": "nope,plurality", "seed": 1})
        assert r.status_code == 200, r.text
        last = r.json()["results"][-1]
        assert (last["method"], last["manipulability_rate"], last["group"]) == ("nope", None, None)

    def test_a_method_that_raises_leaves_the_others_standing(self, client, monkeypatch, caplog):
        real = gibbard.compute_manipulability_index
        monkeypatch.setattr(
            gibbard, "compute_manipulability_index",
            lambda method, *a, **kw: 1 / 0 if method == "borda" else real(method, *a, **kw))
        with caplog.at_level("WARNING"):
            r = client.get("/api/v2/simulations/manipulability",
                           params={"num_voters": 60, "methods": "borda,plurality", "seed": 1})
        assert r.status_code == 200, r.text
        first, last = r.json()["results"]
        assert (first["method"], first["group"]) == ("plurality", 1)
        assert (last["method"], last["manipulability_rate"]) == ("borda", None)
        assert "division by zero" in last["error"]
        assert "simulation.manipulability.method_failed" in caplog.text

    def test_the_request_is_held_to_its_limits(self, client):
        r = client.get("/api/v2/simulations/manipulability", params={
            "num_voters": 2000, "num_trials": 500, "methods": "plurality", "seed": 1})
        assert r.status_code == 200, r.text
        assert (r.json()["num_voters"], r.json()["num_trials"]) == (500, 50)

    def test_the_same_seed_gives_the_same_electorates(self, client, monkeypatch):
        """Read on the rankings: the figures are often all 0, with or without a seed."""
        seen = []
        real = compare_module.ranking
        monkeypatch.setattr(compare_module, "ranking",
                            lambda *a: seen.append(real(*a)) or seen[-1])
        params = {"num_candidates": 4, "num_voters": 60, "seed": 7, "methods": "plurality"}
        first = client.get("/api/v2/simulations/manipulability", params=params)
        assert first.status_code == 200, first.text
        assert first.json() == client.get("/api/v2/simulations/manipulability", params=params).json()
        assert seen[:len(seen) // 2] == seen[len(seen) // 2:]

    def test_candidate_positions_set_the_electorate(self, client, monkeypatch):
        """One candidate amid the voters, one in a far corner: nearly all rank the first one
        first, so the positions sent are the ones used, and they set the number of candidates."""
        firsts = []
        monkeypatch.setattr(
            compare_module, "ranking",
            lambda names, key, voter: firsts.append(max(names, key=key)) or sorted(names, key=key, reverse=True),
        )
        got = client.get("/api/v2/simulations/manipulability", params={
            "num_candidates": 8, "num_voters": 60, "seed": 1, "methods": "borda",
            "candidate_x": [1.0, 0.0], "candidate_y": [1.0, 0.0],
        })
        assert got.status_code == 200, got.text
        assert got.json()["num_candidates"] == 2
        assert firsts.count("Bob") > 0.85 * len(firsts)

    def test_positions_must_pair_up(self, client):
        r = client.get("/api/v2/simulations/manipulability",
                       params={"candidate_x": [0.1, 0.2, 0.3], "candidate_y": [0.1, 0.2]})
        assert r.status_code == 400, r.text

    def test_the_default_electorate_is_not_of_one_mind(self, client, monkeypatch):
        """The chart's old population gave nearly every voter the same ranking."""
        seen = []
        monkeypatch.setattr(
            compare_module, "ranking",
            lambda names, key, voter: seen.append(tuple(sorted(names, key=key))) or list(seen[-1]),
        )
        r = client.get("/api/v2/simulations/manipulability",
                       params={"num_candidates": 3, "num_voters": 300, "seed": 42, "methods": "plurality"})
        assert r.status_code == 200, r.text
        one_election = seen[:300]
        assert len(set(one_election)) == 6
        assert max(one_election.count(o) for o in set(one_election)) < 150

    def test_500_and_logs_on_population_build_failure(self, client, monkeypatch, caplog):
        def _boom(*a, **kw):
            raise RuntimeError("engine exploded")
        monkeypatch.setattr(compare_module, "_assembly_voters", _boom)
        with caplog.at_level("WARNING"):
            r = client.get("/api/v2/simulations/manipulability",
                           params={"num_candidates": 3, "num_voters": 60, "num_trials": 10})
        assert r.status_code == 500
        assert "engine exploded" in r.json()["detail"]
        assert "simulation.manipulability.population_build_failed" in caplog.text


@pytest.mark.parametrize("size,elections", [
    ((3, 300, 10), 300),   # the chart's default
    ((3, 500, 10), 185),
    ((8, 500, 10), 15),    # the chart's largest
    ((8, 500, 50), 5),     # the route's largest
    ((2, 50, 10), 300),
])
def test_the_number_of_elections_falls_as_the_request_grows(size, elections):
    assert compare_module._elections_for(*size) == elections


@pytest.mark.parametrize("elections,student", [(5, 2.776), (15, 2.145), (300, 1.968)])
def test_the_interval_widens_when_the_elections_are_few(elections, student):
    assert compare_module._t95(elections) == pytest.approx(student, abs=0.05)


@pytest.mark.parametrize("rates,groups", [
    # Nothing ever differs.
    ({"a": [0] * 10, "b": [0] * 10}, {"a": 1, "b": 1}),
    # b is above a in every election.
    ({"b": [5, 6] * 5, "a": [0] * 10}, {"a": 1, "b": 2}),
    # One lucky election does not separate them.
    ({"a": [0] * 10, "b": [30] + [0] * 9}, {"a": 1, "b": 1}),
    # c is above a in every election, but neither differs from b: nothing is cut between them.
    ({"a": [0] * 6, "b": [6, 0, 0, 6, 0, 0], "c": [3, 2, 2, 3, 2, 2]},
     {"a": 1, "b": 1, "c": 1}),
])
def test_methods_the_elections_do_not_tell_apart_share_a_group(rates, groups):
    assert compare_module._groups(rates) == groups


class TestVoteSteps:
    def test_plurality(self, client):
        r = client.post("/api/v2/simulations/vote-steps",
                        json={"method": "plurality", "num_voters": 50, "candidates": CANDS})
        assert r.status_code == 200, r.text
        assert r.json()["method"] == "plurality"

    def test_approval_elects_the_most_approved(self, client):
        r = client.post("/api/v2/simulations/vote-steps",
                        json={"method": "approval", "num_voters": 50, "candidates": CANDS})
        assert r.status_code == 200, r.text
        body = r.json()
        scores = body["approval_scores"]
        assert body["winner"] == min(scores, key=lambda c: (-scores[c], c))

    def test_irv(self, client):
        r = client.post("/api/v2/simulations/vote-steps",
                        json={"method": "irv", "num_voters": 50, "candidates": CANDS})
        assert r.status_code == 200, r.text
        assert "rounds" in r.json()

    def test_borda(self, client):
        r = client.post("/api/v2/simulations/vote-steps",
                        json={"method": "borda", "num_voters": 50, "candidates": CANDS})
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["method"] == "borda"
        # One step per rank, cumulative tally grows to cover every candidate.
        assert len(body["steps"]) == len(CANDS)
        assert set(body["steps"][-1]["tally"]) == set(CANDS)
        assert body["winner"] in CANDS

    def test_schulze(self, client):
        r = client.post("/api/v2/simulations/vote-steps",
                        json={"method": "schulze", "num_voters": 50, "candidates": CANDS})
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["method"] == "schulze"
        assert set(body["duel_matrix"]) == set(CANDS)
        assert body["winner"] in CANDS

    def test_invalid_method_422(self, client):
        """The worker still answers a direct call with 400; over HTTP the schema's
        Literal catches it first, as on the seven endpoints #611 converted."""
        r = client.post("/api/v2/simulations/vote-steps",
                        json={"method": "nonsense", "num_voters": 50, "candidates": CANDS})
        assert r.status_code == 422, r.text

    def test_duplicate_candidate_names_are_rejected(self, client):
        """Schulze built a pairwise dict over distinct names and then asked it for
        the pair ('Alice', 'Alice'): a KeyError, served as a 500."""
        for method in ("schulze", "plurality", "borda", "irv", "approval"):
            r = client.post("/api/v2/simulations/vote-steps",
                            json={"method": method, "num_voters": 20,
                                  "candidates": ["Alice", "Alice", "Bob"]})
            assert r.status_code == 422, (method, r.text)
            assert "Duplicate candidate name" in r.text




def test_the_borda_replay_counts_a_short_ballot_by_the_field():
    """No ballot ranks all three, so points by the longest ballot would differ from the engine's (D4)."""
    steps, winner = compare_module._borda_steps([["A", "B"], ["C"], ["C"]])
    assert steps[-1]["tally"] == {"A": 2, "B": 1, "C": 4}
    assert winner == "C"
