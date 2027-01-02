// Playground i18n bundle (English). Mirrors playground.fr.ts exactly (typed).
import type { PlaygroundKeys } from './playground.fr';

const pgEn: PlaygroundKeys = {
  masthead: {
    kicker: 'Vote Lab — a laboratory of voting theory',
    title: 'Voting instrument',
    subtitle:
      'One instrument, from simple to complex: pick the question, then move moment by moment and read the effects live.',
  },
  share: {
    button: 'Share this scenario',
    copied: 'Link copied',
    manual: 'Link to this scenario, to copy',
    opened:
      'You are looking at a scenario opened from a link. Yours is kept until you leave this page: the button brings it back.',
    restore: 'Back to my scenario',
    keep: 'Keep this one',
  },
  mode: {
    leader: 'Leader',
    assembly: 'Assembly',
  },
  moments: {
    electorate: { label: 'Electorate', hint: 'Who votes, how they cluster and behave.' },
    method: { label: 'Method', hint: 'The counting rule and the shape of the ballot.' },
    strategy: { label: 'Strategy', hint: 'Tactical voting, blank votes, manipulation.' },
    campaign: { label: 'Campaign', hint: 'How the vote reacts over time.' },
    bilan: { label: 'Verdict', hint: 'The verdict — what it is worth, by your values.' },
  },
  guided: {
    start: 'Start',
    restart: '↻ Replay',
    moment: 'Moment {{n}} / {{total}}',
    next: '{{label}} →',
  },
  report: {
    contentError: 'Report a content error',
    contentErrorTitle:
      'Something wrong about voting? Opens a GitHub form, with this place already filled in.',
  },
  challenges: {
    title: 'Three challenges',
    hint: 'Drag the candidates on the map, or double-click it to add one (Electorate step). Nothing is saved.',
    done: 'Done:',
    notDone: 'To do:',
    already: 'Already true of these candidates: it ticks when your own move makes it true.',
    full: 'There are already 8 candidates, the maximum: remove one first.',
    goals: {
      spoiler: 'Add a candidate who loses, yet changes who wins under plurality.',
      majority: 'Make Borda reject a candidate that more than half the voters rank first.',
      squeeze:
        'Get instant runoff to reject a candidate who beats every other one head-to-head and is ranked first by fewer than one voter in four.',
    },
    met: {
      spoiler:
        '{{spoiler}} does not win, but takes the win from {{without}}: under plurality, {{winner}} wins.',
      majority: '{{majority}} is ranked first by {{pct}} % of voters, yet Borda elects {{winner}}.',
      squeeze:
        '{{champion}} beats every other candidate head-to-head, with {{pct}} % of first choices, yet instant runoff elects {{winner}}.',
    },
  },
  stories: {
    launch: 'Stories',
    launchHint:
      'Guided narratives that make a phenomenon surface in front of you, inside the instrument.',
    quit: 'Quit',
    step: 'Scene {{n}} / {{total}}',
    next: 'Next →',
    prev: '← Back',
    restart: '↻ Replay',
    guess: {
      askRule: 'Next scene: counted with {{rule}}. Who wins?',
      askField: 'Next scene: the candidates change, counted with {{rule}}. Who wins?',
      hit: 'Right: {{winner}} wins.',
      miss: 'You said {{guess}}. {{winner}} wins.',
      hidden:
        'Hidden while a guess is open, so the answer does not show. Guess, or press “Next”, to move on.',
    },
    spoiler: {
      title: 'The spoiler effect',
      tagline: 'A third candidate who cannot win can still decide who does.',
      steps: {
        duel: 'Two candidates on a left–right axis: under plurality, Gore beats Bush.',
        enter:
          'Nader enters on the left. He will not win — but he splits the left vote, and Bush moves ahead. That is the spoiler.',
        irv: 'Same voters, different rule: under instant-runoff (IRV), Nader is eliminated, his votes flow back to Gore, who wins.',
        condorcet:
          'Under Condorcet too, Gore wins: he is the one the majority prefers head-to-head. The spoiler was only an artefact of plurality.',
      },
    },
    squeeze: {
      title: 'The centre squeeze',
      tagline: 'The candidate everyone accepts can be the first one out.',
      steps: {
        field:
          'Three candidates in a line — Left, Centre, Right — facing a polarised electorate. Few voters rank the Centre first.',
        condorcet:
          'Yet the Centre beats both Left AND Right head-to-head: the Condorcet winner, the compromise the majority prefers.',
        irv: 'Under instant-runoff the Centre — weak on first choices — is eliminated at once, and an extreme wins. The centre has been squeezed out.',
      },
    },
    paradox: {
      title: 'It depends who counts',
      tagline: 'One electorate, three methods, three winners — which one is the “real” one?',
      steps: {
        plurality:
          'Three blocs whose preferences run in a circle (A ≻ B ≻ C ≻ A). Under plurality, Alice wins.',
        irv: 'Switch to instant-runoff: Carol wins, with exactly the same ballots.',
        approval: 'Switch to approval voting: this time it is Bob. Three methods, three winners.',
        condorcet:
          'Head-to-head, no one beats both others: Alice beats Bob, Bob beats Carol, but Carol beats Alice. There is no Condorcet winner — this is Condorcet’s paradox. The “Condorcet (Copeland)” rule must still pick someone: each candidate wins one duel, so a tie-break (here, a seeded draw over the names, not the order of the list) names Carol. When the majority goes in circles, the method does the choosing.',
      },
    },
    utile: {
      title: 'The lesser-evil race',
      tagline: 'When the rule pushes you to betray your favourite.',
      steps: {
        sincere:
          'You are on the left. Your heart is with Gauche — but under plurality, voting Gauche risks handing it to the Right.',
        tempt:
          'The lesser-evil temptation: drop Gauche for the sturdier Écolo to block the Right. Plurality rewards that calculation.',
        approval:
          'Under approval voting you approve Gauche AND Écolo without splitting yourself: no need to betray your favourite.',
        irv: 'Under instant-runoff, rank Gauche first at no risk: if she is eliminated, your vote slides to Écolo. Sincerity is safe again.',
      },
    },
    valence: {
      title: 'Majority versus welfare',
      tagline: 'The best-placed candidate is not always the one who would serve people best.',
      steps: {
        position:
          'Two candidates on the axis. The Incumbent, near the centre, wins on position alone — the geographic favourite.',
        quality:
          'Turn on valence (non-ideological quality): the Reformer, slightly off-centre but far more competent, becomes the welfare-maximising choice. Position is not the whole story.',
      },
    },
    five: {
      title: 'One electorate, several presidents',
      tagline: 'France 2002: the same ballots, three different winners across five methods.',
      steps: {
        plurality:
          'Eight candidates, a polarised electorate. Under single-round plurality, Chirac comes first.',
        irv: 'Under instant-runoff, the transfers change everything: Jospin wins.',
        borda: 'Under the Borda method, which rewards consensus, Bayrou moves ahead.',
        condorcet:
          'Condorcet confirms Bayrou: he is the one who beats the most rivals head-to-head.',
        approval:
          'Approval voting crowns Bayrou too. Bottom line: several possible presidents for one electorate — the method is not neutral.',
      },
    },
    clones: {
      title: 'The clone strategy',
      tagline:
        'A candidate can get elected by fielding an ally almost identical to themself — but not under just any method.',
      steps: {
        duel: 'Two candidates on the left–right axis. Under the Borda method, B gathers 56% of the electorate and wins comfortably.',
        clone:
          'A’s camp fields a second candidate, A2, almost identical to A but a little further left. No voter changed their mind — yet under Borda, A now wins.',
        condorcet:
          'Under Condorcet, cloning is pointless here: B still beats both A AND A2 head-to-head, so B stays the winner. But that’s not a general property of Condorcet methods — Copeland itself stays manipulable by cloning in other configurations.',
        irv: 'Under instant-runoff (IRV) too: B, still preferred by the majority, wins no matter how many clones the other camp lines up.',
      },
    },
    blank: {
      title: 'The blank vote, four fates',
      tagline:
        'The same voters, the same ballot — the rule that counts the blank decides everything.',
      steps: {
        clean:
          'Camille wins with 67% of the vote against Farid’s 33%. A clean win — among those who picked someone.',
        todayLaw:
          'Enable the blank vote: 62% of the electorate is too far from both candidates and rejects the choice. Current French law excludes it from the count — Camille stays elected, on 96% of the few expressed votes.',
        ifCounted:
          'Count the blank among the expressed votes: Camille’s share drops to 36% of all voters. Below the 50% mark, there’s no clear mandate anymore.',
        competitive:
          'Treat the blank as a candidate, Uruguayan-style: at 62%, it outpolls Camille and Farid combined. The race reopens.',
      },
    },
    monotonie: {
      title: 'Winning votes, losing the election',
      tagline:
        'Under the alternative vote, winning new voters over can, in some cases, make you lose.',
      steps: {
        avant:
          'Alternative vote (IRV), three candidates. First choices: Nora 38%, Karim 32%, Yanis 29%. Yanis, the least supported, is eliminated — his votes transfer to Nora, who wins.',
        apres:
          'A group of undecided voters, who ranked Karim first and Nora right behind, are won over by Nora and now rank her first. Her first-choice share climbs to 49%. And yet: it’s now Karim who is least supported, he is eliminated, and his transfer elects Yanis. Nora gained votes — and lost the election.',
      },
    },
    renversement: {
      title: 'The vote upside down',
      tagline: 'Reverse every ballot: plurality can re-elect the very same winner.',
      steps: {
        avant:
          'Malik holds a loyal base (39%); Inès (33%) and Sami (28%) split the rest. Under first-past-the-post, Malik wins.',
        inverse:
          'Flip every ballot — each voter’s first choice becomes their last, and vice versa. Result: Malik wins again, this time with 61% of the vote. He was already the candidate most rejected by everyone else: plurality can’t tell beloved from despised, it only ever looks at who comes first.',
      },
    },
    soutien: {
      title: 'One approval too many',
      tagline:
        'Under approval voting, sincerely endorsing a second choice can defeat your favourite.',
      steps: {
        avant:
          'Approval voting, three candidates. A bloc of voters approves only Léa, their favourite — Hugo is too far off for them to approve him too. Tally: Léa 61%, Hugo 39%. Léa wins.',
        apres:
          'Nothing changed in their preferences: Léa is still their favourite, still their top choice. But they now find Hugo acceptable enough to approve him too, sincerely, alongside Léa. Result: Hugo’s score climbs to 72% and overtakes Léa — still at 61%. Sincerely approving one more choice cost them their favourite.',
      },
    },
    seuil: {
      title: 'The threshold that erases',
      tagline: 'A 5 % bar does not just remove seats: it moves votes.',
      steps: {
        pur: 'Pure proportional representation, 100 seats, no threshold. Five parties, and the Sovereignists — 4.1 % of the vote — take 4 seats. The assembly is a near-exact mirror of the electorate.',
        barre:
          'Switch the 5 % threshold on: the Sovereignists drop to zero seats. Their 4.1 % becomes wasted votes, and their seats are redistributed to the parties already represented.',
        desertion:
          'Now add strategic voting: knowing the threshold dooms their party, those voters defect to the Right, which climbs from 22 % to 26 %. The threshold did not merely erase a party — it strengthened another.',
      },
    },
    structures: {
      title: 'One vote, three parliaments',
      tagline: 'Same ballots, same parties: proportional, first-past-the-post, or mixed?',
      steps: {
        pr: 'National proportional representation: each party above the 5 % threshold gets roughly its vote share; the Sovereignists, on 4.1 %, get no seat. The Gallagher index (votes-to-seats distortion) is very low.',
        fptp: 'Switch to single-member districts: the Centre, on 36 % of the vote, takes 42 % of the seats, while the Greens — on 18.5 % — fall to 8 %, winning only 8 of the 100 districts. Nearly a third of all votes now count for nothing.',
        mmp: 'Under mixed-member proportional, local winners are kept but compensatory seats restore the proportions: the fidelity of PR without giving up territorial representation.',
      },
    },
    diviseur: {
      title: 'The divisor decides',
      tagline: 'Two ways to round proportional representation — two assemblies.',
      steps: {
        dhondt:
          'A 21-seat assembly, no threshold, D’Hondt method. The Centre takes 8 seats and the Sovereignists none: D’Hondt systematically rounds in favour of the large parties.',
        sainteLague:
          'Same electorate, Sainte-Laguë method: the Centre falls back to 7 seats and the Sovereignists gain 1. No voter changed their mind — only the rounding formula did.',
      },
    },
  },
  common: {
    loading: 'Loading…',
    candidates: 'candidates',
    parties: 'parties',
    voters: 'voters',
  },
  robustness: {
    summary: '{{name}} wins in {{pct}}% of {{n}} resamples',
    aria: 'Robustness: {{name}} wins in {{pct}}% of {{n}} electorate resamples',
    fragile: '— fragile verdict',
  },
  scene: {
    drag: 'Drag to rotate',
    dragYou: 'Drag the diamond to move yourself',
    pauseSpin: '⏸ rotation',
    playSpin: '▶ rotation',
    aria: '3D view of the electorate',
    winner: 'Winner',
  },
  timeline: {
    thesisAt: 'On',
    thesisWins: 'wins. During a campaign, the result can',
    thesisMove: 'move',
    subtitle: 'Pick a scenario, then advance time to see whether the winner holds.',
    scenarioLabel: 'Scenario',
    scenarioAria: 'Campaign scenario',
    scenarios: {
      derive: {
        label: 'Drift (Hotelling)',
        blurb: 'Candidates converge toward the median voter.',
      },
      sondages: {
        label: 'Polls',
        blurb: 'Convergence perturbed by poll volatility (peak at mid-campaign).',
      },
      durcissement: {
        label: 'Hardening',
        blurb: 'Candidates radicalise their positions (move away from the median).',
      },
      meilleure_reponse: {
        label: 'Best response (Downs)',
        blurb:
          'Each candidate moves to wherever it maximises its own score — under THE rule you picked. Change method: the equilibrium moves.',
      },
    },
    method: 'Method',
    intensity: 'Intensity',
    intensityTitle: 'Distance travelled by the candidates by the end of the campaign.',
    rounds: 'Rounds',
    mapLabel: 'Ideology — drift',
    trajLabel: 'Trajectory — value of the result',
    centrality: 'centrality',
    optimality: 'optimality',
    trajAria: 'Trajectory of the value of the result over the campaign',
    caption:
      'Bottom ribbon = winner; a colour change (vertical line) is a flip. Optimality = 1 − regret.',
    winnerAt: 'Winner (J{{day}})',
    flip: 'flipped since J0',
    condorcetNone: 'No Condorcet winner (cycle)',
    condorcetHeld: '✓ Condorcet winner respected',
    condorcetBroken: '✗ Condorcet broken (CW: {{cw}})',
    regret: 'Regret',
    centralityMeter: 'Centrality',
    day: 'Day',
    round: 'Round',
    betweenRounds: 'between two rounds',
    scrubberAria: 'Campaign progress',
    roundTitle: 'Round {{n}}',
    pause: '⏸ Pause',
    play: '▶ Play the campaign',
    prevRound: '◀ Prev. round',
    nextRound: 'Next round ▶',
    resetJ0: '↺ J0',
    pinTitle:
      'Carries the candidates’ current positions back into the playground as the new starting state. This is the only action that modifies the playground.',
    pin: 'Pin into the playground',
    pinned: '✓ Positions carried into the playground (J{{day}}).',
    mapAria: 'Ideology map — candidates drift over the campaign',
  },
  anchorBody: {
    blank: {
      intro:
        'Not choosing is not nothing: abstention, the blank vote, "none of these candidates". A theme of its own — because what the rule makes of a refusal can change everything.',
    },
    mechanisms: {
      intro:
        'Other collective-decision mechanisms than the classic election — each on the same electorate, computed on demand.',
      jury: 'Jury theorem (Condorcet)',
      nota: 'NOTA vote (none of the candidates)',
      liquid: 'Liquid democracy (delegation)',
      sortition: 'Sortition (random selection)',
      deliberation: 'Deliberation then vote',
      conviction: 'Conviction voting',
      epistocracy: 'Epistocracy (competence-weighted vote)',
      identity: 'Identity voting',
    },
    analysis: {
      intro:
        'In-depth comparative measures on the same electorate — distributions, regret, manipulability, collective will. Each module computes on demand.',
      montecarlo: 'Monte-Carlo (distributions)',
      manipulability: 'Manipulability (per method)',
      manipulation: 'Manipulation analysis',
      collective: 'Collective will',
      assumptions: 'Assumption testing',
      combined: 'Combined effects (factorial)',
    },
    results: {
      intro:
        'The “raw” result of the election on the shared electorate: the all-methods table and the animated tally.',
      table: 'Full results (all methods)',
      animation: 'Animated tally',
    },
    systems: {
      intro:
        'Electoral systems and geography: seats, coalitions, districts, ballot. Each module computes on demand.',
      coalition: 'Coalitions',
      multiwinner: 'Multiwinner (STV/SPAV/Phragmén)',
      districts: 'Districts',
      gerrymander: 'Gerrymander',
      stv: 'Single transferable vote (STV)',
      ballot: 'Ballot complexity',
      pipeline: 'Election pipeline (animation)',
    },
    campaign: {
      intro:
        'The scrubber above shows one trajectory (candidates drift toward the median voter). These four steps dig deeper: the targeted equilibrium, the polling effect, the impact of polarisation, then the evolution of the party system over several elections.',
      hotelling: '① Toward which equilibrium? (Hotelling-Downs)',
      campaign: '② Polling effect (campaign sensitivity)',
      polarization: '③ Polarised electorate (quality of the result)',
      party: '④ Party evolution (Duverger over time)',
    },
    theory: {
      intro:
        'The paradoxes of social choice and democratic theory — the formal limits every voting rule must face. Each module computes on demand.',
      arrow: 'Arrow’s impossibility theorem (1951)',
      sen: 'Sen’s paradox (liberal paretian)',
      judgment: 'Judgment aggregation (discursive dilemma)',
      agenda: 'Agenda manipulation (McKelvey)',
      tyranny: 'Tyranny of the majority',
      apportionment: 'Apportionment (Balinski-Young)',
      power: 'Power indices (Shapley-Shubik, Banzhaf)',
      backsliding: 'Democratic backsliding (Levitsky-Ziblatt)',
      intergen: '⏳ Intergenerational representation',
      polis: 'Pol.is (deliberative clustering)',
    },
    breal: {
      intro:
        'The playground result assumes ideal voters. Here, real behaviour distorts a single election — order bias, shy voters, choice overload, differential turnout, affective polarisation. Each module computes on demand.',
      biases: 'Voting biases (order, anchoring)',
      shyvoter: 'Shy voter (Bradley effect)',
      overload: 'Choice overload',
      compulsory: 'Compulsory voting',
      demographic: 'Turnout by demographics',
      affective: 'Affective polarisation',
    },
    tdyn: {
      intro:
        'Phenomena that unfold over time — across several rounds or through sequence effects. Each starts from the same electorate (state J0) and computes on demand.',
      adaptive: 'Adaptive voting (tactics over time)',
      replay: 'Historical replay',
      primary: 'Primaries',
      cascade: 'Information cascade',
      fatigue: 'Voter fatigue',
    },
  },
  canvas: {
    ruleLabel: 'Rule',
    winnerLabel: 'Winner:',
    replayCta: '▶ Watch it unfold',
    viewLabel: 'View',
    lensWinner: 'Winner',
    lensManipulation: 'Manipulation',
    lensProbability: 'Probability',
    lensCriteria: 'Criteria',
    view3d: '3D view',
    viewPlane: '▦ x–y plane (edit)',
    svgAria: 'Ideology map — electing a leader',
    summaryVoters_one: '{{count}} voter.',
    summaryVoters_other: '{{count}} voters.',
    summaryCandidate: '{{name}} at {{position}}: first choice of {{pct}}%.',
    summaryWinner: 'Under {{rule}}, {{name}} wins.',
    summaryNoWinner: 'Under {{rule}}, no fixed winner.',
    candidateAria: '{{name}} — drag, or use arrow keys to move (Shift for a bigger step)',
    manipCompromise: 'Tempted to vote tactically (drops their favourite)',
    manipBurying: 'Tempted to bury a rival (ranks them too low)',
    manipSafe: 'Stays sincere (nothing to gain by gaming)',
    manipUnder: 'Under',
    manipMid:
      ': {{pct}}% of voters tempted to vote tactically ({{compromise}} compromise · {{burying}} burying). Random ballot:',
    manipEnd:
      ' — strategyproof; among lotteries, the only rule that is also Pareto-efficient and treats voters alike (Gibbard 1977). As soon as three or more candidates can win, every deterministic, non-dictatorial ordinal rule is manipulable: that is the Gibbard-Satterthwaite boundary.',
    methodHeader: 'Method',
    criteriaLegend:
      '✓ satisfied · ✗ violated · – not triggered on this electorate. Measured live — drag a candidate to provoke a violation. The Condorcet winner is ringed on the map.',
    condorcetMarker: 'Condorcet',
    lotteryTitle: 'Random-ballot lottery — win probability (= share of first preferences)',
    zAxis: 'z axis (depth) — set by slider',
    entrantZone: 'A new entrant’s region',
    youMarker: 'You',
    capManip:
      'Manipulation lens: each voter is treated as a conviction bloc; its colour says whether the rule pushes them to vote tactically. Drag a candidate or change the rule — the temptations redraw. ',
    capCriteria:
      'Criteria lens: an axiomatic matrix measured on THIS electorate. The Condorcet winner (if any) is ringed on the map — compare it to the chosen rule’s winner. ',
    capProbability:
      'Probability lens: under random ballot, one ballot is drawn at random — the intensity shows a new entrant’s win chance, and each basin becomes a probability (not a sharp boundary). ',
    capDims1:
      '1-dimensional space: everything plays out on one axis — the terrain of the median-voter theorem.',
    capDims2:
      'Drag the candidates. The coloured regions show who would win if a candidate were placed there — the boundaries reveal the regions vulnerable to tactical voting.',
    capDims3Scene:
      '3D orbital view: drag to rotate; voters are coloured by nearest candidate (in 3-D). Switch to “x–y plane” to edit and see the overlay.',
    capDims3Plane:
      'x–y plane (set z by slider); the winner is computed in full 3-D, but the overlay is only a z=0 slice.',
  },
  candidates: {
    title: 'Candidates',
    titleParty: 'Parties',
    subtitle: '{{count}} of {{max}} · rename, add, remove',
    hint: 'The map, the winner and every method follow. Between {{min}} and {{max}}, each with its own name. Double-click an empty spot of the map to add one there.',
    nameLabel: 'Name of candidate {{n}}',
    nameLabelParty: 'Name of party {{n}}',
    defaultName: 'Candidate',
    defaultParty: 'Party',
    add: '+ Add a candidate',
    addParty: '+ Add a party',
    addMax: 'At most {{max}}.',
    remove: 'Remove {{name}}',
    removeMin: 'At least {{min}} are needed.',
    err_empty: 'A name is needed.',
    err_duplicate: 'Another one already has this name.',
    err_tooLong: 'At most {{max}} characters.',
  },
  electorate: {
    composeTitle: 'Compose the electorate',
    composeSubComposed: '{{count}} communities · mixture',
    composeSubSimple: 'simple gaussian',
    startLabel: 'Starting point',
    startModels: 'Theoretical models',
    startElections: 'Inspired by elections',
    summary: '{{points}} {{pointWord}} · {{voters}} voters · {{ideology}}',
    advancedTitle: 'Advanced settings',
    advancedSubtitle: 'dimensions, source, valence, behavior, participation',
    dimsLabel: 'Dimensions of the space',
    dims1: '1D — a single axis',
    dims2: '2D — two axes',
    dims3: '3D — three axes',
    dimsLockedSingle: 'Locked to 1D: single-peaked assumes a single axis (Black’s theorem).',
    sourceLabel: 'Source of preferences',
    sourceGroupSpatial: 'Spatial (candidates placed)',
    sourceGroupCulture: 'Statistical cultures (biplot)',
    source_spatial: 'Spatial (Euclidean)',
    source_single_peaked: 'Single-peaked (1 axis)',
    source_impartial: 'Impartial Culture (IC)',
    source_iac: 'Impartial Anonymous Culture (IAC)',
    source_mallows: 'Mallows (consensus)',
    source_urn: 'Pólya urn',
    source_plackett_luce: 'Plackett–Luce (quality)',
    source_didi: 'Dirichlet (DiDi)',
    source_stratification: 'Stratification (tiers)',
    param_mallows: 'Dispersion φ = {{value}} (0 = consensus, 1 = chaos)',
    param_urn: 'Contagion α = {{value}} (small = strong herding)',
    param_plackett_luce: 'Quality gradient = {{value}}',
    param_didi: 'Concentration = {{value}} (high = correlated voters)',
    param_stratification: 'Upper-tier share = {{value}}',
    nonSpatialNote:
      'This culture has no candidate geometry: the map becomes a read-only biplot (positions inferred from the ballots) and candidates can no longer be dragged. The paradox rate, however, does react.',
    behaviorLabel: 'Voter behaviour',
    behaviorSincere: 'Sincere',
    behaviorStrategic: 'Strategic',
    behaviorMixed: 'Mixed',
    valence: 'Valence (non-ideological quality)',
    valenceHint:
      'Per-candidate non-ideological quality (competence, name recognition…): utility = −distance + valence. Enough valence can let a non-central candidate win.',
    participationTitle: 'Turnout (abstention)',
    abstentionModelLabel: 'Abstention model',
    abstentionFull: 'Full turnout',
    abstentionAlienation: 'Alienation (too far from everyone)',
    abstentionIndifference: 'Indifference (tie-break too close)',
    intensity: 'Intensity: {{pct}} %',
    turnoutLabel: 'Turnout rate:',
    turnoutAbstentions: '({{count}} abstentions)',
    downsNote:
      'Downsian abstention: alienation (even the best choice is too far) or indifference (no clear gap between the top two).',
    abstentionAnchorTitle: 'Differential abstention (analysis)',
    abstentionAnchorSub: 'full distribution',
  },
  method: {
    note: 'The counting rule and the view are chosen directly on the instrument →. Here, set what the voter is allowed to express.',
    multiSelectNote:
      'Check the methods to compare. Only checked methods appear in the verdict and the values chart.',
    family: {
      majoritarian: 'Majoritarian',
      positional: 'Positional',
      condorcet: 'Condorcet',
      cardinal: 'Cardinal',
      other: 'Other',
    },
    selectAll: 'Select all',
    enabledCount: '{{count}} / {{total}} methods active',
    ballotTitle: 'Ballot (expression)',
    ballotTypeLabel: 'Ballot type',
    ballot: {
      full: 'Full information',
      choose_one: 'Single choice (1 mark)',
      approve: 'Approval',
      rank_full: 'Full ranking',
      rank_truncated: 'Truncated ranking (top-k)',
      score: 'Scores (scale)',
      grade: 'Grades (MJ)',
      cumulative: 'Cumulative (points budget)',
    },
    truncateLabel: 'Rank the top {{n}}',
    levelsLabel: 'Levels: {{n}}',
    expressiveness: 'Expressiveness',
    cognitiveLoad: 'Cognitive load',
    flips_one: 'Same rule, this ballot changes the winner for {{count}} method: {{list}}.',
    flips_other: 'Same rule, this ballot changes the winner for {{count}} methods: {{list}}.',
    incompatible: '{{count}} methods excluded (the ballot information cannot tally them honestly).',
    blankAnchorTitle: 'Blank-vote divergence (analysis)',
    blankAnchorSub: 'blank rule',
    assemblyTitle: 'Assembly',
    structureLabel: 'Structure',
    structurePr: 'Proportional (lists)',
    structureFptp: 'Single-member districts (FPTP)',
    structureMmp: 'Mixed (MMP)',
    seatsLabel: 'Seats: {{n}}',
    thresholdLabel: 'Threshold: {{pct}} %',
    apportionmentLabel: 'Seat apportionment',
    dhondt: 'D’Hondt',
    sainteLague: 'Sainte-Laguë',
  },
  strategy: {
    intro:
      'A “strategic” voter backs not their favourite but the best-placed candidate they can live with — the tactical vote. On the map, coloured dots are the voters who would gain by doing so; grey ones have nothing to gain. The less colour, the more the method resists manipulation.',
    behaviorHint:
      'Sincere: everyone votes their true preference. Strategic: tempted voters desert their favourite. Mixed: a blend of the two.',
    tacticTitle: 'Bloc tactic',
    tacticLabel: 'How the bloc lies',
    tacticCompromise: 'Useful vote (compromise)',
    tacticBurying: 'Burying',
    tactic_compromise_desc:
      'The bloc ranks a less-liked but more viable candidate first, so its vote is not “wasted”.',
    tactic_burying_desc:
      'The bloc keeps its favourite first but pushes the sincere winner to the bottom, to defeat it in favour of a closer rival.',
    coalitionLabel: 'Coalition size: {{pct}}% of the electorate',
    coalitionHint:
      'A single voter rarely matters. The larger the coordinated bloc, the more strategic voting can overturn the result — the “cost” of manipulation.',
    outcomeFlipPre: 'Strategic voting flips the winner:',
    outcomeHoldPre: 'The winner holds despite strategic voting:',
    outcomeHoldPost: 'stays elected.',
    outcomeDefect: '{{pct}}% of voters drop their favourite for the tactical vote.',
    leaderOnly: 'Detailed strategic analysis is available in Leader mode.',
    sincereTitle: 'Sincere or tactical vote?',
    sincereHint: 'Your conviction, method by method — drag the “You” diamond on the map.',
    vulnTitle: 'Strategic vulnerability (Gibbard–Satterthwaite)',
    vulnSub: 'on demand · slow',
    equilibriumTitle: 'Strategic equilibrium (iterated game)',
    equilibriumSub: 'on demand · every camp plays',
    manipTitle: 'Manipulation: principle vs practice',
    manipPrinciple: 'Gameable in principle (Gibbard–Satterthwaite) · computing the right lie:',
    probeIntro: 'Probe on this electorate:',
    probeCoalition: 'a coalition of {{pct}} % suffices (naïve compromise)',
    probeNone: 'no naïve compromise ≤ 40 % overturns the winner here',
    probeBackfire: ' · some attempts backfire on the coalition',
    exampleIntro: 'Example:',
    examplePluralityOk: 'under plurality, {{pct}} % suffice',
    examplePluralityFail: 'under plurality, the compromise fails here',
    exampleIrvMid: ' ; the same strategy under IRV ',
    exampleIrvDemands: 'requires {{pct}} %',
    exampleIrvFail: 'fails',
    exampleIrvBackfire: ' (and may backfire)',
    assemblyTitle: 'Assembly strategy',
    duverger: 'Strategic desertion (Duverger)',
    duvergerTitle:
      'Voters desert non-viable parties (FPTP: outside their district’s top 2; PR: below the threshold) for their nearest viable party — Duverger’s law as mechanics.',
    duvergerNote:
      'Desertion squeezes non-viable parties toward their viable neighbour: Duverger, as mechanics. The effect reads live on the assembly’s composition →.',
    blankTitle: 'Blank vote (live)',
    blankToggle: 'Enable the blank vote',
    blankHint:
      'Voters too far from every candidate spoil their ballot instead of voting for one of them.',
    blankLensLabel: 'Constitutional regime',
    blankRate: '{{count}} voters out of the total cast a blank ballot ({{pct}} %).',
    blankLabNote:
      'To hand-compose a result and compare all four regimes → the Blank Vote sheet in the Lab.',
    svIntro:
      'Share of voters who could get a result they like better by voting differently from what they really think, while the others change nothing (Gibbard–Satterthwaite). At most 15 voters are tried, one at a time. Methods that count rankings: every possible order up to 4 candidates, 100 orders drawn at random from 5. Methods that count scores: only “the top score to one candidate, zero to the others”. Not every way of gaining is tried, so among those voters this is a low estimate. For the whole electorate, the real share can be higher or lower. A lower figure means fewer cases were found here, not that the method is safe. Heavy compute — on demand, outside the real-time read-out.',
    svComputing: 'Computing… (a few seconds)',
    youTitle: '◆ Should you vote by conviction?',
    youSubtitle: 'Drag the diamond on the map: each method is judged for you.',
    svRun: '▶ Compute strategic vulnerability',
    svError: 'Compute unavailable (backend). Retry after a restart.',
    svFooter:
      'Bar = share of the voters tried for whom a paying lie was found (0 % = none found, not that none exists). Random ballot is not tried: its 0 % is a theorem, lying never helps there.',
    svColManip: 'Manipulable',
    svColNoShow: 'No-show',
    svColLnh: 'LNH',
    svNoShowYes: 'No-show paradox found on this electorate',
    svNoShowNo: 'No no-show paradox on this electorate',
    svLnhOk: 'Satisfies Later-No-Harm: hiding your last choices never hurts',
    svLnhFail: 'Violates Later-No-Harm: ranking a candidate low can make them win',
    svAxiomFooter:
      'No-show = computed live on THIS electorate (a coalition would gain by abstaining). LNH = known, profile-invariant property of the method.',
  },
  vse: {
    title: 'The welfare cost of strategic voting (VSE)',
    intro:
      'Voter Satisfaction Efficiency (VSE, Quinn 2017, after Merrill 1984): 1 = the method elects the welfare-maximising candidate, 0 = it does no better than drawing a name from a hat, negative = it does worse. We sweep the share of voters who vote tactically.',
    aria: 'VSE curves per method against the share of strategic voters',
    xAxis: 'Share of strategic voters',
    best: 'best',
    random: 'random',
    need2: 'At least two candidates are needed to measure welfare.',
    readout:
      'Each curve is a method. The number in the legend is the welfare lost between a sincere electorate and a fully strategic one. Hover a method to isolate it.',
    flat: 'On this electorate every method already elects the same candidate — the best one — and strategy changes nothing. That is a real finding, not a bug: try a polarised electorate (Electorate → Compose) or a squeezed centrist to see strategy bite.',
    convention:
      'Stated convention: a “strategic” voter applies Duverger compression — they read the two frontrunners off the sincere first preferences (that IS the poll), rank their preferred one top and the other last. Utility is always read from their REAL preferences: they lie on the ballot, never about what they want. Bands = p10–p90 over electorate resamples.',
  },
  parliament: {
    mirror: {
      left_lib: 'Left · liberal',
      left_cons: 'Left · conservative',
      right_lib: 'Right · liberal',
      right_cons: 'Right · conservative',
    },
    unavailable:
      'Hemicycle unavailable: the assembly computation did not complete. If you just updated, restart the backend server (uvicorn) so it picks up the new schema.',
    mapAria: 'Ideology map — parties and territories',
    partyAria: '{{name}} — drag, or use arrow keys to move (Shift for a bigger step)',
    hemicycleAria: 'Hemicycle — seats per party',
    hemicycleData: 'Hemicycle: {{seats}} seats, majority at {{majority}}. {{parties}}.',
    partySeats: '{{name}} {{count}}',
    announce: '{{party}} leads with {{seats}} of {{total}} seats',
    announceTie: '{{parties}} tie for the lead, {{seats}} of {{total}} seats each',
    seatsLine: '{{seats}} seats · majority {{majority}}',
    computing: 'Computing the assembly…',
    awaiting: '{{seats}} seats — awaiting apportionment',
    gallagherTitle: 'Gallagher index — 0 = perfectly proportional',
    disproportion: 'Disproportion',
    effPartiesTitle: 'Effective number of parties (seats)',
    effParties: 'Effective parties',
    wastedTitle: 'Share of votes with no representation',
    wasted: 'Wasted votes',
    coalitionToggleTitle: 'Click to add/remove from the coalition',
    votesSeatsNote: 'Light bar = votes, solid bar = seats. ✕ = excluded by the threshold.',
    congruenceTitle:
      'Distance between the elected body’s position (seat-weighted) and the median voter — on the map: ✚ median, ● assembly, ◆ governing coalition.',
    congruenceHead: 'Congruence (✚ median · ● assembly · ◆ government)',
    gapLine: 'Assembly–median gap:',
    governingCoalition: 'governing coalition:',
    mirrorTitle:
      'Does the assembly resemble the electorate, ideological region by region? (Descriptive representation over the modelled space — no demographics are invented.)',
    mirrorHead: 'Descriptive mirror (ideological regions)',
    mirrorNote: 'Grey bar = electorate, solid bar = seats.',
    coalitionEmpty: 'Click parties to assemble a majority coalition ({{majority}} seats).',
    coalitionLabel: 'Coalition:',
    seatsWord: 'seats',
    coalitionMajority: ' — majority ✔',
    coalitionNoMajority: ' — no majority',
    coalitionSpan: ' · ideological span {{span}}',
  },
  noshow: {
    title: 'No-show paradox (example — two-round runoff)',
    intro:
      '34 voters, 3 candidates. C-supporters rank them C ▸ A ▸ B. Make a few of them abstain: watch the winner.',
    abstainers: 'C-supporters who abstain: {{n}}',
    winner: 'Winner:',
    paradox:
      ' — Paradox! By abstaining, C-supporters get {{winner}} elected (their choice #{{rank}}), whom they prefer to {{base}} (their choice #{{baseRank}}/last). Their participation was hurting them.',
    noFlip: ' — with all voters, it is C-supporters’ 3rd choice that wins.',
  },
  bilan: {
    whyTitle: 'Why they disagree',
    whyDuel: 'Head to head, {{x}} beats {{y}}: {{xv}} voters to {{yv}}.',
    whyAnyway: '{{rule}} elects {{y}} all the same. {{reason}}',
    evaluatedFor: 'Evaluated for:',
    sensibility: 'Your sensibility',
    fineTune: 'Fine-tune…',
    dialTitle:
      'One dial that sets correlated weights (a stated convention) — fine-tuning stays available.',
    simpleDial: '← Simple dial',
    majoritarian: 'Majoritarian (decisive)',
    consensualist: 'Consensualist (inclusive)',
    bandNote: '{{count}} resamples',
    labCtaNote: 'Paradoxes, theory, mechanisms, temporal dynamics…',
    labCta: '→ Explore further in the Lab',
    tableTitle: 'Results by method',
    colMethod: 'Method',
    colWinner: 'Winner',
    colStability: 'Stability',
    colStrategy: 'Strategy',
    colCondorcet: 'Condorcet',
    verdictTitle: 'The verdict',
    verdictSplit: '{{count}} different winners, depending on the method',
    verdictSplitSub: 'The choice of rule changes the outcome — that is the whole point.',
    verdictConsensus: '{{name}} wins under every method',
    verdictConsensusSub: 'A rare consensus: here, the choice of method changes nothing.',
    condorcetIs: 'Condorcet winner: {{name}} — beats every rival head-to-head.',
    condorcetNone: 'No Condorcet winner: the head-to-head duels form a cycle.',
    winnersTitle: 'Who wins, and with which methods',
    methodCountOne: '1 method',
    methodCountMany: '{{count}} methods',
    condorcetBadge: 'Condorcet',
    robustnessTitle: 'How robust is each verdict',
    robustnessSub: 'Three resistance axes, over {{count}} electorate resamples.',
    robustnessLegend:
      'Each score runs 0–100 (higher = more robust); the pale bar = the range over {{count}} electorate resamples, the tick = the mean.',
  },
  replay: {
    title: 'How it works: {{method}}',
    methodLabel: 'Method',
    groupCompared: 'Compared methods',
    groupExtra: 'To discover',
    sampleNote: 'over {{count}} randomly drawn voters',
    step: '{{i}} / {{n}}',
    winner: 'Winner:',
    play: 'Play',
    pause: 'Pause',
    restart: 'Replay',
    reshuffle: 'New draw',
    speed: 'Speed',
    speed_calm: 'Slow',
    speed_normal: 'Normal',
    speed_fast: 'Fast',
    tie: 'Perfect tie — no decisive winner.',
    family: {
      count: 'Ballots are counted one at a time: each bar rises as votes come in.',
      elim: 'Round by round, one candidate is eliminated and their votes redistributed.',
      pairwise: 'Duel by duel: each candidate faces another, we count the duels won.',
      twophase: 'Two stages: add up the scores, then a runoff decides between the top two.',
      lottery: 'A single ballot is drawn at random: its first choice wins.',
    },
    unit: {
      votes: 'votes',
      points: 'points',
      duels: 'duels won',
      grade: 'median grade (0–5)',
    },
    count: {
      start: 'No votes counted yet. Each voter will cast their ballot.',
      plurality: 'Voter {{n}} votes for their 1st choice: {{cand}}.',
      borda: 'Voter {{n}} ranks the candidates (1st: {{cand}}) → points to each by rank.',
      approval: 'Voter {{n}} approves: {{cand}}.',
      score: 'Voter {{n}} gives each candidate a score (favourite: {{cand}}).',
      antiPlurality:
        'Voter {{n}} votes against their worst choice ({{cand}}): every other scores 1.',
      dowdall: 'Voter {{n}} ranks the candidates (1st: {{cand}}) → 1, ½, ⅓… by rank.',
      cumulative: 'Voter {{n}} splits their one point across candidates (mostly {{cand}}).',
      maximin: 'Voter {{n}}: keep their worst rating ({{cand}}) — a bar can only fall.',
      nash: 'Voter {{n}}: multiply the ratings (geometric mean) — a zero rating wipes it out.',
      done: '{{cand}} has the most votes: elected.',
    },
    elim: {
      tr1: 'Round 1: count everyone’s 1st choices.',
      trRunoff: 'No majority: round 2 between {{a}} and {{b}}.',
      majority: 'Round {{round}}: {{cand}} passes 50% — elected.',
      irvRound:
        'Round {{round}}: {{cand}} has the fewest 1st choices → eliminated, votes transfer.',
      coombsRound: 'Round {{round}}: {{cand}} is most often ranked last → eliminated.',
      nansonRound: 'Round {{round}}: Borda score below average → eliminated: {{cand}}.',
      baldwinRound: 'Round {{round}}: lowest Borda score → eliminated: {{cand}}.',
      bucklinRound: 'Rank {{round}}: add the rank-{{round}} choices, still no majority.',
      bucklinMajority: 'Rank {{round}}: {{cand}} passes 50% of mentions — elected.',
      done: '{{cand}} is the last one standing: elected.',
    },
    pairwise: {
      start: 'Every pair of candidates is put head-to-head.',
      duel: '{{a}} vs {{b}}: {{av}}–{{bv}} → {{cand}} wins the duel.',
      duelTie: '{{a}} vs {{b}}: {{av}}–{{bv}} → a tie, a win for neither.',
      doneCopeland:
        'Copeland: {{cand}} has the best record of duels won minus duels lost — elected.',
      doneMinimax: 'Minimax: {{cand}} has the smallest worst defeat — elected.',
      doneSchulze: 'Schulze: {{cand}} wins by strongest beat-paths — elected.',
      doneRankedPairs: 'Ranked pairs: lock the clearest duels first, {{cand}} leads — elected.',
      doneBlack: 'Black: the Condorcet winner if one exists, otherwise Borda decides → {{cand}}.',
      doneSplitCycle: 'Split Cycle: discard the weakest defeat in each cycle → {{cand}}.',
      doneKemeny:
        'Kemeny-Young: the ranking that best agrees with every ballot puts {{cand}} on top.',
      doneRiver: 'River: like ranked pairs, but only one incoming lock per candidate → {{cand}}.',
    },
    benham: {
      cw: 'Round {{round}}: {{cand}} beats every remaining rival (Condorcet) — elected.',
      round: 'Round {{round}}: no Condorcet winner → eliminate the weakest ({{cand}}).',
    },
    raynaud: {
      round: 'Round {{round}}: worst pairwise loss ({{margin}}) → eliminated: {{cand}}.',
    },
    smith: {
      set: 'Keep the Smith set — the smallest group that beats everyone else: {{cand}}.',
      irv: 'Round {{round}}: within that group, eliminate the fewest first choices ({{cand}}).',
    },
    phase: {
      starScores: 'Stage 1 — add up each candidate’s scores.',
      starRunoff: 'Stage 2 — runoff: {{a}} vs {{b}}, each voter prefers one of them.',
      mjMedian: 'Rank each candidate by their median grade.',
      done: '{{cand}} wins.',
    },
    lottery: {
      shares: 'Each candidate’s share is proportional to their 1st choices.',
      draw: 'A ballot is drawn at random → {{cand}} (most likely outcome).',
    },
  },
  realElection: {
    title: 'Reality check: real elections',
    pick: 'Ballot box',
    headlinePre: 'On the very same ballots,',
    headlineEnd: 'different winners by method alone.',
    note: 'Genuine ranked ballots (Burlington: PrefLib 00005; Alaska: Graham-Squire & McCune, arXiv:2303.00108, tab. 4 — the published ballot-type breakdown of the state’s cast vote record). We tabulate only the methods that are unambiguous on truncated ballots (plurality, two-round, IRV, the Condorcet family); Borda and score-family rules need a convention the ballots don’t supply. Details: pairwise duels won (Condorcet), worst defeat margin (minimax).',
  },
  approvalExperiment: {
    title: 'What if the ballot changed? Approval voting (2017)',
    sub: 'Same election, same electorate — an approval ballot instead of one name. The winner holds (Macron), but the order collapses: Le Pen drops 2nd → 5th, Mélenchon climbs 4th → 2nd. Approval would have sent Macron into the runoff against Mélenchon, not Le Pen.',
    colApproval: 'Approval',
    colOfficial: 'Official 1st round',
    caveat:
      '“Voter Autrement” in-situ experiment, 2017 first round: 3,894 approval ballots across 5 municipalities, a self-selected sample extrapolated to France. An approval rate (a voter may approve several candidates — 2.48 on average) is not a vote share: compare the two columns by their order, not their totals.',
    source:
      'Approval: Baujard et al. (rangevoting.org/France2017). Official: Ministère de l’Intérieur.',
  },
  lexique: {
    title: 'Glossary',
    intro: 'Every notion in one plain sentence — and a link to see it at work.',
    search: 'Search a term…',
    seeInAction: 'See it in action',
    empty: 'No term matches.',
    count: '{{n}} terms',
  },
  blankVote: {
    title: 'Blank vote — then what?',
    act1Kicker: '1 — You can vote blank',
    act1Title: 'Three silences, not one',
    act1Lede:
      'Not choosing is not a single thing. Three very different gestures hide behind "I did not vote for a candidate".',
    silences: {
      abstention: {
        term: 'Abstention',
        desc: 'You stay home, you cast nothing. The ballot never exists — it drops out of the count.',
      },
      blanc: {
        term: 'Blank vote',
        desc: 'You show up and drop an empty envelope. An expressed choice: "none of these", but I am here.',
      },
      nul: {
        term: 'Spoiled vote',
        desc: 'A crossed-out, torn or non-compliant ballot. Often a mistake, sometimes anger — but legally invalid.',
      },
    },
    act2Kicker: '2 — What do we do with it?',
    act2Title: 'The blank wins. Now what?',
    act2Lede:
      'Build a result, push the blank until it dominates, and watch: the same vote meets four fates depending on the counting rule. None is "the right one" — that is the question.',
    mixerTitle: 'Compose the result',
    realToggle: 'Use my electorate',
    realHint:
      'These shares come from the electorate currently configured in the Playground (candidates, voters) — including those too far from all of them to pick one, counted as blank at the same radius as the Strategy moment’s own slider.',
    presets: {
      balanced: 'Balanced',
      blankLeads: 'Blank leads',
      blankMajority: 'Blank majority',
    },
    blankLabel: 'Blank',
    redoBadge: 'Do it again',
    electedBadge: 'Elected',
    lens: {
      france_today: {
        label: 'France today (outside the expressed votes)',
        mechanism:
          'Since 2014 the blank is counted and published, but removed from the expressed votes: it weighs on no threshold.',
      },
      in_exprimes: {
        label: 'If the blank counted (reform)',
        mechanism:
          'Fold it into the expressed votes: the denominator grows, and the 50% majority bar gets harder to clear.',
      },
      competitive: {
        label: 'Competitive (Uruguay)',
        mechanism:
          'The blank is treated as a candidate: if it beats the front-runner, the field reopens.',
      },
      threshold: {
        label: '50% threshold (Colombia)',
        mechanism:
          'If the blank passes half the votes, the election is annulled and rerun with new candidates.',
      },
    },
    outcome: {
      elected: '{{winner}} is elected — {{pct}} of the expressed votes.',
      no_majority: '{{winner}} leads at {{pct}}, but below a majority: no clear mandate.',
      blank_wins: 'The blank beats everyone ({{pct}}): the campaign reopens.',
      annulled: 'Blank majority ({{pct}}): the election is annulled.',
    },
    reflectTitle: 'Your call',
    reflectQ1:
      'A massive blank vote — is it a mandate to start over, or an abdication that lets others decide?',
    reflectQ2:
      'If the blank could block an election, how far: a runoff, an annulment, new candidates?',
    reflectQ3: 'And the risk of endless deadlock — is it worth recognising a legitimate refusal?',
    worldKicker: 'What already exists',
    worldTitle: 'How the world answers',
    worldLede:
      'Sixteen countries, sixteen answers to the same question. The two marked with a dot (Uruguay, Colombia) actually let the blank change the outcome.',
    col: {
      country: 'Country',
      status: 'Blank status',
      rate: 'Typical rate',
      impact: 'Effect',
    },
    status: {
      counted_separate: 'Counted separately',
      symbolic: 'Symbolic',
      competitive: 'Competitive',
      threshold: 'Trigger threshold',
      merged_invalid: 'Merged with spoiled',
    },
    impactYes: 'Can change or annul the election',
    impactNo: 'No effect on the result',
    source: 'Sources: national electoral legislation (see data/blankVoteRegimes).',
  },
  atlas: {
    kicker: 'Atlas',
    title: 'Atlas of electoral regimes',
    intro:
      'A spinning globe: every democracy in its place, coloured by its voting method — or by what it does with the blank vote. Let it turn, or grab it to orient it, then click a country.',
    colorBy: 'Colour by:',
    byMethod: 'Method',
    byBlank: 'Blank vote',
    dragHint: 'Click a dot to see the country’s regime.',
    methodLabel: 'Method:',
    blankLabel: 'Blank vote:',
    unknownBlank: 'Not recorded',
    source: 'Sources: national electoral legislation (see lib/electoralAtlas).',
    method: {
      fptp: 'First-past-the-post (FPTP)',
      two_round: 'Two-round runoff',
      irv: 'Instant-runoff (IRV)',
      stv: 'Single transferable vote (STV)',
      mmp: 'Mixed-member proportional (MMP)',
      party_list_pr: 'Party-list proportional',
      mixed: 'Mixed (parallel) system',
    },
  },
  curiosity: {
    title: 'Where to start? Follow your question.',
    sub: 'Each question opens the story that answers it, inside the instrument.',
    q: {
      wasted: 'Why do people say my vote is “wasted”?',
      spoiler: 'How can a no-hope candidate make my favourite lose?',
      centre: 'Can the candidate almost everyone accepts still be eliminated?',
      method: 'Can the counting method change who wins?',
      best: 'Is the front-runner really the best for everyone?',
      small: 'Can a small party be wiped out by a single threshold?',
    },
  },
  lot: {
    winner: '{{names, list}} tied; {{winner}} was drawn by lot.',
    runoff: '{{names, list}} tied for a place in the runoff; {{picked}} was drawn by lot.',
  },
  explain: {
    kicker: 'Why this winner?',
    count: '{{winner}} wins on the highest total: {{winnerVal}} to {{runnerUp}}’s {{runnerUpVal}}.',
    pairwise:
      '{{winner}} wins every duel: the candidate the majority prefers against each rival, one-on-one.',
    pairwiseCycle:
      '{{winner}} does not beat every rival head to head ({{wins}} of {{duels}} duels won outright): this method elects them by how it weighs the duels.',
    kickerRule: 'Why, under {{rule}}?',
    twophase:
      '{{winner}} wins the runoff: of the two finalists, they edge out {{runnerUp}} ({{winnerVal}} to {{runnerUpVal}}).',
    lottery:
      '{{winner}} is drawn by lot: each candidate’s chance was proportional to their support.',
    byRule: '{{winner}} is elected by this method’s rule.',
    maximin:
      '{{winner}} leaves its least-satisfied voter best off: {{winnerPct}}% satisfied at worst, against {{runnerUpPct}}% for {{runnerUp}}.',
    nash: '{{winner}} has the highest geometric mean of satisfaction: {{winnerPct}}%, against {{runnerUpPct}}% for {{runnerUp}}.',
    irv: '{{winner}} ends ahead of {{runnerUp}} in the last count, {{winnerVal}} to {{runnerUpVal}}: the candidate with the fewest first choices is eliminated and their ballots transfer, until someone has a majority.',
    twoRound:
      '{{winner}} ends ahead of {{runnerUp}} in the last count, {{winnerVal}} to {{runnerUpVal}}: a first-round majority wins outright, otherwise the top two go on to a second round.',
    rule: {
      majority_judgment:
        '{{winner}} has the best median grade (equal medians are settled by majority judgment’s tie-break): at least half the voters grade them that high or higher.',
      bucklin:
        '{{winner}} wins once lower preferences are added round by round: in the first round where anyone reaches a majority of mentions, {{winner}} has the most.',
      coombs:
        '{{winner}} survives the eliminations: round by round, the candidate ranked last by the most voters goes out, until someone has a majority.',
      nanson:
        '{{winner}} survives the eliminations: round by round, every candidate below the average Borda score goes out.',
      baldwin:
        '{{winner}} survives the eliminations: round by round, the candidate with the lowest Borda score goes out.',
      raynaud:
        '{{winner}} survives the eliminations: round by round, the candidate with the heaviest defeat in a duel goes out.',
      benham:
        '{{winner}} is elected by Benham’s rule: eliminations as in IRV, but as soon as one remaining candidate beats every other in a duel, that candidate wins.',
      smith_irv:
        '{{winner}} wins IRV run within the Smith set: the smallest group of candidates who each beat everyone outside it in a duel.',
    },
  },
  scorecard: {
    drillTitle: 'Dig deeper in the Lab',
    drillAria: 'Dig into “{{label}}” in the Lab',
    bandFooter: 'Band = p10–p90 over {{note}}; tick = mean.',
  },
  composer: {
    sample: 'Sample',
    numVoters: 'Number of voters: {{n}}',
    seed: 'Seed: {{seed}}',
    rerollTitle: 'Draw a new electorate (same settings, another sample).',
    reroll: 'Re-draw',
    ideoTitle:
      'Shape of the gaussian cloud in simple mode (composed mode replaces it with the communities).',
    ideoLabel: 'Ideology (simple mode)',
    ideoRandom: 'Random (broad)',
    ideoCentrist: 'Centrist (tight)',
    ideoPolarized: 'Polarised (two camps)',
    modeSimple: 'Simple (gaussian)',
    modeComposed: 'Composed (communities)',
    hintComposed: 'A mixture of blocs — edit each community below.',
    hintSimple: 'A single ideological cloud (the “ideology” setting).',
    models: 'Template',
    modelsPlaceholder: '— Pick a template —',
    corrTitle: 'Couples the social axis to the economic axis.',
    corr: 'Axis correlation: {{val}}',
    noiseTitle:
      'Global measurement blur added to all positions — polling uncertainty, distinct from the blocs’ real spread.',
    noise: 'Measurement noise (polling): {{pct}} %',
    colCommunity: 'Community',
    colEcon: 'Econ. (x)',
    colSocial: 'Social (y)',
    colSpread: 'Spread',
    colSize: 'Size',
    removeTitle: 'Remove',
    turnoutRow: '{{label}} · turnout',
    zRow: '{{label}} · 3rd axis (z)',
    addCommunity: '+ Add a community',
    ioSummary: 'Input data — import / export (JSON)',
    import: 'Import',
    copied: 'Copied ✓',
    export: 'Export (copy)',
    jsonError: 'Invalid JSON (a non-empty “communities” array is required).',
    footer:
      'The composed electorate feeds the leader view (map, regions, verdict, coloured by community), the parliament (seats, assembly verdict) and the paradox rate (the true spatial cycle rate, resampled). The 3rd axis only acts in 3D map mode; measurement noise simulates polling uncertainty.',
  },
  sincerity: {
    fewCandidates:
      'With fewer than three candidates there is no strategic dilemma: every method is conviction-safe by construction.',
    typeCompromise: 'tactical vote (compromise)',
    typeBurying: 'burying a rival',
    intro:
      'You are a voter. Your single vote weighs little — the temptation to vote “tactically” is collective, so set the size of your conviction bloc. For each method: is voting sincerely your best response, or does the method push you to betray your favourite?',
    posEcon: 'Your position (econ. axis): {{val}}',
    posSocial: 'Your position (social axis): {{val}}',
    posZ: 'Your position (z axis): {{val}}',
    sincereOrder: 'Your sincere order:',
    tip: 'Tip: drag the marker',
    tipMarker: '◆ You',
    tipEnd: 'directly on the map.',
    blocTitle:
      'Number of voters who share your conviction and would vote like you — your collective leverage.',
    blocLabel: 'Voters like you: {{n}}',
    headlinePre: 'In your shoes,',
    headlineMid: '/{{total}} methods reward conviction;',
    headlineEnd: 'push you toward a tactical vote.',
    temptingHead: 'You would be tempted to betray your favourite',
    temptSincere: 'sincere → {{winner}} ; but vote',
    safeHead: '✓ Voting sincerely is your best response',
    elects: 'Elects {{winner}}',
    scanTitle:
      'Samples real voters from this electorate and measures, per method, how often they would be tempted to vote tactically.',
    scanRescan: '↻ Re-sweep the electorate',
    scanRun: '▶ Sweep the electorate (all methods)',
    scanHeadPre: 'Over {{sampled}} voters, the method that minimises the tactical vote:',
    scanHeadEnd: '({{pct}} %).',
    scanFooter:
      'Bar = share of voters tempted to betray their conviction (shorter = more sincere method on this electorate).',
    note: 'The project’s central constraint: vote by conviction, never by elimination. We test the classic strategies (compromise “tactical vote” and burying a rival); the absence of temptation here does not prove infallibility, but signals a robust method for this electorate.',
  },
  equilibrium: {
    intro:
      'What if EVERY camp voted tactically? We replay the deviations in turn (each bloc best-responds to the situation) until the ballots settle. Does the sincere winner survive strategic play, or does the method tip onto someone else?',
    runTitle:
      'Plays iterated better-response from a sincere electorate, per method, until an equilibrium (or a cycle).',
    run: '▶ Simulate strategic play (all methods)',
    rerun: '↻ Replay',
    headlinePre: 'Under strategic play,',
    headlineEnd: 'methods change winner ({{groups}} preference blocs).',
    shiftedHead: 'Strategy moves the winner',
    afterPasses: '(after {{n}} rounds)',
    cycleHead: '∞ No equilibrium (the game cycles)',
    cycleTitle: 'Ballots never settle: no pure equilibrium under these dynamics.',
    stableHead: '✓ The sincere winner holds',
    elects: 'Elects {{winner}}, before and after strategy',
    note: 'Iterated better-response (“iterative voting”, Meir et al.), same strategies as above (compromise, burying). A winner that moves, or a cycle, signals a method fragile to strategic play on this electorate; a convention, not a theorem.',
  },
  structural: {
    title: 'Structural fairness',
    malTitle: '0 = equal-population districts; 1 = strongly unequal (≈ 4:1).',
    mal: 'Malapportionment',
    analyze: '▶ Analyse',
    intro:
      'The rules around the rule: district size, redistricting, council weighting, multi-member voting — each shifts power without touching the voting method.',
    unequalWeight: 'Unequal vote weight',
    popPerSeat: 'Population per seat: ratio',
    controlShare: 'Vote share that can control a majority of seats:',
    vsEqual: '(vs {{pct}} % with equal districts)',
    egTitle:
      '(wasted votes A − wasted votes B) / two-party total — the standard gerrymander metric. Wasted = losing votes + surplus beyond 50 % + 1.',
    egLabel: 'Efficiency gap ({{a}} vs {{b}})',
    disfavors: '{{pct}} % — disfavours',
    penroseTitle:
      'Weighting delegates by √population equalises citizen influence (Penrose approximation); equal or proportional weights unbalance it.',
    penroseHead: 'Council — Penrose law (√)',
    schemeEqual: '1 district = 1 vote',
    schemeProp: 'Weight ∝ population',
    schemePenrose: 'Weight ∝ √population',
    citizenPower: 'citizen power max/min:',
    cumTitle:
      'M seats in a single district: under bloc voting the leading party takes all; under cumulative voting a cohesive minority concentrates its votes and wins seats.',
    cumHead: 'Multi-member: bloc vs cumulative ({{seats}} seats)',
    bloc: 'Bloc',
    cumulative: 'Cumulative',
    minorityLead: 'Minority seats:',
    blocSuffix: '(bloc) →',
    cumSuffix: '(cumulative)',
  },
  issues: {
    yes: 'Yes',
    no: 'No',
    title: 'Issues & bundling (Ostrogorski)',
    issuesLabel: 'Issues',
    analyze: '▶ Analyse',
    demoTitle:
      'The canonical constructed profile: the winning platform is rejected issue by issue by the majority.',
    demo: 'Constructed paradox',
    intro:
      'Electing a platform bundles the issues; per-issue majorities can say the opposite. Spatial mode: each issue is a dividing line of the plane (stated convention, same seed = same issues).',
    paradoxPrefix: 'Ostrogorski paradox: ',
    divergeOn_one:
      'wins the platform vote, but the majority rejects it on {{count}}/{{num}} issue.',
    divergeOn_other:
      'wins the platform vote, but the majority rejects it on {{count}}/{{num}} issues.',
    yesShare: 'Yes (share)',
    majorityCol: 'Issue majority',
    platformCol: 'Elected platform',
  },
  democracy: {
    title: 'Map of democracies (Lijphart axis)',
    aria: 'Majoritarian–consensus axis',
    majoritarian: '← Majoritarian (decisive, winner-take-all)',
    consensus: 'Consensus (proportional, power-sharing) →',
    footer:
      'Countries: approximate “executives-parties” scores (Lijphart 2012), for context. Your structures are placed live: mean of proportionality, pluralism, minorities and (1 − governability) over the current electorate — stated convention, a single dimension (federalism is not modelled).',
  },
  values: {
    weightsTitle: 'Your weights',
    dominated: 'dropped (dominated)',
    spotlight: 'by your weights',
    onFrontier: 'on the frontier',
    footer:
      'Dominated options are dropped — an objective fact. Among those that remain there is no “best” system: your sliders only spotlight a point on the frontier, and weighting is already a value choice.',
  },
  campaign: {
    emptyPrompt:
      'First compose an electorate in moment ① Electorate, then come back to run a campaign.',
  },
  nonspatial: {
    computing: 'Computing profile…',
    aria: 'Non-spatial profile biplot: voters and candidates projected onto a plane.',
    winnerPre: 'Winner on this profile:',
    noWinner: 'No decisive winner (cycle or tie).',
    caption:
      'Positions are inferred from the ballots (PCA projection), not chosen: candidates cannot be dragged. Each candidate sits at the centroid of the voters who support it.',
  },
  strip: {
    under: 'Under {{rule}}:',
    stamp: 'Elected',
    noFixedWinner: 'no fixed winner',
    noFixedWinnerTitle:
      'A random ballot draws one ballot at random: each candidate wins with the share of voters who rank them first.',
    othersElect: 'The other ticked methods elect:',
    othersAgree_one: 'The other ticked method elects the same winner.',
    othersAgree_other: 'The other {{count}} ticked methods elect the same winner.',
    sincere: '(sincere votes)',
    announce: '{{rule}}: {{name}} wins',
    announceStrategic: '{{rule}}, strategic votes: {{name}} wins',
    announceNone: '{{rule}}: no fixed winner',
    flip: 'The winner changed: {{from}} → {{to}}.',
  },
  instrument: {
    labelLeader: 'Ideology map — leader',
    labelAssembly: 'Composition of the assembly',
    flipCaption: 'Same voters, opposite character.',
    paradox: 'paradox {{pct}} %',
    paradoxTitle:
      'Share of resampled electorates with no Condorcet winner — a high rate signals the result depends heavily on the assumptions.',
    shake: 'Shake the assumptions',
    shakeTitle:
      'Resamples the electorate 60 times (same assumptions, new draws) — separates a structural property from a chosen setting.',
    shakeHint: 'Full Monte-Carlo in the advanced explorations (Analysis)',
    shakeHoldsMid: 'holds',
    shakeHoldsEnd: 'of the {{count}} resamples.',
    shakeCI: '95% CI: {{lo}}–{{hi}}%',
    shakeCITitle: '95% confidence interval (Wilson): {{lo}}–{{hi}}%',
    shakeCIFooter:
      'Solid bar = estimate; the faint overlay is the 95% confidence interval (Wilson, n = {{n}}). More draws = tighter interval.',
    democracyTitle: 'Map of democracies (Lijphart)',
    democracySub: 'majoritarian ↔ consensus',
    democracyComputing: 'Computing…',
    issuesTitle: 'Issues & bundling (Ostrogorski)',
    structuralTitle: 'Structural fairness',
  },
  rules: {
    plurality: 'Plurality (1 round)',
    two_round: 'Two-round runoff',
    irv: 'Instant-runoff (IRV)',
    borda: 'Borda',
    approval: 'Approval',
    condorcet: 'Condorcet (Copeland)',
    minimax: 'Condorcet (minimax)',
    schulze: 'Condorcet (Schulze)',
    bucklin: 'Bucklin',
    coombs: 'Coombs',
    nanson: 'Nanson',
    baldwin: 'Baldwin',
    ranked_pairs: 'Condorcet (ranked pairs)',
    random_ballot: 'Random ballot (lottery)',
    star: 'STAR',
    majority_judgment: 'Majority judgment',
    score: 'Score',
    anti_plurality: 'Anti-plurality (veto)',
    dowdall: 'Dowdall (Nauru)',
    black: 'Black (Condorcet-Borda)',
    copeland: 'Copeland',
    evaluative: 'Evaluative (scores)',
    smith_irv: 'Smith-IRV (Tideman)',
    split_cycle: 'Split Cycle',
    kemeny: 'Kemeny-Young',
    cumulative: 'Cumulative voting',
    maximin: 'Maximin (utility)',
    benham: 'Benham (Condorcet-IRV)',
    river: 'River',
    nash: 'Nash (product of utilities)',
    raynaud: 'Raynaud',
  },
  // Plain-language method labels (plain-language mode): one per rule, all 29. A rule added to the
  // engine needs its plain name here (useVotingLabels.test.tsx fails until it has one), in both
  // languages, short enough for a checkbox row (34 characters).
  rulesPlain: {
    plurality: 'Most votes',
    two_round: 'Two rounds',
    irv: 'Round-by-round',
    coombs: 'Drop the most-rejected',
    borda: 'Points by rank',
    condorcet: 'Best in duels',
    approval: 'Tick who’s OK',
    score: 'Average ratings',
    star: 'Rate, then duel',
    cumulative: 'Points to spread',
    minimax: 'Smallest worst defeat',
    schulze: 'Strongest chain of wins',
    bucklin: 'Add choices till a majority',
    nanson: 'Drop the below-average',
    baldwin: 'Drop the lowest points',
    ranked_pairs: 'Lock in the biggest wins',
    random_ballot: 'Draw a ballot at random',
    majority_judgment: 'Best median grade',
    anti_plurality: 'Fewest last places',
    dowdall: 'Shrinking points by rank',
    black: 'Duel winner, else points',
    smith_irv: 'Top group, then round-by-round',
    split_cycle: 'Cut each cycle’s weakest win',
    kemeny: 'Best overall ranking',
    maximin: 'Best for the least happy',
    benham: 'Round-by-round, duel winner wins',
    river: 'Strongest wins, no loops',
    nash: 'Best product of ratings',
    raynaud: 'Drop the heaviest defeat',
  },
  structures: {
    pr: 'Proportional (lists)',
    fptp: 'Single-member districts (FPTP)',
    mmp: 'Mixed (MMP)',
  },
  axes: {
    condorcet_efficiency: {
      label: 'Condorcet efficiency',
      hint: 'Share of resamples (with a Condorcet winner) where the rule elects it.',
    },
    strategic_resistance: {
      label: 'Strategic resistance',
      hint: 'Does the winner survive a strategic compression toward the top two? (documented heuristic)',
    },
    welfare: {
      label: 'Welfare (regret)',
      hint: '1 − normalised Bayesian regret of the winner (utility = −distance).',
    },
    majority_satisfaction: {
      label: 'Majority satisfaction',
      hint: 'Share of voters for whom the winner is worth at least their median candidate.',
    },
    simplicity: {
      label: 'Simplicity',
      hint: 'Stated convention: complexity of the ballot and the tally (no band).',
    },
    stability: {
      label: 'Stability',
      hint: 'Share of resamples electing the modal winner.',
    },
    proportionality: {
      label: 'Proportionality',
      hint: '1 − Gallagher index (normalised).',
    },
    pluralism: {
      label: 'Pluralism (diversity)',
      hint: 'Share of vote diversity (ENP) that survives into seats.',
    },
    effective_votes: {
      label: 'Effective votes',
      hint: '1 − share of wasted votes.',
    },
    minority_representation: {
      label: 'Minority representation',
      hint: 'Parties ≥ 3 % of votes holding at least one seat.',
    },
    governability: {
      label: 'Governability',
      hint: '1 / size of the smallest majority coalition.',
    },
    gerrymander_resistance: {
      label: 'Gerrymander resistance',
      hint: 'Seat stability when the district map changes (re-districting x→y).',
    },
  },
  presets: {
    two_party: {
      label: 'Two-party',
      desc: 'Two camps on a left–right axis — the median-voter terrain.',
    },
    fragmented: {
      label: 'Fragmented multi-party',
      desc: 'Six parties in 2D — proportional, thresholds and coalitions.',
    },
    single_issue: {
      label: 'Single issue',
      desc: 'Three options on a single axis — median-voter clarity.',
    },
    france2002_like: {
      label: 'France 2002 (synthetic)',
      desc: 'Fragmented left, polarised extremes — spoiler terrain.',
    },
    usa2000_like: {
      label: 'USA 2000 (synthetic)',
      desc: 'Nader spoils Gore — Bush wins plurality despite Gore being the Condorcet winner.',
    },
    weimar1932_like: {
      label: 'Weimar 1932 (synthetic)',
      desc: 'Five polarised parties, PR with no threshold — no majority without an extreme.',
    },
  },
  manip: {
    plurality: { label: 'P (trivial)', ref: 'direct compromise' },
    approval: { label: 'P (trivial)', ref: 'approve the challenger' },
    score: { label: 'P (trivial)', ref: 'max score to the challenger' },
    star: { label: 'P (score + runoff)', ref: 'STAR — score then duel' },
    majority_judgment: { label: 'P (median)', ref: 'Balinski–Laraki 2010' },
    borda: {
      label: 'P for one manipulator · NP-hard in coalition',
      ref: 'Bartholdi–Tovey–Trick 1989 ; Betzler et al. / Davies et al. 2011',
    },
    two_round: { label: 'P (one manipulator)', ref: 'Conitzer–Sandholm–Lang 2007' },
    condorcet: { label: 'P (Copeland)', ref: 'Bartholdi–Tovey–Trick 1989' },
    minimax: { label: 'P (pairs)', ref: 'minimax — polynomial' },
    schulze: { label: 'P (strongest path)', ref: 'Schulze 2011' },
    bucklin: { label: 'P (direct)', ref: 'Xia et al. 2009' },
    coombs: { label: 'P (eliminate by lasts)', ref: 'elimination, cf. IRV' },
    nanson: { label: 'NP-hard to manipulate', ref: 'Narodytska–Walsh–Xia 2011' },
    baldwin: { label: 'NP-hard to manipulate', ref: 'Narodytska–Walsh–Xia 2011' },
    irv: {
      label: 'NP-hard, even for a single manipulator',
      ref: 'Bartholdi–Orlin 1991 (STV/IRV)',
    },
    ranked_pairs: {
      label: 'NP-hard, even for a single manipulator',
      ref: 'Xia et al. 2009',
    },
    random_ballot: {
      label: 'Strategyproof — strategy gains nothing',
      ref: 'Gibbard 1977 (the only strategyproof, Pareto-efficient, anonymous lottery)',
    },
    anti_plurality: { label: 'P (veto)', ref: 'positional rule' },
    dowdall: { label: 'P (positional)', ref: 'positional rule' },
    black: { label: 'P (Condorcet/Borda)', ref: 'Black 1958' },
    smith_irv: { label: 'NP-hard (IRV component)', ref: 'Tideman 1987' },
    split_cycle: { label: 'P (paths)', ref: 'Holliday–Pacuit 2021' },
    kemeny: { label: 'NP-hard', ref: 'Bartholdi–Tovey–Trick 1989' },
    cumulative: { label: 'P (allocation)', ref: 'cardinal rule' },
    maximin: { label: 'P (min utility)', ref: 'cardinal rule' },
    benham: { label: 'NP-hard (IRV component)', ref: 'Condorcet-IRV' },
    river: { label: 'P (paths)', ref: 'Heitzig 2004' },
    nash: { label: 'P (product)', ref: 'cardinal rule' },
    raynaud: { label: 'P (pairs)', ref: 'eliminate the worst defeat' },
  },

  gallery: {
    eyebrow: 'To discover',
    title: 'Method gallery',
    intro:
      'Every voting method on one page — the common ones first, then the more niche. Each with a real-life analogy, the winner on your current electorate, and a step-by-step animation of how it is counted.',
    watch: '▶ Watch it unfold',
    liveWinner: 'Winner on your current electorate',
  },
  duel: {
    eyebrow: 'Head-to-head',
    title: 'Compare two methods',
    intro:
      'Two methods, the same ballots, counted side by side. Pick a rule on each side and watch the tally: does the winner depend on the method?',
    winner: 'Winner',
    verdictSame: 'Same winner on both sides: {{name}}. Here the method changes nothing.',
    verdictDiffer:
      'Different winners: {{a}} on the left, {{b}} on the right. The method changes the result.',
    replayBoth: 'Replay both',
    needCandidates: 'Add at least two candidates in the Playground.',
  },
  lab: {
    eyebrow: 'Vote Lab · advanced analysis',
    title: 'Lab',
    intro:
      'Deep-dive tools — paradoxes, social choice theory, alternative mechanisms, temporal dynamics. Set up an election in the Playground first, then explore here.',
    backToPlayground: 'Back to Playground',
    instrumentHint:
      'This map stays the same for every section alongside it — change the rule, the electorate, or the lens here, and the analyses update.',
    mechanisms: {
      title: 'Alternative decision procedures',
      subtitle: 'jury theorem, NOTA, liquid democracy, sortition…',
    },
    systems: {
      title: 'Electoral systems & districts',
      subtitle: 'coalitions, STV, gerrymandering, pipeline…',
    },
    campaign: {
      title: 'Campaign trajectories',
      subtitle: 'Hotelling, polls, polarization, party dynamics',
    },
    temporal: {
      title: 'Temporal mechanisms',
      subtitle: 'adaptive voting, historical replay, primaries, cascade, fatigue',
    },
    behavioral: {
      title: 'Behavioral realism',
      subtitle: 'biases, shy voter, choice overload, compulsory voting, affective polarization',
    },
    analysis: {
      title: 'Deep analysis',
      subtitle: 'Monte Carlo, manipulability, collective will, combined effects',
    },
    theory: {
      title: 'Social choice theory & paradoxes',
      subtitle: 'Sen, judgment, agenda, tyranny, apportionment, Pol.is',
    },
    blank: {
      title: 'Blank vote & abstention',
      subtitle: 'not choosing, rejecting the field — and what the rule makes of it',
    },
    results: {
      title: 'Full results',
      subtitle: 'detailed tally, animated count',
    },
    ballot: {
      title: 'Ballot configuration (expression)',
      subtitle: 'ballot type, expressiveness, cognitive load',
    },
    strategy: {
      title: 'Deep strategic analysis',
      subtitle: 'sincerity, Gibbard–Satterthwaite vulnerability, iterated equilibrium',
    },
    values: {
      title: 'Values & sensitivity',
      subtitle: 'Lijphart dial, Pareto frontier',
    },
    groups: {
      methods: 'Methods',
      rules: 'Rules & strategy',
      systems: 'Systems & mechanisms',
      dynamics: 'Dynamics',
      theory: 'Theory & analysis',
      blank: 'Blank vote & abstention',
    },
    compareElec: 'Compare an electorate',
    comparePick: 'Compare the same fiche on:',
    compareStop: 'Close the comparison',
    elecCurrent: 'Current electorate',
    elecIndependent: 'Same on any electorate mix',
    elecIndependentNote:
      'Runs on the candidates, the number of voters and the ideology preset, not on the electorate you compose: comparing electorates would change nothing here.',
    search: 'Search the fiches…',
    searchResults_one: '{{count}} fiche matches',
    searchResults_other: '{{count}} fiches match',
    searchEmpty: 'No fiche matches “{{q}}”.',
    ficheError: {
      title: 'This fiche hit an error',
      body: 'The rest of the Laboratoire still works: pick another fiche, or try this one again.',
      retry: 'Try again',
    },
    matrix: {
      title: 'Method comparison',
      colMethod: 'Method',
      yes: 'Yes',
      no: 'No',
      conditional: 'Conditional',
      liveRow: 'Winner with your current electorate',
      familyMajoritarian: 'Majoritarian',
      familyOrdinal: 'Ordinal',
      familyCondorcet: 'Condorcet',
      familyCardinal: 'Cardinal',
      cellHint: 'Click a cell to see what its verdict rests on.',
      basis: {
        engineTested: 'Tested on both engines (axiom tests)',
        literature: 'From the literature',
        variant: 'This engine’s variant: it departs from the textbook verdict',
      },
      source: 'Source:',
      unsourced: 'source to be confirmed (expert review pending)',
      note: 'Note:',
      criteria: {
        condorcet_winner: 'Elects Condorcet winner',
        condorcet_loser: 'Eliminates Condorcet loser',
        majority: 'Majority criterion',
        monotonicity: 'Monotonicity',
        iia: 'IIA',
        strategy_proof: 'Strategy resistance',
        participation: 'Participation',
        reversal: 'Reversal symmetry',
      },
    },
  },
  fullResults: {
    intro:
      'The full method table (winner · Bayesian regret · Condorcet compliance), plus the narrative read and the historical reference — on the shared electorate.',
    running: 'Simulating…',
    rerun: '↻ Re-run',
    run: '▶ Simulate every method',
    error: 'Simulation failed.',
  },
};

export default pgEn;
