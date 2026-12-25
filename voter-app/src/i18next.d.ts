import 'i18next';

// i18next 27 turns `strictInterpolationChecks` on by default: `t(key, opts)` then requires the
// interpolation values the key's resource declares, so a `TFunction` no longer fits the loose
// `(key: string, opts?: Record<string, unknown>) => string` props that panels take. Our keys are
// plain strings (no `resources` is registered here, the typed catalogue is `playground.fr.ts`), so keep
// the 26 behaviour. Remove it once those props are typed `TFunction` (tsc then says where it is still needed).
declare module 'i18next' {
  interface CustomTypeOptions {
    strictInterpolationChecks: false;
  }
}
