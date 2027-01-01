// Turns a sound into the pattern sand would make on a vibrating steel plate (a Chladni figure).
// The machine's usual tones drive bends that are the same on every side, so a healthy sound makes
// a symmetrical crest. What is new in a recording drives lopsided bends, which break the crest.

export const SIZE = 128;
const GROUPS = 16; // of 8 tones each

const pairs = [];
for (let n = 1; n <= 10; n++) for (let m = 0; m <= n; m++) pairs.push([n, m]);
pairs.sort((a, b) => a[0] ** 2 + a[1] ** 2 - b[0] ** 2 - b[1] ** 2);
// Low tones get the simplest bends, as on a real plate
const EVEN = pairs.filter(([n, m]) => n % 2 === 0 && m % 2 === 0).slice(0, GROUPS);
const LOPSIDED = pairs.filter(([n, m]) => n % 2 || m % 2).slice(0, GROUPS);

const COS = Array.from({ length: 11 }, (_, n) =>
  Float32Array.from({ length: SIZE }, (_, i) => Math.cos((n * Math.PI * (i + 0.5)) / SIZE)),
);

const grouped = (tones) => Array.from({ length: GROUPS }, (_, g) => tones.slice(8 * g, 8 * g + 8).reduce((a, b) => a + b) / 8);
const scaled = (values, to) => {
  const size = Math.hypot(...values) || 1;
  return values.map((x) => (to * x) / size);
};

/** Remember what `make` returned for each list of tones, because the same plates are drawn again and again. */
function once(make) {
  const made = new WeakMap();
  return (tones) => made.get(tones) ?? made.set(tones, make(tones)).get(tones);
}

/** Add up bends. Each is [strength, across, down], with one number per point of the plate's side. */
function bend(bends) {
  const height = new Float32Array(SIZE * SIZE);
  for (const [strength, across, down] of bends) {
    for (let y = 0, at = 0; y < SIZE; y++) {
      const here = strength * down[y];
      for (let x = 0; x < SIZE; x++, at++) height[at] += across[x] * here;
    }
  }
  return height;
}

/** The even shapes of a machine's usual sound. */
const evenBends = once((usual) => {
  const loud = grouped(usual);
  const own = loud.map((x, g) => {
    const near = loud.slice(Math.max(0, g - 2), g + 3);
    return x - near.reduce((a, b) => a + b) / near.length;
  });
  return bend(
    scaled(own, 1).flatMap((strength, g) => {
      const [a, b] = EVEN[g].map((n) => COS[n]);
      return [[strength, a, b], [strength, b, a]];
    }),
  );
});

/** The uneven shapes of what is new in a recording, at strength 1. */
const newBends = once((gaps) =>
  bend(
    scaled(grouped(gaps), 1).map((strength, g) => {
      const [c, d] = (g % 2 ? LOPSIDED[g] : LOPSIDED[g].toReversed()).map((n) => COS[n]);
      return [1.4 * strength, c, d];
    }),
  ),
);

/** The plate's movement at SIZE × SIZE points, four numbers each: height, slope across, slope down, and how new it is.
 *  `strangeness` is the detector's score (1 = alarm limit), so the crest breaks only as much as the score says. */
export function pattern(usual, gaps, strangeness) {
  const even = evenBends(usual);
  const uneven = newBends(gaps);
  const push = 0.4 * Math.min(strangeness, 2) ** 2;
  const height = new Float32Array(SIZE * SIZE);
  let power = 0;
  for (let i = 0; i < height.length; i++) {
    height[i] = even[i] + push * uneven[i];
    power += height[i] ** 2;
  }
  const scale = Math.sqrt(height.length / power);
  const out = new Float32Array(4 * SIZE * SIZE);
  for (let y = 0, i = 0; y < SIZE; y++) {
    for (let x = 0; x < SIZE; x++, i++) {
      out[4 * i] = height[i] * scale;
      out[4 * i + 1] = (height[x < SIZE - 1 ? i + 1 : i] - height[x ? i - 1 : i]) * scale;
      out[4 * i + 2] = (height[y < SIZE - 1 ? i + SIZE : i] - height[y ? i - SIZE : i]) * scale;
      out[4 * i + 3] = strangeness > 1 ? Math.abs(push * uneven[i]) * scale : 0;
    }
  }
  return out;
}

/** Sand that hasn't gathered anywhere yet. */
export const loose = () => new Float32Array(4 * SIZE * SIZE).map((_, i) => (i % 4 ? 0 : 1));

/** Draw a pattern flat on a small canvas. The colours are [steel, sand, alarm], each [red, green, blue]. */
export function drawFlat(canvas, field, [steel, sand, alarm]) {
  canvas.width = canvas.height = SIZE;
  const context = canvas.getContext("2d");
  const image = context.createImageData(SIZE, SIZE);
  const { data } = image;
  for (let i = 0; i < SIZE * SIZE; i++) {
    const height = Math.abs(field[4 * i]);
    const line = height > 0.5 ? 0 : Math.exp(-((height / 0.17) ** 2)); // most of the plate is bare steel
    const fresh = Math.min(Math.max((field[4 * i + 3] - 0.12) / 0.38, 0), 1);
    for (let c = 0; c < 3; c++) data[4 * i + c] = steel[c] + (sand[c] + (alarm[c] - sand[c]) * fresh - steel[c]) * line;
    data[4 * i + 3] = 255;
  }
  context.putImageData(image, 0, 0);
}
