# Predict-then-reveal and challenges (P7-2): design note

> **status:** live. Written 2026-12-31 (D9: this is the first Phase 7 feature). **The owner
> agreed to it on 2026-12-31** ("Yes, build it"): the first version, P7-2a, is being built, for
> computer screens only (see [Phones](#phones-left-out-for-now)).

## What the app has already

- **À vous de jouer** asks "Guess first (optional)" in the booth, before any result, then says
  right or wrong against the engine's winner (PR #86). Nothing is saved. An anonymous
  `guess_made` event is sent when analytics are set up.
- **Playground stories:** 11 about who wins, 3 about seats. Most scenes change something and
  the new result is on screen at once: nobody is asked first. Stories were left for later when
  the booth guess was built.
- **Playground:** candidates can be dragged and added, and a scenario can be shared by link.
- **Laboratoire and the real-election panel:** they explain; neither asks for a guess.

## The smallest first version: a guess inside the stories

When the next scene changes the counting rule or the candidates, the story bar asks, for
example, "Next, instant-runoff counts. Who wins?", with one button per candidate. A tap on a
name opens the next scene and says whether the guess was right. "Next" still works without a
guess.

- Six stories and 17 questions: spoiler, centre squeeze, "It depends who counts", lesser-evil
  race, "One electorate, several presidents" (8 candidates) and clones.
- It asks at every such scene, also when the winner stays the same: asking only when it
  changes would give the answer away.
- The map keeps showing the current scene and its winner while you guess the next one. What
  counts the same electorate by **other** methods is hidden while a question is open: the line
  above the map, the campaign and result panels, the map's criteria table and Condorcet ring,
  its "Replay" button and the "You" panel. Changing the counting rule closes the question, and
  everything comes back.

**New:** the question and the verdict line in the story bar (the booth's buttons, reused),
that hiding, and the French and English text. No change to the voting engine or the server.

**Stored:** nothing. The guess is forgotten at the next scene. The `guess_made` event would
also say which story it was.

**Left out:** challenges (next step), scores and leaderboards, guessing while playing freely in
the Playground, guessing real elections, and the other stories (seats, blank vote, and the four
where something else than the rule or the candidates changes).

**Then, challenges** (a second step): a goal the app checks on your own electorate, such as
"move one candidate so that plurality and Condorcet pick different winners". Three of them,
ticked when met, nothing saved.

## How it would be tested

- Component tests on the story player: a question only before a scene with a new rule or new
  candidates, "Next" skips it, no other method's winner is shown while it is open, the verdict
  matches the winner on screen, quitting clears it.
- One page test walks all 17 questions, every moment and every view of the map.
- One browser test on a story, on a computer.
- The buttons work with the keyboard and the verdict is read out by a screen reader.

## Phones: left out for now

The owner, 2026-12-31: "CAN ignore the phone constraint for now". Read as: no question on a
phone, where the stories stay as they were. No question either in a window under 1024 px wide and
800 px high: the story bar is capped there too, and at 960 x 600 "Next" was pushed out of it on
11 of the 17 questions. So: under 640 px wide, or under 1024 px wide and 800 px high, nothing is
asked. Larger windows and computer screens ask.

For later, what was measured on the eight-candidate story at 360 x 780 in French. The story bar
may take 40% of the screen, 312 px there.

| Layout | Bar needed | Result |
|---|---|---|
| Scene text, then the question | 442 px | "Next" is scrolled out of view |
| The question replaces the text | 360 px, 408 px with a verdict | "Next" is scrolled out of view |
| Names in three columns, 44 px buttons | 304 px, 352 px with a verdict | fails after a guess |
| Bar up to 55% (429 px) while a question is open | 360 to 408 px | passes, map fully visible |

With the text replaced, the other five stories fit. The last layout would still scroll on a
375 x 667 screen (by arithmetic, not measured).

## Decided (the owner, 2026-12-31)

| Question | Decision |
|---|---|
| Where to guess first | In the guided stories |
| Challenges in the first version | No, as a second step |
| Must the visitor guess to go on | No, it stays optional |
| A score at the end of a story | Not at first |
| Phones | Left out for now |

## Work orders

Listed in the status table of [`WORK_ORDERS_2026-11.md`](WORK_ORDERS_2026-11.md).

- **P7-2a. A guess inside the stories.** Branch `feat/story-guess`. The first version above:
  the six stories and the hidden other winners, on computer screens.
- **P7-2b. Three challenges.** Branch `feat/playground-challenges`. After P7-2a. Which three
  goals is settled when it starts.
