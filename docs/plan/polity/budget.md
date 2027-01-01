# The budget: what exists, the studies, the designs

> **status:** written 2026-12-28; a page of studies. The owner chose design B and answered [the questions](#7-questions-for-the-owner) the same day. **Built: the first three pull requests** (who reacts, `budget.cut_reaction`, and before it the money, its journal and the yearly vote with the interest to cover, off by default, [ADR-053](../../adr/ADR-053-budget-money-and-journal.md), which holds the owner's two answers of 2026-12-29 on that interest) **and the bankruptcy ending** the owner added on 2026-12-28: a debt above 200% of GDP, 5 years of budget, ends the run. It replaces "debt has no fixed limit" below. The screen is built (#1360). **The test has run** ([budget-test.md](budget-test.md#results), 2026-12-31): `half-weak` was proposed, and **the owner turned it on the same day, with the president's block**, in the scenario profile's rule runs (version 23, [ADR-053](../../adr/ADR-053-budget-money-and-journal.md#turned-on-the-owners-2026-12-31)). The counts below are a description, not a confirmatory test. [Item 5 of the 0.4.0 features](features-0.4.0.md#5-budget) has the choices already made (2026-12-25 and 27): the full budget goes in 0.4.0; 70% of spending is already committed (50% and 85% are tested too); debt has no fixed limit but costs more and more; only citizens who care about an area react when it is cut, in a weak and a strong version; no drift such as gifts before an election is programmed, it is watched for.

## In short

- **A law costs nothing today.** There are positions on taxes and spending, and laws move them, but no money, no debt and no budget.
- **The voters already judge those moves**, each in proportion to how much they care about the issue. A budget must not count the same cut a second time.
- **The president's block is the main way a budget could fail.** In cohabitation, 39% of years, a third of bills become law, against 80% when the president's party governs, and the block stops nearly all the rest. The suggestion is no block on the budget ([Q3](#7-questions-for-the-owner)).
- **Few citizens both care and lose** when one area is cut: about 6 in 100. A weak reaction should change little.
- **Suggested first step:** one budget a year, voted by the assembly, over the positions that already exist, with a debt that costs more as it grows. Off by default, rule runs only. 5 or 6 pull requests.

## 1. What exists today

Checked in the code at `cabe1b26`, under `fast_api_voter/api/domain/polity/`.

| | today |
|---|---|
| The positions a budget would pay for | Six of the 20 issues (`agents.py`): taxation (low or high taxes), public spending (a lean state or large public services), welfare (individual responsibility or generous welfare), healthcare (private insurance or universal public care), education (school choice or a uniform public school), defence (low or high military spending). Taxation, public spending, welfare and defence can be read as amounts of money; the healthcare and education positions say **who provides**, not how much. |
| The policy in force | One number from 0 to 1 per issue, starting at the citizens' median ([ADR-009](../../adr/ADR-009-ordinary-legislation.md), `legislation.py`). |
| A law | Every half year, at most 2 issues, each moved at most 0.1 (`polity_config.yaml`), toward the president's position, or under cohabitation toward the government's platform. |
| The vote | A party votes yes if the bill brings policy closer to its platform. In scenario rule runs, coalition partners also back their government, the president can block under cohabitation, and two thirds of the seats override the block ([coalition rules](coalition-rules-tests.md), `profiles.py`). The model engine has neither discipline nor override. |
| The second chamber | A chamber of citizens drawn by lot sits in scenario runs. A majority of it can suspend a bill the assembly passed, for two quarters; the bill then returns for a second vote, and no new bill is proposed meanwhile. On the runs counted below it suspended 373 of the 805 bills it reviewed. |
| What the citizens make of it | At elections and in approval, each citizen judges whether policy came closer to them over the term, **weighted by their own priorities** (`simple_rules.policy_gain`, weight 2.0 in the exploration and scenario profiles). A move that hurts one side pleases the other. Anger comes from the distance to the president, not from laws. |
| Money | **None.** No revenue, no spending, no debt. A law costs nothing. The "economy" is a random series (`shock.py`) that no government decision moves. |

## 2. The counts

Rule engine, scenario profile version 19, 30 years, 100 citizens, 14 seats, seeds 1-30, coalition rules on. Settings and definitions were written into the script before its first run; the last table was added after it, and a review then moved the reading of a cut to the moment the law passes, and a second one added the chamber's count. Run again on version 19, which turned the blank return on the same day: the figures moved little.

These count a society without a budget: the script turns it off, which the profile has on since version 23.

```bash
cd fast_api_voter && PYTHONHASHSEED=0 python scripts/polity_budget_count.py   # CPU, under a minute
```

| | change of policy over 30 years: median (lowest to highest) | raises, cuts per run |
|---|---|---|
| taxation | 0.00 (−0.26 to +0.18) | 1.5, 1.6 |
| public spending | 0.00 (−0.21 to +0.30) | 1.6, 1.3 |
| welfare | 0.00 (−0.20 to +0.20) | 1.5, 1.5 |
| healthcare | 0.00 (−0.18 to +0.14) | 1.2, 1.2 |
| education | 0.00 (−0.22 to +0.10) | 1.1, 1.0 |
| defence | +0.01 (−0.20 to +0.29) | 1.5, 1.3 |

- **Spending and taxes move separately.** The mean change of the five spending positions minus that of taxation ends above +0.05 in 13 runs and below −0.05 in 6. Priced, today's laws would run a debt in some societies and a surplus in others.
- **Nothing links the two in people's heads.** 25% of citizens want lower taxes and more public spending than the starting policy, about what two unrelated views would give. No citizen has a view on debt.
- **Who cares.** A citizen's priorities over the 20 issues average 0.05 each. 13.4% put 0.10 or more on a given area, 4.5% put 0.15 or more, and 54% put 0.10 or more on at least one of the five.
- **Who is hit by a cut.** There are 6.3 cuts per run to the five areas, median size 0.10. Citizens who care (0.10) **and** wanted more: 6.0% on average, 14% at most. At 0.15: 2.0%, 8% at most.

| government when a bill is first read | share of years | bills enacted | not enacted because the president blocked |
|---|---|---|---|
| the president's party governs | 60% | 591 of 736 (80%) | 2 |
| cohabitation | 39% | 187 of 601 (31%) | 394 |
| no coalition | under 1% | 4 of 4 | 0 |

A budget is not a bill of two issues, so these are a guide to where it would fail, not a forecast of how often.

## 3. What the studies say

Every link was opened on 2026-12-28. This is a short search, not a systematic review. "Abstract" means nothing else was read. The NBER, IMF and US budget office sites refused the fetch, so their papers are read from abstracts elsewhere or not at all.

| Assumption | What was found | Source, and how much was read | Limits and disagreement |
|---|---|---|---|
| **70% committed** | "Structural" rigid spending (the part of wages, pensions and interest explained by the economy, the population and institutions; transfers to local governments are not counted) is below 70% of the total on average in Latin America, and higher in rich countries, Europe and Central Asia, the Middle East. Earlier country studies gave over 90% for many. | Herrera and Olaberria, World Bank 2020, [report](https://documents1.worldbank.org/curated/en/181171586472396016/pdf/Budget-Rigidity-in-Latin-America-and-the-Caribbean-Causes-Consequences-and-Policy-Implications.pdf), overview | This is not the same as "committed by law", and the figure depends on the definition. 70 is a fair middle and 85 plausible for a rich country; nothing found supports 50. |
| **Debt costs more and more** | In the US, 1 more point of expected debt (share of GDP) raises long rates by 3-4 basis points (later estimates 2-3), and 1 more point of expected deficit by about 25. A panel of 31 countries finds the size depends on the country's situation. On 19 rich countries, the first paper's own estimate is lower: 0.7 to 1.2 basis points on the 10-year rate. | [Davis and Derr 2026](https://www.dallasfed.org/~/media/documents/research/papers/2026/wp2614r1.pdf), their review; [Laubach](https://www.federalreserve.gov/pubs/feds/2003/200312/200312abs.html), abstract; [Baldacci and Kumar 2010](https://ideas.repec.org/p/imf/imfwpa/2010-184.html), abstract | [Blanchard 2019](https://ideas.repec.org/a/aea/aecrev/v109y2019i4p1197-1229.html) (abstract): when interest stays under growth, debt may cost the budget nothing. |
| **No fixed limit** | A study of 23 rich countries finds that governments cannot keep raising their surplus as debt rises, so there **is** a level beyond which debt cannot be rolled over. | [Ghosh and others](https://ideas.repec.org/p/nbr/nberwo/16782.html), abstract | It argues against "no limit" at very high debt. The owner's choice stands; a run with very high debt should be read as outside what the model can say. |
| **Governments react to debt** | The US surplus rises when debt rises. | [Bohn 1998](https://ideas.repec.org/a/oup/qjecon/v113y1998i3p949-963..html), abstract | One country. It gives no figure for the model. |
| **Cuts cost votes** | Yes, in survey experiments in 5 European countries, spending cuts more than tax rises. | [Hübscher, Sattler and Wagner 2021](https://ideas.repec.org/a/cup/bjposi/v51y2021i4p1751-1760_24.html), abstract | Stated intentions, not votes. In real elections, the 2024 study two rows down finds that it is tax rises that carry a significant cost. |
| | No, or not systematically, in real elections: 19 OECD countries (large deficit reductions), 20 European countries (welfare changes). | [Alesina, Carloni and Lecce](https://ideas.repec.org/h/nbr/nberch/12654.html), abstract; [Ahrens and Bandau 2023](https://kops.uni-konstanz.de/server/api/core/bitstreams/d5a4dae8-5f50-4388-b8f9-71b15f81e3d4/content), abstract and introduction | The survey study argues that observed elections understate the cost: governments that expect to be punished avoid cutting. |
| | It depends on the party: retrenching welfare gains votes for liberal and religious parties, with no clear effect for others. Packages made mostly of tax rises cost votes; cutting spending costs more for a party that did not promise a small state, and may help one that did. | [Nelson and Giger 2011](https://research.vu.nl/ws/files/2937389/268892.pdf), abstract and introduction; [Alesina and others 2024](https://ideas.repec.org/a/bla/econom/v91y2024i363p1075-1099.html), abstract | Fits a cut that pleases part of the voters, which the engine already does. |
| **Those who care react** | People exposed to UK welfare cuts turned to UKIP. | [Fetzer 2019](https://ideas.repec.org/a/aea/aecrev/v109y2019i11p3849-86.html), abstract | Exposure (who loses money), not how much one cares. |
| | Opinion follows spending more in domains the public cares about. | Soroka and Wlezien, [first chapter](https://assets.cambridge.org/97805216/87898/excerpt/9780521687898_excerpt.pdf); [Hiaeshutter-Rice and others](https://par.nsf.gov/servlets/purl/10176336), in part (a paper on press freedom that restates it) | About wanting more or less, not about votes. No figure for "weak" or "strong": **not found**. |
| **A better service can cost votes** | In Brazil, news of better municipal schools lowered support for the mayor; parents of pupils reacted the other way. Voters who care less about schools read it as money not spent elsewhere. | [Boas, Hidalgo and Toral 2021](https://kind-kepler-284f86.netlify.app/research/competence_vs_priorities/competence_vs_priorities.pdf), authors' copy, in part | Mayors in one country. |
| **A floor can become a ceiling** | When Brazil made municipalities spend at least 15% on health, those below raised their spending and those **above cut it**. | [Szklo, Clarke and Rocha 2024](https://docs.iza.org/dp16829.pdf), abstract and introduction | Health, municipalities, one reform. |
| **Some cuts are less visible** | Latin American adjustments fell more and more on public investment (55% of the typical one before 2007, 79% after). | Cited inside Herrera and Olaberria (second-hand) | Nothing was read on a delay or a visibility per area. |
| **Gifts before elections** | Seen in new democracies, not significant in established ones; voters in new democracies do not reward election-year deficits. | [Drazen 2006](https://www.hnb.hr/documents/20182/120652/drazen.pdf/c2b42ab5-7232-417f-b6fe-38ca771034de), review, in part | |
| **Spending helps the economy, or not** | It depends. Multipliers differ by openness, exchange rate and debt; after 2008 they were higher than forecasters assumed. | [Ilzetzki, Mendoza and Végh](https://warwick.ac.uk/fac/soc/economics/seminars/seminars/conferences/peuk10/programme/imv_052010.pdf), conference version, in part; [Blanchard and Leigh 2013](https://ideas.repec.org/a/aea/aecrev/v103y2013i3p117-20.html), abstract | Real disagreement, so both views should be run when the economy is linked. |
| **No budget passes** | Germany keeps paying what the law requires and what was already approved, and may borrow up to a quarter of the last budget. France votes a law allowing taxes and borrowing until the budget passes, two years running. Where the fallback favours the executive, democracies broke down sooner than where the government shuts down. | [Basic Law, art. 111](https://www.gesetze-im-internet.de/englisch_gg/englisch_gg.html); [French Senate, 2025](https://www.senat.fr/rap/l25-249/l25-249-syn.pdf); [Cox](https://gwcox.people.stanford.edu/working-papers), abstract | No cross-country count of how often budgets fail was found. |

## 4. The designs

All three are **off by default**, for **rule runs only** (a model president is not told about a budget), and leave a run with the setting off unchanged.

| | what it does | pull requests | complexity |
|---|---|---|---|
| **A. A price tag** | Spending, revenue, debt and interest are computed from the policy as laws move it, journaled and shown. Nothing reads them. | 1-2 | Low. No behaviour changes, so it tells nothing about politics. |
| **B. A yearly budget** (suggested) | A, plus one budget a year that is voted, a debt that squeezes it, and citizens who react to cuts. | 5 or 6 | Medium: one new vote and about six settings (on or off, committed share, interest covered, reaction strength, interest rate, the president's block). |
| **C. Areas of their own** | B, plus five areas (living standards, public services, environment, security, freedoms) with their own condition, delay and visibility, and bargaining with the assembly. | 8 or more | High. Little evidence read for the delays or the bargaining. |

### B in detail

- **The lines.** Five spending lines, the positions on public spending (all the rest of the state), welfare, healthcare, education and defence, and one revenue line, taxation. With the budget on, **only the budget moves these six**; ordinary laws keep the other 14 issues.
- **The money**, in years of the starting budget. A run starts balanced. Yearly deficit = 2 × (free share × average rise of the five lines − 0.3 × rise of taxation) + interest, rises counted from the start of the run. Free share = 1 − committed share, so 0.3 at 70%: all five lines up by 0.1 adds 6% to spending. The 0.3 on taxation is a choice that makes the two sides count alike at 70% and does not change with the committed share, so a higher share leaves less room in the lines to pay for the same debt.
- **The cost of debt.** Interest rate = 2% + 1.5 points per year of budget owed; savings earn nothing and cost nothing. The 1.5 comes from 3-4 basis points per point of GDP, **assuming** a budget of 40% of GDP; the lowest estimate above gives 0.3. The 2% is a choice. The test tries 0.5, 1.5 and 3 points.
- **The reaction to debt.** A setting: the share of the year's interest the budget must cover, by lowering a spending line or raising taxation, starting with the one its proposer weighs least.
- **The vote.** Drafted by whoever sets the agenda today, at most 0.1 per line, voted by the assembly with the coalition rules. The president cannot block it and the chamber does not review it, so a suspended bill does not hold up the budget; the block is a second arm of the test ([Q3](#7-questions-for-the-owner)). A partner is not bound to back a budget that moves a line it owns away from its platform, and if it passes without that partner, the partner leaves the coalition ([ADR-042](../../adr/ADR-042-coalition-agreement-proposed.md)).
- **No budget.** Last year's lines carry on, interest still runs, and the year is journaled.
- **Who reacts.** A citizen with 0.10 or more on a line judges its cut; the others ignore it. Weak: as they judge any policy today. Strong: a cut counts three times. Raises are judged as today.
- **A new leader** inherits the lines and the debt.

**The pull requests:** the money and its journal; the budget vote and what happens without one; who reacts; the screen; the test's rules, committed before the first run; its results. The features page put the whole budget at 6-8.

## 5. Expected effects, before any test

For B. "Spread" is the difference between seeds.

| # | Expected | What would show it wrong |
|---|---|---|
| E1 | Setting off: every run is byte for byte as today | Any difference |
| E2 | With no block and no chamber review, a budget passes about as often in cohabitation as when the president's party governs, and less often than an ordinary bill does there (80%), because it moves more lines and partners may own some. With the block (second arm), most cohabitation budgets fail, as bills do | Without the block, cohabitation still fails far more; with it, cohabitation passes as often as other years; or a budget passes as easily as a bill |
| E3 | With no interest to cover, debt ends up in some runs and down in others, as in the counts | It rises, or falls, in nearly every run: a drift built into the money, which the owner wants watched and not programmed |
| E4 | The more interest a budget must cover (none, half, all), the more cuts and tax rises | The three give about the same |
| E5 | Covering the same debt takes twice the cut to the lines at 85% committed as at 70%, and 0.6 times at 50%: cuts are deeper at 85% | The three shares give the same readings, so the setting does nothing |
| E6 | Weak reaction: presidents who cut are re-elected about as often as those who did not. Strong: less often | Weak already separates them beyond the spread, or strong does not |
| E7 | Coalitions break more often the more interest must be covered | The rupture count does not move from none to all |
| E8 | No difference between budgets in election years and others: a rule proposer aims at fixed positions and cannot time a gift | Any difference: a fault, or a drift nobody programmed. Gifts can only really be watched with a model president, later |
| E9 | Diversity: ten runs with the budget on follow different debt paths; no new kind of run is expected | All ten follow the same path: the budget adds rules and no variety |

The settings are compared with each other (none, half and all; weak and strong; 50, 70 and 85%), and the ten runs of E9 with one another (`trajectory.py`), not with a run without the budget.

**What would count as realistic.**

- The [three targets](realism-targets.md) and the plausibility band, read as always. Budgets are counted apart from R1's bills. No setting is picked to move re-election (R2) into its range.
- Cuts do not sink governments across the board, while those who care and lose move away: the two halves of the evidence above. The weak version should look like the first, the strong like the second.
- **No target** for the debt level or for how often budgets fail: no published figure was found. Both are reported.
- The rules of the test are written and committed before its first run ([budget-test.md](budget-test.md)). Work on seeds 1-30; confirm on seeds no recorded test has used. **701-730, set aside here, turned out used** (inside the press variety test's 601-1000): the test names 4001-4200.

## 6. Ideas recorded, not approved

| Idea (from the owner's notes) | Where it stands here |
|---|---|
| Five areas that move, each with its own delay and visibility | Design C |
| A new leader inherits the state of the areas and the debt | In B for the lines and the debt |
| Who votes the budget in each system | Later: B has the assembly only |
| Guard rails added one at a time | Fits B: none at first. Brazil's health floor shows one can lower spending above it |
| Bargaining with the assembly instead of plain rejection | Design C. The "only 9% passed" of a first try outside the repository was not checked; here two readings above give 80% and 31% of bills |
| Always test both views of the economy | B does not touch the economy. The next step would, with both arms |
| Improving a service can cost votes | One study supports it. In B it can happen: voters who want less of a line move away when it rises |

## 7. Questions for the owner

| # | Question | Suggestion |
|---|---|---|
| Q1 | Which design first? | **B** |
| Q2 | Are the healthcare and education positions money lines? Their wording says who provides, not how much | **Yes**, read as how much public money; add no new issue |
| Q3 | May the president block a budget under cohabitation, or the chamber suspend it? | **Neither in the first step**: blocked as bills are, most cohabitation years might have no budget, and the chamber suspends almost half of what it reviews. Run the block as a second arm and compare |
| Q4 | What happens when no budget passes? | **Last year's carries on**, nothing else (no new election) |
| Q5 | Must a government cover the interest, by a cut or a tax rise? Without that, the debt is a number nothing reads | **Test none, half and all**, choose after |
| Q6 | Who "cares", and how strong is strong? | **0.10** of a citizen's attention; weak = as today, strong = **three times** |

**Answered by the owner on 2026-12-28: all six with the suggestion above** ("yes to all six, start the first budget PR").

## Where this comes from

- **Checked in the code (`cabe1b26`):** section 1. The counts: `scripts/polity_budget_count.py`.
- **Read outside:** section 3, as far as each row says.
- **Taken from the owner's todo and the features page:** the decided choices and the ideas of section 6.
- **Not consulted:** `claude/polity-hypotheses.md` and the other design pages in the claude.ai project, which are not in the repository. If they say more, they win over this page.
