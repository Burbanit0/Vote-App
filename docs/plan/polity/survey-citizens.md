# Citizens from survey data: what exists and what it could fill

> **status:** live, written 2026-12-30 (DATA-10). A study waiting for a decision: nothing was built when it was written, no survey data file was downloaded,
> no account was created and no terms were accepted. The terms of use are only partly read
> ([section 3](#3-what-the-terms-allow)).

**Note, 2027-01-01.** This page was written on 2026-12-30 and is kept as the record the owner decided from. He chose
design A that day. A is built ([ADR-055](../../adr/ADR-055-oriented-issues.md)) and on in the scenario profile's rule
runs, not in its model runs (except under `--compare`); its test results are in
[orient-issues-test.md](orient-issues-test.md#results). Design B is still open. The table in section 1 and "which way is
random" describe the config defaults, where A is off. In those rule runs, judging a budget cut now also reads priorities
([ADR-053](../../adr/ADR-053-budget-money-and-journal.md)), which section 4 does not list.

## The answer

- **Surveys can fill some settings, not all.** They ask for opinions on some of our issues, what matters most to people,
  and whether they voted. **No rule of the simulator reads a citizen's trust**, so trust answers have nowhere to go today.
- **The French file that is easiest to check has almost no opinions on our issues.** The international study that carries
  it (CSES) has trust, turnout, party closeness, left-right and a question on referendums. The American study (ANES) asks
  about many of our issues.
- **The terms are not clear enough to publish anything derived from these surveys yet.** Several pages refused automated
  reading or did not answer. Someone has to read them.
- **One gap needs no survey.** Today, whether two related issues go together or against each other is a coin flip in each
  run. That can be fixed by hand.
- **My recommendation:** if that gap matters to you, fix it by hand first. Use survey data only if you want the numbers
  themselves to come from a real country.

## 1. What a citizen is drawn with today

Each founding citizen gets 20 opinions (from two hidden "leanings" plus noise), 20 issue weights, a tolerance (how far a
candidate may be and still be acceptable), an ambition and a wake-up threshold for protest. The last four are drawn
separately from the opinions and from each other
([`citizen.py`](../../../fast_api_voter/api/domain/polity/citizen.py)).

Measured on seeds 1-30, 100 citizens each, with
[`polity_citizen_draws.py`](../../../fast_api_voter/scripts/polity_citizen_draws.py) (a description, not a test):

| two issues whose "high" ends usually go together | runs where they do, out of 30 |
|---|---|
| high taxes, large public services | 15 |
| generous welfare, universal public care | 11 |
| climate first, renewables only | 18 |
| open immigration, international integration | 16 |

- Issues are strongly tied to each other (correlation typically 0.54, median run), but **which way is random**: from
  -0.96 to +0.94 for taxes and services. This follows from how they are drawn. Which pairs "usually go together" is my
  reading of the labels, not a measurement.
- A citizen's most important issue weighs 0.17 of the total (median); equal weights would be 0.05.
- Tolerance, ambition, wake-up threshold, a citizen's average opinion and their first issue's weight are unrelated (mean
  correlation 0.08, about what chance gives with 100 people).

## 2. What the surveys offer

| | ANES (United States) | French Election Study 2022 | ENEF 2022 (France, CEVIPOF) |
|---|---|---|---|
| What it is | interviews before and after each presidential election, since 1948 ([Wikipedia](https://en.wikipedia.org/wiki/American_National_Election_Studies)) | an online panel in 5 waves, 2021-2022; one wave is France's part of CSES ([CSES design](https://access.gesis.org/dbk/78372), [wave 1](https://api.datacite.org/dois/10.21410/7E4/UQ55HB)) | an online panel of over 10,000 registered voters ([announcement](https://www.sciencespo.fr/recherche/fr/actualites/science-ouverte-l-enquete-electorale-2022-du-cevipof-publiee-par-le-cdsp/)) |
| Sample | 8,280 in 2020 ([as used here](https://arxiv.org/pdf/2411.03321)) | 1,575 in the CSES part, after the presidential election ([CSES design](https://access.gesis.org/dbk/78372)) | 12,706 in wave 10 ([record](https://api.datacite.org/dois/10.21410/7E4/M9OMPY)) |
| Opinions on issues | yes: public services, health insurance, defence, jobs, environment, immigration, abortion and more ([list](https://arxiv.org/pdf/2410.20746)) | wave 1 asks opinions "on a series of issues" ([record](https://api.datacite.org/dois/10.21410/7E4/UQ55HB)); **of ours, the CSES part has only referendums** (Q05c, [variables](https://access.gesis.org/dbk/78369)) | not checked |
| What matters most | free-text answers on problems, 2020 ([as used here](https://arxiv.org/pdf/2609.30030)) | wave 1 covers which campaign issues stand out ([record](https://api.datacite.org/dois/10.21410/7E4/UQ55HB)) | not checked |
| Trust | trust in government, trust in people ([list](https://arxiv.org/pdf/2410.20746)) | parliament, government, parties, scientists, traditional and social media ([variables](https://access.gesis.org/dbk/78369)) | not checked |
| Voting | voted at the previous election ([list](https://arxiv.org/pdf/2410.20746)) | voted in 2022 and in 2017 ([variables](https://access.gesis.org/dbk/78369)) | second-round intention, first-round vote and why people voted or abstained; 12 waves, April 2021 to June 2022 ([record](https://api.datacite.org/dois/10.21410/7E4/M9OMPY)) |

**Limits of this table.** I did not read ANES's own codebook, nor the French data portal's pages: the ANES site and the
portal refuse automated reading. The ANES column rests on research papers that reproduce its questions, so its list may
be incomplete. Turnout in a survey is what people say they did.

## 3. What the terms allow

This repository is public, under the MIT licence.

| source | what I read | what is still unknown |
|---|---|---|
| ANES | use only for research or statistics, do not identify respondents, cite it ([quoted by a third party](https://github.com/jamesmartherus/anesr)) | redistribution, derived figures, registration. [ANES's own page](https://electionstudies.org/data-center/) was not read |
| CSES | "a single, free, public dataset", with a citation to give ([introduction](https://access.gesis.org/dbk/78368)) | I found no licence in that document; the [download page](https://cses.org/data-download/cses-module-6-2021-2026/) did not answer |
| French Election Study (data portal) | nothing | the access conditions of each wave |
| ENEF 2022 (through Sciences Po's data centre, CDSP) | for researchers, students and engineers, after accepting terms ([announcement](https://www.sciencespo.fr/recherche/fr/actualites/science-ouverte-l-enquete-electorale-2022-du-cevipof-publiee-par-le-cdsp/)); "restricted access" and CC BY-SA 4.0 ([record](https://api.datacite.org/dois/10.21410/7E4/M9OMPY)) | the [terms themselves](https://data.sciencespo.fr/misc/cond_jur/ToU.pdf): not read, the portal asks automated readers to stay off that page |

- **No respondent's answers should go into the repository**, from any of these.
- **Nothing I read says whether a table of fitted numbers** (averages, correlations) may be published. Treat it as not
  allowed until the terms or the study's team say so.
- CC BY-SA asks that adaptations keep the same licence. Whether our fitted numbers would count as an adaptation, I do not
  know.

A lead outside this study's scope: the European Social Survey publishes its data under
[CC BY-NC-SA 4.0](https://www.europeansocialsurvey.org/contact/disclaimer) (non-commercial use). I did not look at its
contents.

## 4. Which settings could be filled

| setting | what the rules do with it | survey material | fit |
|---|---|---|---|
| **Starting opinions** (20) | every vote, the founding parties, the gap with the president | ANES issue questions; possibly French wave 1; CSES for referendums only | partial. The ANES list I read covers about 9 of our 20 issues, and none of agriculture, technology or direct democracy |
| **Priorities** (20 weights) | every vote, the citizen chamber's votes on bills, the president's broken-pledge gap, what a model leader is told they care about | most important problem (ANES free text, French wave 1) | partial. Free text must be sorted into our 20 issues, and one "most important" answer is not 20 weights |
| **Habit of voting** | no setting of a citizen's own. Citizens stay home for three reasons: anger (some give up until it falls, a few for good), indifference (nobody worth the trip), and, with a model only, 5% kept home at random at each vote (scenario profile) | voted at this election and the previous one | good material, two observations per person. Needs a new per-citizen setting, set so it does not count the other two reasons twice |
| **Trust** | **nothing reads it** | several questions | none without a new rule |
| Party closeness | a citizen's party is the nearest platform; in the current profiles, belonging adds nothing to a candidate's score, except that in model runs a scandal costs a president half as much with their own party | "do you feel close to a party" | not worth it alone |
| Tolerance | the blank vote, staying home, approval of the president, anger | no direct question seen | none |
| Ambition, wake-up threshold | candidacy, protest | no direct question seen | none |

Two things any design has to handle:

- **Newcomers.** The scenario profile replaces 3% of citizens a year, so after 30 years about 6 in 10 are no longer
  founding citizens (my arithmetic). A newcomer takes the two leanings from the people around them, and the issue-by-issue
  personal remainder from the person they replace, so survey opinions are passed on, with drift. Their issue weights, tolerance, ambition and wake-up threshold are drawn fresh: weights (and a
  voting habit, if added) must come from the same source, or the survey's share fades.
- **Opinions move.** At each step, opinions are recomputed from the two hidden leanings. Survey opinions pasted in as
  they are would be overwritten: they have to be expressed as leanings plus a personal remainder.

## 5. Designs

All the effects below are **expectations**: none was measured. All need engine work, a new profile version, and a new
reading of the [realism targets](realism-targets.md), because some settings (turnout among them) were tuned on today's
citizens.

| design | what it is | expected effect | cost and risk |
|---|---|---|---|
| **A. Orient by hand** | decide which end of each issue goes with which; keep the random strengths | related issues go together the same way in every run; parties easier to read as left or right. Effect on turnout or number of parties: unknown | small; no data, no terms. The directions are our opinion |
| **B. Fitted numbers** | someone obtains a survey under its terms and runs a fitting script on their own computer; only summary numbers enter the repository | as A, with real directions and strengths; priorities closer to what people name; if a voting habit is added, some people stay home election after election, on top of those who give up (in model runs it could replace the random 5%) | medium; needs terms that allow publishing the numbers |
| **C. One citizen = one respondent** | each citizen copies a real person's answers, as some election studies with language models do ([example](https://arxiv.org/pdf/2410.20746)) | the most realistic mixtures of opinions, turnout and trust | respondents' answers would end up in run journals, and from there in the example run or the public site. **Not recommended** |

**Which country, for B.** France is closer to our institutions (a two-round president), and its CSES file holds trust and
two elections of turnout in one place, but almost no issue opinions. ANES has the richer opinions. Mixing two countries in one
citizen would describe nobody.

## What to decide

1. Whether this is worth doing, and if so A, B or both.
2. For B: the country, and someone who reads the terms (or writes to the study's team) before any download.
3. Whether trust should do something in the rules. That is a new mechanism, whatever the numbers come from.
