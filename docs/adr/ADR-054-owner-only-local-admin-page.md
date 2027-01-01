# ADR-054: an owner-only local admin page

**Status**: Accepted (the owner, 2026-12-29). Steps 1 and 2 are built: the lock, and the engine atlas behind it.
**Date**: 2026-12-29
**Context**: the engine atlas (`scripts/build_engine_atlas.py`) answers "why did the engine do that?" from runs, prompts and
model exchanges that sit on the owner's computer. The owner wants it as an admin page of the app.
[ADR-007](ADR-007-no-authentication-stateless-anonymous-app.md) says the app has no accounts and no login. The public site
is static, so it can protect nothing: whatever it holds, anyone can read.

## Decision

**The admin right is being at the computer.** No account, no password, no login, nothing stored per user. This completes
ADR-007 and does not reopen it: the public app is unchanged.

1. **Off by default.** The admin routes are added to the server only when `POLITY_ADMIN=1`. Without it they do not exist,
   and `/admin/…` answers like any other unknown path.
2. **One lock on every admin route.** A request must pass all three, or gets a 404:
   - it comes from a loopback address;
   - its `Host` is `localhost` or `127.0.0.1`, with or without a port, so that a page elsewhere cannot reach it through a
     domain name pointed at this computer;
   - it carries no forwarding header (`Forwarded`, `Via`, `X-Real-IP`, any `X-Forwarded-*`), so that a proxy which
     announces itself cannot pass for local.
3. **Under `/admin/`, not `/api/`.** The routes are left out of the API description and are not part of the engine that
   runs in the browser.
4. **The Vite proxy announces itself.** `xfwd: true` is set on the `^/api/` proxy of `vite.config.ts`, so whatever comes
   through it carries forwarding headers and is refused. The admin page is therefore opened on the backend's own port,
   `http://localhost:4434/admin/atlas`, never on Vite's `:3000`.
5. **`/admin/atlas` is the engine atlas** (step 2; step 1 was an empty page): its Flow and Parts views on the runs under
   `POLITY_RUN_ROOTS`, the previous atlas at `/admin/atlas/old/`. It only reads: it shows what a run journaled and
   recomputes nothing with the engine's rules, so what the journal does not hold (the numbers behind a rule decision, a
   rule run's ballots) is said to be missing. The page is `scripts/engine_atlas/flow/`, its data
   `api/domain/polity/atlas_flow.py`. Its scripts and fonts are served from the repository: the page asks no other site.
6. **A route that does something** (changing a setting, starting a run) needs more than this lock (POST only, same
   origin, a token drawn at each start) and is decided with that step.

**What the lock does not stop.** It reads the request, so it cannot see a relay that leaves no trace in it: an SSH or
other TCP tunnel to the backend's port, or a proxy that adds no header and rewrites `Host` (nginx's `proxy_pass` does
both by default). Do not put one in front of a backend that has `POLITY_ADMIN=1`. Every program and every user of the
computer passes.

## Why the Vite proxy is part of the lock

Measured with Vite 8.4.4, on the proxy as it is today:

- a request sent to a Vite listening on the network (`--host`) from a non-loopback address reaches the backend from
  `127.0.0.1`, with `Host: localhost:…` and no forwarding header: it would pass all three checks;
- `/api/../admin` sent through the proxy reaches the backend as `/admin`, so keeping the routes out of `/api/` does not
  keep them away from it.

With `xfwd: true` both carry `X-Forwarded-For`. Vite by default listens on this computer only, so the first needs `--host`;
the lock should not depend on that.

## Alternatives set aside

- **Accounts or a login on the public site**: needs a real server and stored users, and reopens ADR-007.
- **A hidden address or a password in the static page**: not protection.
- **A private network to reach the computer from a phone**: not needed (the owner, 2026-12-28).
- **Also serving the page on `:3000`**: a second proxy entry, for `/admin/`, that would repeat the address check in
  `vite.config.ts`. It puts the lock in two places for the sake of a port number.
- **Relying on Vite's `allowedHosts`**: it refuses foreign domain names but lets any IP address through, and says nothing
  about where a request comes from.

## Consequences

- `npm run dev` passes the environment to the backend, so `POLITY_ADMIN=1 npm run dev` turns the page on.
- In development the app calls the backend on `:4434` directly, not through the proxy, so a later "open in the atlas"
  button can ask the backend whether the admin page is on.
- Behind the Vite proxy the backend now sees the visitor's own address, as it does behind any proxy in front of it.
- In Docker, a published port reaches the backend from the bridge's address, not loopback, so the page stays closed. With
  `network_mode: host` it would not.
- Where the server also serves the built frontend, its service worker answers navigations with the app: `/admin` is
  excluded from it (`navigateFallbackDenylist` in `vite.config.ts`).
- The page's fonts (OFL) are committed beside it, with their licences, outside the app's dependencies: Dependabot does
  not watch them.
- The Flow view is drawn flat (`flow.js`: HTML, SVG and a canvas, no library). It replaced a 3D board built on three.js
  (the owner, 2027-01-01), which the owner's browser could not start.
