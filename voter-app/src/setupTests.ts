import '@testing-library/jest-dom/vitest';
import { vi } from 'vitest';

// @testing-library/react auto-advances fake timers inside `waitFor()` by calling
// a GLOBAL `jest.advanceTimersByTime(...)`. Vitest exposes `vi`, not `jest`, so
// without this shim every `waitFor` under `vi.useFakeTimers()` hangs to the test
// timeout. Provide a minimal `jest` global mapping the methods testing-library
// uses to their `vi` equivalents. (Runtime `jest.*` test calls were migrated to
// `vi.*`; this object is only consumed by testing-library internals.)
(globalThis as unknown as { jest: unknown }).jest = {
  advanceTimersByTime: (ms: number) => vi.advanceTimersByTime(ms),
  advanceTimersToNextTimer: () => vi.advanceTimersToNextTimer(),
};

// A matchMedia that never matches, for every component that does responsive
// checks (ElectionLabPage, several Simulation/* charts). Installed even when
// jsdom has its own: jsdom 31.2 answers width queries against its window, so
// "(min-width: 1024px)" would match and tests would render the desktop layout.
// A test that needs a match sets its own with `fakeMedia` (src/test/frames.ts).
if (typeof window !== 'undefined') {
  Object.defineProperty(window, 'matchMedia', {
    writable: true,
    value: (query: string) => ({
      matches: false,
      media: query,
      onchange: null,
      addListener: () => {}, // legacy API still used by some libs
      removeListener: () => {},
      addEventListener: () => {},
      removeEventListener: () => {},
      dispatchEvent: () => false,
    }),
  });
}

// jsdom also lacks ResizeObserver — used by recharts <ResponsiveContainer>
// and any component that watches its own size.
if (typeof window !== 'undefined' && !window.ResizeObserver) {
  window.ResizeObserver = class {
    observe() {}
    unobserve() {}
    disconnect() {}
  };
}

// …and IntersectionObserver (the homepage's ballot box starts filling when it comes
// into view). A no-op: tests that need an intersection install their own.
if (typeof window !== 'undefined' && !window.IntersectionObserver) {
  window.IntersectionObserver = class {
    observe() {}
    unobserve() {}
    disconnect() {}
    takeRecords() {
      return [];
    }
  } as unknown as typeof IntersectionObserver;
}

// Initialize i18next so components using useTranslation() work in tests.
// jsdom's navigator.language is 'en-US', so the detector resolves to English;
// `en` is now code-split (lazy), so we await both bundles here before any test
// runs (top-level await — supported by Vitest's ESM setup files). Otherwise
// English-asserting tests would see the French fallback.
// Skipped, like the stubs above, by a test that runs in the node environment
// (viteConfig.test.ts): there is no document to set up.
if (typeof window !== 'undefined') {
  const { i18nReady, loadLanguage } = await import('./i18n');
  await i18nReady;
  await loadLanguage('en');

  // jsdom does not implement scrolling; App's ScrollToTop calls it on navigation.
  window.scrollTo = () => {};
}
