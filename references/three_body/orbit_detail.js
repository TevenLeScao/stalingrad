/**
 * Detail: one orbit on a large stage, with playback controls, its invariants,
 * initial conditions, rating and neighbours.
 */

import { h, clear, fmtSig, fmtExp, fmtAuto, fmtInt, svgIcon } from '../dom.js';
import { FAMILIES, SOURCES, getOrbit, sameOrbitAs, orbitTitle, isStable, stabilityLabel, stabilitySource, ratingScore, FEATURED, atlasAssets, spatialNeighbours, thumbUrl, orbitPageTitle, orbitDescription, orbitSummary, familySlug } from '../catalogue.js';
import { loadOrbit, prefetchOrbit, dataUrl } from '../orbit-data.js';
import { perturbOrbit, warmPerturb, randomSeed, seedForKey } from '../perturb.js';
import { setMeta } from '../meta.js';
import { OrbitStage, prefersReducedMotion, SCHEMES, DEFAULT_SCHEME, LOOK_RANGE } from '../renderer.js';
import { onRatings, getRating, myRating, rate, ratingsAvailable, leaderboard } from '../ratings.js';
import { onBattles, loadBattles, getBattle, battleBoard } from '../battle.js';
import { rotatingFrame, rotatedOrbit, analyseOrbit, samplerOf, printLabel } from '../shape-sphere.js';
import { ShapeComposition } from '../shape-view.js';

const SPEEDS = [0.25, 0.5, 1, 2, 4, 8];
const TRAILS = [
  { id: 'short', label: 'Short trail', v: 0.25 },
  { id: 'medium', label: 'Medium trail', v: 0.55 },
  { id: 'long', label: 'Long trail', v: 1.2 },
  { id: 'none', label: 'No trail', v: 0 },
];
const LOOK_DEFAULT = { scheme: DEFAULT_SCHEME, lineScale: 1, trailIntensity: 1 };
/** The shape sphere's trail, as a fraction of the period, for each trail setting of the stage. */
const SHAPE_TRAIL = { short: 0.04, medium: 0.08, long: 0.16, none: 0 };
/** The catalogued topology (data/topology.json, class labels per orbit key), fetched once; absent until the data host has it. */
let topologyTable = null;
let topologyLoading = null;
function loadTopology() {
  if (topologyTable) return Promise.resolve(topologyTable);
  if (!topologyLoading) {
    topologyLoading = fetch(dataUrl('topology.json'))
      .then((r) => (r.ok ? r.json() : {}))
      .catch(() => ({}))
      .then((table) => { topologyTable = table && typeof table === 'object' ? table : {}; return topologyTable; });
  }
  return topologyLoading;
}
function storedNumber(key, [lo, hi], fallback) {
  const v = Number(localStorage.getItem(key));
  return localStorage.getItem(key) !== null && Number.isFinite(v) ? Math.min(hi, Math.max(lo, v)) : fallback;
}
const prefs = {
  speed: Number(localStorage.getItem('tbo.speed')) || 1,
  trail: localStorage.getItem('tbo.trail') || 'medium',
  trace: localStorage.getItem('tbo.trace') !== '0',
  // The look: colour scheme, line thickness and trail intensity, kept like the playback settings.
  scheme: SCHEMES[localStorage.getItem('tbo.scheme')] ? localStorage.getItem('tbo.scheme') : DEFAULT_SCHEME,
  lineScale: storedNumber('tbo.line', LOOK_RANGE.lineScale, 1),
  trailIntensity: storedNumber('tbo.trailIntensity', LOOK_RANGE.trailIntensity, 1),
  // Two more views of the orbit page: the frame turning with an orbit that has angular
  // momentum (off: the true motion), and the shape-sphere composition (desktop only).
  // Off by default: the atlas shows the true motion; the co-rotating frame is the extra view.
  corotate: localStorage.getItem('tbo.corotate') === '1',
  shape: localStorage.getItem('tbo.shape') === '1',
};

/**
 * The small print under the closure figure: the seed's own closure when the
 * refinement improved it, and for a choreography a reminder that the loop is one
 * third of the period with its two relabelled copies, so the closure is the seam
 * between them (see About).
 */
function closureNote(o) {
  const parts = [];
  if (o.closure0 > o.closure * 10) parts.push(`from ${fmtExp(o.closure0)}`);
  if (o.symmetry === 'choreography') parts.push('seam of the three-fold loop');
  return parts.length ? h('span.unit', ` ${parts.join(', ')}`) : null;
}

export function render(container, params, ctx) {
  const { catalogue, navigate } = ctx;
  const key = params[0];
  const o = getOrbit(key);
  if (!o) {
    setMeta({ title: 'Orbit not found — Three Body Orbits', description: 'There is no orbit at this address.', path: `/orbit/${key}` });
    container.append(
      h('section.wrap.status', [
        h('h2.major', 'That orbit is not in the atlas.'),
        h('p', ['Nothing is catalogued under the name ', h('code.mono', key), '. The atlas lists every orbit in the collection.']),
        h('p', h('a.btn', { href: '/' }, 'Open the atlas')),
      ]),
    );
    return () => {};
  }
  const fam = FAMILIES[o.family];
  const src = fam ? SOURCES[fam.source] : null;
  setMeta({
    title: orbitPageTitle(o),
    description: orbitDescription(o),
    path: `/orbit/${key}`,
    image: thumbUrl(key),
    imageAlt: `${o.name}, a periodic three-body orbit: the paths of the three bodies over one period`,
  });
  const disposers = [];
  let disposed = false;
  disposers.push(() => { disposed = true; });

  // Neighbours follow the map: island by island, row by row, so the arrow keys
  // walk across the atlas.
  const assets = atlasAssets();
  const order = assets && assets.order.length ? assets.order : catalogue.orbits.map((x) => x.key);
  const pos = order.indexOf(key);
  const prevKey = pos > 0 ? order[pos - 1] : order[order.length - 1];
  const nextKey = pos >= 0 && pos < order.length - 1 ? order[pos + 1] : order[0];
  prefetchOrbit(nextKey);

  // ---- Stage ---------------------------------------------------------------
  const canvas = h('canvas.stage', { 'aria-label': `${o.name}, animated over one period` });
  const progress = h('span.progress');
  const hint = h('span.hint', 'Paused');
  const scrub = h('input.scrub', { type: 'range', min: 0, max: 1000, value: 0, step: 1, 'aria-label': 'Position within the period' });
  const liveTag = h('span.live-tag.mono', { hidden: true }, 'live · Cash–Karp 4/5');
  const frame = h('div.stage-frame.frame', { style: { viewTransitionName: 'orbit-stage' } }, [h('span.bk'), canvas, progress, scrub, hint, liveTag]);
  const stage = new OrbitStage(canvas, { trace: prefs.trace, trail: TRAILS.find((t) => t.id === prefs.trail)?.v ?? 0.55, speed: prefs.speed, scheme: prefs.scheme, lineScale: prefs.lineScale, trailIntensity: prefs.trailIntensity });
  disposers.push(() => stage.destroy());

  const timeNow = h('strong');
  const timeSpan = document.createTextNode('');
  const timeEl = h('span.time', ['t ', timeNow, timeSpan]);
  let scrubbing = false;
  const span = () => (stage.orbit ? stage.orbit.period : o.T);
  // Runs every frame. The progress bar moves by a transform (no layout); the
  // readout and the slider, whose updates do force layout, change ten times a
  // second while playing and at once when the stage is stopped or seeking.
  let lastT = '';
  let lastPeriod = 0;
  let lastScrub = -1;
  let lastReadout = -Infinity;
  stage.onFrame = (t) => {
    if (comp && comp.shown) comp.update(t);
    const T = span();
    progress.style.transform = `scaleX(${(t / T).toFixed(4)})`;
    const now = performance.now();
    if (stage.playing && now - lastReadout < 100) return;
    lastReadout = now;
    const tt = t.toFixed(2);
    if (tt !== lastT) { lastT = tt; timeNow.textContent = tt; }
    if (T !== lastPeriod) { lastPeriod = T; timeSpan.data = ` / ${fmtSig(T, 6)}`; }
    const pos = Math.round((t / T) * 1000);
    if (!scrubbing && pos !== lastScrub) { lastScrub = pos; scrub.value = String(pos); }
  };
  let wasPlaying = false;
  scrub.addEventListener('pointerdown', () => {
    scrubbing = true;
    wasPlaying = stage.playing;
    stage.pause();
    syncPlay();
  });
  scrub.addEventListener('input', () => {
    scrubbing = true;
    stage.seek((Number(scrub.value) / 1000) * span());
  });
  const endScrub = () => {
    if (!scrubbing) return;
    scrubbing = false;
    if (wasPlaying) stage.play();
    syncPlay();
  };
  scrub.addEventListener('pointerup', endScrub);
  scrub.addEventListener('pointercancel', endScrub);
  scrub.addEventListener('keyup', endScrub);
  scrub.addEventListener('change', () => { if (!wasPlaying) stage.seek((Number(scrub.value) / 1000) * span()); });

  const playBtn = h('button.icon-btn.playing', { type: 'button', 'aria-label': 'Pause', html: svgIcon.play + svgIcon.pause });
  const syncPlay = () => {
    playBtn.classList.toggle('playing', stage.playing);
    playBtn.setAttribute('aria-label', stage.playing ? 'Pause' : 'Play');
    hint.classList.toggle('show', !stage.playing);
  };
  playBtn.addEventListener('click', () => {
    stage.toggle();
    syncPlay();
  });
  canvas.addEventListener('click', () => {
    stage.toggle();
    syncPlay();
  });

  const speedSel = h('select', { 'aria-label': 'Playback speed' }, SPEEDS.map((s) => h('option', { value: s }, `${s}× speed`)));
  speedSel.value = String(prefs.speed);
  speedSel.addEventListener('change', () => {
    prefs.speed = Number(speedSel.value);
    stage.speed = prefs.speed;
    localStorage.setItem('tbo.speed', String(prefs.speed));
  });
  const trailSel = h('select', { 'aria-label': 'Trail length' }, TRAILS.map((t) => h('option', { value: t.id }, t.label)));
  trailSel.value = prefs.trail;
  trailSel.addEventListener('change', () => {
    prefs.trail = trailSel.value;
    stage.trailLength = TRAILS.find((t) => t.id === prefs.trail).v;
    localStorage.setItem('tbo.trail', prefs.trail);
    if (comp) comp.setTrail(trailFraction());
    if (!stage.playing) stage.draw();
  });

  // ---- The frame turning with the orbit, and the shape sphere ---------------------------
  // An orbit with angular momentum may return to its start, rotated, after a fraction of its
  // period: in the frame turning with it the loop it traces stands still. Off, the stage shows
  // the true motion in the centre-of-mass frame, as the map and the thumbnails do.
  let frameInfo = null;
  let rotated = null;
  let analysis = null;
  let comp = null;
  const shownOrbit = () => (prefs.corotate && rotated ? rotated : exactOrbit);
  const corotateInput = h('input', { type: 'checkbox' });
  corotateInput.checked = prefs.corotate;
  const corotateLabel = h('label.toggle.corotate', { hidden: true }, [corotateInput, 'Co-rotating frame']);
  corotateInput.addEventListener('change', () => {
    prefs.corotate = corotateInput.checked;
    localStorage.setItem('tbo.corotate', prefs.corotate ? '1' : '0');
    if (exactOrbit && nudge.p <= 0) {
      stage.setOrbit(shownOrbit(), { reveal: false, keepTime: true });
      syncPlay();
    }
  });
  // The composition is for a desk: a wide screen and a pointer that can drag the sphere.
  const desktop = window.matchMedia('(min-width: 960px) and (pointer: fine)');
  const shapeInput = h('input', { type: 'checkbox' });
  shapeInput.checked = prefs.shape;
  const shapeLabel = h('label.toggle.shape', { hidden: !desktop.matches, title: 'The orbit’s shape on the shape sphere, its Mercator map and its topological word, beside the animation' }, [shapeInput, 'Shape sphere']);
  const trailFraction = () => SHAPE_TRAIL[prefs.trail] ?? 0.08;
  const syncShape = () => {
    if (!comp) return;
    if (prefs.shape && desktop.matches && nudge.p <= 0) comp.show();
    else comp.hide();
    if (!stage.playing) stage.draw();
  };
  const setShape = (on) => {
    prefs.shape = on;
    shapeInput.checked = on;
    localStorage.setItem('tbo.shape', on ? '1' : '0');
    if (on && !comp) {
      comp = new ShapeComposition(frame, { scheme: prefs.scheme, lineScale: prefs.lineScale, trailIntensity: prefs.trailIntensity, trail: trailFraction() });
      if (exactOrbit && analysis) comp.setOrbit(exactOrbit, analysis);
    }
    if (on) scheduleAnalysis();
    syncShape();
  };
  shapeInput.addEventListener('change', () => setShape(shapeInput.checked));
  const onDesktop = () => {
    shapeLabel.hidden = !desktop.matches;
    syncShape();
  };
  desktop.addEventListener('change', onDesktop);
  disposers.push(() => desktop.removeEventListener('change', onDesktop));
  disposers.push(() => { if (comp) comp.destroy(); });
  const traceToggle = h('input', { type: 'checkbox' });
  traceToggle.checked = prefs.trace;
  traceToggle.addEventListener('change', () => {
    prefs.trace = traceToggle.checked;
    stage.setShowTrace(prefs.trace);
    localStorage.setItem('tbo.trace', prefs.trace ? '1' : '0');
  });

  const controls = h('div.controls', [
    playBtn,
    timeEl,
    h('span.spacer'),
    h('label.field', [speedSel]),
    h('label.field', [trailSel]),
    h('label.toggle', [traceToggle, 'Full trace']),
  ]);

  // ---- Look: colour scheme, line thickness, trail intensity --------------------
  const schemeSel = h('select', { 'aria-label': 'Colour scheme' }, Object.entries(SCHEMES).map(([id, sc]) => h('option', { value: id }, sc.label)));
  schemeSel.value = prefs.scheme;
  const lineRange = h('input.range', { type: 'range', min: LOOK_RANGE.lineScale[0], max: LOOK_RANGE.lineScale[1], step: 0.05, value: prefs.lineScale, 'aria-label': 'Line thickness' });
  const lineValue = h('span.mono.range-value');
  const trailRange = h('input.range', { type: 'range', min: LOOK_RANGE.trailIntensity[0], max: LOOK_RANGE.trailIntensity[1], step: 0.05, value: prefs.trailIntensity, 'aria-label': 'Trail intensity' });
  const trailValue = h('span.mono.range-value');
  const resetLook = h('button.linkish', { type: 'button' }, 'Reset');
  const isDefaultLook = () => prefs.scheme === LOOK_DEFAULT.scheme && prefs.lineScale === LOOK_DEFAULT.lineScale && prefs.trailIntensity === LOOK_DEFAULT.trailIntensity;
  const syncLook = () => {
    lineValue.textContent = `${prefs.lineScale.toFixed(2).replace(/0$/, '')}×`;
    trailValue.textContent = `${Math.round(prefs.trailIntensity * 100)}%`;
    resetLook.hidden = isDefaultLook();
  };
  const applyLook = () => {
    stage.setLook({ scheme: prefs.scheme, lineScale: prefs.lineScale, trailIntensity: prefs.trailIntensity });
    if (comp) comp.setLook({ scheme: prefs.scheme, lineScale: prefs.lineScale, trailIntensity: prefs.trailIntensity });
    localStorage.setItem('tbo.scheme', prefs.scheme);
    localStorage.setItem('tbo.line', String(prefs.lineScale));
    localStorage.setItem('tbo.trailIntensity', String(prefs.trailIntensity));
    syncLook();
  };
  schemeSel.addEventListener('change', () => {
    prefs.scheme = schemeSel.value;
    applyLook();
  });
  // Thickness re-strokes the cached trace, so it follows the slider only once it settles;
  // the trails, drawn every frame, follow at once.
  let lineTimer = 0;
  lineRange.addEventListener('input', () => {
    prefs.lineScale = Number(lineRange.value);
    syncLook();
    clearTimeout(lineTimer);
    lineTimer = setTimeout(applyLook, 90);
  });
  trailRange.addEventListener('input', () => {
    prefs.trailIntensity = Number(trailRange.value);
    applyLook();
  });
  resetLook.addEventListener('click', () => {
    Object.assign(prefs, LOOK_DEFAULT);
    schemeSel.value = prefs.scheme;
    lineRange.value = String(prefs.lineScale);
    trailRange.value = String(prefs.trailIntensity);
    applyLook();
  });
  disposers.push(() => clearTimeout(lineTimer));
  syncLook();
  const look = h('div.controls.look', [
    h('label.field', [h('span', 'Colours'), schemeSel]),
    h('label.field.range-field', [h('span', 'Line'), lineRange, lineValue]),
    h('label.field.range-field', [h('span', 'Trail'), trailRange, trailValue]),
    corotateLabel,
    shapeLabel,
    resetLook,
  ]);
  const keys = h('p.keys', [
    h('span', [h('kbd.kbd', '←'), ' ', h('kbd.kbd', '→'), ' neighbours']),
    h('span', [h('kbd.kbd', 'space'), ' pause']),
    h('span', [h('kbd.kbd', 'r'), ' random']),
    h('span', [h('kbd.kbd', 'f'), ' trace']),
    h('span', [h('kbd.kbd', 'esc'), ' atlas']),
  ]);

  // ---- Panel -----------------------------------------------------------------
  const stable = isStable(o);
  const stabSrc = stabilitySource(o);
  const topologyDd = h('dd.topology', h('span.unit', 'reading the drawing'));
  const data = h('dl.data-table', [
    h('dt', 'Period'),
    h('dd', fmtSig(o.T, 10)),
    h('dt', 'Masses'),
    h('dd', o.massText),
    h('dt', 'Energy'),
    h('dd', fmtSig(o.E, 6)),
    h('dt', 'Angular momentum'),
    h('dd', fmtAuto(o.L, 5)),
    h('dt', 'Closest approach'),
    h('dd', fmtAuto(o.rmin, 4)),
    h('dt', 'Top speed'),
    h('dd', fmtAuto(o.vmax, 4)),
    h('dt', 'Path length'),
    h('dd', fmtSig(o.arc, 5)),
    h('dt', 'Alignments per period'),
    h('dd', String(o.syz)),
    h('dt', 'Topology'),
    topologyDd,
    h('dt', 'Stability'),
    h('dd', { class: stable ? 'stable' : '' }, o.stab < 0 && !stabSrc ? 'not computed' : `${stabilityLabel(o)} `,
      typeof o.stab_pub === 'number' ? h('span.unit', `|λ|max ${fmtAuto(o.stab_pub, 4)}, ${stabSrc ? stabSrc.authors + ' ' + stabSrc.year : 'published'}`)
        : typeof o.stable_pub === 'boolean' ? h('span.unit', `${stabSrc ? stabSrc.authors + ' ' + stabSrc.year : 'published'}${o.stab >= 0 ? `, ours |λ|max ${fmtAuto(o.stab, 4)}` : ''}`)
        : o.stab >= 0 ? h('span.unit', `|λ|max ${fmtAuto(o.stab, 4)}`) : null),
    h('dt', 'Loop closure'),
    h('dd', o.closure < 0 ? 'unknown' : [fmtExp(o.closure), closureNote(o)]),
  ]);

  const ratingSquares = h('div.rating-squares', { role: 'radiogroup', 'aria-label': 'Your rating' });
  const ratingText = h('span.rating-text');
  const rankEl = h('p.rank');
  const ratingNote = h('p.note');
  let mine = myRating(key);
  const paintSquares = (preview = 0) => {
    ratingSquares.querySelectorAll('button').forEach((b, i) => {
      b.classList.toggle('on', i < mine && !preview);
      b.classList.toggle('preview', preview > 0 && i < preview);
      b.setAttribute('aria-checked', String(i + 1 === mine));
    });
  };
  for (let i = 1; i <= 5; i++) {
    const b = h('button', {
      type: 'button',
      role: 'radio',
      'aria-label': `${i} of 5`,
      onMouseenter: () => paintSquares(i),
      onMouseleave: () => paintSquares(0),
      onClick: async () => {
        mine = i;
        paintSquares(0);
        ratingNote.textContent = '';
        try {
          await rate(key, i);
          ratingNote.textContent = 'Saved. Thank you.';
        } catch (err) {
          mine = myRating(key);
          paintSquares(0);
          ratingNote.textContent = ratingsAvailable() ? err.message : 'Ratings are only available on the live site.';
          ratingNote.classList.add('err');
        }
      },
    });
    ratingSquares.append(b);
  }
  paintSquares(0);

  const refreshRating = () => {
    const r = getRating(key);
    clear(ratingText);
    if (r.count) ratingText.append(h('strong', r.mean.toFixed(1)), ` from ${fmtInt(r.count)} ${r.count === 1 ? 'rating' : 'ratings'}`);
    else ratingText.append('No ratings yet');
    const board = leaderboard((s, k) => ratingScore(s, k));
    const idx = board.findIndex((x) => x.key === key);
    clear(rankEl);
    if (idx >= 0) rankEl.append('Rank ', h('strong', `#${idx + 1}`), ` of ${fmtInt(board.length)} rated orbits. `, h('a.text', { href: '/leaderboard' }, 'See the leaderboard'));
    else rankEl.append('Not on the ', h('a.text', { href: '/leaderboard' }, 'leaderboard'), ' yet. A first rating puts it there.');
  };
  disposers.push(onRatings(refreshRating));

  // Head-to-head record, once the battle table is in.
  const battleEl = h('p.rank.battle-line');
  const refreshBattle = () => {
    const b = getBattle(key);
    clear(battleEl);
    if (!b.games) {
      battleEl.append('No head-to-head battles yet. ', h('a.text', { href: '/battle' }, 'Rank a pair'), '.');
      return;
    }
    const board = battleBoard();
    const idx = board.findIndex((x) => x.key === key);
    battleEl.append('Head-to-head: ', h('strong', String(Math.round(b.rating))), ` after ${fmtInt(b.games)} ${b.games === 1 ? 'battle' : 'battles'}, ${fmtInt(b.wins)} won`);
    if (idx >= 0) battleEl.append(`, rank #${idx + 1} of ${fmtInt(board.length)}. `);
    else battleEl.append('. ');
    battleEl.append(h('a.text', { href: '/battle' }, 'Rank a pair'));
  };
  loadBattles();
  disposers.push(onBattles(refreshBattle));

  const icPre = h('pre');
  const icDetails = h('details.ic', [h('summary', 'Initial conditions'), icPre]);
  const linkBtn = h('button.btn', { type: 'button', html: `${svgIcon.copy}<span>Copy link</span>` });
  linkBtn.addEventListener('click', async () => {
    try {
      await navigator.clipboard.writeText(location.href);
      linkBtn.querySelector('span').textContent = 'Link copied';
      setTimeout(() => (linkBtn.querySelector('span').textContent = 'Copy link'), 1600);
    } catch {
      // No clipboard access (some WebViews, insecure contexts): show a field
      // the visitor can copy from, instead of stretching the button.
      linkBtn.querySelector('span').textContent = 'Copy from the field below';
      if (!linkBtn.parentElement.querySelector('.copy-fallback')) {
        const field = h('input.field.copy-fallback', { type: 'text', readOnly: true, value: location.href, 'aria-label': 'Link to this orbit' });
        linkBtn.parentElement.after(field);
        field.focus();
        field.select();
      }
    }
  });

  const relatedEl = h('div.related');
  const related = assets ? spatialNeighbours(key, 6) : pickRelated(o, catalogue.orbits);
  for (const r of related) {
    relatedEl.append(
      h('a', { href: `/orbit/${r.key}`, title: r.name }, [
        h('img', { src: thumbUrl(r.key), alt: '', loading: 'lazy', width: 160, height: 160 }),
        h('span.cap', [r.name, r.qualifier ? ` ${r.qualifier}` : '']),
      ]),
    );
  }

  // ---- Nudge: perturb the orbit and switch to the live integrator -------------
  const urlParams = new URLSearchParams(location.search);
  const maxPeriods = Math.max(1, Math.min(10, Math.floor(600 / o.T)));
  const nudge = {
    p: Math.max(0, Math.min(0.1, Number(urlParams.get('p')) || 0)),
    seed: urlParams.has('s') && Number.isFinite(Number(urlParams.get('s'))) ? Number(urlParams.get('s')) >>> 0 : seedForKey(key),
    periods: Math.max(1, Math.min(maxPeriods, Number(urlParams.get('n')) || Math.min(3, maxPeriods))),
  };
  const kick = h('input.range', { type: 'range', min: 0, max: 0.1, step: 0.001, value: nudge.p, 'aria-label': 'Kick amplitude' });
  const kickValue = h('span.mono.kick-value', nudge.p.toFixed(3));
  const periodsSel = h('select', { 'aria-label': 'Periods to integrate' }, Array.from({ length: maxPeriods }, (_, i) => h('option', { value: i + 1 }, `${i + 1} ${i ? 'periods' : 'period'}`)));
  periodsSel.value = String(nudge.periods);
  const rerollBtn = h('button.btn', { type: 'button' }, 'New random kick');
  const exactBtn = h('button.btn.btn-quiet', { type: 'button', disabled: nudge.p === 0 }, 'Exact orbit');
  const precomputedLabel = o.precision === 'double' ? 'Precomputed: DOP853, rtol 10⁻¹³' : 'Precomputed: Taylor series in double-double, tol 10⁻³⁰';
  const nudgeStatus = h('p.note.nudge-status.mono', precomputedLabel);
  const nudgeSection = h('section.nudge', [
    h('h3', 'Nudge the orbit'),
    h('p.note', 'Kick the velocities and masses and watch what a periodic orbit does when it is no longer exact. The slider sets how hard; the stage switches to the personal generator’s live integrator.'),
    h('label.field.range-field', [h('span', 'Kick'), kick, kickValue]),
    h('div.actions', [h('label.field', [h('span', 'Run for'), periodsSel]), rerollBtn, exactBtn]),
    nudgeStatus,
  ]);

  let exactOrbit = null;
  let nudgeRun = 0;
  let nudgeBusy = false;
  let nudgeQueued = false;
  const writeNudgeUrl = () => {
    const q = new URLSearchParams(location.search);
    if (nudge.p > 0) {
      q.set('p', nudge.p.toFixed(3));
      q.set('s', String(nudge.seed));
      q.set('n', String(nudge.periods));
    } else {
      q.delete('p');
      q.delete('s');
      q.delete('n');
    }
    const qs = q.toString();
    history.replaceState(history.state, '', location.pathname + (qs ? `?${qs}` : ''));
  };
  const setLive = (on) => {
    liveTag.hidden = !on;
    data.classList.toggle('stale', on);
    exactBtn.disabled = !on;
    // The two views are of the exact orbit: a nudged run is the true motion of another orbit.
    corotateInput.disabled = on;
    shapeInput.disabled = on;
    syncShape();
  };
  /**
   * The topology row: the catalogued class when the data host has it, else the class read from
   * the drawing, trusted only when every crossing is clear of a close passage (a twentieth of
   * the orbit's size) and the count is the catalogue's; the rest say so.
   */
  const fillTopology = () => {
    // The catalogued class needs no analysis of the drawing: it fills the row as soon as the table is here, and the
    // analysis (a long task on a phone) runs only for an orbit the table lacks or for the shape sphere.
    const known = topologyTable && topologyTable[key] && typeof topologyTable[key].label === 'string' ? topologyTable[key] : null;
    if (known) {
      clear(topologyDd);
      const note = ['free-group class'];
      if (known.q > 1) note.push(`shape period T/${known.q}`);
      topologyDd.append(printLabel(known.label), ' ', h('span.unit', note.join(', ')));
      return;
    }
    if (!analysis) {
      if (topologyTable) scheduleAnalysis();
      return;
    }
    clear(topologyDd);
    if (!exactOrbit) return;
    const { words, events } = analysis;
    const sample = samplerOf(exactOrbit);
    const q = [0, 0, 0, 0, 0, 0];
    let clearance = Infinity;
    for (const e of events) {
      sample(e.t, q);
      clearance = Math.min(clearance, Math.hypot(q[0] - q[2], q[1] - q[3]), Math.hypot(q[0] - q[4], q[1] - q[5]), Math.hypot(q[2] - q[4], q[3] - q[5]));
    }
    const trusted = events.length === o.syz && clearance / exactOrbit.extent >= 0.05;
    const entry = trusted ? { label: words.label, q: words.q } : null;
    if (!entry) {
      topologyDd.append('unresolved ', h('span.unit', 'close passages hide the crossings in the drawing'));
      return;
    }
    const note = ['free-group class, read from the drawing'];
    if (entry.q > 1) note.push(`shape period T/${entry.q}`);
    topologyDd.append(printLabel(entry.label), ' ', h('span.unit', note.join(', ')));
  };
  let analysisQueued = false;
  const scheduleAnalysis = () => {
    if (analysisQueued || analysis || !exactOrbit) return;
    analysisQueued = true;
    const run = () => {
      if (disposed || !exactOrbit) return;
      analysis = analyseOrbit(exactOrbit);
      // Before the table is here the row waits for it (the catalogued class comes first).
      if (topologyTable) fillTopology();
      if (comp) comp.setOrbit(exactOrbit, analysis);
    };
    if (typeof requestIdleCallback === 'function') requestIdleCallback(run, { timeout: 1200 });
    else setTimeout(run, 60);
  };
  const startTopology = () => {
    loadTopology().then(() => { if (!disposed) fillTopology(); });
    if (prefs.shape && desktop.matches) scheduleAnalysis();
  };
  async function applyNudge() {
    // The worker integrates one request at a time; while it is busy remember
    // only that newer parameters exist and run them once it is free.
    if (nudgeBusy) {
      nudgeQueued = true;
      kickValue.textContent = nudge.p.toFixed(3);
      writeNudgeUrl();
      return;
    }
    const run = ++nudgeRun;
    kickValue.textContent = nudge.p.toFixed(3);
    writeNudgeUrl();
    if (nudge.p <= 0) {
      if (exactOrbit) {
        stage.setOrbit(shownOrbit(), { reveal: true });
        syncPlay();
      }
      setLive(false);
      nudgeStatus.textContent = precomputedLabel;
      return;
    }
    if (!exactOrbit) return;
    nudgeStatus.textContent = 'Integrating…';
    nudgeBusy = true;
    try {
      const result = await perturbOrbit({ key, ic: exactOrbit.icRefined, masses: o.masses, period: exactOrbit.period, perturbation: nudge.p, seed: nudge.seed, periods: nudge.periods, frame: exactOrbit.bbox });
      if (run !== nudgeRun || disposed) return;
      stage.setOrbit(result.orbit, { live: true });
      syncPlay();
      setLive(true);
      const met = result.events && result.events.length ? `, two bodies met at t = ${result.events[0].time.toFixed(2)} and the run stopped there` : '';
      nudgeStatus.textContent = `Live: Cash–Karp 4/5, rtol 10⁻⁷, ${fmtInt(result.steps)} steps in ${Math.round(result.ms)} ms, energy drift ${fmtExp(Math.abs(result.energyDrift))}${met}`;
    } catch (err) {
      if (run !== nudgeRun || disposed) return;
      nudgeStatus.textContent = `The live integrator is unavailable: ${err.message}`;
    } finally {
      nudgeBusy = false;
      if (nudgeQueued && !disposed) {
        nudgeQueued = false;
        applyNudge();
      }
    }
  }
  let kickTimer = 0;
  kick.addEventListener('input', () => {
    nudge.p = Number(kick.value);
    kickValue.textContent = nudge.p.toFixed(3);
    clearTimeout(kickTimer);
    kickTimer = setTimeout(() => applyNudge(), 140);
  });
  periodsSel.addEventListener('change', () => {
    nudge.periods = Number(periodsSel.value);
    if (nudge.p > 0) applyNudge();
    else writeNudgeUrl();
  });
  rerollBtn.addEventListener('click', () => {
    nudge.seed = randomSeed();
    if (nudge.p <= 0) {
      nudge.p = 0.01;
      kick.value = String(nudge.p);
    }
    applyNudge();
  });
  exactBtn.addEventListener('click', () => {
    nudge.p = 0;
    kick.value = '0';
    applyNudge();
  });
  kick.addEventListener('pointerenter', warmPerturb, { once: true });

  const same = sameOrbitAs(o, getOrbit);
  const panel = h('aside.panel', [
    h('div.panel-head', [
      h('p.family', fam ? h('a', { href: `/family/${familySlug(o.family)}` }, fam.label) : o.family),
      h('h1.name', o.name),
      o.qualifier ? h('p.qual', o.qualifier) : null,
      src
        ? h('p.source', [
            'From ',
            h('a', { href: src.url, target: '_blank', rel: 'noopener' }, `${src.authors} (${src.year})`),
            src.note ? `. ${src.note}` : '',
          ])
        : null,
    ]),
    h('p.blurb', [orbitSummary(o), fam && fam.paper ? [' ', h('a', { href: fam.paper.href, 'data-external': '' }, fam.paper.text)] : null,
      same ? [' It is identical to ', h('a', { href: `/orbit/${same.key}` }, orbitTitle(same)), ', which the atlas lists from another source.'] : null]),
    o.approx
      ? h('p.note.approx', `This orbit passes within ${fmtSig(o.rmin, 2)} of a collision, too close for the integrator to follow exactly. The loop shown here was closed by spreading a residual of ${fmtExp(Math.max(o.closure, 0))} along the period, so treat it as a faithful sketch rather than an exact solution.`)
      : null,
    h('section', [h('h3', 'Measured over one period'), data, h('p.note.stale-note', 'These values describe the exact orbit, not the nudged one playing now.')]),
    nudgeSection,
    h('section', [
      h('h3', 'Rate this orbit'),
      h('div.rating', [ratingSquares, ratingText]),
      rankEl,
      battleEl,
      ratingNote,
    ]),
    h('section', [h('h3', 'Share and reproduce'), h('div.actions', [linkBtn]), icDetails]),
    related.length ? h('section', [h('h3', 'Neighbours on the map'), relatedEl]) : null,
  ]);

  const bar = h('div.detail-bar', [
    h('a.back', { href: `/?focus=${key}#atlas`, html: `${svgIcon.back}<span>Atlas</span>` }),
    h('span.pos', pos >= 0 ? `${fmtInt(pos + 1)} of ${fmtInt(order.length)}` : ''),
    h('span.pager', [
      h('a.icon-btn', { href: `/orbit/${prevKey}`, 'aria-label': 'Previous orbit', html: svgIcon.prev }),
      h('a.icon-btn', { href: `/orbit/${nextKey}`, 'aria-label': 'Next orbit', html: svgIcon.next }),
      h('button.icon-btn', { type: 'button', 'aria-label': 'Random orbit', html: svgIcon.shuffle, onClick: () => navigate(`/orbit/${order[Math.floor(Math.random() * order.length)]}`) }),
    ]),
  ]);

  container.append(
    h('section.detail', [
      h('div.wrap', [
        bar,
        h('div.detail-body', [h('div.stage-wrap', [frame, controls, look, keys]), panel]),
      ]),
    ]),
  );

  // ---- Load ------------------------------------------------------------------
  const loadingNote = h('p.loading', 'Loading the orbit');
  // The reveal starts once the route transition has finished, so the stage is
  // still while the frame is flying in and gets the whole frame budget afterwards.
  // The loading note appears only if the orbit is still on its way by then.
  const loaded = loadOrbit(key);
  const settled = ctx.settled || Promise.resolve();
  let arrived = false;
  loaded.then(() => { arrived = true; }, () => { arrived = true; });
  settled.then(() => { if (!arrived && !disposed) frame.append(loadingNote); });
  Promise.all([loaded, settled])
    .then(([orbit]) => {
      if (disposed) return;
      loadingNote.remove();
      exactOrbit = orbit;
      frameInfo = Math.abs(o.L) > 1e-6 ? rotatingFrame(orbit) : null;
      if (frameInfo) {
        rotated = rotatedOrbit(orbit, frameInfo.omega);
        const turns = (frameInfo.omega * orbit.period) / (2 * Math.PI);
        const count = fmtSig(Math.abs(turns), 3).replace(/\.?0+$/, '');
        corotateLabel.title = `On: the frame turns with the orbit, ${count} ${count === '1' ? 'turn' : 'turns'} per period ${turns < 0 ? 'clockwise' : 'counterclockwise'}, so the loop the orbit traces every T/${frameInfo.q} stands still. Off (the default): the true motion in the centre-of-mass frame, with no correction of any kind, as the map and the thumbnails show it.`;
        corotateLabel.hidden = false;
      }
      stage.setOrbit(shownOrbit(), { reveal: nudge.p === 0 });
      startTopology();
      if (prefs.shape && desktop.matches) setShape(true);
      syncPlay();
      stage.onRevealEnd = () => syncPlay();
      icPre.innerHTML = formatIc(orbit, o);
      if (nudge.p > 0) applyNudge();
    })
    .catch((err) => {
      if (disposed) return;
      loadingNote.textContent = err.message;
      loadingNote.classList.add('err');
      if (!loadingNote.isConnected) frame.append(loadingNote);
    });

  // ---- Keyboard ------------------------------------------------------------
  const onKey = (e) => {
    if (e.target.closest('input, select, textarea, button, a[href], [contenteditable]') || e.metaKey || e.ctrlKey || e.altKey) return;
    switch (e.key) {
      case 'ArrowLeft':
        navigate(`/orbit/${prevKey}`);
        break;
      case 'ArrowRight':
        navigate(`/orbit/${nextKey}`);
        break;
      case ' ':
        e.preventDefault();
        stage.toggle();
        syncPlay();
        break;
      case 'r':
        navigate(`/orbit/${order[Math.floor(Math.random() * order.length)]}`);
        break;
      case 'f':
        traceToggle.checked = !traceToggle.checked;
        traceToggle.dispatchEvent(new Event('change'));
        break;
      case 'Escape':
        navigate(`/?focus=${key}#atlas`);
        break;
      default:
        return;
    }
  };
  window.addEventListener('keydown', onKey);
  disposers.push(() => window.removeEventListener('keydown', onKey));

  return () => {
    for (const d of disposers) d();
  };
}

/** Same family neighbours and the same code at other mass ratios. */
function pickRelated(o, orbits) {
  const out = [];
  const seen = new Set([o.key]);
  const push = (x) => {
    if (x && !seen.has(x.key) && out.length < 6) {
      seen.add(x.key);
      out.push(x);
    }
  };
  // Same code, other masses (the Li–Liao and free-fall families).
  for (const x of orbits) if (x.family === o.family && x.code === o.code) push(x);
  // Neighbours in the same family by catalogue order.
  const fam = orbits.filter((x) => x.family === o.family);
  const i = fam.findIndex((x) => x.key === o.key);
  for (let d = 1; d < fam.length && out.length < 6; d++) {
    push(fam[i + d]);
    push(fam[i - d]);
  }
  if (out.length < 3) for (const k of FEATURED) push(getOrbit(k));
  return out;
}

function formatIc(orbit, o) {
  const ic = orbit.icPublished;
  const ref = orbit.icRefined;
  const line = (label, vals) => `<b>${label}</b>  ${vals.map((v) => v.toFixed(12).padStart(17)).join('')}`;
  const rows = [];
  rows.push('# Published initial conditions (G = 1, planar), positions then velocities');
  rows.push(`<b>masses </b>  ${o.masses.map((m) => String(m).padStart(17)).join('')}`);
  for (let b = 0; b < 3; b++) rows.push(line(`body ${b + 1}`, [ic[2 * b], ic[2 * b + 1], ic[6 + 2 * b], ic[6 + 2 * b + 1]]));
  rows.push(`<b>period </b>  ${o.T0.toFixed(10).padStart(17)}`);
  rows.push('');
  rows.push('# Re-converged (centre-of-mass frame, Newton shooting on the monodromy matrix)');
  for (let b = 0; b < 3; b++) rows.push(line(`body ${b + 1}`, [ref[2 * b], ref[2 * b + 1], ref[6 + 2 * b], ref[6 + 2 * b + 1]]));
  rows.push(`<b>period </b>  ${orbit.period.toFixed(12).padStart(17)}`);
  return rows.join('\n');
}
