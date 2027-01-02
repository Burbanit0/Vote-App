/* The Flow view: what the citizens asked themselves in one quarter, drawn flat. A dot is a citizen, going from question to
   question into a box. All of it is the run's journal (atlas/run); what it does not record is said to be missing.
   Layers as in Parts: HTML for the questions and boxes (it wraps in any language), SVG for the lines, a canvas for the
   dots. The strings are in English and French: the page's <html lang> (i18n.js) picks. */
{
const many = (n, one, other) => `${n} ${n > 1 ? other : one}`;
const STR = {
  en: {
    label: 'What the citizens asked themselves this quarter',
    judges: (n) => `${n} citizens judge the president`,
    who: (h, n) => `(citizen ${h}, one of the ${n})`,
    nobody: 'No president this quarter: nobody to judge.',
    one: 'one citizen',
    counted: 'a count only (earlier signatures, ballots)',
    citizen: (i) => `Citizen ${i}`,
    q: ['Far enough to wake?', 'Too far to accept?', 'Can they sign?', 'Enough to force a vote?', 'Keep the president?'],
    sub1: 'past their own alarm level',
    sub2: 'past their own limit',
    sub3: 'petition open, not yet signed',
    q3model: 'Do they sign?', sub3model: 'the petition, or the street instead',
    sub4: (need, floor) => `${need} needed${floor ? `, or legitimacy under ${floor}` : ''}`,
    sub5: (pc) => `more than ${pc}% must say keep`,
    miss1: 'alarm levels: not recorded',
    miss2: 'limits: not recorded',
    miss5: 'ballots: not recorded',
    from1: (a, b) => `alarm levels: ${a} to ${b}`,
    from2: (a, b) => `limits: ${a} to ${b}`,
    countedEarlier: 'a count only (earlier signatures)',
    disengaged: (n) => `${n} had given up on politics`,
    exited: (n) => `${n} had left politics`,
    closed: (n) => `${n} found the petition closed to new signatures`,
    could: (n) => `${n} could have signed`,
    noNew: (list) => `No new petition either: ${list}.`,
    cooldown: (n) => `too soon after the last one for ${n}`,
    barred: (n) => `${n} barred from starting one`,
    yes: 'yes', no: 'no', sign: (n) => (n === 1 ? 'signs' : 'sign'),
    rest: 'At rest', calm: 'Put up with it', street: 'In the street', signatures: 'Signatures', vote: 'Confidence vote',
    keep: 'Keep', remove: 'Remove', none: 'None',
    noBox: (name) => `no: ${name.toLowerCase()}`,
    ofNeeded: (need) => `of ${need} needed`,
    had: (n) => `${n} had signed earlier`,
    noPetition: (n) => `${n} had no petition open`,
    unknown: (n) => `${n}: reason not recorded`,
    waits: (n) => `${many(n, 'is past their limit but waits', 'are past their limit but wait')} for the election`,
    vain: (n) => `${n} chose a petition they could not sign`,
    held: (n) => `${n} signed earlier`,
    signs: (n) => `${n} ${n === 1 ? 'signs' : 'sign'} this quarter`,
    short: (k, L, floor) => `No vote: ${many(k, 'signature', 'signatures')} short${L === null || !floor ? '' : `, and legitimacy ${L} is above ${floor}`}.`,
    byFloor: (L, floor) => `Vote called: legitimacy ${L} is under ${floor}.`,
    byPetition: (total, need) => `Vote called: ${total} signatures, ${need} needed.`,
    noVote: 'No vote was called this quarter.',
    noResult: 'No vote was called this quarter, so there is no result.',
    ofBallots: (cast, pc) => `of ${cast} ballots, ${pc}%`,
    silent: (n) => `${n} cast no ballot.`,
    stays: 'STAYS', recalled: 'RECALLED',
    goneNote: 'The legitimacy floor removed the president, without a vote.',
    anyway: 'The legitimacy floor removed the president all the same.',
  },
  fr: {
    label: 'Les questions que les citoyens se sont posées ce trimestre',
    judges: (n) => `${n} citoyens jugent le président`,
    who: (h, n) => `(le citoyen ${h}, l’un des ${n})`,
    nobody: 'Pas de président ce trimestre\u00a0: personne à juger.',
    one: 'un citoyen',
    counted: 'un simple décompte (signatures antérieures, bulletins)',
    citizen: (i) => `Citoyen ${i}`,
    q: ['Assez loin pour réagir\u00a0?', 'Trop loin pour l’accepter\u00a0?', 'Peuvent-ils signer\u00a0?', 'De quoi forcer un vote\u00a0?', 'Garder le président\u00a0?'],
    sub1: 'au-delà de leur seuil d’alerte',
    sub2: 'au-delà de leur propre limite',
    sub3: 'pétition ouverte, pas encore signée',
    q3model: 'Signent-ils\u00a0?', sub3model: 'la pétition, ou plutôt la rue',
    sub4: (need, floor) => `${need} nécessaires${floor ? `, ou légitimité sous ${floor}` : ''}`,
    sub5: (pc) => `plus de ${pc}\u00a0% doivent voter pour le garder`,
    miss1: 'seuils d’alerte\u00a0: non enregistrés',
    miss2: 'limites\u00a0: non enregistrées',
    miss5: 'bulletins\u00a0: non enregistrés',
    from1: (a, b) => `seuils d’alerte\u00a0: de ${a} à ${b}`,
    from2: (a, b) => `limites\u00a0: de ${a} à ${b}`,
    countedEarlier: 'un simple décompte (signatures antérieures)',
    disengaged: (n) => `${many(n, 'avait', 'avaient')} renoncé à la politique`,
    exited: (n) => `${many(n, 'avait', 'avaient')} quitté la politique`,
    closed: (n) => `${many(n, 'a trouvé', 'ont trouvé')} la pétition fermée aux signatures`,
    could: (n) => `${many(n, 'pouvait', 'pouvaient')} signer`,
    noNew: (list) => `Pas de nouvelle pétition non plus\u00a0: ${list}.`,
    cooldown: (n) => `trop tôt après la précédente pour ${n}`,
    barred: (n) => `${many(n, 'empêché', 'empêchés')} d’en lancer une`,
    yes: 'oui', no: 'non', sign: (n) => (n > 1 ? 'signent' : 'signe'),
    rest: 'Au repos', calm: 'S’en accommodent', street: 'Dans la rue', signatures: 'Signatures', vote: 'Vote de confiance',
    keep: 'Garder', remove: 'Rappeler', none: 'Aucun',
    noBox: (name) => `non\u00a0: ${name.charAt(0).toLowerCase()}${name.slice(1)}`,
    ofNeeded: (need) => `sur ${need} nécessaires`,
    had: (n) => `${many(n, 'avait', 'avaient')} déjà signé`,
    noPetition: (n) => `${many(n, 'n’avait', 'n’avaient')} aucune pétition ouverte`,
    unknown: (n) => `${n}\u00a0: raison non enregistrée`,
    waits: (n) => `${many(n, 'a dépassé sa limite mais attend', 'ont dépassé leur limite mais attendent')} l’élection`,
    vain: (n) => `${many(n, 'a choisi une pétition qu’il ne pouvait pas', 'ont choisi une pétition qu’ils ne pouvaient pas')} signer`,
    held: (n) => `${many(n, 'avait', 'avaient')} signé auparavant`,
    signs: (n) => `${many(n, 'signe', 'signent')} ce trimestre`,
    short: (k, L, floor) => `Pas de vote\u00a0: il manque ${many(k, 'signature', 'signatures')}${L === null || !floor ? '' : `, et la légitimité, ${L}, est au-dessus de ${floor}`}.`,
    byFloor: (L, floor) => `Vote déclenché\u00a0: la légitimité, ${L}, est sous ${floor}.`,
    byPetition: (total, need) => `Vote déclenché\u00a0: ${total} signatures, ${need} nécessaires.`,
    noVote: 'Aucun vote n’a été déclenché ce trimestre.',
    noResult: 'Aucun vote n’a été déclenché ce trimestre\u00a0: il n’y a pas de résultat.',
    ofBallots: (cast, pc) => `sur ${cast} bulletins, ${pc}\u00a0%`,
    silent: (n) => `${many(n, 'n’a pas', 'n’ont pas')} voté.`,
    stays: 'MAINTENU', recalled: 'RAPPELÉ',
    goneNote: 'Le plancher de légitimité a écarté le président, sans vote.',
    anyway: 'Le plancher de légitimité a tout de même écarté le président.',
  },
};

/* why a citizen on the street had not signed: the journal's word (ADR-058), and the box's line for it */
const BLOCKS = [['already_signed', 'had'], ['no_petition', 'noPetition'], ['closed', 'closed'], ['disengaged', 'disengaged'], ['exited', 'exited'], ['could', 'could'], ['unknown', 'unknown']];
const clamp = (x) => Math.max(0, Math.min(1, x)), ease = (t) => (t < .5 ? 2 * t * t : 1 - (-2 * t + 2) ** 2 / 2);
/* the point a fraction f of the way along a line through pts */
const along = (pts, f) => {
  const len = pts.slice(1).map((p, i) => Math.hypot(p[0] - pts[i][0], p[1] - pts[i][1]));
  let d = f * len.reduce((a, b) => a + b, 0), i = 0;
  while (i < len.length - 1 && d > len[i]) d -= len[i++];
  const k = d / (len[i] || 1), a = pts[i], b = pts[i + 1];
  return [a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k];
};

/* api: run(), tick(), clock() = [phase, progress in it], playing(), still, check = the accountability phase's place,
   rules() = the ones in force this quarter, cit() = the followed citizen, pick(i), colours(), events() = what was journaled this quarter, as [type, value, phase]. */
window.makeFlow = (api, host) => {
  let built = '', painted = '', walking = false, q = null, L = null, T = STR.en, shown = [];

  /* who ended where, as the journal tells it */
  function quarter() {
    const run = api.run(), t = api.tick(), row = run.ticks[t], R = api.rules(), N = run.n, h = row.h;
    const acts = (run.acts[t] || []), need = Math.ceil(R.signatureShare * N - 1e-9);
    const woke = new Set(acts.map((a) => a[0])), ids = (test) => acts.filter(test).map((a) => a[0]);
    /* [citizen, the engine's act, where it led (0 put up with it, 1 signed, 2 started the petition, 3 street), why not] */
    const calm = ids((a) => a[2] === 0), signed = ids((a) => a[2] === 1 || a[2] === 2), street = ids((a) => a[2] === 3);
    /* What kept each one on the street from signing: as recorded (ADR-058), else what the journal lets one tell. */
    const wake = run.reasons.wake[t], ballots = run.reasons.confidence[t];
    const blocked = new Map(), noLaunch = new Map();
    for (const [into, groups] of [[blocked, wake?.no_sign], [noLaunch, wake?.no_launch]])
      for (const [reason, cids] of Object.entries(groups || {})) for (const i of cids) into.set(i, reason);
    /* a woken citizen was checked: nothing against them, and a petition the journal shows open to them, means they could
       have signed. One who was never woken (a stakeholder's own act) was not checked. */
    const checked = new Set(wake?.woken);
    const told = (a) => blocked.get(a[0]) ?? (a[3] ? ['already_signed', 'no_petition'][a[3] - 1] : checked.has(a[0]) ? 'could' : 'unknown');
    const why = BLOCKS.map(([reason]) => ids((a) => a[2] === 3 && told(a) === reason));
    const noNew = ['cooldown', 'barred'].map((reason) => [reason, street.filter((i) => noLaunch.get(i) === reason).length]).filter(([, n]) => n);
    const recorded = (column) => (column || []).filter((x) => x !== null);
    const range = (values) => (values.length ? [Math.min(...values), Math.max(...values)] : null);
    const rest = h < 0 ? [] : [...Array(N).keys()].filter((i) => i !== h && !woke.has(i));
    /* The signatures already there: the journal's count after the last signing, less this quarter's signers. With no
       signing, what stood at the start, void once an election has been held before the citizens' turn (a snap election
       comes after it). An expiry is written after the signing, so it voids nothing here. */
    const today = api.events(), last = today.filter(([name]) => name === 'petition_launched' || name === 'petition_signed').at(-1);
    const void_ = today.some(([name, , phase]) => ['elected', 'election_no_winner', 'election_invalidated'].includes(name) && phase <= api.check);
    const held = last ? last[1] - signed.length : void_ ? 0 : row.s0;
    return {
      run, t, row, R, N, h, need, rest, calm, signed, street, why, noNew, held, v: row.v, ballots,
      alarms: range(recorded(wake?.threshold)), limits: range(recorded(wake?.limit)), nobodyWoke: wake?.woken.length === 0, withReasons: Object.keys(run.reasons.wake).length > 0,
      judges: rest.length + acts.length, total: held + signed.length,
      /* removed by the legitimacy floor: with no vote, or whatever a vote said (runs before ADR-025) */
      gone: today.some(([name]) => name === 'recalled') && !(row.v && !row.v[2]),
      waits: acts.filter((a) => a[1] === 4).length,
      vain: acts.filter((a) => a[2] === 0 && (a[1] === 1 || a[1] === 2)).length,
    };
  }

  /* ── the cards and boxes of a quarter; its dots are placed once the browser has laid them out ── */
  function html(col) {
    const { N, R, h, need, v, gone, why, held, signed } = q, off = h < 0;
    const L2 = q.row.L === null ? null : window.atlasI18n.num(q.row.L), floor = R.floorCallsVote ? window.atlasI18n.num(R.floor) : '';
    const card = (i, sub, note, dim, title) => `<div class="fq${dim ? ' off' : ''}" data-i="${i}" data-testid="flow-q"><b>${i}. ${title || T.q[i - 1]}</b><span>${sub}</span>${note || ''}</div>`;
    /* what the card compared: the values when the run recorded them, else that it did not */
    /* with nobody in office a run that records reasons has nothing to record */
    const values = (range, said, miss) => (off && q.withReasons ? '' : off ? `<em>${miss}</em>` : range ? `<small>${said(...range.map((x) => window.atlasI18n.num(x)))}</small>` : `<em>${miss}</em>`);
    const area = (set) => `<div class="area" data-set="${set}" data-testid="flow-${set}"></div>`;
    const count = (set, n, extra = '') => `<p class="n"><b data-count="${set}" data-testid="flow-count">${n}</b> <span>${extra}</span></p>`;
    const note = (s) => (s ? `<p class="m">${s}</p>` : '');
    const box = (i, key, c, body, dim) => `<section class="fb${dim ? ' off' : ''}" data-i="${i}" data-box="${key}" style="--c:${c}" data-testid="flow-box">${body}</section>`;
    const model = q.run.modelMechanics.includes('pressure');
    const exit = (i, key, c, ids, body) => box(i, key, c, `<h3>${col ? T.noBox(T[key]) : T[key]}</h3>${off ? count(key, '–') : count(key, ids.length) + body}`, off);

    const noNew = q.noNew.length ? note(T.noNew(q.noNew.map(([reason, n]) => T[reason](n)).join(', '))) : '';
    const street = BLOCKS.map(([, label], i) => (why[i].length ? `<p class="g">${T[label](why[i].length)}</p>${area(`why${i}`)}` : '')).join('') + noNew;
    const reason = v ? (q.row.cause === 2 ? T.byFloor(L2, window.atlasI18n.num(R.floor)) : T.byPetition(q.row.peak, need)) : T.short(Math.max(0, need - q.total), L2, floor);
    let vote;
    if (v) {
      const [keep, cast, kept] = v;
      vote = `<h3>${T.keep}</h3>${count('keep', keep, T.ofBallots(cast, Math.round((keep / cast) * 100)))}${area('keep')}<h3>${T.remove}</h3>${count('remove', cast - keep)}${area('remove')}${note(N > cast ? T.silent(N - cast) : '')}${note(gone ? T.anyway : '')}<span class="stp on" data-testid="flow-stamp">${kept && !gone ? T.stays : T.recalled}</span>`;
    } else if (gone) {
      vote = `<h3>${T.vote}</h3><span class="stp on in" data-testid="flow-stamp">${T.recalled}</span>${note(T.goneNote)}`;
    } else vote = `<h3>${T.vote}</h3>${count('', off ? '–' : T.none)}${note(off ? '' : T.noResult)}`;

    const dot = (r, fill) => `<svg width="12" height="12" aria-hidden="true"><circle cx="6" cy="6" r="${r}" ${fill ? 'fill="currentColor"' : 'fill="none" stroke="currentColor" stroke-width="2"'}/></svg>`;
    return `<p class="fx-top"><span>${off ? `<b>${T.nobody}</b>` : `<b>${T.judges(q.judges)}</b> ${T.who(h, N)}`}</span><span class="fx-key"><span>${dot(5, true)} ${T.one}</span><span>${dot(4)} ${q.ballots ? T.countedEarlier : T.counted}</span></span></p>
<div class="fx-grid">
${card(1, T.sub1, values(q.alarms, T.from1, T.miss1), off)}${exit(1, 'rest', 'var(--mute)', q.rest, area('rest'))}
${card(2, T.sub2, q.nobodyWoke ? '' : values(q.limits, T.from2, T.miss2), off)}${exit(2, 'calm', 'var(--petrol)', q.calm, area('calm') + note([q.waits && T.waits(q.waits), q.vain && T.vain(q.vain)].filter(Boolean).join('<br>')))}
${card(3, model ? T.sub3model : T.sub3, '', off, model && T.q3model)}${exit(3, 'street', 'var(--orange)', q.street, street)}
${card(4, T.sub4(need, floor), '', off)}${box(4, 'signatures', 'var(--blue)', `<h3>${T.signatures}</h3>${off ? count('sign', '–') : `${count('sign', held + signed.length, T.ofNeeded(need))}${area('sign')}<p class="g">${T.held(held)}<br>${T.signs(signed.length)}</p>${note(reason)}`}`, off)}
${card(5, v || (!col && !gone && !off) ? T.sub5(Math.round(R.retain * 100)) : gone || off ? '' : T.noVote, v && !q.ballots ? `<em>${T.miss5}</em>` : '', !v && !gone)}${box(5, 'vote', (v && !v[2]) || gone ? 'var(--red)' : 'var(--green)', vote, !v && !gone)}
</div>
<svg class="fx-wires" aria-hidden="true"><path/><path class="dash"/><path class="heads"/></svg><canvas data-testid="flow-dots" aria-hidden="true"></canvas>`;
  }

  function build() {
    const W = host.clientWidth, col = W < 1000;
    q = quarter();
    T = STR[document.documentElement.lang] || STR.en;
    let root = host.querySelector('.fx');
    if (!root) { root = document.createElement('div'); host.append(root); }
    root.className = `fx${col ? ' col' : ''}`;
    root.setAttribute('role', 'group');
    root.setAttribute('aria-label', T.label);
    root.dataset.testid = 'flow';
    root.innerHTML = html(col);
    const areas = [...root.querySelectorAll('.area')];

    /* one spacing everywhere, so that heights compare; rows of ten read at a glance (twenty with 500 citizens) */
    const tens = (col ? 20 : 10) * Math.max(1, Math.round(Math.sqrt(q.N / 125)));
    const width = areas.length ? Math.min(...areas.map((a) => a.clientWidth)) : 0;
    const step = Math.min(width / tens, 18), radius = step * .36;
    const ids = { rest: q.rest, calm: q.calm, sign: q.signed, keep: q.ballots?.keep, remove: q.ballots?.remove, ...Object.fromEntries(q.why.map((w, i) => [`why${i}`, w])) };
    const places = Math.max(q.need, q.total);
    const length = (set) => (set === 'sign' ? places : set === 'keep' ? q.v[0] : set === 'remove' ? q.v[1] - q.v[0] : ids[set].length);
    for (const a of areas) a.style.height = `${Math.ceil(length(a.dataset.set) / tens) * step}px`;
    /* side by side, a full box is the whole society */
    if (!col) for (const b of root.querySelectorAll('.fb')) b.style.minHeight = `${Math.max(280, 118 + Math.ceil(q.N / tens) * step)}px`;

    const base = root.getBoundingClientRect();
    const rect = (el) => { const r = el.getBoundingClientRect(); return { l: r.left - base.left, t: r.top - base.top, w: r.width, h: r.height, r: r.right - base.left, b: r.bottom - base.top, cx: r.left - base.left + r.width / 2, cy: r.top - base.top + r.height / 2 }; };
    const Q = [...root.querySelectorAll('.fq')].map(rect), B = [...root.querySelectorAll('.fb')].map(rect);
    const rail = Q[0].l + 14, mid = Q[0].cy, off = q.h < 0, voted = !!q.v || q.gone;

    /* the lines and the count at each split */
    const lines = ['', '', ''], labels = []; // solid, dashed, arrow heads
    const line = (pts, arrow, dashed) => {
      lines[dashed ? 1 : 0] += `M${pts.map((p) => p.join(' ')).join('L')}`;
      if (!arrow) return;
      const [x, y] = pts.at(-1), [px, py] = pts.at(-2), n = Math.hypot(x - px, y - py) || 1, ux = (x - px) / n, uy = (y - py) / n;
      lines[2] += `M${x} ${y}L${x - ux * 9 - uy * 5} ${y - uy * 9 + ux * 5}L${x - ux * 9 + uy * 5} ${y - uy * 9 - ux * 5}Z`;
    };
    const label = (x, y, n, word, cls = '') => {
      const span = document.createElement('span'), count = document.createElement('b');
      span.className = `fx-l ${cls}`;
      Object.assign(span.style, { left: `${x}px`, top: `${y}px` });
      count.textContent = n;
      span.append(count, ` ${word}`);
      labels.push(span);
    };
    const yes = [q.judges - q.rest.length, q.judges - q.rest.length - q.calm.length, q.signed.length];
    const no = [q.rest.length, q.calm.length, q.street.length];
    for (let i = 0; i < 4; i++) {
      const dashed = off || (i === 3 && !q.v);
      const n = off ? '' : i < 3 ? yes[i] : q.v ? T.yes : T.no, word = i < 3 && !off ? (i === 2 ? T.sign(yes[i]) : T.yes) : '';
      if (col) {
        if (i < 3) {
          const elbow = B[i].t + 30;
          line([[rail, Q[i].b], [rail, elbow], [B[i].l, elbow]], true, off);
          line([[rail, elbow], [rail, Q[i + 1].t]], true, dashed);
        } else line([[rail, B[3].b], [rail, Q[4].t]], true, dashed);
        label(rail + 14, (B[i].b + Q[i + 1].t) / 2, n, word, 'side');
      } else {
        line([[Q[i].r, mid], [Q[i + 1].l - 2, mid]], true, dashed);
        const x = (Q[i].r + Q[i + 1].l) / 2;
        label(x, mid - 7, n, '', 'over');
        label(x, mid + 7, '', word, 'under');
        if (i < 3) {
          line([[Q[i].cx, Q[i].b], [Q[i].cx, B[i].t - 3]], true, off);
          label(Q[i].cx + 12, (Q[i].b + B[i].t) / 2, off ? '' : no[i], off ? '' : T.no, 'side');
        }
      }
    }
    if (!col) { line([[Q[3].cx, Q[3].b], [Q[3].cx, B[3].t]], false, off); line([[Q[4].cx, Q[4].b], [Q[4].cx, B[4].t]], false, !voted); }

    /* the dots: their places, and the way each citizen takes to theirs */
    const start = col ? [rail, Q[0].t + 24] : [Q[0].l - 12, mid];
    const way = (set, area, boxAt) => {
      const drop = [B[boxAt].cx, area.t - 6];
      if (col) return boxAt < 3 ? [start, [rail, B[boxAt].t + 30], [B[boxAt].l, B[boxAt].t + 30]] : [start, [rail, B[3].t]];
      return [start, ...Q.slice(0, boxAt + 1).map((c) => [c.cx, mid]), [B[boxAt].cx, B[boxAt].t], drop];
    };
    const whys = Object.fromEntries(q.why.map((w, i) => [`why${i}`, i]));
    const colour = { rest: 'mute', calm: 'petrol', sign: 'blue', keep: 'green', remove: 'red' };
    const boxOf = { rest: 0, calm: 1, sign: 3, keep: 4, remove: 4 };
    for (const set in whys) { colour[set] = 'orange'; boxOf[set] = 2; }
    const dots = [];
    for (const el of areas) {
      const set = el.dataset.set, a = rect(el), at = (k) => [a.l + (col ? 0 : (a.w - tens * step) / 2) + ((k % tens) + .5) * step, a.t + (Math.floor(k / tens) + .5) * step];
      const add = (k, kind, i) => { const [x, y] = at(k); dots.push({ set, kind, i, x, y, c: colour[set] }); };
      /* a ballot recorded is its citizen's dot; else the count, as rings */
      if (set === 'keep' || set === 'remove') for (let k = 0; k < length(set); k++) add(k, q.ballots ? 'dot' : 'ring', ids[set]?.[k] ?? null);
      else if (set === 'sign') {
        for (let k = 0; k < q.held; k++) add(k, 'ring', null);
        const path = way(set, a, 3);
        q.signed.forEach((i, k) => { add(q.held + k, 'dot', i); dots.at(-1).path = path; });
        for (let k = q.total; k < places; k++) add(k, 'empty', null);
      } else {
        const path = way(set, a, boxOf[set]);
        ids[set].forEach((i, k) => { add(k, 'dot', i); dots.at(-1).path = path; });
      }
    }
    /* each sets off in turn, by citizen number */
    dots.filter((d) => d.path).sort((a, b) => a.i - b.i).forEach((d, k, all) => { d.wait = .02 + (k / all.length) * .56; d.nth = k; });

    const FW = root.offsetWidth, H = root.offsetHeight, dpr = Math.min(2, window.devicePixelRatio || 1);
    const svg = root.querySelector('.fx-wires'), canvas = root.querySelector('canvas');
    svg.setAttribute('width', FW);
    svg.setAttribute('height', H);
    [...svg.children].forEach((path, i) => path.setAttribute('d', lines[i]));
    root.append(...labels);
    Object.assign(canvas, { width: FW * dpr, height: H * dpr });
    canvas.style.height = `${H}px`;
    const near = (e) => {
      const r = canvas.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top;
      let best = window.matchMedia('(pointer:coarse)').matches ? 18 : Math.max(6, radius * 1.5), found = null;
      for (const d of shown) { const far = Math.hypot(d[0] - x, d[1] - y); if (far < best) { best = far; found = d[2]; } }
      return found;
    };
    canvas.onclick = (e) => api.pick(near(e));
    canvas.onpointermove = (e) => { const i = near(e); canvas.style.cursor = i === null ? 'default' : 'pointer'; canvas.title = i === null ? '' : T.citizen(i); };
    L = { root, canvas, ctx: canvas.getContext('2d'), dots, radius, start, dpr, W: FW, H };
  }

  /* ── one moment: p is how far the quarter's walk has gone, 1 once everyone has arrived ── */
  function paint(p, cit) {
    const { ctx, dots, radius, start, dpr, W, H, root } = L, C = api.colours(), arrived = {};
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, W, H);
    shown = [];
    const followed = cit !== null && dots.some((d) => d.i === cit);
    for (const d of dots) {
      let { x, y } = d, c = d.c;
      if (d.path) {
        const t = p >= 1 ? 1 : clamp((p - d.wait) / .3);
        if (t >= 1) arrived[d.set] = (arrived[d.set] || 0) + 1;
        else {
          c = 'petrol';
          [x, y] = t <= 0 ? [start[0] + (d.nth % 3) * 5 - 5, start[1] + (d.nth % 5) * 5 - 10] : along([...d.path, [x, y]], ease(t));
        }
        shown.push([x, y, d.i]);
      } else if (d.set === 'keep' || d.set === 'remove') {
        if (p < .9) continue;
        if (d.i !== null) shown.push([x, y, d.i]);
      }
      const mine = followed && d.i === cit;
      ctx.globalAlpha = followed && !mine ? .25 : d.kind === 'empty' ? .35 : 1;
      ctx.fillStyle = ctx.strokeStyle = C[d.kind === 'empty' ? 'mute' : c];
      ctx.beginPath();
      if (d.kind === 'ring') { ctx.lineWidth = radius > 4 ? 2 : 1.3; ctx.arc(x, y, Math.max(1, radius - .9), 0, 7); ctx.stroke(); }
      else { ctx.arc(x, y, d.kind === 'empty' ? radius * .45 : mine ? radius * 1.7 : radius, 0, 7); ctx.fill(); }
    }
    ctx.globalAlpha = 1;
    L.canvas.dataset.dots = dots.filter((d) => d.path).length; // the citizens drawn, for the browser test
    L.canvas.dataset.voters = shown.length - Number(L.canvas.dataset.dots);
    /* the boxes count what has arrived */
    const put = (set, n) => { const e = root.querySelector(`[data-count="${set}"]`); if (e && q.h >= 0 && e.textContent !== String(n)) e.textContent = n; };
    put('rest', arrived.rest || 0);
    put('calm', arrived.calm || 0);
    put('street', BLOCKS.reduce((n, _, i) => n + (arrived[`why${i}`] || 0), 0));
    put('sign', q.held + (arrived.sign || 0));
    root.querySelector('[data-box="vote"]').classList.toggle('later', (!!q.v || q.gone) && p < .9);
  }

  return {
    size() { built = ''; },
    repaint() { painted = ''; },
    frame() {
      if (!host.clientWidth) return;
      const key = `${api.run().key}/${api.tick()}`;
      if (key !== built) { build(); built = key; painted = ''; walking = false; }
      walking ||= api.playing();
      const [ph, f] = api.clock();
      /* a quarter reached by scrubbing shows its outcome; playing it walks there, and a pause holds the walk */
      const p = api.still || ph > api.check ? 1 : ph === api.check && (walking || f > 0) ? f : walking ? 0 : 1, cit = api.cit();
      const now = `${p.toFixed(3)}/${cit}`;
      if (now !== painted) { paint(p, cit); painted = now; }
    },
    /* seconds a phase lasts at 1x: the walk takes its time, the phases drawn elsewhere pass */
    dur(ph, n) { if (ph === api.check) { const row = api.run().ticks[api.tick()]; return row.h < 0 ? .4 : row.v ? 12 : 9; } return n ? .55 : .05; },
    destroy() { host.querySelector('.fx')?.remove(); },
  };
};
}
