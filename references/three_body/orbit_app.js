/**
 * Application shell: routing, page chrome and shared state.
 */

import { loadCatalogue, loadAtlasAssets } from './catalogue.js';
import { loadRatings } from './ratings.js';
import { h, clear } from './dom.js';
import * as home from './views/home.js';
import * as detail from './views/detail.js';
import * as board from './views/leaderboard.js';
import * as battle from './views/battle.js';
import * as about from './views/about.js';
import * as family from './views/family.js';
import { setMeta } from './meta.js';

const SITE = 'Three Body Orbits';
const main = document.getElementById('main');
// `?perf` in the address shows a frame-timing overlay (see perf.js).
if (new URLSearchParams(location.search).has('perf')) import('./perf.js');
// `parent`: the hunt kept mounted under its garden ({ dispose, route, kept: its hidden nodes, scrollY }); `host`: the
// garden's own box beside it.
let current = { dispose: null, route: null, parent: null, host: null };
// Site announcements (js/banners.js, docs/banners.md), mounted after the first view so they never hold it up; the
// atlas's routes and the hunt (with its garden) are their two areas.
let banners = null;
const bannerArea = (name) => (name === 'hunt' || name === 'garden' ? 'hunt' : 'atlas');
// The hunt's view and its modules (most of the site's script) are loaded on the way to /hunt, at once when the page is
// /hunt itself and otherwise when the atlas is idle (or a hunt link is about to be followed), so an atlas page neither
// waits for them nor runs them while it starts, and an in-app visit to the hunt finds them ready.
let huntModule = null;
const loadHunt = () => huntModule || (huntModule = import('./views/hunt.js').catch((err) => { huntModule = null; throw err; }));
const isHuntPath = (path) => /^\/hunt\/?$/.test(path);
// The hunt's garden (js/views/garden.js), the hunt's child: reached from the hunt page (its band, or the site's Garden
// link), it mounts over the hunt, which stays mounted underneath (hidden, inert, its display suspended, its search
// running); entered directly or by that link from any other page, it mounts alone and no hunt module loads.
let gardenModule = null;
const loadGarden = () => gardenModule || (gardenModule = import('./views/garden.js').catch((err) => { gardenModule = null; throw err; }));
const isGardenPath = (path) => /^\/hunt\/garden(?:\/[0-9a-f]{8,12})?\/?$/.test(path);
// The garden's page modules; index.html's head script preloads the same list on a direct entry, before this shell runs.
const GARDEN_MODULES = ['views/garden.js', 'garden/data.js', 'garden/map.js', 'garden/map-gl.js', 'garden/map-2d.js', 'garden/overlay.js', 'garden/sheet.js', 'garden/stage.js', 'garden/score.js', 'garden/search.js', 'garden/halls.js', 'garden/list.js', 'garden/thumbs.js', 'hunt/wording.js'].map((m) => `/js/${m}`);

const routes = [
  { pattern: /^\/$/, view: home, name: 'atlas' },
  { pattern: /^\/orbit\/([a-z0-9_]+)\/?$/, view: detail, name: 'orbit' },
  { pattern: /^\/leaderboard\/?$/, view: board, name: 'leaderboard' },
  { pattern: /^\/battle\/?$/, view: battle, name: 'battle' },
  { pattern: /^\/hunt\/?$/, view: null, load: loadHunt, name: 'hunt' },
  { pattern: /^\/hunt\/garden(?:\/([0-9a-f]{8,12}))?\/?$/, view: null, load: loadGarden, name: 'garden', parent: 'hunt' },
  { pattern: /^\/about\/?$/, view: about, name: 'about' },
  { pattern: /^\/families\/?$/, view: { render: family.renderIndex }, name: 'families' },
  { pattern: /^\/family\/([a-zA-Z0-9_-]+)\/?$/, view: family, name: 'family' },
];

function match(path) {
  for (const r of routes) {
    const m = path.match(r.pattern);
    if (m) return { ...r, params: m.slice(1) };
  }
  return null;
}

export function navigate(url, { replace = false, state = null } = {}) {
  const u = new URL(url, location.origin);
  if (u.origin !== location.origin) {
    location.href = url;
    return;
  }
  if (replace) history.replaceState(state, '', u.pathname + u.search + u.hash);
  else {
    // Remember where the previous page was scrolled to.
    history.replaceState({ ...(history.state || {}), scrollY: window.scrollY }, '');
    history.pushState(state, '', u.pathname + u.search + u.hash);
  }
  render({ pop: false }).catch(showFailure);
}

/** Disposes the current view, and the hunt kept under a garden. */
function disposeCurrent() {
  if (current.dispose) current.dispose();
  if (current.parent) current.parent.dispose?.();
  current = { dispose: null, route: null, parent: null, host: null };
}

function showFailure(err) {
  console.error(err);
  document.documentElement.classList.remove('garden-entry');
  disposeCurrent();
  clear(main).append(
    h('section.wrap.status', [
      h('h2.major', 'The atlas could not be loaded.'),
      h('p', String((err && err.message) || err)),
      h('p', h('button.btn', { onClick: () => location.reload() }, 'Try again')),
    ]),
  );
}

// Renders wait on different things (the hunt's modules, the catalogue), so they can finish out of order: only the
// latest navigation's render may show its page.
let renderSeq = 0;

async function render({ pop }) {
  const seq = ++renderSeq;
  if (/^\/map\/?$/.test(location.pathname)) history.replaceState(history.state, '', '/#atlas');
  const path = location.pathname;
  const route = match(path);
  // The hunt uses neither the catalogue nor the map: its page renders without waiting for them, and they are read
  // when the page is idle, ready for the way back to the atlas.
  let catalogue = null;
  try {
    if (route && route.name === 'hunt') {
      route.view = await route.load();
      prefetchAtlasWhenIdle();
    } else if (route && route.name === 'garden') {
      // The garden reads its own host only: no catalogue, no map files, no hunt module.
      route.view = await route.load();
    } else {
      catalogue = await loadCatalogue();
      await loadAtlasAssets().catch((err) => console.warn(err));
    }
  } catch (err) {
    if (seq !== renderSeq) return; // a later navigation owns the page: no failure notice over it
    throw err;
  }
  if (seq !== renderSeq) return; // a later navigation owns the page
  // Views that start motion (the orbit stage) wait for `settled`, so the reveal
  // does not run inside the route transition's own animation.
  let settle;
  const settled = new Promise((resolve) => { settle = resolve; });
  // `first`: the page's first view (nothing was shown before it), which a view may build in steps after its first frame.
  const context = { navigate, catalogue, settled, first: !rendered };
  rendered = true;
  const previousName = current.route?.name;
  const run = () => {
    document.documentElement.classList.remove('garden-entry');
    // Within the garden (another loop's address): the garden follows without a new mount.
    if (route?.name === 'garden' && current.route?.name === 'garden' && current.dispose?.update) {
      current.dispose.update(route.params);
      return;
    }
    // From the hunt to its garden: the hunt stays mounted underneath, hidden and inert, its display suspended and its
    // search running; the garden gets a box of its own.
    if (route?.name === 'garden' && current.route?.name === 'hunt' && current.dispose?.suspendDisplay) {
      const kept = [...main.children];
      for (const el of kept) {
        el.hidden = true;
        el.inert = true;
      }
      const hunt = { dispose: current.dispose, route: current.route, kept, scrollY: window.scrollY };
      hunt.dispose.suspendDisplay();
      const host = h('div.route-child');
      main.append(host);
      setNav('garden');
      banners?.setArea('hunt');
      const parent = { searching: () => !!hunt.dispose.status?.().searching, back: () => history.back() };
      current = { dispose: route.view.render(host, route.params, { ...context, parent }), route, parent: hunt, host };
      window.scrollTo(0, 0);
      return;
    }
    // Back from the garden to the hunt under it: the hunt shows again as it was left.
    if (route?.name === 'hunt' && current.parent) {
      const hunt = current.parent;
      if (current.dispose) current.dispose();
      current.host?.remove();
      for (const el of hunt.kept) {
        el.hidden = false;
        el.inert = false;
      }
      current = { dispose: hunt.dispose, route: hunt.route, parent: null, host: null };
      hunt.dispose.resumeDisplay?.();
      setNav('hunt');
      banners?.setArea('hunt');
      requestAnimationFrame(() => window.scrollTo(0, hunt.scrollY));
      return;
    }
    disposeCurrent();
    clear(main);
    if (route && route.name !== 'hunt' && route.name !== 'garden') loadRatings();
    setNav(route?.name);
    banners?.setArea(bannerArea(route?.name));
    if (!route) {
      current = { dispose: notFound(main), route: null };
      setMeta({ title: `Not found — ${SITE}`, description: 'There is no page at this address.', path });
      window.scrollTo(0, 0);
      return;
    }
    current = { dispose: route.view.render(main, route.params, context), route };
    const saved = pop ? history.state?.scrollY : null;
    if (typeof saved === 'number' && route.name === 'atlas') {
      requestAnimationFrame(() => window.scrollTo(0, saved));
    } else if (!location.hash) {
      window.scrollTo(0, 0);
    } else {
      requestAnimationFrame(() => document.querySelector(location.hash)?.scrollIntoView());
    }
  };
  const useTransition =
    document.startViewTransition && !window.matchMedia('(prefers-reduced-motion: reduce)').matches && previousName !== undefined;
  if (useTransition) {
    await document.startViewTransition(run).finished.catch(() => {});
  } else run();
  settle();
}

let rendered = false;

/**
 * Reads the catalogue and the map's files on the hunt's page, for the way back to the atlas: in idle time, and not in a
 * visit's first seconds (Start, the first results), when a phone has the least time to spare.
 */
let atlasPrefetched = false;
function prefetchAtlasWhenIdle() {
  if (atlasPrefetched) return;
  atlasPrefetched = true;
  const go = () => loadCatalogue().then(() => loadAtlasAssets()).catch(() => {});
  setTimeout(() => {
    if (typeof requestIdleCallback === 'function') requestIdleCallback(go, { timeout: 20000 });
    else go();
  }, 20000);
}

function setNav(name) {
  for (const a of document.querySelectorAll('.nav a[data-route]')) {
    if (a.dataset.route === name) a.setAttribute('aria-current', 'page');
    else a.removeAttribute('aria-current');
  }
}

function notFound(container) {
  container.append(
    h('section.wrap.status', [
      h('h2.major', 'There is no orbit at this address.'),
      h('p', 'The link may be incomplete. The atlas lists every orbit in the collection.'),
      h('p', h('a.btn', { href: '/' }, 'Open the atlas')),
    ]),
  );
  return () => {};
}

// Intercept in-app links.
document.addEventListener('click', (e) => {
  if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
  const a = e.target.closest('a[href]');
  if (!a || a.target === '_blank' || a.hasAttribute('download') || a.dataset.external != null) return;
  const url = new URL(a.href, location.origin);
  if (url.origin !== location.origin) return;
  if (url.pathname.startsWith('/personal') || url.pathname.startsWith('/data/') || /\.\w{2,5}$/.test(url.pathname)) return;
  if (!match(url.pathname)) return;
  e.preventDefault();
  if (url.pathname === location.pathname && url.hash) {
    document.querySelector(url.hash)?.scrollIntoView({ behavior: 'smooth' });
    history.replaceState(history.state, '', url.pathname + url.hash);
    return;
  }
  navigate(url.href);
});

window.addEventListener('popstate', () => render({ pop: true }).catch(showFailure));

// A link about to be followed (the pointer over it, the focus on it) starts loading what its page needs: the hunt's
// modules, or (from the hunt) the atlas's files. Not on a touch's pointerdown: that work would land between the touch
// and its click, in the tap's own wait.
const intent = (e) => {
  const a = e.target && e.target.closest ? e.target.closest('a[href]') : null;
  if (!a) return;
  let url;
  try { url = new URL(a.href, location.origin); } catch { return; }
  if (url.origin !== location.origin || !match(url.pathname)) return;
  if (isHuntPath(url.pathname)) loadHunt().catch(() => {});
  else if (isGardenPath(url.pathname)) loadGarden().catch(() => {});
  else if (isHuntPath(location.pathname)) loadCatalogue().then(() => loadAtlasAssets()).catch(() => {});
};
for (const type of ['mouseover', 'focusin']) document.addEventListener(type, intent, { passive: true });

// Boot. The ratings come with the first atlas view, not with the hunt page (every request
// counts against the data host's daily allowance, and the hunt shows no rating).
history.scrollRestoration = 'manual';
const bootOnHunt = isHuntPath(location.pathname);
// A direct entry to the garden (a shared link) loads the garden alone: no ratings, no hunt module, no atlas files.
const bootOnGarden = isGardenPath(location.pathname);
if (bootOnHunt) loadHunt().catch(() => {});
else if (bootOnGarden) {
  // The garden's modules are named at once, not found one import at a time; its manifest is asked for meanwhile.
  for (const m of GARDEN_MODULES) document.head.append(h('link', { rel: 'modulepreload', href: m }));
  import('./garden/data.js').then(({ gardenUrl }) => {
    const url = gardenUrl('manifest.json');
    if (url) document.head.append(h('link', { rel: 'preload', as: 'fetch', crossorigin: 'anonymous', href: url }));
  }).catch(() => {});
  loadGarden().catch(() => {});
} else loadRatings();
render({ pop: true }).catch(showFailure).finally(() => {
  import('./banners.js').then((m) => { banners = m.mountBanners({ area: bannerArea(match(location.pathname)?.name) }); }).catch(() => {});
  // On an atlas page the hunt's modules load once the page is idle.
  if (!bootOnHunt && !bootOnGarden) {
    const go = () => loadHunt().catch(() => {});
    if (typeof requestIdleCallback === 'function') requestIdleCallback(go, { timeout: 15000 });
    else setTimeout(go, 5000);
  }
});
