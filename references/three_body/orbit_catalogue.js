/**
 * The catalogue: family metadata, loading of data/catalogue.json, naming,
 * the map layout and reading order.
 */

import { setDataVersion, dataUrl, DATA_BASE } from './orbit-data.js';

export const SOURCES = {
  suvakov: {
    authors: 'Šuvakov & Dmitrašinović',
    year: 2013,
    title: 'Three classes of Newtonian three-body planar periodic orbits',
    venue: 'Physical Review Letters 110, 114301',
    url: 'https://doi.org/10.1103/PhysRevLett.110.114301',
    note: 'Sequences of orbits from the Belgrade three-body gallery.',
  },
  broucke: {
    authors: 'Broucke',
    year: 1975,
    title: 'On relative periodic solutions of the planar general three-body problem',
    venue: 'Celestial Mechanics 12, 439–462',
    url: 'https://doi.org/10.1007/BF01595390',
  },
  liliao2017: {
    authors: 'Li & Liao',
    year: 2017,
    title: 'More than six hundred new families of Newtonian periodic planar collisionless three-body orbits',
    venue: 'Science China Physics, Mechanics & Astronomy 60, 129511',
    url: 'https://doi.org/10.1007/s11433-017-9078-5',
  },
  lijingliao2018: {
    authors: 'Li, Jing & Liao',
    year: 2018,
    title: 'Over a thousand new periodic orbits of a planar three-body system with unequal masses',
    venue: 'Publications of the Astronomical Society of Japan 70, 64',
    url: 'https://doi.org/10.1093/pasj/psy057',
  },
  liliao2019: {
    authors: 'Li & Liao',
    year: 2019,
    title: 'Collisionless periodic orbits in the free-fall three-body problem',
    venue: 'New Astronomy 70, 22–26',
    url: 'https://doi.org/10.1016/j.newast.2019.01.003',
  },
  hristov2026: {
    authors: 'Hristov, Hristova & Tanikawa',
    year: 2026,
    title: 'An extensive search for stable periodic orbits of the equal-mass zero angular momentum three-body problem',
    venue: 'New Astronomy 125',
    url: 'https://arxiv.org/abs/2510.22802',
  },
  hristov2023: {
    authors: 'Hristov, Hristova, Puzynin, Puzynina, Sharipov & Tukhliev',
    year: 2023,
    title: 'A database of high precision trivial choreographies for the planar three-body problem',
    venue: 'Lecture Notes in Computer Science 13858, 171–180',
    url: 'https://arxiv.org/abs/2210.00594',
  },
  hristov2022: {
    authors: 'Hristov, Hristova, Puzynin, Puzynina, Sharipov & Tukhliev',
    year: 2022,
    title: 'New families of periodic orbits for the planar three-body problem computed with high precision',
    venue: 'CEUR Workshop Proceedings 3191, 45–50',
    url: 'https://arxiv.org/abs/2205.14709',
  },
  lililiao2021: {
    authors: 'Li, Li & Liao',
    year: 2021,
    title: 'One family of 13315 stable periodic orbits of non-hierarchical unequal-mass triple systems',
    venue: 'Science China Physics, Mechanics & Astronomy 64, 219511',
    url: 'https://doi.org/10.1007/s11433-020-1624-7',
  },
  rose2016: {
    authors: 'Rose',
    year: 2016,
    title: 'Geometric phase and periodic orbits of the equal-mass, planar three-body problem with vanishing angular momentum',
    venue: 'PhD thesis, University of Sydney',
    url: 'https://hdl.handle.net/2123/14416',
  },
  hristov2024nc: {
    authors: 'Hristov, Hristova, Puzynin, Puzynina, Sharipov & Tukhliev',
    year: 2024,
    title: 'Nontrivial choreographies of the planar three-body problem',
    venue: 'Physics of Particles and Nuclei 55, 495–497',
    url: 'https://doi.org/10.1134/S1063779624030444',
  },
  simo2001: {
    authors: 'Simó',
    year: 2001,
    title: 'Dynamical properties of the figure eight solution of the three-body problem',
    venue: 'Contemporary Mathematics 292 (Celestial Mechanics, dedicated to Donald Saari)',
    url: 'https://doi.org/10.1090/conm/292',
  },
  brouckeboggs1975: {
    authors: 'Broucke & Boggs',
    year: 1975,
    title: 'Periodic orbits in the planar general three-body problem',
    venue: 'Celestial Mechanics 11, 13–38',
    url: 'https://doi.org/10.1007/BF01228732',
  },
  dmitrasinovic2018: {
    authors: 'Dmitrašinović, Hudomal, Shibayama & Sugita',
    year: 2018,
    title: 'Linear stability of periodic three-body orbits with zero angular momentum and topological dependence of Kepler’s third law',
    venue: 'Journal of Physics A 51, 315101',
    url: 'https://arxiv.org/abs/1705.03728',
  },
  titov2012: {
    authors: 'Titov',
    year: 2012,
    title: 'Periodic solutions of the three-body problem with unequal masses in the vicinity of the figure-eight',
    venue: 'Russian Journal of Nonlinear Dynamics 8, 377–389',
    url: 'https://doi.org/10.20537/nd1202012',
  },
  mothcap2026: {
    authors: 'Three-body Moth-I¹³ computer-assisted proof',
    year: 2026,
    title: 'A computer-assisted proof of a periodic orbit near moth I at masses 1, 1, 1.001',
    venue: 'GitHub, Rexyysilent/three-body-moth13-cap',
    url: 'https://github.com/Rexyysilent/three-body-moth13-cap',
  },
  henon1976: {
    authors: 'Hénon',
    year: 1976,
    title: 'A family of periodic solutions of the planar three-body problem, and their stability',
    venue: 'Celestial Mechanics 13, 267–285',
    url: 'https://doi.org/10.1007/BF01228647',
  },
  moorenauenberg2006: {
    authors: 'Moore & Nauenberg',
    year: 2006,
    title: 'New periodic orbits for the n-body problem',
    venue: 'Journal of Computational and Nonlinear Dynamics 1, 307–311',
    url: 'https://doi.org/10.1115/1.2338323',
  },
  sheen2016: {
    authors: 'Sheen',
    year: 2016,
    title: 'Periodic three-body solutions found with a root finder, example code for Cornell’s Intermediate Dynamics course',
    venue: 'GitHub, mws262/MAE5730_examples; six of them in the Belgrade three-body gallery',
    url: 'https://github.com/mws262/MAE5730_examples/blob/master/3BodySolutions/getSolutionNum.m',
  },
  bh2026: {
    authors: 'Three Body Orbits',
    year: 2026,
    title: 'Two previously uncatalogued Broucke-region orbits',
    venue: 'Research note, threebodyorbits.com, 8 September 2026',
    url: '/papers/broucke-region-orbits-2026.html',
    // Linked from the orbit pages only: the About list, family pages and structured data cite it without a link.
    unlisted: true,
  },
  bh2026r3: {
    authors: 'Three Body Orbits',
    year: 2026,
    title: 'Eight-hour Broucke-like orbit search',
    venue: 'Research note, threebodyorbits.com, 9 September 2026',
    url: '/papers/broucke-like-rosettes-2026.html',
    unlisted: true,
  },
  bh2026r4: {
    authors: 'Three Body Orbits',
    year: 2026,
    title: 'New-family orbit search',
    venue: 'Research note, threebodyorbits.com, 9 September 2026',
    url: '/papers/new-unequal-mass-families-2026.html',
    unlisted: true,
  },
  pancake2026: {
    authors: 'Three Body Orbits',
    year: 2026,
    title: 'golden pancake drama: a linearly stable three-body orbit on an unequal-mass isola',
    venue: 'Draft numerical research note (PDF), threebodyorbits.com, 9 September 2026',
    url: '/papers/golden-pancake-drama-2026.pdf',
    unlisted: true,
  },
  bhh2026: {
    authors: 'Three Body Orbits',
    year: 2026,
    title: 'Stable satellites of the Broucke–Hadjidemetriou–Hénon family',
    venue: 'Research note, threebodyorbits.com, 27 September 2026',
    url: '/papers/bhh-satellites-2026.html',
    unlisted: true,
  },
  suvakovpc: {
    authors: 'Šuvakov',
    year: 2026,
    title: 'Newtonian periodic three-body orbits with angular momentum',
    venue: 'Personal communication, September 2026',
    url: '',
    note: 'Thirteen equal-mass orbits with angular momentum from Milovan Šuvakov’s own searches, shared with this atlas.',
    unlisted: true,
    personal: true,
  },
  vasiljevic2023: {
    authors: 'Vasiljević, Raonić & Dmitrašinović',
    year: 2023,
    title: 'An island of linearly stable non-hierarchical unequal mass periodic three-body orbits',
    venue: 'New Astronomy 100, 101969',
    url: 'https://doi.org/10.1016/j.newast.2022.101969',
  },
};

/**
 * Families in display order. `word` is the name used in front of an orbit's
 * code; `group` collects families into collections used by the map.
 */
export const FAMILIES = {
  V: { label: 'Figure-8', word: 'Figure-8', group: 'belgrade', source: 'suvakov', blurb: 'Three equal masses chase each other along a single figure-eight curve, the most famous choreography.' },
  I: { label: 'Butterfly I', word: 'Butterfly', group: 'belgrade', source: 'suvakov', blurb: 'Two wings of tight loops, with the bodies crossing through the centre at high speed.' },
  II: { label: 'Dragonfly II', word: 'Dragonfly', group: 'belgrade', source: 'suvakov', blurb: 'Slim, elongated wings that stretch far from the centre of mass.' },
  III: { label: 'Yin-Yang III', word: 'Yin-Yang', group: 'belgrade', source: 'suvakov', blurb: 'Two interlocking halves whose lobes wrap around each other.' },
  IVa: { label: 'Moth IVa', word: 'Moth', group: 'belgrade', source: 'suvakov', blurb: 'Broad, fringed wings built from many overlapping passes.' },
  IVb: { label: 'Butterfly IVb', word: 'Butterfly', group: 'belgrade', source: 'suvakov', blurb: 'A second butterfly sequence with a different topology from class I.' },
  IVc: { label: 'Moth IVc', word: 'Moth', group: 'belgrade', source: 'suvakov', blurb: 'Moth-like shapes from a third topological class.' },
  VI: { label: 'Yarn VI', word: 'Yarn', group: 'belgrade', source: 'suvakov', blurb: 'Dense skeins of thread wound around a hollow core.' },
  VIIa: { label: 'Moth VIIa', word: 'Moth', group: 'belgrade', source: 'suvakov', blurb: 'Symmetric moths whose wings meet along a luminous seam.' },
  VIIb: { label: 'Moth VIIb', word: 'Moth', group: 'belgrade', source: 'suvakov', blurb: 'Related moths with a different winding of the outer lobes.' },
  VIII: { label: 'Sequence VIII', word: '', group: 'belgrade', source: 'dmitrasinovic2018', blurb: 'The eighth sequence of the Belgrade gallery, recovered from its archived pages; three orbits that appear in no other catalogue.' },
  brouckeA: { label: 'Broucke A', word: 'Broucke', group: 'broucke', source: 'broucke', blurb: 'Broucke’s 1975 retrograde family: a binary and a third body circling it, the binary turning one way and the third body’s orbit the other; several are linearly stable.' },
  brouckeR: { label: 'Broucke R', word: 'Broucke', group: 'broucke', source: 'broucke', blurb: 'The prograde counterpart of the A family: the binary and the third body’s orbit turn the same way.' },
  brouckeS: { label: 'Broucke–Boggs', word: 'Broucke–Boggs', group: 'broucke', source: 'brouckeboggs1975', massQ: 'all', blurb: 'Broucke and Boggs’s 1975 survey of periodic orbits at many mass ratios, most of them reported linearly stable.' },
  rosette: { label: 'Broucke-like rosettes', word: 'Rosette', group: 'own', source: 'bh2026r3', massQ: 'all', paper: { href: '/papers/broucke-like-rosettes-2026.html', text: 'The search, the verification tiers and a candid novelty assessment are in the research note.' }, blurb: 'Zero-angular-momentum relatives of Broucke’s rosettes: two equal bodies in a close binary and a lighter third body circling them the other way, its mass tuned so that the precession closes the pattern after a whole number of turns and the inner paths cross the outer one. Fourteen representatives from the site’s own September 2026 search, all linearly stable; points on a known continuous family rather than a new one. Named by the inner and outer winding counts.' },
  li_IA: { label: 'I.A', word: '', group: 'li', source: 'lijingliao2018', blurb: 'Class I.A orbits found with Liao’s clean numerical simulation method, for a third body of varying mass.' },
  li_IB: { label: 'I.B', word: '', group: 'li', source: 'liliao2017', blurb: 'Class I.B orbits, for equal and unequal masses.' },
  li_IC: { label: 'I.C', word: '', group: 'li', source: 'lijingliao2018', blurb: 'The rare class I.C orbits.' },
  li_IIA: { label: 'II.A', word: '', group: 'li', source: 'lijingliao2018', blurb: 'Class II.A orbits with an unequal third mass.' },
  li_IIB: { label: 'II.B', word: '', group: 'li', source: 'lijingliao2018', blurb: 'Class II.B orbits, mostly long-period.' },
  li_IIC: { label: 'II.C', word: '', group: 'li', source: 'liliao2017', blurb: 'The largest class in the atlas: hundreds of II.C orbits for seven mass ratios.' },
  li_IID: { label: 'II.D', word: '', group: 'li', source: 'lijingliao2018', blurb: 'Two class II.D orbits with a heavy third body.' },
  freefall: { label: 'Free-fall', word: 'Free-fall', group: 'freefall', source: 'liliao2019', blurb: 'Three bodies released from rest fall together, swing past each other and return to rest exactly where they started.' },
  hs_eight: { label: 'Figure-8 satellites', word: 'Figure-8 satellite', group: 'sofia', source: 'hristov2026', blurb: 'Stable orbits found by an exhaustive search of the figure-eight’s neighbourhood: each traces the eight with extra loops and twists, and every one is linearly stable to 40 digits.' },
  hs_moth: { label: 'Moth region', word: 'Moth region', group: 'sofia', source: 'hristov2026', blurb: 'Stable orbits from the moth-like part of the search domain, between the figure-eight and the Schubart regions.' },
  hs_schubart: { label: 'Schubart region', word: 'Schubart region', group: 'sofia', source: 'hristov2026', blurb: 'Stable orbits that pass extremely close to a binary collision, descended from Schubart’s rectilinear orbit. They needed 100-digit arithmetic to find.' },
  hs_broucke: { label: 'Broucke region', word: 'Broucke region', group: 'sofia', source: 'hristov2026', blurb: 'Stable orbits related to Broucke’s isosceles orbit, with one body swinging through the other two.' },
  hs_chor: { label: 'Choreographies', word: 'Choreography', group: 'choreo', source: 'hristov2023', blurb: 'All three bodies follow one closed curve, each a third of a period behind the next. Every one here is linearly stable.' },
  hs_nchor: { label: 'Nontrivial choreographies', word: 'Choreography', group: 'choreo', source: 'hristov2024nc', blurb: 'Choreographies whose knot is not a power of the figure-eight’s: three bodies on one closed curve with a topology of its own. Computed to 180 digits; all unstable.' },
  simo: { label: 'Simó’s choreographies', word: 'Choreography', group: 'choreo', source: 'simo2001', blurb: 'Carles Simó’s catalogue of three-body choreographies with nonzero angular momentum, the curves that made choreographies famous. All unstable except the figure-eight.' },
  titov: { label: 'Split figure-eights', word: 'Split figure-8', group: 'belgrade', source: 'titov2012', massQ: 'm3', blurb: 'Titov’s continuations of the figure-eight to a lighter third body, where the curve splits into two lobes.' },
  certified: { label: 'Certified satellite', word: 'Moth satellite', group: 'belgrade', source: 'mothcap2026', massQ: 'm3', blurb: 'A satellite of moth I whose existence at masses 1, 1, 1.001 is established by a computer-assisted proof.' },
  hs_family: { label: 'New families', word: 'Family', group: 'sofia', source: 'hristov2022', blurb: 'Orbits from topological families that no earlier catalogue contained; all of them unstable.' },
  li2021: { label: 'Moth IVa.2.A, unequal masses', word: 'Moth', group: 'li', source: 'lililiao2021', blurb: 'The stable moth IVa.2.A continued to unequal masses: one body a little lighter or heavier than the other two, and the orbit stays stable.' },
  rose: { label: 'Rose’s Bestiary', word: 'Bestiary', group: 'belgrade', source: 'rose2016', blurb: 'Orbits from Rose’s survey of the symmetry-reduced problem, which reaches parts of phase space the other searches do not.' },
  bhunt: { label: 'New Broucke-region orbits', word: '', group: 'own', source: 'bh2026', paper: { href: '/papers/broucke-region-orbits-2026.html', text: 'How they were found, verified and compared with the catalogues is set out in the research note.' }, blurb: 'Three linearly stable orbits found here in September 2026 by pushing the Broucke region past the published catalogue’s limit of T* = 800: two continue known lap sequences, one is a seventeen-fold resonant satellite of the Broucke-region orbit B1. Verified independently to 160 bits and again by this atlas’s own tool; not published elsewhere.' },
  r4new: { label: 'New unequal-mass families', word: '', group: 'own', source: 'bh2026r4', massQ: 'all', paper: { href: '/papers/new-unequal-mass-families-2026.html', text: 'The search, its checks and the catalogue comparison are in the research note.' }, blurb: 'Forty-two periodic orbits of topologies absent from the checked catalogues, found in a September 2026 search at unequal masses: the middle body lighter or heavier than the outer two, or all three different. Each is named by its free-group word, a few by a nickname; all are unstable. Candidate new families relative to the catalogues checked, not established discoveries.' },
  pancake: { label: 'Golden pancake drama', word: '', group: 'own', source: 'pancake2026', massQ: 'all', paper: { href: '/papers/golden-pancake-drama-2026.pdf', text: 'The orbit, its verification and the mapping of its isola are set out in the research note (PDF).' }, blurb: 'Golden pancake drama is the one linearly stable orbit of the September 2026 new-family search, with masses 1, 0.612 and 1; beside it are six samples of the closed mass loop it sits on, an isola whose middle mass runs from 0.469 to 0.635 and never reaches equal masses, with a stretch of the orbit’s own topology and a stretch shaped like a threefold figure-eight satellite. Numerically verified to 160 bits; not published elsewhere.' },
  suvakov_pc: { label: 'Šuvakov’s other orbits', word: '', group: 'belgrade', source: 'suvakovpc', blurb: 'Thirteen equal-mass orbits with angular momentum from Milovan Šuvakov’s own searches, shared with this atlas in September 2026. Seven are the figure-eight carried to nonzero angular momentum, its 1/5 to 2/3 resonances, all linearly stable; four lie on a branch that ends, at zero angular momentum, in Broucke’s isosceles collision orbit; two branch off Broucke’s A family. Numbered as in his file.' },
  bhhsat: { label: 'BHH satellites', word: 'BHH satellite', group: 'own', source: 'bhh2026', paper: { href: '/papers/bhh-satellites-2026.html', text: 'How they were found, checked against the catalogues and what is and is not new about them is set out in the research note.' }, blurb: 'Satellites of the Broucke–Hadjidemetriou–Hénon family at equal masses, closed by a rational rotation. A satellite loop is k laps around the binary, of the retrograde (A) or the prograde (R) branch, and the pattern turns r/s of a turn per loop, so the orbit closes after s loops. Fourteen linearly stable ones from the site’s own September 2026 bifurcation search, none in the catalogues checked. Their words are powers of the family’s one-letter word: new orbits, not new topologies. Coded by branch, k and r/s. One further orbit, A 2/3 (0.3:0.6:1), is no satellite: a stable member of the A family itself at masses 0.3, 0.6 and 1, closed at two thirds of a turn per loop, a known family at a closure the catalogues do not list, included for its shape.' },
  sheen: { label: 'Sheen’s orbits', word: '', group: 'belgrade', source: 'sheen2016', blurb: 'A dozen orbits Matthew Sheen found in 2016 with a root finder and hand-picked starting guesses while a teaching assistant on Cornell’s dynamics course, named for what they look like; six hang in the Belgrade gallery. Most of them carry angular momentum. His loop-ended triangles turned out to be Broucke and Boggs’s S4 of 1975, mirrored, and is listed under that name.' },
};

export const GROUPS = [
  { id: 'all', label: 'All orbits' },
  { id: 'belgrade', label: 'Belgrade classes', families: ['V', 'I', 'II', 'III', 'IVa', 'IVb', 'IVc', 'VI', 'VIIa', 'VIIb', 'VIII', 'titov', 'certified', 'rose', 'sheen', 'suvakov_pc'] },
  { id: 'broucke', label: 'Broucke', families: ['brouckeA', 'brouckeR', 'brouckeS'] },
  { id: 'li', label: 'Li–Liao classes', families: ['li_IA', 'li_IB', 'li_IC', 'li_IIA', 'li_IIB', 'li_IIC', 'li_IID', 'li2021'] },
  { id: 'freefall', label: 'Free-fall', families: ['freefall'] },
  { id: 'sofia', label: 'Sofia searches', families: ['hs_eight', 'hs_moth', 'hs_schubart', 'hs_broucke', 'hs_family'] },
  { id: 'choreo', label: 'Choreographies', families: ['hs_chor', 'hs_nchor', 'simo'] },
  { id: 'own', label: 'This site’s searches', families: ['bhunt', 'rosette', 'r4new', 'pancake', 'bhhsat'] },
];

// Linear stability: every Floquet multiplier on the unit circle, so the largest |λ| is 1 up to the computation's error.
// The atlas's double-double values split cleanly (14 Oct 2026: 229 within 1e-9 of 1, none from 1 + 1e-9 to 1.0001, 56
// from 1.0001 up); the 1.02 used before called weakly unstable orbits such as Butterfly I.8.A (|λ| 1.0141) and IVb.6.A
// (1.0151, published as 1.01513 by Hristov & Hristova 2024) stable, and no published |λ| lies between the two lines.
export const STABLE_THRESHOLD = 1 + 1e-6;

/** Orbits we like to show first: the hero rotation and empty-state examples. */
export const FEATURED = [
  'iva_moth_iva_8_g',
  'broucke_broucke_a_11',
  'v_figure_8_v_1_a',
  'iii_yin_yang_iii_15_a_',
  'broucke_broucke_a_14',
  'ii_dragonfly_ii_17_b',
  'ia_ic_part3_i_a_1_i_c__2',
  'vi_yarn_vi_2_a',
  'broucke_broucke_a_8',
  'ivc_moth_ivc_19_a',
  'freefall_part1_f1111',
  'broucke_broucke_r_12',
];

const FAMILY_ORDER = Object.keys(FAMILIES);

function formatMass(m) {
  if (Number.isInteger(m)) return String(m);
  return String(Math.round(m * 1000) / 1000);
}

export function massLabel(masses) {
  return masses.map(formatMass).join(' : ');
}

export function isEqualMass(masses) {
  return masses.every((m) => Math.abs(m - masses[0]) < 1e-9);
}

/** Human name of an orbit, e.g. "Moth IVa.8.G", "Broucke A11", "II.C.17". */
export function orbitName(o) {
  const fam = FAMILIES[o.family];
  if (!fam) return o.code;
  // A BHH code without its k ("A 2/3 (0.3:0.6:1)") is a closure of the family itself, not a satellite.
  if (o.family === 'bhhsat' && !/^[AR]\d/.test(o.code || '')) return `BHH ${o.code.replace(/^([AR]) /, '$1-family closure ')}`;
  return fam.word ? `${fam.word} ${o.code}` : o.code;
}

/** Secondary qualifier shown next to the name, e.g. the mass ratio. */
export function orbitQualifier(o) {
  const fam = FAMILIES[o.family];
  if (!fam) return '';
  if (o.family === 'li2021') return `m₁ = ${o.masses[0].toFixed(3)}`;
  if (fam.massQ === 'm3' && !isEqualMass(o.masses)) return `m₃ = ${formatMass(o.masses[2])}`;
  if (fam.massQ === 'all' && !isEqualMass(o.masses)) return `(${o.masses.map(formatMass).join(', ')})`;
  if (fam.group === 'li' && !isEqualMass(o.masses)) return `m₃ = ${formatMass(o.masses[2])}`;
  if (fam.group === 'freefall' && !isEqualMass(o.masses)) return `(${o.masses.map(formatMass).join(', ')})`;
  return '';
}

/**
 * Whether an orbit counts as linearly stable. A published verdict (a Floquet
 * multiplier or a stable/unstable label from the source) wins over our own
 * computation, which is less reliable for long orbits with close approaches.
 */
export function isStable(o) {
  if (typeof o.stab_pub === 'number') return o.stab_pub < STABLE_THRESHOLD;
  if (typeof o.stable_pub === 'boolean') return o.stable_pub;
  return o.stab >= 0 && o.stab < STABLE_THRESHOLD;
}

export function stabilityLabel(o) {
  if (isStable(o)) return 'stable';
  if (o.stab < 0) return 'unknown';
  if (o.stab < 10) return 'weakly unstable';
  return 'unstable';
}

/** Where the stability verdict comes from, for the detail page. */
export function stabilitySource(o) {
  if (o.stab_src && SOURCES[o.stab_src]) return SOURCES[o.stab_src];
  return null;
}

// ---------------------------------------------------------------------------
// Summary text. Used by the detail and family views and, through
// scripts/make-pages.mjs, by the pre-rendered pages and their meta
// descriptions, so a search result says the same thing as the page.
// ---------------------------------------------------------------------------

const SITE_NAME = 'Three Body Orbits';

function sig(n, s = 4) {
  if (n == null || !Number.isFinite(n)) return '';
  if (n === 0) return '0';
  const d = Math.max(0, s - 1 - Math.floor(Math.log10(Math.abs(n))));
  return Number(n).toFixed(Math.min(d, 10)).replace(/\.?0+$/, '');
}

const SUPERSCRIPT = { '-': '⁻', 0: '⁰', 1: '¹', 2: '²', 3: '³', 4: '⁴', 5: '⁵', 6: '⁶', 7: '⁷', 8: '⁸', 9: '⁹' };

function exp10(n) {
  if (n == null || !Number.isFinite(n) || n === 0) return '0';
  const e = Math.floor(Math.log10(Math.abs(n)));
  return `${(n / 10 ** e).toFixed(1)}×10${String(e).split('').map((c) => SUPERSCRIPT[c] ?? c).join('')}`;
}

/** A Floquet multiplier: three decimals near 1, significant digits when large. */
function multiplier(m) {
  return m < 10 ? m.toFixed(3) : sig(m, 4);
}

/** "Figure-8 V.1.A" with its qualifier, e.g. "Moth IVa.2.A m₁ = 0.960". */
export function orbitTitle(o) {
  return `${o.name || orbitName(o)}${(o.qualifier ?? orbitQualifier(o)) ? ' ' + (o.qualifier ?? orbitQualifier(o)) : ''}`;
}

// Orbits that are one and the same motion listed from two sources (6 Dec 2026: the first of each pair was stored as two
// laps of the second until its period was corrected). Both stay; each page names the other.
const SAME_ORBIT_PAIRS = [
  ['vi_yarn_vi_4_a', 'iva_moth_iva_2_a'],
  ['rose2016_t0k8i3_1_1_1', 'ivb_butterfly_ivb_3_a'],
  ['rose2016_t0k8i4_1_1_1', 'iva_moth_iva_4_a'],
  ['rose2016_t0k8i6_1_1_1', 'ivc_moth_ivc_5_a'],
];
export const SAME_ORBIT = Object.fromEntries(SAME_ORBIT_PAIRS.flatMap(([a, b]) => [[a, b], [b, a]]));

/** The other atlas entry of the same orbit, `lookup(key)` giving it, or null. */
export function sameOrbitAs(o, lookup) {
  const other = SAME_ORBIT[o.key] ? lookup(SAME_ORBIT[o.key]) : null;
  return other || null;
}

/** The title tag of an orbit page. */
export function orbitPageTitle(o) {
  return `${orbitTitle(o)}, a periodic three-body orbit — ${SITE_NAME}`;
}

/**
 * One paragraph about an orbit: what it is, where it comes from, how it moves
 * and whether it is stable, from the catalogue's numbers.
 */
export function orbitSummary(o) {
  const fam = FAMILIES[o.family];
  const src = fam ? SOURCES[fam.source] : null;
  const masses = massLabel(o.masses);
  const equal = isEqualMass(o.masses);
  const parts = [];
  parts.push(`${orbitTitle(o)} is a periodic orbit of the planar three-body problem: three ${equal ? 'equal masses' : `masses in the ratio ${masses}`} that return to their starting positions and velocities every ${sig(o.T, 5)} time units${src && !src.personal ? `, published by ${src.authors} (${src.year})` : ''}.`);
  if (fam && fam.blurb) parts.push(fam.blurb);
  const stab = typeof o.stab_pub === 'number' ? o.stab_pub : o.stab;
  const stable = isStable(o);
  const stabText = stable
    ? `It is linearly stable${stab >= 0 ? ` (largest Floquet multiplier ${multiplier(stab)})` : ''}, so a small nudge only makes it wobble.`
    : o.stab < 0 && typeof o.stable_pub !== 'boolean' ? ''
    : `It is ${stabilityLabel(o)}${stab >= 0 ? ` (largest Floquet multiplier ${multiplier(stab)})` : ''}, so a small nudge makes it unravel over a few periods.`;
  if (stabText) parts.push(stabText);
  parts.push(`The bodies pass within ${sig(o.rmin, 3)} of each other at a top speed of ${sig(o.vmax, 3)}, line up ${o.syz} times a period, and the computed loop closes to ${exp10(o.closure)}.`);
  return parts.join(' ');
}

// Search engines show about 160 characters of a description; longer ones are
// cut, so every description here is trimmed to that at a word boundary.
const DESCRIPTION_MAX = 158;

function clip(s) {
  return s.length <= DESCRIPTION_MAX ? s : s.slice(0, DESCRIPTION_MAX - 1).replace(/\s+\S*$/, '') + '…';
}

/**
 * `base` followed by whole sentences that fit: from each group of
 * alternatives (longest first), the first one that fits is appended.
 */
function fit(base, groups) {
  let s = clip(base);
  for (const group of groups) {
    const x = group.find((alt) => alt && (s + ' ' + alt).length <= DESCRIPTION_MAX);
    if (x) s += ' ' + x;
  }
  return s;
}

/** The first sentence of a blurb. */
function firstSentence(text) {
  const m = /^(.*?[.!?])(\s|$)/.exec(text || '');
  return m ? m[1] : text || '';
}

/** The home page's description. */
export function homeDescription(count) {
  return clip(`An atlas of ${count.toLocaleString('en-US')} periodic three-body orbits, precomputed to machine precision and animated one period at a time. Explore the map, open any orbit, rank them.`);
}

/** The families index's description. */
export function familiesDescription(count, families) {
  return clip(`The ${count.toLocaleString('en-US')} orbits of the atlas in ${families} families: figure-8 and choreographies, butterflies, moths, Broucke, free-fall and the Li–Liao classes, each shown in full.`);
}

/** The About page's description. */
export function aboutDescription(count) {
  return clip(`How the ${count.toLocaleString('en-US')} periodic three-body orbits in the atlas were computed to machine precision, where they were published, and how ratings and battles work.`);
}

/** A meta description for an orbit page. */
export function orbitDescription(o) {
  const fam = FAMILIES[o.family];
  const src = fam ? SOURCES[fam.source] : null;
  const equal = isEqualMass(o.masses);
  const facts = `a periodic three-body orbit with ${equal ? 'equal masses' : `masses ${massLabel(o.masses)}`}, period ${sig(o.T, 5)}, ${stabilityLabel(o)}`;
  const tails = [['Watch it play, nudge it, rate it.', 'Watch it play.']];
  // With the source when it fits, without it otherwise (the page itself cites it).
  const withSource = `${orbitTitle(o)}: ${facts}${src ? `, from ${src.authors} (${src.year})` : ''}.`;
  if (withSource.length <= DESCRIPTION_MAX) return fit(withSource, tails);
  return fit(`${orbitTitle(o)}: ${facts}.`, tails);
}

/**
 * The URL slug of a family, derived from its label: /family/figure-8,
 * /family/broucke-a. Lower case throughout, because the host lower-cases
 * paths before matching them to files.
 */
export function familySlug(id) {
  const fam = FAMILIES[id];
  if (!fam) return String(id).toLowerCase();
  return fam.label.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[’']/g, '').replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
}

const SLUG_TO_ID = new Map(Object.keys(FAMILIES).map((id) => [familySlug(id), id]));

/** The family id for a URL slug (or an old-style id), or undefined. */
export function familyFromSlug(slug) {
  if (FAMILIES[slug]) return slug;
  return SLUG_TO_ID.get(String(slug).toLowerCase());
}

/** "Figure-8 orbits", "Choreographies", "Broucke A orbits". */
export function familyTitle(id) {
  const fam = FAMILIES[id];
  if (!fam) return id;
  return /(ies|graphies|eights|region|Bestiary|orbits|rosettes|satellites|families|masses|drama)$/i.test(fam.label) ? fam.label : `${fam.label} orbits`;
}

/** The title tag of a family page. */
export function familyPageTitle(id) {
  return `${familyTitle(id)}: periodic three-body orbits — ${SITE_NAME}`;
}

/** One paragraph about a family: size, stability, periods, masses and source. */
export function familySummary(id, orbits) {
  const fam = FAMILIES[id];
  if (!fam) return '';
  const src = SOURCES[fam.source];
  const n = orbits.length;
  const stable = orbits.filter(isStable).length;
  const T = orbits.map((o) => o.T).sort((a, b) => a - b);
  const equal = orbits.every((o) => isEqualMass(o.masses));
  const parts = [];
  parts.push(`${familyTitle(id)} are periodic solutions of the planar three-body problem. The atlas holds ${n} of them${n > 1 ? `, with periods from ${sig(T[0], 4)} to ${sig(T[n - 1], 4)}` : ` (period ${sig(T[0], 4)})`}, ${equal ? 'all with equal masses' : 'for several mass ratios'}; ${stable === n ? (n > 1 ? 'all of them are' : 'it is') : stable === 0 ? 'none is' : `${stable} of them are`} linearly stable.`);
  if (src) parts.push(`They come from ${src.authors} (${src.year}), ${src.title}.`);
  parts.push('Every orbit is precomputed to machine precision and plays one period at a time; open one to watch it, nudge it or rate it.');
  return parts.join(' ');
}

export function familyDescription(id, orbits) {
  const fam = FAMILIES[id];
  const src = fam ? SOURCES[fam.source] : null;
  return fit(`${orbits.length} ${familyTitle(id)}${src ? ` from ${src.authors} (${src.year})` : ''}.`, [[fam ? fam.blurb : '', fam ? firstSentence(fam.blurb) : ''], ['Each plays one period at a time.']]);
}

/** Compares codes so that A2 sorts before A11 and I.B.9 before I.B.10. */
function compareNatural(a, b) {
  const ta = a.split(/(\d+)/);
  const tb = b.split(/(\d+)/);
  for (let i = 0; i < Math.max(ta.length, tb.length); i++) {
    const x = ta[i] ?? '';
    const y = tb[i] ?? '';
    if (x === y) continue;
    const nx = /^\d+$/.test(x);
    const ny = /^\d+$/.test(y);
    if (nx && ny) return Number(x) - Number(y);
    return x < y ? -1 : 1;
  }
  return 0;
}

let catalogue = null;
let byKey = null;
let cataloguePromise = null;

/** Loads the catalogue once and decorates each entry with derived fields. */
export function loadCatalogue() {
  if (catalogue) return Promise.resolve(catalogue);
  if (!cataloguePromise) {
    cataloguePromise = fetchCatalogue().catch((err) => {
      cataloguePromise = null;
      throw err;
    });
  }
  return cataloguePromise;
}

async function fetchCatalogue() {
  const res = await fetch(`${DATA_BASE}/catalogue.json`);
  if (!res.ok) throw new Error('The catalogue could not be loaded.');
  return decorateCatalogue(await res.json());
}

/**
 * Turns the raw catalogue file into the decorated, ordered list the views use,
 * and makes it the current catalogue. Exported so scripts/make-pages.mjs can
 * build the pre-rendered pages from the same names, order and rules.
 */
export function decorateCatalogue(json) {
  // Orbits whose published initial conditions do not produce a periodic orbit at all
  // (or whose closure could not be measured, stored as -1) are kept in data/ for
  // completeness but not shown. scripts/make-*.py apply the same rule.
  const usable = json.orbits.filter((o) => o.closure >= 0 && o.closure <= 0.5);
  const orbits = usable.map((o, index) => ({
    ...o,
    index,
    approx: o.closure > 1e-2 || o.closure < 0,
    name: orbitName(o),
    qualifier: orbitQualifier(o),
    massText: massLabel(o.masses),
    equal: isEqualMass(o.masses),
    familyOrder: FAMILY_ORDER.indexOf(o.family),
    stable: isStable(o),
    search: `${orbitName(o)} ${o.code} ${o.key} ${FAMILIES[o.family]?.label || ''} ${(o.aliases || []).join(' ')}`.toLowerCase(),
  }));
  orbits.sort((a, b) => a.familyOrder - b.familyOrder || compareNatural(a.code, b.code) || a.masses[2] - b.masses[2] || a.masses[1] - b.masses[1] || a.index - b.index);
  orbits.forEach((o, i) => (o.order = i));
  byKey = new Map(orbits.map((o) => [o.key, o]));
  catalogue = { orbits, count: orbits.length, generated: json.generated };
  setDataVersion(json.generated);
  return catalogue;
}

/** URL of an orbit's thumbnail, tagged with the data version. */
export function thumbUrl(key) {
  return dataUrl(`thumbs/${key}.webp`);
}

export function getOrbit(key) {
  return byKey ? byKey.get(key) : undefined;
}

export function allOrbits() {
  return catalogue ? catalogue.orbits : [];
}

/** Bayesian average with a mild prior so a single 5 does not top the board. */
export function ratingScore(ratings, key) {
  const r = ratings && ratings[key];
  if (!r) return 0;
  const [count, sum] = r;
  if (!count) return 0;
  const prior = ratings.__mean ?? 3.6;
  const weight = 4;
  return (prior * weight + sum) / (weight + count);
}

// ---------------------------------------------------------------------------
// Map layout (data/layout.json) and sprite index
// ---------------------------------------------------------------------------

let assets = null;
let assetsPromise = null;

/** Loads the map layout and the sprite index once. */
export function loadAtlasAssets() {
  if (assets) return Promise.resolve(assets);
  if (assetsPromise) return assetsPromise;
  assetsPromise = Promise.all([
    fetch(`${DATA_BASE}/layout.json`).then((r) => {
      if (!r.ok) throw new Error('The map layout could not be loaded.');
      return r.json();
    }),
    fetch(`${DATA_BASE}/sprites/index.json`).then((r) => {
      if (!r.ok) throw new Error('The sprite index could not be loaded.');
      return r.json();
    }),
  ]).then(([layout, sprites]) => setAtlasAssets(layout, sprites));
  return assetsPromise;
}

/** Installs the map layout and sprite index (from a fetch, or from files in Node). */
export function setAtlasAssets(layout, sprites) {
  assets = { layout, sprites, order: computeSpatialOrder(layout) };
  return assets;
}

export function atlasAssets() {
  return assets;
}

/**
 * Reading order across the map: island by island in family order, rows
 * alternating direction so consecutive orbits are neighbours.
 */
function computeSpatialOrder(layout) {
  const byFamily = new Map();
  for (const [key, [cx, cy]] of Object.entries(layout.orbits)) {
    const o = getOrbit(key);
    if (!o) continue;
    if (!byFamily.has(o.family)) byFamily.set(o.family, []);
    byFamily.get(o.family).push({ key, cx, cy });
  }
  const order = [];
  for (const fam of Object.keys(FAMILIES)) {
    const items = byFamily.get(fam) || [];
    const rows = new Map();
    for (const it of items) {
      if (!rows.has(it.cy)) rows.set(it.cy, []);
      rows.get(it.cy).push(it);
    }
    [...rows.keys()].sort((a, b) => a - b).forEach((y, i) => {
      const row = rows.get(y).sort((a, b) => a.cx - b.cx);
      if (i % 2) row.reverse();
      for (const it of row) order.push(it.key);
    });
  }
  return order;
}

/** The orbits closest to `key` on the map, nearest first. */
export function spatialNeighbours(key, n = 6) {
  if (!assets) return [];
  const cell = assets.layout.orbits[key];
  if (!cell) return [];
  const out = [];
  for (const [k, [cx, cy]] of Object.entries(assets.layout.orbits)) {
    if (k === key) continue;
    const d = (cx - cell[0]) ** 2 + (cy - cell[1]) ** 2;
    if (d <= 8) out.push({ k, d });
  }
  out.sort((a, b) => a.d - b.d);
  return out.slice(0, n).map((x) => getOrbit(x.k)).filter(Boolean);
}
