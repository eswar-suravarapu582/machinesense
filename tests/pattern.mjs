// A usual sound must draw a symmetrical crest, and a stranger one a less symmetrical crest.
import assert from "node:assert";
import { SIZE, pattern } from "../site/pattern.js";

const tones = Array.from({ length: 128 }, (_, i) => 60 + 12 * Math.sin(i / 3) + (i * 37) % 11);
const gaps = tones.map((_, i) => Math.cos(i / 5) * 2);

function lopsidedness(strangeness) {
  const field = pattern(tones, gaps, strangeness);
  assert(field.every(Number.isFinite));
  let most = 0;
  for (let y = 0; y < SIZE; y++) {
    for (let x = 0; x < SIZE; x++) {
      most = Math.max(most, Math.abs(field[4 * (y * SIZE + x)] - field[4 * (y * SIZE + SIZE - 1 - x)]));
    }
  }
  return most;
}

assert(lopsidedness(0) < 1e-4);
const [slight, clear, strong] = [0.5, 1, 2].map(lopsidedness);
assert(0 < slight && slight < clear && clear < strong, `${slight}, ${clear}, ${strong}`);
