// The engine atlas's Flow view (/admin/atlas, ADR-054): a page of the backend, not of the app. The
// admin surface is off on the e2e backend (:4434), so this file starts its own, on a free port, with
// one run written here: 500 citizens over four quarters (an election, a petition that expires, a
// confidence vote that removes the president, then nobody in office). PYTHON names an interpreter with the backend's packages, as
// for static.setup.ts.
import { spawn, type ChildProcess } from 'node:child_process';
import { mkdtempSync, mkdirSync, rmSync, writeFileSync } from 'node:fs';
import { createServer } from 'node:net';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { chromium, expect, test, type Page } from '@playwright/test';

// The page takes the app's language, else the browser's: English here.
test.use({ locale: 'en-US' });

const N = 500;
let server: ChildProcess;
let root: string;
let atlas: string;
let run: string;
let runWithReasons: string;

/* With `reasons`, the same run with what ADR-058 records, in quarters 0 and 2 only: quarter 1 has none. */
function writeRun(dir: string, reasons = false) {
  mkdirSync(dir, { recursive: true });
  const events: object[] = [];
  const add = (tick: number, event_type: string, citizen_id: number | null, payload = {}) =>
    events.push({
      run_id: 'e2e',
      tick,
      event_type,
      citizen_id,
      payload,
      codebook_version: '',
      motif: null,
      rationale: null,
      event_id: events.length,
    });
  const act = (tick: number, id: number, code: number) =>
    add(tick, 'pressure_action', id, { act: code });

  // Quarter 0: citizen 0 is elected; 1 starts the petition, 2 and 3 sign it,
  // 4 to 13 put up with the president, 14 to 17 go to the street.
  const why = (value: object) => (reasons ? { why: value } : {});
  const column = <T>(of: (id: number) => T) => Array.from({ length: N }, (_, id) => of(id));
  // The president, citizen 0, is not asked: a null in every column of the wake check.
  const others = <T>(of: (id: number) => T) => column((id) => (id ? of(id) : null));
  add(0, 'candidacy_declared', 0, { path: 'rupture' });
  add(0, 'elected', 0, {
    office: 'president',
    // Citizen 14 stood aside; everybody else put 0 before 20.
    ...why({
      candidates: [0, 20],
      limit: column(() => 0.5),
      ballot: column((id) => (id === 14 ? null : [0, 20])),
      home: { disengaged: [14] },
      distance: column((id) => (id === 14 ? null : [0.1, 0.3])),
      score: column((id) => (id === 14 ? null : [-0.1, -0.3])),
    }),
  });
  // The budget, only in the run with reasons (the other one has none), whose ticks are years: the opening books, then
  // the books and a budget each year.
  const books = (tick: number, spending: number, revenue: number, interest: number, debt: number) =>
    reasons && add(tick, 'budget_status', null, { spending, revenue, interest, debt });
  // Healthcare, the third line, moves too little to show at two decimals.
  const lines = {
    dimensions: [0, 2, 10],
    status_quo: [0.5, 0.5, 0.5],
    proposal: [0.6, 0.4, 0.50001],
  };
  const budget = (tick: number, by: string, proposer: number, vote: object, moves = lines) => {
    if (!reasons) return;
    const draft = { bill_id: 10 + tick, agenda_setter: by, proposer, unmet: 0.02, ...moves };
    add(tick, 'budget_proposed', proposer, draft);
    const seats = { yes_seats: 60, no_seats: 40, yes_parties: [0], passed: 1 };
    add(tick, 'budget_voted', null, { bill_id: 10 + tick, ...seats, ...vote });
  };
  books(0, 1, 1, 0, 0);
  const assembly = (tick: number, first: number, second: number) => {
    add(tick, 'legislative_result', null, { seats: { '0': first, '1': second } });
    add(tick, 'coalition_formed', null, { coalition: [0] });
  };
  assembly(0, 60, 40);
  act(0, 1, 2);
  add(0, 'petition_launched', 1, { signatures: 1, expires_at_tick: 9 });
  for (const id of [2, 3]) {
    act(0, id, 1);
    add(0, 'petition_signed', id, { signatures: id });
  }
  for (let id = 4; id < 14; id++) act(0, id, 0);
  for (let id = 14; id < 18; id++) act(0, id, 3);
  if (reasons) {
    // 18 takes to the street without having been woken (a choice of their own); 19 wanted to start a petition while
    // one was already open.
    act(0, 18, 3);
    act(0, 19, 2);
  }
  if (reasons)
    add(0, 'wake_check', null, {
      holder: 0,
      distance: others(() => 0.4),
      base: others(() => 0.35),
      threshold: others((id) => (id < 18 ? 0.1 : 0.6)),
      moved: { election: 0.25 },
      woken: [...Array.from({ length: 17 }, (_, i) => i + 1), 19],
      limit: others((id) => (id < 18 ? 0.2 : null)),
      scale: 0.9,
      // Nothing is against 17: they could have signed.
      no_sign: { disengaged: [14, 15], exited: [16] },
      no_launch: { cooldown: [14, 15, 16], open: [19] },
    });
  const legitimacy = { office: 'president', legitimacy: 0.8, approval: 0.5, mandate_strength: 0.6 };
  add(0, 'legitimacy_updated', 0, legitimacy);
  // Quarter 1: the petition expires. Quarter 2: a confidence vote removes the
  // president. Quarter 3: nobody in office.
  const expired = { signatures: 3, signed_ratio: 0.006 };
  // The same quarter, the constitution is amended: fewer signatures, a higher floor.
  const amend = (article: string, old: number, value: number) =>
    add(1, 'constitution_amended', null, { article, old, new: value, version: 1, source: 'vote' });
  amend('petition.signature_threshold', 0.25, 0.15);
  amend('legitimacy.recall_floor', 0.2, 0.3);
  // And a larger assembly, from the next election on: the one elected in quarter 2, which passes a bill.
  amend('institutions.assembly_seats', 100, 200);
  add(1, 'petition_expired', 0, expired);
  // Year 1: the government's budget is blocked, and nothing says why each party voted so.
  books(1, 1.03, 0.97, 0, 0.06);
  budget(1, 'government', 1, { blocked: 1, conceded: [0] });
  assembly(2, 120, 80);
  // Year 2: a government's budget carried over the president's block, with each party's reason.
  books(2, 1.03, 0.97, 0, -0.03);
  budget(2, 'government', 0, {
    yes_seats: 120,
    no_seats: 80,
    overridden: 1,
    ...why({
      parties: [
        [0, 0.5, 0.4, 'closer'],
        [1, 0.2, 0.3, 'not_closer'],
      ],
    }),
  });
  if (reasons) add(2, 'coalition_ruptured', null, { bill_id: 12, leavers: [1] });
  add(2, 'bill_proposed', null, {
    bill_id: 1,
    proposer: 0,
    agenda_setter: 'president',
    dimensions: [0],
    status_quo: [0.5],
    proposal: [0.6],
  });
  add(2, 'bill_voted', null, {
    bill_id: 1,
    reading: 1,
    yes_seats: 120,
    no_seats: 80,
    yes_parties: [0],
    passed: true,
    ...why({
      parties: [
        [0, 0.5, 0.4, 'closer'],
        [1, 0.2, 0.3, 'not_closer'],
      ],
    }),
  });
  if (reasons)
    add(2, 'bill_reviewed', null, {
      bill_id: 1,
      yes: 1,
      no: 0,
      veto: false,
      why: { members: [[5, 1, 0.3, 0.2]] },
    });
  // Quarter 2: a gate nobody got past, so no limit was looked at.
  if (reasons)
    add(2, 'wake_check', null, {
      holder: 0,
      distance: others(() => 0.1),
      base: others(() => 0.35),
      threshold: others(() => 0.6),
      moved: {},
      woken: [],
    });
  add(2, 'confidence_vote_triggered', 0, { office: 'president' });
  const ids = (from: number, to: number) => Array.from({ length: to - from }, (_, i) => from + i);
  add(2, 'confidence_vote_result', 0, {
    keep: 100,
    ballots: 300,
    retained: false,
    ...why({ keep: ids(0, 100), remove: ids(101, 301) }),
  });
  add(2, 'recalled', 0, { office: 'president', trigger: 'confidence_vote' });
  add(3, 'petition_expired', null, expired);
  // Year 3 opens with nobody in office: books and no budget. Year 4: a new president's own draft, which moves no line
  // and is rejected. Year 5: bankruptcy.
  books(3, 1.4, 0.9, 0.4, 0.5);
  if (reasons) {
    add(4, 'elected', 7, { office: 'president' });
    books(4, 1.4, 0.9, 0.4, 1);
    const none = { dimensions: [], status_quo: [], proposal: [] };
    budget(4, 'president', 7, { passed: 0 }, none);
    books(5, 1.4, 0.9, 0.4, 6);
    add(5, 'society_ended', null, { year: 5, cause: 'bankruptcy', debt: 6, ceiling: 5 });
  }

  writeFileSync(join(dir, 'events.jsonl'), events.map((e) => JSON.stringify(e) + '\n').join(''));
  writeFileSync(
    join(dir, 'config.json'),
    JSON.stringify({
      run: {
        seed: 1,
        population_size: N,
        ticks_per_year: reasons ? 1 : 4,
        duration_years: reasons ? 5 : 1,
      },
      legitimacy: { recall_floor: 0.2, floor_calls_vote: true },
    })
  );
  writeFileSync(
    join(dir, 'snapshots.jsonl'),
    Array.from({ length: N }, (_, citizen_id) => JSON.stringify({ citizen_id, tick: 0 })).join('\n')
  );
}

const freePort = () =>
  new Promise<number>((done) => {
    const probe = createServer().listen(0, '127.0.0.1', () => {
      const { port } = probe.address() as { port: number };
      probe.close(() => done(port));
    });
  });

test.beforeAll(async () => {
  test.setTimeout(90_000);
  root = mkdtempSync(join(tmpdir(), 'atlas-e2e-'));
  writeRun(join(root, 'three-quarters'));
  writeRun(join(root, 'with-reasons'), true);
  const port = await freePort();
  server = spawn(
    process.env.PYTHON ?? 'python3',
    ['-m', 'uvicorn', 'api.main:app', '--host', '127.0.0.1', '--port', String(port)],
    {
      cwd: '../fast_api_voter',
      env: {
        ...process.env,
        POLITY_ADMIN: '1',
        POLITY_RUN_ROOTS: `e2e=${root}`,
        REDIS_URL: '',
        TRUSTED_PROXIES: '',
      },
      stdio: 'ignore',
    }
  );
  atlas = `http://127.0.0.1:${port}/admin/atlas`;
  await expect
    .poll(async () => (await fetch(`${atlas}/runs`).catch(() => null))?.status, {
      timeout: 60_000,
    })
    .toBe(200);
  const listed = (await (await fetch(`${atlas}/runs`)).json()) as { key: string; path: string }[];
  run = listed.find((r) => r.path === 'three-quarters')!.key;
  runWithReasons = listed.find((r) => r.path === 'with-reasons')!.key;
});

test.afterAll(() => {
  server?.kill();
  if (root) rmSync(root, { recursive: true, force: true });
});

/** Wait for the page to have drawn what it was last asked for. */
const drawn = (page: Page) =>
  page.evaluate(
    () => new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done)))
  );

/** Flow at one quarter, with every error the page raises. */
async function open(page: Page, tick: number, key = run) {
  const errors: string[] = [];
  page.on('pageerror', (error) => errors.push(error.message));
  page.on('console', (message) => message.type() === 'error' && errors.push(message.text()));
  await page.goto(`${atlas}?run=${key}&tick=${tick}`);
  await expect(page.getByTestId('flow')).toBeVisible();
  // The page lays Flow out again once its fonts are in: wait for that before measuring.
  await page.evaluate(() => document.fonts.ready.then(() => null));
  await drawn(page);
  return errors;
}

// At rest, put up with it, in the street, signatures, confidence vote (keep and remove when there is one).
const ELECTION = ['482', '10', '4', '3', 'None'];

test.describe('reduced motion', () => {
  test.use({ contextOptions: { reducedMotion: 'reduce' } });

  test('an election quarter is drawn at its outcome, one dot a citizen', async ({ page }) => {
    const errors = await open(page, 0);
    await expect(page.getByTestId('flow-q')).toHaveCount(5);
    // Final at once: the walk takes longer than an assertion waits (5 s).
    await expect(page.getByTestId('flow-count')).toHaveText(ELECTION);
    // Everyone but the president.
    await expect(page.getByTestId('flow-dots')).toHaveAttribute('data-dots', String(N - 1));
    // A run without a budget shows no card for one.
    await expect(page.getByTestId('why-cards')).not.toContainText(/budget/i);
    // Under the drawing: the election's card, and none of the five questions again.
    await expect(page.getByTestId('why-cards').getByRole('heading')).toHaveCount(1);
    // Play walks nobody either.
    await page.evaluate('window.atlas.seek(0); window.atlas.play()');
    await drawn(page);
    await expect(page.getByTestId('flow-count')).toHaveText(ELECTION);
    await page.evaluate('window.atlas.pause()');
    // A tap on the first dot at rest follows that citizen.
    const canvas = (await page.getByTestId('flow-dots').boundingBox())!;
    const rest = (await page.getByTestId('flow-rest').boundingBox())!;
    const position = { x: rest.x - canvas.x + 4, y: rest.y - canvas.y + 4 };
    await page.getByTestId('flow-dots').click({ position });
    await expect(page.getByTestId('why-head')).toContainText('18');
    expect(errors).toEqual([]);
  });

  test('an expiry under amended rules, a removal, then no president', async ({ page }) => {
    const errors = await open(page, 0);
    const force = page.getByTestId('flow-q').nth(3);
    await expect(force).toContainText('125 needed, or legitimacy under 0.20');
    // The rules in force at the quarter on screen, not the ones the run started with.
    await page.goto(`${atlas}?run=${run}&tick=1`);
    await expect(force).toContainText('75 needed, or legitimacy under 0.30');
    // The floor line of Parts' legitimacy chart moves when playing crosses the amendment.
    await page.evaluate('window.atlas.show(false); window.atlas.seek(0, 16)');
    const line = page.getByTestId('floor-line');
    const founding = (await line.getAttribute('d'))!;
    await page.evaluate('window.atlas.play()');
    await expect(line).not.toHaveAttribute('d', founding);
    await page.evaluate('window.atlas.pause(); window.atlas.show(true)');
    await page.goto(`${atlas}?run=${run}&tick=1`);
    // The signatures the petition held when it expired are still shown.
    await expect(page.getByTestId('flow-count')).toHaveText(['499', '0', '0', '3', 'None']);
    await page.goto(`${atlas}?run=${run}&tick=2`);
    await expect(page.getByTestId('flow-count')).toHaveText(['499', '0', '0', '0', '100', '200']);
    await expect(page.getByTestId('flow-stamp')).toHaveText('RECALLED');
    await page.goto(`${atlas}?run=${run}&tick=3`);
    await expect(page.getByTestId('flow-count')).toHaveText(['–', '–', '–', '–', '–']);
    await expect(page.getByTestId('flow-dots')).toHaveAttribute('data-dots', '0');
    expect(errors).toEqual([]);
  });

  test('the seats follow the sitting assembly, and the coalition and the majority with them', async ({
    page,
  }) => {
    const errors = await open(page, 0);
    const at = async (tick: number) => {
      // The quarter's last phase, with everything it journaled.
      await page.evaluate(`window.atlas.show(false); window.atlas.seek(${tick}, 16)`);
      await drawn(page);
    };
    const seats = page.getByTestId('slip-legislative').locator('circle');
    const governing = page.getByTestId('slip-coalition').locator('strong span');
    const bar = page.getByTestId('coalition-share').first();
    await at(0);
    await expect(seats).toHaveCount(100);
    await expect(governing).toHaveAttribute('aria-label', '60');
    // Amended to 200, but the sitting assembly keeps its 100 until the next election.
    await at(1);
    await expect(seats).toHaveCount(100);
    await at(2);
    await expect(seats).toHaveCount(200);
    await expect(governing).toHaveAttribute('aria-label', '120');
    // Three fifths of the seats, whatever their number: 72 of the bar's 120 units.
    await expect(bar).toHaveCSS('width', '72px');
    await page.evaluate('window.atlas.show(true)');
    await expect(page.getByTestId('why-cards')).toContainText('more than 100 were needed');
    await at(0);
    await expect(seats).toHaveCount(100);
    expect(errors).toEqual([]);
  });

  test('a run with a budget shows it each time, with the reasons it recorded', async ({ page }) => {
    const errors = await open(page, 0, runWithReasons);
    const cards = page.getByTestId('why-cards');
    const show = async (tick: number, id: number | null = null) => {
      await page.evaluate(`window.atlas.choose(${id}); window.atlas.seek(${tick}, 16)`);
      await drawn(page);
    };
    await expect(cards).toContainText('The budget at the start');
    await expect(cards).toContainText('Spending 100%');
    await show(1);
    await expect(cards).toContainText('Budget for year 1');
    await expect(cards).toContainText('Blocked by the president');
    await expect(cards).toContainText('Drafted by the government, under party 1.');
    await expect(cards).toContainText('What it would have changed');
    await expect(cards).toContainText('Taxation: from 0.50 to 0.60, toward high taxes.');
    await expect(cards).toContainText('Healthcare: from 0.50000 to 0.50001');
    await expect(cards).toContainText('2.0% of the starting budget would have been borrowed.');
    await expect(cards).toContainText('Last year’s lines stay.');
    await expect(cards).toContainText('Party 0 (60): yes, only because of the coalition deal.');
    await expect(cards).toContainText('The journal does not record why each party voted so.');
    await expect(cards.getByTestId('party-reasons')).toHaveCount(0);
    await expect(cards).toContainText('The money of year 0');
    await expect(cards).toContainText('Debt 6% (0% the year before)');
    await show(1, 0);
    await expect(cards).toContainText('Blocked it');
    // A government's draft is a party's: citizen 1, who shares its number, has no part in it.
    await show(1, 1);
    await expect(cards).not.toContainText('Budget for year');
    await show(2);
    await expect(cards).toContainText('Passes over the president’s block');
    await expect(cards).toContainText('What changes, each line from 0 to 1');
    await expect(cards).toContainText('2.0% of the starting budget is borrowed.');
    await expect(cards).toContainText('Over this budget, party 1 left the government.');
    // Each party's vote is always shown, on the budget's card and then the bill's; why they voted so is behind a
    // button on each, closed until asked for, that Enter and Space work.
    const votes = cards.getByText('Party 1 (80): no.');
    await expect(votes).toHaveCount(2);
    const reasons = cards.getByTestId('party-reasons');
    await expect(reasons).toHaveCount(2);
    for (const [i, over] of ['budget', 'bill'].entries()) {
      await expect(votes.nth(i)).toBeVisible();
      const why = reasons.nth(i).locator('p');
      await expect(why).toBeHidden();
      await reasons.nth(i).locator('summary').focus();
      await page.keyboard.press('Enter');
      await expect(why).toBeVisible();
      await expect(why).toContainText(
        `Party 1 (80): no, the ${over} is not closer to its platform`
      );
      await page.keyboard.press(' ');
      await expect(why).toBeHidden();
    }
    await expect(page.getByTestId('journal')).toContainText(
      'Party 1 leaves the government over budget 12'
    );
    // The journal names the lines the draft moves.
    await expect(page.getByTestId('journal')).toContainText(
      'Budget 12 proposed by the government: taxation, welfare and healthcare'
    );
    await expect(cards).toContainText('Savings 3% (debt 6% the year before)');
    await show(2, 0);
    await expect(cards).toContainText('Blocked it, and was overridden');
    await show(3);
    await expect(cards).toContainText('No budget was voted');
    await expect(cards).toContainText('Debt 50% (savings 3% the year before)');
    await show(4);
    await expect(cards).toContainText('Rejected');
    await expect(cards).toContainText('It moves no line.');
    await show(4, 7);
    await expect(cards).toContainText('Drafted it');
    await show(5);
    await expect(cards).toContainText('The budget at the end');
    await expect(cards).toContainText('above the ceiling of 500%: the state is bankrupt');
    await expect(cards).not.toContainText('lines stay');
    // Without recorded reasons, the votes and no button.
    await page.goto(`${atlas}?run=${run}&tick=2`);
    await expect(cards.getByText('Party 1 (80): no.')).toBeVisible();
    await expect(cards.getByTestId('party-reasons')).toHaveCount(0);
    // In French.
    await page.evaluate(() => localStorage.setItem('votelab_lang', 'fr'));
    await page.goto(`${atlas}?run=${runWithReasons}&tick=2`);
    await expect(cards).toContainText('Budget de l’année 2');
    await expect(cards).toContainText('Ce qui change');
    await expect(cards).toContainText('Pourquoi chaque parti a voté ainsi');
    await drawn(page);
    await page.evaluate('window.atlas.seek(2, 16)');
    await expect(page.getByTestId('journal')).toContainText(
      'Budget 12 proposé par le gouvernement\u00a0: fiscalité, protection sociale et santé'
    );
    await expect(page.getByTestId('journal')).toContainText(
      'Le parti 1 quitte le gouvernement sur le budget 12'
    );
    expect(errors).toEqual([]);
  });

  test('a run that ends in good standing closes on its books, one still going does not', async ({
    page,
  }) => {
    // The same run as served, altered: no bankruptcy, its last budget passed, and a model's pressure acts.
    let planned = 5;
    await page.route(/atlas\/run\//, async (route) => {
      const served = await route.fetch();
      const body = await served.json();
      delete body.budgets['5'].end;
      body.budgets['4'].vote.passed = 1;
      await route.fulfill({
        response: served,
        json: { ...body, planned, modelMechanics: ['pressure'] },
      });
    });
    const errors = await open(page, 4, runWithReasons);
    const cards = page.getByTestId('why-cards');
    await expect(cards).toContainText('Passes');
    await page.evaluate('window.atlas.seek(5, 16)');
    await expect(cards).toContainText('The budget at the end');
    await expect(cards).toContainText('The run ends here');
    await page.evaluate('window.atlas.choose(14); window.atlas.seek(0, 16)');
    await expect(cards).toContainText('3. Do they sign?');
    // Planned further: the last quarter written is not the run's end.
    planned = 9;
    await page.goto(`${atlas}?run=${runWithReasons}&tick=5`);
    await expect(cards).toContainText('No budget was voted');
    await expect(cards).not.toContainText('The run ends here');
    expect(errors).toEqual([]);
  });

  test('a run that recorded its reasons shows them, and says where it did not', async ({
    page,
  }) => {
    const errors = await open(page, 0, runWithReasons);
    const cards = page.getByTestId('why-cards');
    const gates = page.getByTestId('flow-q');
    const follow = (id: number | null) => page.evaluate(`window.atlas.choose(${id})`);
    const at = async (tick: number) => {
      await page.evaluate(`window.atlas.choose(null); window.atlas.seek(${tick}, 16)`);
      await drawn(page);
    };
    await expect(gates.nth(0)).toContainText('alarm levels: 0.10 to 0.60');
    await expect(gates.nth(1)).toContainText('limits: 0.20 to 0.20');
    const street = page.getByTestId('flow-box').nth(2);
    await expect(street).toContainText('2 had given up on politics');
    await expect(street).toContainText('1 had left politics');
    await expect(street).toContainText('1 could have signed');
    await expect(street).toContainText('1: reason not recorded');
    await expect(street).toContainText('too soon after the last one for 3');
    await expect(cards).toContainText('First choices: no. 0 499.');
    await follow(14);
    await expect(cards).toContainText('Casts no ballot');
    await expect(cards).toContainText('They had given up on politics.');
    await expect(cards).toContainText('Their distance to the president: 0.400.');
    await expect(cards).toContainText('Moved this quarter by: coming election +25%.');
    await expect(cards).toContainText('Their limit: 0.200.');
    await expect(cards).toContainText('Anger multiplies their limit by 0.900.');
    await expect(cards).toContainText('Cannot sign: they have given up on politics.');
    await expect(cards).toContainText('Cannot start one: too soon after the last petition.');
    await follow(17);
    await expect(cards).toContainText('They could have signed.');
    await follow(18);
    await expect(cards).toContainText('The journal does not record why they could not sign.');
    await follow(19);
    await expect(cards).toContainText('Cannot start one: a petition is already there.');
    await follow(5);
    await expect(cards).toContainText('Their ballot, in order: no. 0, no. 20.');
    await expect(cards).toContainText('No. 20: distance 0.300, score -0.300');
    // Quarter 1 recorded nothing: each card says so, and no number is carried over.
    await at(1);
    await expect(gates.nth(0)).toContainText('alarm levels: not recorded');
    await expect(gates.nth(1)).toContainText('limits: not recorded');
    // Quarter 2 has the ballots, the bill's votes and a gate nobody passed: one dot a voter.
    await at(2);
    await expect(gates.nth(0)).toContainText('alarm levels: 0.60 to 0.60');
    await expect(gates.nth(1)).not.toContainText('limits');
    await expect(gates.nth(4)).not.toContainText('not recorded');
    await expect(page.getByTestId('flow-dots')).toHaveAttribute('data-voters', '300');
    await expect(cards).toContainText('Party 1 (80): no, the bill is not closer to its platform');
    await follow(5);
    await expect(cards).toContainText('Votes to keep');
    // The card numbers its steps as the Flow does.
    await expect(gates.nth(4)).toContainText('5. Keep the president?');
    await expect(cards).toContainText('5. Keep the president?');
    await expect(cards).toContainText('Citizen chamber, bill 1');
    await follow(150);
    await expect(cards).toContainText('Votes to remove');
    await follow(0);
    await expect(cards).toContainText('Holds the office');
    await expect(cards).toContainText('Votes to keep');
    // Quarter 3: nobody in office, so there was nothing to record.
    await at(3);
    await expect(gates.nth(0)).not.toContainText('not recorded');
    // In French, on the next load.
    await page.evaluate(() => localStorage.setItem('votelab_lang', 'fr'));
    await page.goto(`${atlas}?run=${runWithReasons}&tick=0`);
    await expect(gates.nth(0)).toContainText('seuils d’alerte : de 0,10 à 0,60');
    await expect(street).toContainText('2 avaient renoncé à la politique');
    await at(2);
    await follow(5);
    await expect(cards).toContainText('5. Garder le président');
    expect(errors).toEqual([]);
  });

  test('a phone gets one column', async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await open(page, 0);
    const lefts = await page
      .getByTestId('flow-q')
      .evaluateAll((cards) => cards.map((card) => Math.round(card.getBoundingClientRect().left)));
    expect(new Set(lefts).size).toBe(1);
    // With no vote, the column ends on the fifth question: no empty box under it.
    await expect(page.getByTestId('flow-box').nth(4)).toBeHidden();
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(
      390
    );
  });
});

test.describe('in motion', () => {
  test.use({ contextOptions: { reducedMotion: 'no-preference' } });

  test('the citizens walk to their boxes', async ({ page }) => {
    test.setTimeout(60_000);
    const errors = await open(page, 0);
    const counts = page.getByTestId('flow-count');
    await expect(counts.first()).toHaveText('0');
    // A pause before the citizens' turn holds the walk: it does not jump to the outcome.
    await page.evaluate('window.atlas.pause()');
    await drawn(page);
    await expect(counts.first()).toHaveText('0');
    await page.evaluate('window.atlas.play()');
    await expect(counts).toHaveText(ELECTION, { timeout: 30_000 });
    expect(errors).toEqual([]);
  });
});

// The app keeps its language and theme in localStorage, which this page shares when one server serves both.
test.describe('the app’s settings', () => {
  test.use({ contextOptions: { reducedMotion: 'reduce' }, colorScheme: 'dark' });

  const save = (page: Page, lang: string, theme: string) =>
    page.evaluate(
      ([l, t]) => {
        localStorage.setItem('votelab_lang', l);
        localStorage.setItem('votelab_theme', t);
      },
      [lang, theme]
    );
  const background = (page: Page) =>
    page.evaluate(() => getComputedStyle(document.body).backgroundColor);

  test('French and dark when the app is, from the next load', async ({ page }) => {
    const errors = await open(page, 0);
    const html = page.locator('html');
    // Nothing saved: the browser's language, and the app's light theme whatever the system's.
    await expect(html).toHaveAttribute('lang', 'en');
    await expect(html).toHaveAttribute('data-theme', 'light');
    expect(await background(page)).toBe('rgb(246, 247, 244)');

    await save(page, 'fr', 'dark');
    await page.goto(`${atlas}?run=${run}&tick=0`);
    await expect(page.getByTestId('flow')).toBeVisible();
    await expect(html).toHaveAttribute('lang', 'fr');
    expect(await background(page)).toBe('rgb(15, 23, 34)');
    await expect(page.getByRole('heading', { level: 1 })).toHaveText('Atlas du moteur');
    await expect(page.getByTestId('flow-q').first()).toContainText('Assez loin pour réagir');
    await expect(page.getByTestId('why-cards')).toContainText('Qui devient président');
    // The journal's sentences come from the server, a mechanic's text from content.json.
    await page.evaluate('window.atlas.seek(0, 16); window.atlas.show(false)');
    await expect(page.getByTestId('journal')).toContainText('est élu président');
    await page.evaluate("window.atlas.open('petitions')");
    await expect(page.getByTestId('sheet')).toContainText(
      'Pétitions, votes de confiance et rappel'
    );
    await expect(page.getByTestId('sheet')).toContainText('La règle');
    // The laws: quarter 2 has a bill, voted and not yet enacted.
    await page.evaluate('window.atlas.open(null); window.atlas.seek(2, 16)');
    await expect(page.getByTestId('laws')).toContainText('Les lois jusqu’ici');
    await expect(page.getByTestId('laws')).toContainText('1 en attente');
    await page.evaluate('window.atlas.openLaw(1)');
    await expect(page.getByTestId('sheet')).toContainText('Projet de loi 1');
    await expect(page.getByTestId('sheet')).toContainText('Vote de l’assemblée : adopté');
    const [en, fr] = await page.evaluate(() => {
      const keys = (node: object, path = ''): string[] =>
        Object.entries(node).flatMap(([k, v]) =>
          v && typeof v === 'object' && !Array.isArray(v) ? keys(v, `${path}${k}.`) : [path + k]
        );
      const { STR } = (window as unknown as { atlasI18n: { STR: Record<'en' | 'fr', object> } })
        .atlasI18n;
      // Run statuses are the engine's words, which English shows as they are.
      return [STR.en, STR.fr].map((table) =>
        keys(table)
          .filter((k) => !k.startsWith('statuses.'))
          .sort()
      );
    });
    expect(fr).toEqual(en);
    expect(errors).toEqual([]);
  });

  test('a saved value the app does not know gives its default', async ({ page }) => {
    await open(page, 0);
    await save(page, 'de', 'sepia');
    await page.reload();
    await expect(page.getByTestId('flow')).toBeVisible();
    await expect(page.locator('html')).toHaveAttribute('lang', 'en');
    await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
  });
});

// Its own Chromium, whatever the project: the switches that turn WebGL off are Chromium's.
test('Flow opens in a browser that cannot start WebGL', async () => {
  const browser = await chromium.launch({ args: ['--disable-webgl', '--disable-3d-apis'] });
  try {
    const page = await browser.newPage({ reducedMotion: 'reduce', locale: 'en-US' });
    const errors = await open(page, 0);
    expect(await page.evaluate(() => !!document.createElement('canvas').getContext('webgl'))).toBe(
      false
    );
    await expect(page.getByTestId('flow-count')).toHaveText(ELECTION);
    await expect(page.getByTestId('flow-dots')).toHaveAttribute('data-dots', String(N - 1));
    expect(errors).toEqual([]);
  } finally {
    await browser.close();
  }
});
