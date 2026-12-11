import 'i18next';

// i18next 27 turns `strictInterpolationChecks` on by default: `t(key, opts)` then requires the
// interpolation values the key's resource declares, so a `TFunction` no longer fits the loose
// `(key: string, opts?: Record<string, unknown>) => string` props that panels take. Our keys are
// plain strings (the typed catalogue is `playground.fr.ts`, mirrored by tsc), so keep the 26 behaviour.
declare module 'i18next' {
  interface CustomTypeOptions {
    strictInterpolationChecks: false;
  }
}
