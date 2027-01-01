import js from '@eslint/js';
import globals from 'globals';
import reactHooks from 'eslint-plugin-react-hooks';
import prettier from 'eslint-plugin-prettier';
import parser from '@typescript-eslint/parser';
import jsxA11y from 'eslint-plugin-jsx-a11y';
import unusedImports from 'eslint-plugin-unused-imports';
import sonarjs from 'eslint-plugin-sonarjs';
import vitest from '@vitest/eslint-plugin';

export default [
  js.configs.recommended,
  {
    files: ['**/*.{js,jsx,ts,tsx}'],
    languageOptions: {
      globals: {
        ...globals.browser,
        ...globals.vitest,
      },
      parser: parser,
      parserOptions: {
        ecmaFeatures: {
          jsx: true,
        },
        ecmaVersion: 'latest',
        sourceType: 'module',
      },
    },
    plugins: {
      'react-hooks': reactHooks,
      prettier,
      'jsx-a11y': jsxA11y,
      'unused-imports': unusedImports,
      // Registered (not enabled -- no `sonarjs/*` entry below) purely so
      // `// eslint-disable-next-line sonarjs/<rule>` comments resolve here
      // too, on a file this config also lints. Without this, ESLint treats
      // that disable comment as referencing an unknown rule and errors on
      // it -- exactly the opposite of what a verified-false-positive
      // suppression is for. The actual sonarjs rules stay off here; they
      // only run informationally via eslint.sonarjs.config.js (Lot 6.6).
      sonarjs,
    },
    rules: {
      // The plugin was registered above but never actually wired to a rule —
      // found while investigating PLAN_SURFACE_EXTERIEURE.md §2.J
      // (PlaygroundController.tsx's manually-duplicated dependency array):
      // nothing in this repo could ever catch a missing/stale hook
      // dependency, in that file or any other. exhaustive-deps stays `warn`,
      // not `error` — same informational status as sonarjs above, since
      // enabling it surfaced 51 pre-existing warnings across 37 files that
      // haven't been triaged one by one (a /code-review ultra pass on this
      // exact enablement caught two real bugs behind PlaygroundController.tsx's
      // own "deliberate, not a bug" serialized-key comments — see its
      // shakeKey/leaderScKey/parlScKey — so "most are fine" cannot be
      // assumed for the rest without the same file-by-file check).
      // rules-of-hooks is `error`, not `warn`: unlike exhaustive-deps it had
      // zero existing violations when enabled, and its violations (a hook
      // called conditionally/in a loop/after an early return) are near-always
      // real runtime crashes, not a style judgment call — the same reasoning
      // that ratcheted jsx-a11y/unused-imports straight to `error` below once
      // their backlogs hit zero, not to `warn` first.
      'react-hooks/exhaustive-deps': 'warn',
      'react-hooks/rules-of-hooks': 'error',
      // TypeScript already resolves identifiers + reports unused symbols far more
      // accurately than the base rules, which false-positive on type-signature
      // params and Node/worker globals. Defer to the TS-aware rule and the compiler.
      'no-undef': 'off',
      'no-unused-vars': 'off',
      // unused-imports auto-removes dead imports (fixable); the TS rule keeps
      // flagging dead locals/params (underscore-prefixed names are intentional).
      'unused-imports/no-unused-imports': 'error',
      // Dead local vars/params are a code smell: the backlog was burned down to
      // zero, so this now blocks (underscore-prefixed names stay intentional).
      'unused-imports/no-unused-vars': [
        'error',
        {
          args: 'after-used',
          argsIgnorePattern: '^_',
          varsIgnorePattern: '^_',
          caughtErrors: 'none',
          ignoreRestSiblings: true,
        },
      ],
      'prettier/prettier': ['error', { endOfLine: 'auto' }],
      // WCAG 2.1 AA accessibility rules. The alt-text / interactive-supports-focus
      // / label-has-associated-control backlog was burned down to zero, so these
      // now block (ratcheted from 'warn' → 'error').
      'jsx-a11y/alt-text': 'error',
      'jsx-a11y/aria-props': 'error',
      'jsx-a11y/aria-proptypes': 'error',
      'jsx-a11y/aria-role': 'error',
      'jsx-a11y/aria-unsupported-elements': 'error',
      'jsx-a11y/interactive-supports-focus': 'error',
      'jsx-a11y/label-has-associated-control': 'error',
      'jsx-a11y/no-noninteractive-element-interactions': 'warn',
      'jsx-a11y/no-redundant-roles': 'error',
    },
  },
  {
    // Test integrity (CI hardening plan, phase 11b): the unit tests themselves
    // are linted for tests that can pass without checking anything. `error`
    // for every rule with zero existing violations (a focused/skipped test, a
    // test with no assertion, a duplicated title, a malformed expect, an
    // expect outside a test, a test declared under a condition).
    // no-conditional-expect stays off: its 13 hits (2026-10-03) are all
    // data-driven invariant loops ("for every row where it applies, assert
    // X"), checked one by one, not weakened tests; and as a warning it would
    // also inflate the quality ratchet's sonarjs count, which lints with this
    // config as its base. Playwright e2e specs (tests/e2e) use Playwright's own
    // `test`/`expect`, which this plugin doesn't model, so they're excluded.
    files: ['src/**/*.test.{ts,tsx}'],
    plugins: { vitest },
    rules: {
      'vitest/no-focused-tests': 'error',
      'vitest/no-disabled-tests': 'error',
      'vitest/no-identical-title': 'error',
      'vitest/no-standalone-expect': 'error',
      'vitest/no-conditional-tests': 'error',
      'vitest/valid-title': 'error',
      // Vitest's expect(value, message) form is a feature, not a mistake.
      'vitest/valid-expect': ['error', { maxArgs: 2 }],
      // fast-check property tests assert through fc.assert.
      'vitest/expect-expect': [
        'error',
        { assertFunctionNames: ['expect', 'expect*', 'fc.assert'] },
      ],
    },
  },
  {
    // Repo tooling (scripts/check-flaky.mjs …): Node, not the browser. The main
    // block above only matches .js/.jsx/.ts/.tsx, so .mjs would otherwise fall
    // through to js.configs.recommended with browser-only globals.
    files: ['scripts/**/*.{mjs,cjs,js}'],
    languageOptions: {
      globals: { ...globals.node },
      sourceType: 'module',
      ecmaVersion: 'latest',
    },
  },
  {
    ignores: [
      'dist/',
      'build/',
      // npm run build:static's output (the static build, W6): gitignored, like build/.
      'build-static/',
      'coverage/',
      'playwright-report/',
      'node_modules/',
      'src/api/types.gen.ts',
      // Stryker's instrumented sandbox copy of src/ — gitignored, so CI never
      // sees it, but a machine that's run mutation testing locally will have
      // one lying around. Left in, `eslint .` tries to lint the duplicate
      // tree too and the stylish formatter overflows (RangeError: Invalid
      // string length) trying to print the doubled-up results.
      '.stryker-tmp/',
      // Other gitignored output, absent in CI: a local ratchet measure would count it.
      '.stryker-diff-tmp/',
      'playwright-report-visual/',
      'reports/',
    ],
  },
];
