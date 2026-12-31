// Scores a recording and draws its picture away from the page, so the page never freezes.
import { biggestDifference, closest, fingerprint, logMel } from "./detector.js";

onmessage = async ({ data: { audio, model, limit, filters, percentile }, ports: [reply] }) => {
  const frames = logMel(audio, filters);
  const clip = fingerprint(frames, percentile);
  const { score, normal } = closest(clip, model);
  const difference = biggestDifference(clip, normal, model.spread);
  const gaps = Array.from(clip, (x, i) => (x - normal[i]) / model.spread[i]);
  reply.postMessage({ clip, normal: normal.slice(), gaps, strangeness: score / limit, ...difference, picture: await paint(frames) });
};

// From quiet to loud: the black of the plate, then the gold of the sand
const COLOURS = [[12, 9, 10], [38, 28, 24], [112, 76, 40], [214, 164, 78], [255, 240, 204]];

/** Draw loudness over time as a picture, with low tones at the bottom. */
function paint(frames) {
  const bands = frames[0].length;
  const canvas = new OffscreenCanvas(frames.length, bands);
  const context = canvas.getContext("2d");
  const image = context.createImageData(frames.length, bands);
  const sorted = new Float64Array(frames.length * bands);
  frames.forEach((frame, x) => sorted.set(frame, x * bands));
  sorted.sort();
  const low = sorted[Math.floor(sorted.length * 0.02)];
  const high = sorted[Math.floor(sorted.length * 0.998)];
  frames.forEach((frame, x) =>
    frame.forEach((db, band) => {
      const place = Math.min(Math.max((db - low) / (high - low || 1), 0), 0.9999) * (COLOURS.length - 1);
      const [from, to] = [COLOURS[Math.floor(place)], COLOURS[Math.floor(place) + 1]];
      const at = 4 * ((bands - 1 - band) * frames.length + x);
      for (let c = 0; c < 3; c++) image.data[at + c] = from[c] + (to[c] - from[c]) * (place % 1);
      image.data[at + 3] = 255;
    }),
  );
  context.putImageData(image, 0, 0);
  return canvas.convertToBlob();
}
