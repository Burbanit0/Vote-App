import { test, expect } from './coverageFixtures';
import { AxeBuilder } from '@axe-core/playwright';
import { SURFACES, ANCHORS, assertEverySurfaceAnchored } from './routes';

// Surfaces come from src/routes.ts via ./surfaces — one list, no drift.

// Axe rules disabled globally:
//   color-contrast — the maps and charts are SVG with theme-aware colours axe
//     scores against the wrong background; candidate text contrast is computed
//     by hand for both themes in src/lib/palette.ts (textTone).
const DISABLED_RULES = ['color-contrast'];

async function audit(page: import('@playwright/test').Page, name: string) {
  const results = await new AxeBuilder({ page })
    .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'])
    .disableRules(DISABLED_RULES)
    .analyze();

  // Only critical/serious block; minor/moderate are reported, not gating.
  const blocking = results.violations.filter(
    (v) => v.impact === 'critical' || v.impact === 'serious'
  );
  if (blocking.length > 0) {
    const summary = blocking
      .map(
        (v) =>
          `[${v.impact?.toUpperCase()}] ${v.id}: ${v.description}\n` +
          v.nodes
            .slice(0, 3)
            .map((n) => `    ${n.html.substring(0, 120)}`)
            .join('\n')
      )
      .join('\n\n');
    throw new Error(`${blocking.length} accessibility violation(s) on ${name}:\n\n${summary}`);
  }

  const informational = results.violations.filter(
    (v) => v.impact !== 'critical' && v.impact !== 'serious'
  );
  if (informational.length > 0) {
    console.info(
      `[a11y] ${name}: ${informational.length} minor/moderate — ` +
        informational.map((v) => v.id).join(', ')
    );
  }
}

test.describe('WCAG 2.1 AA — axe-core audit', () => {
  test('every surface in src/routes.ts is audited here', () => {
    expect(assertEverySurfaceAnchored).not.toThrow();
  });

  for (const path of SURFACES) {
    test(`${path} has no critical/serious violations`, async ({ page }) => {
      await page.goto(path);
      await expect(page.locator(ANCHORS[path])).toBeVisible();
      await audit(page, path);
    });
  }

  test('the record of a polity run passes the audit', async ({ page }) => {
    await page.goto('/polity/explorer?view=record');
    await expect(page.getByTestId('record-reader')).toBeVisible();
    await audit(page, 'PolityPage (record)');
  });

  test('the playground passes the audit in dark mode too', async ({ page }) => {
    // Seed the theme the way the store reads it (localStorage 'votelab_theme'),
    // so the page paints dark on first render.
    await page.addInitScript(() => localStorage.setItem('votelab_theme', 'dark'));
    await page.goto('/playground');
    await expect(page.locator('[data-testid="playground-page"]')).toBeVisible();
    await expect(page.locator('html')).toHaveAttribute('data-bs-theme', 'dark');
    await audit(page, 'PlaygroundPage (dark)');
  });

  test('the moment rail is operable with the keyboard', async ({ page }) => {
    await page.goto('/playground');
    const method = page.locator('[data-testid="moment-method"]');
    await method.focus();
    await expect(method).toBeFocused();
    await method.press('Enter');
    await expect(method).toHaveAttribute('aria-checked', 'true');
    await expect(page.locator('[data-testid="moment-method-panel"]')).toBeVisible();
  });

  test('a candidate can be nudged with arrow keys on the leader map', async ({ page }) => {
    await page.goto('/playground');
    const candidate = page.locator('[data-testid="candidate-0"]');
    const dot = candidate.locator('circle').first();
    await candidate.focus();
    await expect(candidate).toBeFocused();
    const before = Number(await dot.getAttribute('cx'));
    await candidate.press('ArrowRight');
    await expect(async () => {
      expect(Number(await dot.getAttribute('cx'))).toBeGreaterThan(before);
    }).toPass();
  });

  // W3.6: the results in words. Text is language-dependent, so this checks the wiring by
  // testid: each map is described, and each winner is announced once it settles.
  test('a screen reader gets each map described and each winner announced', async ({ page }) => {
    await page.goto('/playground');
    const described = async (map: string) => {
      const id = await page.getByTestId(map).getAttribute('aria-describedby');
      await expect(page.locator(`[id="${id}"]`)).toHaveText(/\S/);
    };
    await described('leader-map');
    await expect(page.getByTestId('winner-announce')).toHaveText(/\S/);

    await page.getByTestId('mode-toggle-parliament').click();
    await described('parliament-map');
    // Seats come from the backend.
    await expect(page.getByTestId('assembly-announce')).toHaveText(/\S/, { timeout: 30_000 });
    await expect(page.getByTestId('hemicycle-svg')).toHaveAttribute('aria-label', /\d/);
  });

  test('a party can be nudged with arrow keys on the assembly map', async ({ page }) => {
    await page.goto('/playground');
    await page.locator('[data-testid="mode-toggle-parliament"]').click();
    const party = page.locator('[data-testid="party-0"]');
    const box = party.locator('rect').first();
    await party.focus();
    await expect(party).toBeFocused();
    const before = Number(await box.getAttribute('x'));
    await party.press('ArrowRight');
    await expect(async () => {
      expect(Number(await box.getAttribute('x'))).toBeGreaterThan(before);
    }).toPass();
  });
});
