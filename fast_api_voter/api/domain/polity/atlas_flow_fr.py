"""The French of atlas_flow's journal sentences, for the atlas when the app is in French (/admin/atlas).
One sentence for each one the page shows (atlas_flow._QUIET ones get none); a type the English gives its bare name
to has a French name here."""
from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from typing import Any

from api.domain.polity.atlas_flow import _top_seats, listed

Event = Mapping[str, Any]
_Say = Callable[[Event, Mapping[str, Any], Any, str], str]

_NBSP = "\u00a0"
_ROLES = {"president": "du président", "nominee": "du candidat", "coalition": "de coalition"}
_MOVES = {"none": "aucun", "join": "rejoindre", "leave": "quitter", "found": "fonder"}
_VOTES = {"yes": "oui", "no": "non", "none": "sans réponse"}
_RULES = {"sticker": "immobile", "aggregator": "agrégateur", "hunter": "chasseur", "explorer": "explorateur"}
_STORIES = {"bill": "un projet de loi", "pledge": "une promesse", "scandal": "un scandale",
            "petition": "une pétition", "rupture": "une candidature de rupture", "confidence_vote": "un vote de confiance"}
_OFFICES = {"president": "le président"}
_AUDIENCES = {"base": "de la base du parti", "undecided": "des indécis"}

NAMES: dict[str, str] = {
    "scandal_occurred": "un scandale éclate", "economic_shock_tick": "choc économique", "extra_legal_act": "acte hors la loi",
    "party_nomination_choice": "choix d’investiture", "nomination_lost": "investiture perdue",
    "vote_intention_poll": "sondage d’intentions de vote", "clamped_at_bound": "valeur ramenée à la borne",
    "campaign_positioning": "positionnement de campagne", "election_no_winner": "élection sans vainqueur",
    "election_invalidated": "élection invalidée", "mandate_pledge_declared": "promesse de mandat",
    "coalition_failed": "coalition impossible", "stakeholders_drawn": "tirage des citoyens avec un but",
    "stakeholder_turn": "tour d’un citoyen avec un but", "private_message": "message privé", "referendum_held": "référendum tenu",
    "candidacy_declared": "candidature déclarée", "policy_status": "état des politiques", "budget_status": "état du budget",
    "bill_blocked": "projet de loi bloqué", "press_chosen": "choix de la presse", "emotions_updated": "émotions mises à jour",
    "engagement_updated": "engagement mis à jour", "representative_response": "réponse de l’élu",
    "mandate_deviation_recorded": "écart au mandat noté", "press_story": "article de presse", "recalled": "élu rappelé",
    "snap_election_triggered": "élection anticipée déclenchée", "opinion_dynamics_step": "les opinions évoluent",
}
"""The types summary() names by their own name (`kind.replace("_", " ")`)."""


def _n(value: Any, places: int = 2) -> str:
    return f"{value:.{places}f}".replace(".", ",")


def _v(value: Any) -> str:
    """A journaled value as it is, with the French decimal comma."""
    return str(value).replace(".", ",") if isinstance(value, float) else str(value)


def _pc(ratio: Any) -> str:
    return f"{ratio:.0%}"[:-1] + f"{_NBSP}%"


def _drafter(p: Mapping[str, Any]) -> str:
    if p.get("agenda_setter") == "government":
        return f"le gouvernement, parti {p.get('proposer')}"
    return f"le citoyen {p.get('proposer')}, président"


def _count(n: Any, *words: str) -> str:
    """"1 siège", "2 citoyens touchés": each word takes the plural from two up."""
    end = "s" if isinstance(n, int) and n > 1 else ""
    return " ".join([str(n), *(word + end for word in words)])


def _move(move: str) -> str:
    """The journal writes the party after the verb: "join 2", "found 5", "leave"."""
    verb, _, party = move.partition(" ")
    return _MOVES.get(verb, verb) + (f" le parti {party}" if party else "")


def _passes(p: Mapping[str, Any]) -> str:
    return "bloqué" if p.get("blocked") else "adopté" if p.get("passed") else "rejeté"


SENTENCES: dict[str, _Say] = {
    "elected": lambda e, p, cid, who: (
        f"le citoyen {cid} est élu {'président' if p.get('office') == 'president' else p.get('office')}"
        + (f" ({p['abstained']} abstentions)" if p.get("abstained") is not None else "")
    ),
    "candidacy_considered": lambda e, p, cid, who: (
        f"{who} {'se déclare' if p.get('outcome') else 'renonce'} (motif {e.get('motif')})"
    ),
    "forum_post": lambda e, p, cid, who: (
        f"{who} publie{_NBSP}; mouvement de parti{_NBSP}: {_move(p.get('party_move') or 'none')}"
        + (f"{_NBSP}; change d’avis sur l’enjeu {p['shift_issue']}" if p.get("shift_issue") not in (-1, None) else "")
    ),
    "citizen_replaced": lambda e, p, cid, who: (
        f"{who} remplacé par un nouveau venu (parti {p.get('party_id')}, avis tirés d’un cercle de {p.get('circle')})"
    ),
    "ties_rewired": lambda e, p, cid, who: (
        f"{p.get('moved')} liens sur {p.get('ties')} déplacés{_NBSP}; les avis de citoyens liés sont en moyenne "
        f"à {_n(p.get('mean_gap'))} les uns des autres"
    ),
    "party_repositioned": lambda e, p, cid, who: (
        f"le parti {p.get('party_id')} "
        + (f"a déplacé son programme de {_n(p.get('shift', 0), 3)}" if p.get("shift") else "a gardé son programme")
        + f" ({_RULES.get(p.get('rule', ''), p.get('rule'))}, part au sondage {_n(p.get('share', 0))})"
    ),
    "president_repositioned": lambda e, p, cid, who: f"{who} s’est rapproché des électeurs de {_n(p.get('shift', 0), 3)}",
    "press_news": lambda e, p, cid, who: f"la presse publie un article sur {_STORIES.get(p.get('kind', ''), p.get('kind'))}",
    "party_founded": lambda e, p, cid, who: f"parti {p.get('party_id')} fondé ({_count(p.get('members'), 'membre')})",
    "party_dissolved": lambda e, p, cid, who: f"parti {p.get('party_id')} dissous ({_count(p.get('members'), 'membre')})",
    "chamber_deliberation": lambda e, p, cid, who: (
        f"membre de la chambre {cid}{_NBSP}: motif {e.get('motif')} (écart {_n(p.get('chamber_deviation', 0))})"
    ),
    "coalition_formed": lambda e, p, cid, who: (
        f"coalition des partis {', '.join(map(str, p.get('coalition', [])))}"
        + (f" en {p['rounds_used']} tour{'s' if p['rounds_used'] > 1 else ''}" if p.get("rounds_used") is not None else "")
    ),
    "coalition_decision": lambda e, p, cid, who: (
        f"le parti {p.get('party_id')} {'rejoint' if p.get('action') == 1 else 'reste hors de'} la coalition du parti {p.get('initiator')}"
        + (f" (tour {p['round']})" if p.get("round") is not None else "")
        + (f", réponse de son chef, le citoyen {p['leader']}" if p.get("leader") is not None else "")
    ),
    "legislative_result": lambda e, p, cid, who: (
        f"assemblée{_NBSP}: " + ", ".join(f"parti {k} {_count(v, 'siège')}" for k, v in _top_seats(p))
    ),
    "bill_voted": lambda e, p, cid, who: (
        f"projet de loi {p.get('bill_id')} {'adopté' if p.get('passed') else 'rejeté'}{_NBSP}: "
        f"{p.get('yes_seats')} pour / {p.get('no_seats')} contre"
    ),
    "society_ended": lambda e, p, cid, who: (
        f"la société s’arrête à l’année {p.get('year')} ({'faillite' if p.get('cause') == 'bankruptcy' else p.get('cause')})"
        f"{_NBSP}: dette de {_v(round(p.get('debt', 0), 2))} au-dessus de {_v(p.get('ceiling'))}"
    ),
    "budget_voted": lambda e, p, cid, who: (
        f"budget {p.get('bill_id')} {_passes(p)}{_NBSP}: {p.get('yes_seats')} pour / {p.get('no_seats')} contre"
    ),
    "amendment_proposed": lambda e, p, cid, who: f"amendement proposé sur {p.get('article')} (aujourd’hui {_v(p.get('old'))})",
    "amendment_resolved": lambda e, p, cid, who: (
        f"amendement sur {p.get('article')} {'ratifié' if p.get('ratified') else 'rejeté'}{_NBSP}: "
        f"{p.get('yes')} oui sur {p.get('members')}"
    ),
    "constitution_amended": lambda e, p, cid, who: (
        f"constitution v{p.get('version')}{_NBSP}: {p.get('article')} {_v(p.get('old'))} -> {_v(p.get('new'))}"
    ),
    "confidence_vote_triggered": lambda e, p, cid, who: (
        f"vote de confiance sur {_OFFICES.get(p.get('office', ''), p.get('office'))}{_NBSP}: "
        + ("la légitimité est passée sous le plancher" if p.get("cause") == "legitimacy_floor"
           else f"la pétition a atteint {_pc(p.get('signed_ratio', 0))}")
    ),
    "confidence_vote_result": lambda e, p, cid, who: (
        f"vote de confiance{_NBSP}: {p.get('keep')} sur {p.get('ballots')} pour garder, "
        f"{'maintenu' if p.get('retained') else 'rappelé'}"
    ),
    "campaign_run": lambda e, p, cid, who: (
        f"le candidat {cid} fait campagne sur l’enjeu {p.get('issue')} auprès {_AUDIENCES.get(p.get('audience', ''), f"de {p.get('audience')}")} "
        f"({_count(p.get('citizens'), 'citoyen', 'touché')})"
    ),
    "agent_turn": lambda e, p, cid, who: (
        f"tour {_ROLES.get(p.get('role', ''), 'de l’agent')} {cid}"
        + (f"{_NBSP}: “{(p.get('note_to_self') or '')[:90]}”" if p.get("note_to_self") else "")
    ),
    "amendment_vote": lambda e, p, cid, who: (
        f"le membre de la chambre {cid} vote {_VOTES.get(p.get('vote', ''), '?')} sur {p.get('article')}"
    ),
    "sortition_rotation": lambda e, p, cid, who: (
        f"chambre renouvelée{_NBSP}: {len(p.get('seated', []))} membres tirés au sort"
    ),
}
_PETITION = {"petition_launched": "pétition lancée", "petition_expired": "pétition expirée"}


def summary(event: Event) -> str:
    """atlas_flow.summary, in French."""
    p: Mapping[str, Any] = event.get("payload") or {}
    kind, cid = str(event["event_type"]), event.get("citizen_id")
    if kind.startswith("petition_"):
        return f"{_PETITION.get(kind, kind)} contre le citoyen {p.get('target', cid)}{_NBSP}: {_pc(p.get('signed_ratio', 0))} de signataires"
    who = f"le citoyen {cid}" if cid is not None else "la société"
    if kind in SENTENCES:
        return SENTENCES[kind](event, p, cid, who)
    return NAMES.get(kind, kind.replace("_", " ")) + (f" ({who})" if cid is not None else "")


def _named(dimensions: Sequence[int], issues: Sequence[str]) -> str:
    return listed([issues[d] if d < len(issues) else f"enjeu {d}" for d in dimensions], "et")


def _budget_proposed(payload: Mapping[str, Any], issues: Sequence[str]) -> str:
    by = "le gouvernement" if payload.get("agenda_setter") == "government" else "le président"
    named = _named(payload.get("dimensions") or [], issues) or "aucune ligne déplacée"
    return f"budget {payload.get('bill_id')} proposé par {by}{_NBSP}: {named}"


def sentence(event: Event, issues: Sequence[str]) -> str:
    """summary(), with the bills' and budgets' sentences naming the issues (`issues`: their French names, by place)."""
    p, kind = event.get("payload") or {}, event["event_type"]
    if kind == "bill_proposed":
        return f"projet de loi {p['bill_id']} proposé par {_drafter(p)}{_NBSP}: {_named(p['dimensions'], issues)}"
    if kind == "budget_proposed":
        return _budget_proposed(p, issues)
    if kind == "bill_reviewed":
        return f"la chambre examine le projet de loi {p['bill_id']}{_NBSP}: {p['yes']} pour / {p['no']} contre"
    if kind == "bill_enacted":
        return f"le projet de loi {p['bill_id']} devient loi"
    if kind == "coalition_ruptured":
        parties, verb = ("le parti", "quitte") if len(p["leavers"]) == 1 else ("les partis", "quittent")
        over = "budget" if p.get("budget") else "projet de loi"
        return f"{parties} {' et '.join(map(str, p['leavers']))} {verb} le gouvernement sur le {over} {p['bill_id']}"
    return summary(event)
