import { test, expect, type Page } from './coverageFixtures';

// The playground is a single instrument: a Dirigeant/Assemblée switch above a
// rail of five moments (Électorat → Méthode → Stratégie → Campagne → Bilan).
// The winner is computed client-side (playgroundVoting.ts) except in Assemblée
// mode, where seats come from the backend /assembly endpoint — that one test is
// the reason the e2e job boots uvicorn.

test.describe('HomePage hero — the thesis, live', () => {
  test('switching the counting rule changes the winner on the same ballots', async ({ page }) => {
    await page.goto('/');
    const winner = page.locator('[data-testid="hero-winner"]');
    const seen = new Set<string>();

    for (const rule of ['plurality', 'runoff', 'approval']) {
      await page.locator(`[data-testid="hero-rule-${rule}"]`).click();
      await expect(winner).not.toBeEmpty();
      seen.add(((await winner.textContent()) ?? '').trim());
    }

    // The whole point of the landing instrument: same electorate, different rule,
    // different laureate. One winner for all three rules means it is broken.
    expect(seen.size).toBeGreaterThan(1);
  });

  test('on a first visit, "open the instrument" carries the home example (three candidates)', async ({
    page,
  }) => {
    await page.goto('/');
    await page.locator('[data-testid="home-open"]').click();
    await expect(page.locator('[data-testid="playground-page"]')).toBeVisible();
    await page.locator('[data-testid="module-candidates-toggle"]').click();
    // The page taught Alice, Bob and Carol; it used to open on eight French candidates.
    for (const [i, name] of ['Alice', 'Bob', 'Carol'].entries()) {
      await expect(page.locator(`[data-testid="candidate-name-${i}"]`)).toHaveValue(name);
    }
    await expect(page.locator('[data-testid="candidate-row-3"]')).toHaveCount(0);
  });

  test('a returning visitor keeps their own candidates when they open the instrument', async ({
    page,
  }) => {
    await page.goto('/playground');
    await page.locator('[data-testid="module-candidates-toggle"]').click();
    const first = page.locator('[data-testid="candidate-name-0"]');
    await first.fill('Zed');
    await first.press('Enter');
    // Saved a moment after the edit (the store writes once a gesture ends).
    await expect
      .poll(() =>
        page.evaluate(() => localStorage.getItem('votelab_election_config')?.includes('Zed'))
      )
      .toBe(true);

    await page.goto('/');
    await page.locator('[data-testid="home-open"]').click();
    await expect(page.locator('[data-testid="playground-page"]')).toBeVisible();
    await page.locator('[data-testid="module-candidates-toggle"]').click();
    await expect(page.locator('[data-testid="candidate-name-0"]')).toHaveValue('Zed');
  });
});

test.describe('Playground — the instrument', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/playground');
    await expect(page.locator('[data-testid="playground-page"]')).toBeVisible();
  });

  test('the moment rail swaps the control panel', async ({ page }) => {
    // Moment 1 is the default.
    await expect(page.locator('[data-testid="moment-electorate-panel"]')).toBeVisible();

    for (const moment of ['method', 'strategy', 'bilan']) {
      await page.locator(`[data-testid="moment-${moment}"]`).click();
      await expect(page.locator(`[data-testid="moment-${moment}-panel"]`)).toBeVisible();
    }
  });

  test('the rule selector appears from the Méthode moment and feeds the winner readout', async ({
    page,
  }) => {
    // Moment 1 deliberately hides the rule UI — the electorate comes first.
    await expect(page.locator('[data-testid="rule-select"]')).toHaveCount(0);

    await page.locator('[data-testid="moment-method"]').click();
    const select = page.locator('[data-testid="rule-select"]');
    await expect(select).toBeVisible();

    const winner = page.locator('[data-testid="field-winner"] strong').first();
    await expect(winner).not.toBeEmpty();

    await select.selectOption('borda');
    await expect(select).toHaveValue('borda');
    await expect(winner).not.toBeEmpty();
  });

  test('the winner strip names a winner on every moment, the same as the map', async ({ page }) => {
    const strip = page.locator('[data-testid="winner-strip-current"] strong');
    for (const moment of ['electorate', 'method', 'strategy', 'campaign', 'bilan']) {
      await page.locator(`[data-testid="moment-${moment}"]`).click();
      await expect(strip, `no winner on ${moment}`).not.toBeEmpty();
    }
    await page.locator('[data-testid="moment-method"]').click();
    const field = page.locator('[data-testid="field-winner"] strong').first();
    await expect(strip).toHaveText((await field.textContent()) ?? '');

    await page.locator('[data-testid="mode-toggle-parliament"]').click();
    await expect(page.locator('[data-testid="winner-strip"]')).toHaveCount(0);
  });

  test("the winner strip says why the winner wins, in the method's own words", async ({ page }) => {
    const why = page.locator('[data-testid="winner-why"]');
    await expect(why).toBeVisible();
    const plurality = (await why.textContent()) ?? '';
    expect(plurality).not.toBe('');
    // The sentence is about the winner the strip names, not another candidate.
    const winner = async () =>
      (
        (await page.locator('[data-testid="winner-strip-current"] strong').textContent()) ?? ''
      ).trim();
    const pluralityWinner = await winner();
    expect(pluralityWinner).not.toBe('');
    // It opens on the winner (the runner-up is named later in it, so a mere "contains" would pass
    // a sentence that swapped the two).
    expect(plurality.trim().startsWith(pluralityWinner)).toBe(true);
    // Another method, another reason: the sentence follows the rule the map is under.
    await page.locator('[data-testid="moment-method"]').click();
    await page.locator('[data-testid="rule-select"]').selectOption('condorcet');
    await expect(why).not.toHaveText(plurality);
    // ...and another winner here (as the known-winner table of playground-method.spec.ts has
    // it): the sentence names the new one.
    await expect(page.locator('[data-testid="winner-strip-current"] strong')).not.toHaveText(
      pluralityWinner
    );
    const condorcetWinner = await winner();
    await expect(why).toContainText(condorcetWinner);
    expect(((await why.textContent()) ?? '').trim().startsWith(condorcetWinner)).toBe(true);
    // No flip is announced for a first reading, or for a change of method.
    await expect(page.locator('[data-testid="winner-flip"]')).toHaveCount(0);
  });

  test('the Bilan moment reports which methods elect whom', async ({ page }) => {
    await page.locator('[data-testid="moment-bilan"]').click();
    await expect(page.locator('[data-testid="bilan-verdict"]')).toBeVisible();
    // At least one laureate group — every enabled method is attributed to someone.
    await expect(page.locator('[data-testid^="winner-group-"]').first()).toBeVisible();
  });

  // GuidedFooter sits BELOW the moment panel (PlaygroundPage.tsx), so every moment
  // change re-flows the panel above it and moves the footer vertically. Playwright's
  // stability check can pass and the click still land at the old coordinates when the
  // new panel settles its height in a second render pass — observed on firefox in CI,
  // where the walk stalled on `strategy` with aria-checked=false for the full 5s.
  //
  // Re-click until the rail actually advances. The aria-checked guard makes a repeat
  // click impossible once the move has landed, so this can never overshoot a moment:
  // it only recovers a click that was swallowed.
  const clickUntilMoment = async (page: Page, control: string, moment: string) => {
    const target = page.locator(`[data-testid="moment-${moment}"]`);
    await expect(async () => {
      if ((await target.getAttribute('aria-checked')) !== 'true') {
        await page.locator(`[data-testid="${control}"]`).click();
      }
      await expect(target).toHaveAttribute('aria-checked', 'true', { timeout: 1_500 });
    }).toPass({ timeout: 15_000 });
  };

  test('the guided footer walks the five moments in order', async ({ page }) => {
    const order = ['electorate', 'method', 'strategy', 'campaign', 'bilan'];

    for (let i = 1; i < order.length; i++) {
      await clickUntilMoment(page, 'guided-next', order[i]);
    }
    // At the end the same control loops back to moment 1 rather than dead-ending.
    await clickUntilMoment(page, 'guided-next', 'electorate');
    await expect(page.locator('[data-testid="guided-prev"]')).toBeDisabled();

    await clickUntilMoment(page, 'moment-bilan', 'bilan');
    await clickUntilMoment(page, 'guided-prev', 'campaign');
  });

  test('a story runs on the instrument, step by step, and can be quit', async ({ page }) => {
    const crashes: string[] = [];
    page.on('pageerror', (err) => crashes.push(err.message));

    await page.locator('[data-testid="story-launch"]').click();
    await expect(page.locator('[data-testid="story-picker"]')).toBeVisible();
    await page.locator('[data-testid="story-pick-spoiler"]').click();

    const beat = page.locator('[data-testid="story-beat"]');
    await expect(page.locator('[data-testid="story-bar"]')).toBeVisible();
    await expect(beat).not.toBeEmpty();

    // Each step must actually say something new about the same instrument.
    const first = (await beat.textContent()) ?? '';
    await page.locator('[data-testid="story-next"]').click();
    await expect(beat).not.toHaveText(first);

    // Walk to the end — "restart" only exists on the last step.
    const next = page.locator('[data-testid="story-next"]');
    for (let i = 0; (await next.count()) > 0 && i < 20; i++) await next.click();
    await expect(page.locator('[data-testid="story-restart"]')).toBeVisible();

    await page.locator('[data-testid="story-restart"]').click();
    await expect(beat).toHaveText(first);

    await page.locator('[data-testid="story-quit"]').click();
    await expect(page.locator('[data-testid="story-bar"]')).toHaveCount(0);
    expect(crashes).toEqual([]);
  });

  test('a story asks who wins the next scene, and judges the guess', async ({ page }) => {
    await page.goto('/playground?story=spoiler');
    // Spoiler: the next scene adds a candidate, and no other method's winner is on screen.
    await expect(page.getByTestId('story-question')).toBeVisible();
    await expect(page.getByTestId('winner-strip-others')).toHaveCount(0);

    await page.getByTestId('story-guess-0').click();
    await expect(page.getByTestId('story-verdict')).toBeFocused();
    await expect(page.getByTestId('story-verdict')).toContainText('Bush');
  });

  test('a story can be deep-linked from the URL', async ({ page }) => {
    await page.goto('/playground?story=squeeze');
    await expect(page.locator('[data-testid="story-bar"]')).toBeVisible();
    await expect(page.locator('[data-testid="story-beat"]')).not.toBeEmpty();
  });

  test('the Dirigeant/Assemblée switch swaps the instrument (backend-backed)', async ({ page }) => {
    await expect(page.locator('[data-testid="leader-canvas"]')).toBeVisible();

    await page.locator('[data-testid="mode-toggle-parliament"]').click();
    await expect(page.locator('[data-testid="mode-toggle-parliament"]')).toHaveAttribute(
      'aria-checked',
      'true'
    );
    // Seats come from the backend — this fails if /assembly is down or broken.
    await expect(page.locator('[data-testid="votes-seats-bars"]')).toBeVisible({ timeout: 30_000 });

    await page.locator('[data-testid="mode-toggle-leader"]').click();
    await expect(page.locator('[data-testid="leader-canvas"]')).toBeVisible();
  });
});
