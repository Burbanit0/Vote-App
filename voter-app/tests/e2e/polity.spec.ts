import { test, expect } from './coverageFixtures';

// The run explorer (/polity/explorer), against the backend's committed fixture run: the
// e2e backend starts with POLITY_RUN_ROOTS unset, so the page lists exactly
// that run (fast_api_voter/polity_fixtures/runs/explorer-fixture).

test.describe('Polity — run explorer', () => {
  test('opens the fixture run and shows its facts', async ({ page }) => {
    await page.goto('/polity/explorer');
    await expect(page.getByTestId('polity-page')).toBeVisible();

    const picker = page.getByTestId('polity-run-picker');
    await expect(picker.locator('option')).toHaveCount(1);
    await expect(picker.locator('option').first()).toHaveText(/^explorer-fixture — 40 /);

    await expect(page.getByTestId('polity-fact-population')).toContainText('40');
    await expect(page.getByTestId('polity-fact-duration')).toContainText('13');
    await expect(page.getByTestId('polity-fact-tick')).toContainText('1');
  });

  test('keeps the tick in the URL and clamps one past the run', async ({ page }) => {
    await page.goto('/polity/explorer?tick=9');
    // 9 ticks at 4 a year: year 3, quarter 2 — asserted on the numbers, not the words.
    await expect(page.getByTestId('polity-fact-tick')).toContainText(/3\D+2/);
    await page.goto('/polity/explorer?tick=999');
    await expect(page.getByTestId('polity-fact-tick')).toContainText(/4\D+1/);
  });

  test('the player scrubs, steps and plays to the end of the run', async ({ page }) => {
    await page.goto('/polity/explorer');
    const tick = () => new URL(page.url()).searchParams.get('tick');

    await page.getByTestId('player-slider').fill('9');
    await expect.poll(tick).toBe('9');
    await page.getByTestId('player-step-forward').click();
    await expect.poll(tick).toBe('10');

    await page.getByTestId('player-speed').selectOption('8');
    await page.getByTestId('player-toggle').click();
    await expect.poll(tick).toBe('12');
    await expect(page.getByTestId('player-toggle')).toHaveAttribute('aria-pressed', 'false');
  });

  test('the timeline shows the fixture run’s recalls and jumps to them', async ({ page }) => {
    await page.goto('/polity/explorer');
    const timeline = page.getByTestId('polity-timeline');
    await expect(
      timeline.locator('[data-testid="timeline-glyph"][data-kind="recall"]')
    ).toHaveCount(1);
    await expect(timeline.getByTestId('timeline-term')).toHaveCount(3);
    await expect(timeline.getByTestId('timeline-legend-recall')).toBeVisible();

    // The event list folds by lane: a recall is under the checks.
    await timeline.locator('details > summary').first().click();
    await timeline.getByTestId('timeline-events-accountability').locator('summary').click();
    await timeline
      .locator('[data-testid="timeline-event-jump"][data-event="recalled"][data-tick="9"]')
      .click();
    await expect.poll(() => new URL(page.url()).searchParams.get('tick')).toBe('9');
  });

  test('the map follows the player, switches lenses and selects a citizen', async ({ page }) => {
    const param = (name: string) => new URL(page.url()).searchParams.get(name);
    // Tick 10 of the fixture run holds an election: 40 ballots, one of them blank.
    await page.goto('/polity/explorer?tick=10&lens=vote');
    await expect(page.getByTestId('polity-map-canvas')).toBeVisible();
    await expect(page.getByTestId('polity-legend-blank')).toContainText('1');
    await expect(page.getByTestId('polity-legend-forWinner')).toBeVisible();

    await page.getByTestId('polity-lens-act').click();
    await expect.poll(() => param('lens')).toBe('act');
    await expect(page.getByTestId('polity-lens-act')).toHaveAttribute('aria-checked', 'true');

    await page.getByTestId('polity-table').locator('summary').click();
    await page.getByTestId('polity-row-3').getByRole('button').click();
    await expect.poll(() => param('citizen')).toBe('3');
    await expect(page.getByTestId('polity-map-selection')).toBeVisible();

    await page.getByTestId('polity-map-surface').focus();
    await page.keyboard.press('Escape');
    await expect.poll(() => param('citizen')).toBeNull();
    await page.keyboard.press('ArrowUp');
    await expect.poll(() => param('citizen')).not.toBeNull();
  });

  test('the curves panel opens on demand and lists the fixture run’s elections', async ({
    page,
  }) => {
    await page.goto('/polity/explorer');
    await expect(page.getByTestId('polity-macro-panel')).toHaveCount(0);
    await page.getByTestId('polity-macro-toggle').click();
    await expect(page.getByTestId('polity-macro-panel')).toBeVisible();
    for (const tick of [0, 10, 12]) {
      await expect(page.getByTestId(`polity-election-${tick}`)).toBeVisible();
    }
    await page.getByTestId('polity-election-10').getByRole('button', { name: '10' }).click();
    await expect.poll(() => new URL(page.url()).searchParams.get('tick')).toBe('10');
  });

  test('a citizen’s biography opens from the map’s table and moves the player', async ({
    page,
  }) => {
    // Citizen 3 of the fixture run takes a pressure act at nearly every tick.
    await page.goto('/polity/explorer');
    await expect(page.getByTestId('polity-biography')).toHaveCount(0);
    await page.getByTestId('polity-table').locator('summary').click();
    await page.getByTestId('polity-row-3').getByRole('button').click();

    const biography = page.getByTestId('polity-biography');
    await expect(biography).toBeVisible();
    // Acts on the same motive share one entry, each act a tick chip of its own.
    const acts = biography
      .getByTestId('biography-section-pressure_acts')
      .getByTestId('biography-tick');
    await expect(acts.first()).toBeVisible();
    expect(await acts.count()).toBeGreaterThan(5);

    await acts.nth(2).click();
    await expect.poll(() => new URL(page.url()).searchParams.get('tick')).not.toBeNull();
    await biography.getByTestId('polity-biography-close').click();
    await expect.poll(() => new URL(page.url()).searchParams.get('citizen')).toBeNull();
  });

  test('a journey through the run: to an election, its winner’s story, the curves', async ({
    page,
  }) => {
    const param = (name: string) => new URL(page.url()).searchParams.get(name);
    await page.goto('/polity/explorer');

    // Tick 10 of the fixture run: the snap election citizen 21 won.
    await page.getByTestId('player-slider').fill('10');
    await expect.poll(() => param('tick')).toBe('10');
    await page.getByTestId('polity-lens-vote').click();
    await expect(page.getByTestId('polity-legend-forWinner')).toBeVisible();

    await page.getByTestId('polity-table').locator('summary').click();
    await page.getByTestId('polity-row-21').getByRole('button').click();
    const roles = page.getByTestId('polity-biography').getByTestId('biography-section-roles');
    await expect(roles.getByTestId('biography-entry').first()).toBeVisible();

    await page.getByTestId('polity-macro-toggle').click();
    await expect(page.getByTestId('polity-election-10')).toContainText('21');
    expect(param('citizen')).toBe('21');
  });

  test('the record reads what was done, follows a link and goes back to the map', async ({
    page,
  }) => {
    const param = (name: string) => new URL(page.url()).searchParams.get(name);
    await page.goto('/polity/explorer');
    await page.getByTestId('polity-view-record').click();
    await expect(page.getByTestId('polity-record')).toBeVisible();
    // Rules decide in the fixture run: it has decisions and no texts.
    await expect(page.getByTestId('record-no-words')).toBeVisible();

    await page.getByTestId('record-filter-citizens').click();
    const reader = page.getByTestId('record-reader');
    // Tick 9 of the fixture run: the president is recalled, and the vacancy leads to the next election.
    await page.locator('[data-testid="record-mark"][data-kind="recall"]').click();
    await expect(reader).toHaveAttribute('data-kind', 'recall');
    await expect(page.getByTestId('record-outcome')).toBeVisible();
    await page.getByTestId('record-after').getByTestId('record-open').first().click();
    await expect(reader).toHaveAttribute('data-kind', 'election');

    await page.getByTestId('record-show-citizen').click();
    await expect(page.getByTestId('polity-map-canvas')).toBeVisible();
    expect(param('view')).toBeNull();
    expect(param('citizen')).not.toBeNull();
  });
});

// The public page (/polity), on the same run: citizen 2 governs from the first quarter, is
// removed in tick 9, citizen 21 wins the next election, and citizen 2 the last one.
test.describe('Polity — the public page', () => {
  test('tells the run a quarter at a time', async ({ page }) => {
    await page.goto('/polity');
    const headline = page.getByTestId('live-headline');
    await expect(headline).toHaveAttribute('data-headline', 'elected');
    await expect(page.getByTestId('live-map').locator('circle')).toHaveCount(40);
    await expect(page.getByTestId('live-term')).toHaveCount(3);
    await expect(page.getByTestId('live-stamp')).toBeVisible();
    await expect(page.getByTestId('live-president')).toBeVisible();

    await page.getByTestId('live-slider').fill('9');
    await expect(headline).toHaveAttribute('data-headline', 'removed');
    await expect(page.getByTestId('live-stamp')).toHaveCount(0);
    await expect(page.getByTestId('live-president')).toHaveCount(0);
  });

  test('plays to the end of the run, then again from the start', async ({ page }) => {
    await page.goto('/polity');
    await page.getByTestId('live-slider').fill('10');
    const play = page.getByTestId('live-play');
    await play.click();
    await expect(page.getByTestId('live-slider')).toHaveValue('12', { timeout: 15_000 });
    await expect(play).toHaveAttribute('aria-pressed', 'false');
    await play.click();
    await expect(page.getByTestId('live-slider')).toHaveValue('0');
    await expect(play).toHaveAttribute('aria-pressed', 'true');
  });

  test('zooms the map in, and follows the citizen clicked there', async ({ page }) => {
    await page.goto('/polity');
    const view = page.getByTestId('live-view');
    await expect(view).toHaveAttribute('transform', 'translate(0,0) scale(1)');
    await page.getByTestId('live-zoom-in').click();
    await expect(view).toHaveAttribute('transform', /scale\(1\.6\)/);
    // The middle of the map stays in view at any zoom: its nearest citizen is one arrow away.
    await page.getByTestId('live-surface').press('ArrowRight');
    const ring = page.getByTestId('live-picked');
    await expect(ring).toHaveCount(1);
    const story = page.getByTestId('live-citizen-story');
    const picked = await story.getAttribute('href');
    const box = await ring.boundingBox();
    await page.getByTestId('live-surface').press('Escape');
    await expect(ring).toHaveCount(0);
    // Clicked where it was ringed, the same citizen is picked: pointer and map agree zoomed in.
    await page.mouse.click(box!.x + box!.width / 2, box!.y + box!.height / 2);
    await expect(story).toHaveAttribute('href', picked!);
    // Last: d3 drops a click made within milliseconds of a drag, as only a test clicks.
    const zoomed = await view.getAttribute('transform');
    const map = (await page.getByTestId('live-map').boundingBox())!;
    await page.mouse.move(map.x + map.width / 2, map.y + map.height / 2);
    await page.mouse.down();
    await page.mouse.move(map.x + map.width / 2 + 60, map.y + map.height / 2, { steps: 4 });
    await page.mouse.up();
    await expect(view).not.toHaveAttribute('transform', zoomed!);
  });

  test('leads to the explorer at the same quarter, and back', async ({ page }) => {
    await page.goto('/polity');
    await page.getByTestId('live-term').nth(1).click();
    await page.getByTestId('live-to-explorer').click();
    await expect(page).toHaveURL(/\/polity\/explorer\?run=[0-9a-f]{16}&tick=10$/);
    await expect(page.getByTestId('polity-map-canvas')).toBeVisible();
    await page.getByTestId('polity-to-live').click();
    await expect(page.getByTestId('live-map')).toBeVisible();
  });

  test('sends the links made for the explorer to its new address', async ({ page }) => {
    await page.goto('/polity?tick=9');
    await expect(page).toHaveURL(/\/polity\/explorer\?tick=9$/);
    await expect(page.getByTestId('polity-fact-tick')).toContainText(/3\D+2/);
  });
});
