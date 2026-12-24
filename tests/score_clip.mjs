// Used by test_site.py: score raw 16 kHz samples with the website's detector.
import { readFileSync } from "node:fs";
import { biggestDifference, closest, fingerprint, logMel, readModel } from "../site/detector.js";

const floats = (file) => { const b = readFileSync(file); return b.buffer.slice(b.byteOffset, b.byteOffset + b.length); };
const data = new URL("../site/data/", import.meta.url);
const info = JSON.parse(readFileSync(new URL("model.json", data)));
const results = process.argv.slice(2).map((arg) => {
  const [machine, file] = arg.split("=");
  const model = readModel(floats(new URL(`${machine}.bin`, data)));
  const clip = fingerprint(logMel(new Float32Array(floats(file)), info.filters), info.bursty.includes(machine.split("-")[0]));
  const { score, normal } = closest(clip, model);
  const { start, end, louder } = biggestDifference(clip, normal, model.spread);
  return [score / info.machines[machine].limit, info.edges[start], info.edges[end + 1], louder];
});
console.log(JSON.stringify(results));
