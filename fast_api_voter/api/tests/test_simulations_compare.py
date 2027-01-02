"""Tests for Phase 4.5.a.7 — simulation_compare on FastAPI (/api/v2/simulations)."""

import api.domain.simulations.compare as compare_module

CANDS = ["Alice", "Bob", "Charlie"]


class TestManipulability:
    def test_happy_path(self, client):
        r = client.get("/api/v2/simulations/manipulability",
                       params={"num_candidates": 3, "num_voters": 60, "num_trials": 10})
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["num_candidates"] == 3
        assert isinstance(body["results"], list) and body["results"]

    def test_specific_methods(self, client):
        r = client.get("/api/v2/simulations/manipulability",
                       params={"num_voters": 60, "num_trials": 10, "methods": "plurality,borda"})
        assert r.status_code == 200, r.text
        assert {m["method"] for m in r.json()["results"]} == {"plurality", "borda"}

    def test_the_same_seed_gives_the_same_electorate(self, client, monkeypatch):
        """Read on the rankings: the figures are often all 0, with or without a seed."""
        seen = []
        real = compare_module.ranking
        monkeypatch.setattr(compare_module, "ranking",
                            lambda *a: seen.append(real(*a)) or seen[-1])
        params = {"num_candidates": 4, "num_voters": 60, "seed": 7, "methods": "plurality"}
        first = client.get("/api/v2/simulations/manipulability", params=params)
        assert first.status_code == 200, first.text
        assert first.json() == client.get("/api/v2/simulations/manipulability", params=params).json()
        assert seen[:60] == seen[60:]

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
        assert firsts.count("Bob") > 50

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
        assert len(set(seen)) == 6
        assert max(seen.count(o) for o in set(seen)) < 150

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
