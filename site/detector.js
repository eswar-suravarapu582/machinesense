// The Python detector (machinesense/features.py and detectors.py), rewritten for the browser.
// tests/test_site.py checks that both give the same scores.

export const RATE = 16000;
export const PIECE = 10 * RATE; // the length of every recording the detector learned from
export const PIECES = 6;
const FFT = 1024;
const HOP = 512;
const HANN = Float64Array.from({ length: FFT }, (_, i) => 0.5 - 0.5 * Math.cos((2 * Math.PI * i) / FFT));
// The turns of the FFT, worked out once because every frame needs them
const COS = Float64Array.from({ length: FFT / 2 }, (_, k) => Math.cos((-2 * Math.PI * k) / FFT));
const SIN = Float64Array.from({ length: FFT / 2 }, (_, k) => Math.sin((-2 * Math.PI * k) / FFT));

/** In-place FFT of one frame (FFT samples). */
function fft(re, im) {
  const n = FFT;
  for (let i = 1, j = 0; i < n; i++) {
    let bit = n >> 1;
    for (; j & bit; bit >>= 1) j ^= bit;
    j ^= bit;
    if (i < j) {
      [re[i], re[j]] = [re[j], re[i]];
      [im[i], im[j]] = [im[j], im[i]];
    }
  }
  for (let size = 2; size <= n; size *= 2) {
    const half = size / 2;
    for (let k = 0; k < half; k++) {
      const cos = COS[(k * n) / size];
      const sin = SIN[(k * n) / size];
      for (let a = k; a < n; a += size) {
        const b = a + half;
        const x = re[b] * cos - im[b] * sin;
        const y = re[b] * sin + im[b] * cos;
        re[b] = re[a] - x;
        im[b] = im[a] - y;
        re[a] += x;
        im[a] += y;
      }
    }
  }
}

/** Loudness in dB of each tone band over time: one array of 128 per frame. */
export function logMel(audio, filters) {
  const frames = 1 + Math.floor(audio.length / HOP);
  const re = new Float64Array(FFT);
  const im = new Float64Array(FFT);
  return Array.from({ length: frames }, (_, f) => {
    const start = f * HOP - FFT / 2;
    for (let i = 0; i < FFT; i++) re[i] = (audio[start + i] ?? 0) * HANN[i];
    im.fill(0);
    fft(re, im);
    return Float64Array.from(filters, (filter) => {
      let power = 0; // a filter is [first bin, weight, weight, ...]
      for (let i = 1, bin = filter[0]; i < filter.length; i++, bin++) power += filter[i] * (re[bin] ** 2 + im[bin] ** 2);
      return 10 * Math.log10(Math.max(power, 1e-10));
    });
  });
}

/** One loudness per band: the average, or this percentile for machines that move in bursts. */
export function fingerprint(frames, percentile) {
  return Float64Array.from(frames[0], (_, band) => {
    const values = Float64Array.from(frames, (frame) => frame[band]);
    if (!percentile) return values.reduce((a, b) => a + b) / values.length;
    values.sort();
    const at = (percentile / 100) * (values.length - 1);
    const low = Math.floor(at);
    return values[low] + (at - low) * ((values[low + 1] ?? values[low]) - values[low]);
  });
}

/** Split a model file into normal fingerprints, band spreads and clip spacings. */
export function readModel(buffer, bands = 128) {
  const all = new Float32Array(buffer);
  const count = (all.length - bands) / (bands + 1);
  return {
    count,
    normal: all.subarray(0, count * bands),
    spread: all.subarray(count * bands, (count + 1) * bands),
    spacing: all.subarray((count + 1) * bands),
  };
}

/** Score a clip by its distance to the most similar normal clip. */
export function closest(clip, { count, normal, spread, spacing }) {
  let best = Infinity;
  let match = 0;
  for (let n = 0; n < count; n++) {
    let sum = 0;
    for (let b = 0; b < clip.length; b++) sum += ((clip[b] - normal[n * clip.length + b]) / spread[b]) ** 2;
    if (sum < best) [best, match] = [sum, n];
  }
  return {
    score: Math.sqrt(best) / spacing[match],
    normal: normal.subarray(match * clip.length, (match + 1) * clip.length),
  };
}

/** The part of a recording that counts: up to six whole pieces of 10 seconds, or all of a shorter one. */
export const usable = (length) => (length < PIECE ? length : PIECE * Math.min(Math.floor(length / PIECE), PIECES));

/** Score each 10 seconds by itself, then average the scores, the clips and their closest normal clips. */
export function judge(audio, model, filters, percentile) {
  const pieces = [];
  for (let start = 0; start < usable(audio.length); start += PIECE) {
    const frames = logMel(audio.subarray(start, start + PIECE), filters);
    const clip = fingerprint(frames, percentile);
    pieces.push({ frames, clip, ...closest(clip, model) });
  }
  const average = (values) => values.reduce((a, b) => a + b) / values.length;
  const bands = (key) => pieces[0].clip.map((_, band) => average(pieces.map((piece) => piece[key][band])));
  return {
    pieces: pieces.length,
    frames: pieces.flatMap((piece) => piece.frames),
    clip: bands("clip"),
    normal: bands("normal"),
    score: average(pieces.map((piece) => piece.score)),
  };
}

/** The 16 neighbouring bands where the clip differs most from its closest normal clip,
 *  and how many dB louder the tone that stands out most is. */
export function biggestDifference(clip, normal, spread, width = 16) {
  const unusual = clip.map((x, b) => ((x - normal[b]) / spread[b]) ** 2);
  let best = -1;
  let start = 0;
  for (let s = 0; s + width <= clip.length; s++) {
    const sum = unusual.subarray(s, s + width).reduce((a, b) => a + b);
    if (sum > best) [best, start] = [sum, s];
  }
  const inside = unusual.subarray(start, start + width);
  const peak = start + inside.indexOf(Math.max(...inside));
  return { start, end: start + width, louder: clip[peak] - normal[peak] };
}
