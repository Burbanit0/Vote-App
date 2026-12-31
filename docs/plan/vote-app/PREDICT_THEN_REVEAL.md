# Predict-then-reveal and challenges (P7-2): design note

> **status:** live. A proposal written 2026-12-31 (D9: this is the first Phase 7 feature).
> No code until the owner agrees.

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
- The map keeps showing the current scene and its winner while you guess the next one. Two
  places also name what **other** methods elect, which would give away 14 of the 17 answers:
  the line above the map and, in the eight-candidate story, the result panel's list. Both are
  hidden while a question is open.

**New:** the question and the verdict line in the story bar (the booth's buttons, reused),
that hiding, and the French and English text. No change to the voting engine or the server.

**Stored:** nothing. The guess is forgotten at the next scene. The `guess_made` event would
also say which story it was.

**Left out:** challenges (next step), scores and leaderboards, guessing while playing freely in
the Playground, guessing real elections, and the other stories (seats, blank vote, and the four
where something else than the rule or the candidates changes).

**Then, challenges:** a goal the app checks on your own electorate, such as "move one
candidate so that plurality and Condorcet pick different winners". Three of them, ticked when
met, nothing saved.

## How it would be tested

- Component tests on the story player: a question only before a scene with a new rule or new
  candidates, "Next" skips it, no other method's winner is shown while it is open, the verdict
  matches the winner on screen, quitting clears it.
- One browser test on a story, on a computer and on a phone: the 8 buttons must fit in the
  phone's story bar (at most 40% of the screen).
- The buttons work with the keyboard and the verdict is read out by a screen reader.

## To decide

| Question | Suggestion |
|---|---|
| Start in the stories, or in free play (which means hiding the winner wherever it shows: much bigger)? | Stories |
| Challenges in the first version? | No, as a second step |
| Must the visitor guess to go on? | No, it stays optional |
| Show a score at the end of a story ("3 of 4")? | Not in the first version |

Once agreed, two work orders: P7-2a (guesses in the stories), then P7-2b (three challenges).
