/**
 * Orbit data: decoding of precomputed TBO spline files, cubic Hermite
 * evaluation, polyline flattening and a small in-memory cache.
 *
 * File layout (little endian), written by tools/precompute:
 *   0    "TBO2" (version 2) or "TBO3" (version 3)
 *   4    u32 version
 *   8    f64 period
 *   16   f64 masses[3]
 *   40   f64 bbox[4]  (xmin, ymin, xmax, ymax) in the centre-of-mass frame
 *   72   f64 initial conditions as published[12]
 *   168  f64 refined initial conditions[12]
 *   264  u32 knot counts[3]
 *   276  per body: u32 t[n] (fixed point, T = 0xFFFFFFFF), then
 *        version 2: u16 x[n], u16 y[n] quantised over the bounding box
 *        version 3: f32 x[n], f32 y[n]
 *        then f16 vx[n], f16 vy[n]
 * Version 3 exists because orbits that pass within 1e-4 of a collision need finer
 * positions than 16-bit quantisation over the whole box gives.
 */

const HEADER_BYTES = 276;
const T_SCALE = 4294967295;

/** Decodes an IEEE 754 half-precision float from its 16 bit pattern. */
function halfToFloat(h) {
  const sign = h & 0x8000 ? -1 : 1;
  const exp = (h >> 10) & 0x1f;
  const frac = h & 0x3ff;
  if (exp === 0) return sign * frac * 2 ** -24;
  if (exp === 31) return frac ? NaN : sign * Infinity;
  return sign * (1 + frac / 1024) * 2 ** (exp - 15);
}

/**
 * @typedef {Object} Body
 * @property {number} n
 * @property {Float64Array} t   knot times, strictly increasing, t[0] = 0, t[n-1] = period
 * @property {Float32Array} x
 * @property {Float32Array} y
 * @property {Float32Array} vx
 * @property {Float32Array} vy
 */

/**
 * @typedef {Object} Orbit
 * @property {number} period
 * @property {number[]} masses
 * @property {number[]} bbox
 * @property {number[]} icPublished
 * @property {number[]} icRefined
 * @property {Body[]} bodies
 * @property {number} cx  centre of the bounding box
 * @property {number} cy
 * @property {number} extent  max(width, height) of the bounding box
 */

/** @returns {Orbit} */
export function decodeOrbit(buffer) {
  if (buffer.byteLength < 276) throw new Error('Not an orbit file');
  const magic = String.fromCharCode(...new Uint8Array(buffer, 0, 4));
  if (magic !== 'TBO2' && magic !== 'TBO3') throw new Error('Not an orbit file');
  const dv = new DataView(buffer);
  const version = dv.getUint32(4, true);
  if (version !== 2 && version !== 3) throw new Error(`Unsupported orbit file version ${version}`);
  const period = dv.getFloat64(8, true);
  const masses = [dv.getFloat64(16, true), dv.getFloat64(24, true), dv.getFloat64(32, true)];
  const bbox = [40, 48, 56, 64].map((o) => dv.getFloat64(o, true));
  const icPublished = [];
  const icRefined = [];
  for (let i = 0; i < 12; i++) {
    icPublished.push(dv.getFloat64(72 + 8 * i, true));
    icRefined.push(dv.getFloat64(168 + 8 * i, true));
  }
  const counts = [dv.getUint32(264, true), dv.getUint32(268, true), dv.getUint32(272, true)];
  const w = bbox[2] - bbox[0];
  const h = bbox[3] - bbox[1];
  let off = HEADER_BYTES;
  const bodies = [];
  for (const n of counts) {
    const qt = new Uint32Array(buffer, off, n);
    off += 4 * n;
    const t = new Float64Array(n);
    const x = new Float32Array(n);
    const y = new Float32Array(n);
    const vx = new Float32Array(n);
    const vy = new Float32Array(n);
    if (version === 3) {
      // f32 positions; the per-body stride stays a multiple of 4 so the views are aligned.
      x.set(new Float32Array(buffer, off, n));
      off += 4 * n;
      y.set(new Float32Array(buffer, off, n));
      off += 4 * n;
    } else {
      const qx = new Uint16Array(buffer, off, n);
      off += 2 * n;
      const qy = new Uint16Array(buffer, off, n);
      off += 2 * n;
      for (let i = 0; i < n; i++) {
        x[i] = bbox[0] + (qx[i] / 65535) * w;
        y[i] = bbox[1] + (qy[i] / 65535) * h;
      }
    }
    const qvx = new Uint16Array(buffer, off, n);
    off += 2 * n;
    const qvy = new Uint16Array(buffer, off, n);
    off += 2 * n;
    for (let i = 0; i < n; i++) {
      t[i] = (qt[i] / T_SCALE) * period;
      vx[i] = halfToFloat(qvx[i]);
      vy[i] = halfToFloat(qvy[i]);
    }
    bodies.push({ n, t, x, y, vx, vy });
  }
  return {
    period,
    masses,
    bbox,
    icPublished,
    icRefined,
    bodies,
    cx: (bbox[0] + bbox[2]) / 2,
    cy: (bbox[1] + bbox[3]) / 2,
    extent: Math.max(w, h),
  };
}

/**
 * Builds an Orbit (the same shape decodeOrbit returns) from integrator samples
 * with exact velocities, so a live integration plays through the same spline
 * renderer as a precomputed orbit. The span of the samples becomes the period.
 *
 * @param {{n:number,t:Float64Array,x:Float32Array,y:Float32Array,vx:Float32Array,vy:Float32Array}[]} bodies
 */
export function orbitFromSamples(bodies, masses, span, frame = null) {
  let bbox;
  if (frame) {
    // Keep the framing of a reference orbit (slightly widened) so a body that
    // escapes leaves the picture instead of shrinking it.
    const w = frame[2] - frame[0];
    const h = frame[3] - frame[1];
    bbox = [frame[0] - 0.1 * w, frame[1] - 0.1 * h, frame[2] + 0.1 * w, frame[3] + 0.1 * h];
  } else {
    let xmin = Infinity;
    let ymin = Infinity;
    let xmax = -Infinity;
    let ymax = -Infinity;
    for (const b of bodies) {
      for (let i = 0; i < b.n; i++) {
        if (b.x[i] < xmin) xmin = b.x[i];
        if (b.x[i] > xmax) xmax = b.x[i];
        if (b.y[i] < ymin) ymin = b.y[i];
        if (b.y[i] > ymax) ymax = b.y[i];
      }
    }
    bbox = [xmin, ymin, xmax, ymax];
  }
  const [xmin, ymin, xmax, ymax] = bbox;
  return {
    period: span,
    masses,
    bbox,
    icPublished: null,
    icRefined: null,
    bodies,
    cx: (xmin + xmax) / 2,
    cy: (ymin + ymax) / 2,
    extent: Math.max(xmax - xmin, ymax - ymin),
    live: true,
  };
}

/**
 * Finds the knot interval containing time `t` (0 <= t < period). `hint` is a
 * previous result used to make sequential playback O(1).
 */
export function locate(body, t, hint = 0) {
  const kt = body.t;
  const last = body.n - 2;
  let i = hint;
  if (i < 0 || i > last) i = 0;
  if (kt[i] <= t && t < kt[i + 1]) return i;
  if (i < last && kt[i + 1] <= t && t < kt[i + 2]) return i + 1;
  let lo = 0;
  let hi = last;
  while (lo < hi) {
    const mid = (lo + hi + 1) >> 1;
    if (kt[mid] <= t) lo = mid;
    else hi = mid - 1;
  }
  return lo;
}

/**
 * Evaluates position (and velocity) on knot interval `i` at time `t`.
 * Writes [x, y, vx, vy] into `out`.
 */
export function evalAt(body, i, t, out) {
  const t0 = body.t[i];
  const h = body.t[i + 1] - t0;
  if (!(h > 0)) {
    out[0] = body.x[i];
    out[1] = body.y[i];
    out[2] = body.vx[i];
    out[3] = body.vy[i];
    return out;
  }
  const s = (t - t0) / h;
  const s2 = s * s;
  const s3 = s2 * s;
  const h00 = 2 * s3 - 3 * s2 + 1;
  const h10 = s3 - 2 * s2 + s;
  const h01 = -2 * s3 + 3 * s2;
  const h11 = s3 - s2;
  const x0 = body.x[i];
  const y0 = body.y[i];
  const x1 = body.x[i + 1];
  const y1 = body.y[i + 1];
  const vx0 = body.vx[i];
  const vy0 = body.vy[i];
  const vx1 = body.vx[i + 1];
  const vy1 = body.vy[i + 1];
  out[0] = x0 * h00 + vx0 * h * h10 + x1 * h01 + vx1 * h * h11;
  out[1] = y0 * h00 + vy0 * h * h10 + y1 * h01 + vy1 * h * h11;
  const d00 = (6 * s2 - 6 * s) / h;
  const d10 = 3 * s2 - 4 * s + 1;
  const d01 = (-6 * s2 + 6 * s) / h;
  const d11 = 3 * s2 - 2 * s;
  out[2] = x0 * d00 + vx0 * d10 + x1 * d01 + vx1 * d11;
  out[3] = y0 * d00 + vy0 * d10 + y1 * d01 + vy1 * d11;
  return out;
}

/** Wraps an arbitrary time into [0, period). */
export function wrapTime(t, period) {
  const r = t % period;
  return r < 0 ? r + period : r;
}

/** The most polyline points one body gets (28 bytes each), whatever the zoom. */
export const FLATTEN_MAX_POINTS = 1.2e6;

/**
 * Flattens a body's spline to a polyline. `maxSeg` is the maximum segment
 * length in world units. Returns interleaved xy and per-point speed.
 *
 * A path long enough to need more than `maxPoints` segments at that
 * resolution is coarsened instead: its trace is a dense wash at any zoom, and
 * the arrays would otherwise run to hundreds of megabytes (a rosette with a
 * period of 11,000 has a path 30,000 units long).
 */
export function flatten(body, maxSeg, maxPoints = FLATTEN_MAX_POINTS) {
  const n = body.n;
  const subs = new Uint16Array(n - 1);
  const lens = new Float64Array(n - 1);
  let estimate = 0;
  for (let i = 0; i < n - 1; i++) {
    const dx = body.x[i + 1] - body.x[i];
    const dy = body.y[i + 1] - body.y[i];
    const chord = Math.hypot(dx, dy);
    const h = body.t[i + 1] - body.t[i];
    const s0 = Math.hypot(body.vx[i], body.vy[i]);
    const s1 = Math.hypot(body.vx[i + 1], body.vy[i + 1]);
    lens[i] = Math.max(chord, h * 0.5 * (s0 + s1));
    const k = Math.min(512, Math.max(1, Math.ceil(lens[i] / maxSeg)));
    subs[i] = k;
    estimate += k;
  }
  if (estimate > maxPoints) {
    maxSeg *= estimate / maxPoints;
    estimate = 0;
    for (let i = 0; i < n - 1; i++) {
      const k = Math.min(512, Math.max(1, Math.ceil(lens[i] / maxSeg)));
      subs[i] = k;
      estimate += k;
    }
  }
  const xy = new Float32Array(2 * (estimate + 1));
  const speed = new Float32Array(estimate + 1);
  const times = new Float64Array(estimate + 1);
  const cum = new Float64Array(estimate + 1);
  const tmp = [0, 0, 0, 0];
  let p = 0;
  let arc = 0;
  for (let i = 0; i < n - 1; i++) {
    const k = subs[i];
    const t0 = body.t[i];
    const h = body.t[i + 1] - t0;
    for (let j = 0; j < k; j++) {
      const tt = t0 + (h * j) / k;
      evalAt(body, i, tt, tmp);
      if (p > 0) arc += Math.hypot(tmp[0] - xy[2 * p - 2], tmp[1] - xy[2 * p - 1]);
      xy[2 * p] = tmp[0];
      xy[2 * p + 1] = tmp[1];
      speed[p] = Math.hypot(tmp[2], tmp[3]);
      times[p] = tt;
      cum[p] = arc;
      p++;
    }
  }
  arc += Math.hypot(body.x[n - 1] - xy[2 * p - 2], body.y[n - 1] - xy[2 * p - 1]);
  xy[2 * p] = body.x[n - 1];
  xy[2 * p + 1] = body.y[n - 1];
  speed[p] = Math.hypot(body.vx[n - 1], body.vy[n - 1]);
  times[p] = body.t[n - 1];
  cum[p] = arc;
  return { xy, speed, times, cum, count: p + 1, total: arc };
}

/** Index of the last polyline point at or before time `t` (times ascending). */
export function polyIndexAt(times, count, t) {
  let lo = 0;
  let hi = count - 2;
  while (lo < hi) {
    const mid = (lo + hi + 1) >> 1;
    if (times[mid] <= t) lo = mid;
    else hi = mid - 1;
  }
  return lo;
}

/**
 * The trail behind a body: the last `length` world units of its path, taken
 * from the flattened polyline so it follows the trace exactly, ending at the
 * body's exact position. Returns points from tail to head with a recency
 * fraction (0 at the tail, 1 at the head).
 *
 * @returns {{xy: Float32Array, f: Float32Array, n: number}}
 */
export function trailPoints(poly, body, time, length, maxPoints = 360, scratch = null, closed = true) {
  // For a periodic orbit (`closed`) the last point repeats the first and a trail
  // that reaches back past t = 0 continues from the end of the loop. A live run
  // is an open curve: its trail simply starts at t = 0.
  const N = closed ? poly.count - 1 : poly.count;
  const total = poly.total;
  const L = Math.min(length, total * 0.95);
  const tmp = scratch || [0, 0, 0, 0];
  evalAt(body, locate(body, time, 0), time, tmp);
  const hx = tmp[0];
  const hy = tmp[1];
  if (N < 2 || L <= 0) return { xy: new Float32Array([hx, hy]), f: new Float32Array([1]), n: 1 };
  const i1 = Math.min(N - 1, polyIndexAt(poly.times, poly.count, time));
  const aHead = poly.cum[i1] + Math.hypot(hx - poly.xy[2 * i1], hy - poly.xy[2 * i1 + 1]);
  let aTail = aHead - L;
  if (aTail < 0) aTail = closed ? aTail + total : 0;
  if (!closed && aHead - aTail < 1e-9) return { xy: new Float32Array([hx, hy]), f: new Float32Array([1]), n: 1 };
  // First polyline point at or after the tail arc position.
  let lo = 0;
  let hi = N - 1;
  while (lo < hi) {
    const mid = (lo + hi) >> 1;
    if (poly.cum[mid] >= aTail) hi = mid;
    else lo = mid + 1;
  }
  const i0 = poly.cum[lo] >= aTail ? lo : 0;
  const m = closed ? ((i1 - i0 + N) % N) + 1 : Math.max(0, i1 - i0 + 1);
  const stride = Math.max(1, Math.ceil(m / maxPoints));
  const keep = Math.min(m, 10); // the newest points stay dense for a smooth head
  const out = [];
  let idx = i0;
  for (let j = 0; j < m; j++) {
    if (j % stride === 0 || j >= m - keep) {
      const a = closed ? (poly.cum[idx] - aTail + total) % total : poly.cum[idx] - aTail;
      out.push(poly.xy[2 * idx], poly.xy[2 * idx + 1], Math.min(1, Math.max(0, a / L)));
    }
    idx++;
    if (closed && idx === N) idx = 0;
  }
  out.push(hx, hy, 1);
  const n = out.length / 3;
  const xy = new Float32Array(2 * n);
  const f = new Float32Array(n);
  for (let i = 0; i < n; i++) {
    xy[2 * i] = out[3 * i];
    xy[2 * i + 1] = out[3 * i + 1];
    f[i] = out[3 * i + 2];
  }
  return { xy, f, n };
}

// ---------------------------------------------------------------------------
// Loading and caching
// ---------------------------------------------------------------------------

const CACHE_LIMIT = 160;
const cache = new Map();
const inflight = new Map();

let dataVersion = '';

/**
 * Where the data folder is served from. Empty means `/data/` on this origin.
 * Set `<meta name="data-base" content="https://orbits.example.com">` in
 * index.html to serve it from another host whose root is the data folder: the
 * splines, thumbnails and sprite sheets are over 150 MB, the one part of the
 * site big enough to strain a metered hosting plan. That host must send
 * `Access-Control-Allow-Origin: *` (see data/_headers).
 */
export const DATA_BASE = (typeof document !== 'undefined' && document.querySelector('meta[name="data-base"]')?.content?.replace(/\/$/, '')) || '/data';

/**
 * Tags data URLs with the catalogue's generation stamp so a regenerated data
 * set is never paired with week-old cached files.
 */
export function setDataVersion(v) {
  dataVersion = v ? `?v=${encodeURIComponent(String(v))}` : '';
}

/** URL of a file in the data folder, e.g. dataUrl('orbits/x.bin'). */
export function dataUrl(path) {
  return `${DATA_BASE}/${path}${dataVersion}`;
}

export function orbitUrl(key) {
  return dataUrl(`orbits/${key}.bin`);
}

/** Loads and decodes an orbit, with an LRU cache of decoded results. */
export function loadOrbit(key) {
  const hit = cache.get(key);
  if (hit) {
    cache.delete(key);
    cache.set(key, hit);
    return Promise.resolve(hit);
  }
  if (inflight.has(key)) return inflight.get(key);
  const p = fetch(orbitUrl(key))
    .then((r) => {
      if (!r.ok) throw new Error(`Orbit ${key} could not be loaded (${r.status})`);
      return r.arrayBuffer();
    })
    .then((buf) => {
      const orbit = decodeOrbit(buf);
      cache.set(key, orbit);
      while (cache.size > CACHE_LIMIT) {
        const oldest = cache.keys().next().value;
        cache.delete(oldest);
      }
      return orbit;
    })
    .finally(() => inflight.delete(key));
  inflight.set(key, p);
  return p;
}

export function peekOrbit(key) {
  return cache.get(key) || null;
}

/** Hints the browser to fetch an orbit file early. */
export function prefetchOrbit(key) {
  if (cache.has(key) || inflight.has(key)) return;
  loadOrbit(key).catch(() => {});
}
