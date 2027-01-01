// The steel plate and its sand, drawn with WebGL 2. The graphics card moves every grain:
// a grain hops while the plate moves under it, and rests where the plate stays still.
import { SIZE } from "./pattern.js";

const DISTANCE = 5.2; // from the eye to the plate, whose sides are 2 long
const STEP = 1 / 60;
const LAYERS = 9; // of the plate's edge
// Pixels per CSS pixel, the share of the grains, and the frames per second below which the next step
// is used. Phones that save battery draw 30, so the last step is only for those that can't even do that
const QUALITY = [[2, 1, 40], [1.5, 0.7, 28], [1, 0.45, 0]];
// Where the page is one column (the same condition as in style.css), the plate scrolls with the text
const COLUMN = "screen and (max-width: 34rem), screen and (max-aspect-ratio: 1)";

const COMMON = `#version 300 es
precision highp float;
uniform sampler2D field;
uniform vec2 screen;
uniform vec4 view; // centre across, centre down, focal length, distance
uniform vec4 turn; // cos and sin of the tilt, cos and sin of the spin
vec3 turned(vec3 p) {
  vec2 q = vec2(p.x * turn.z - p.y * turn.w, p.x * turn.w + p.y * turn.z);
  return vec3(q.x, q.y * turn.x - p.z * turn.y, q.y * turn.y + p.z * turn.x);
}
vec4 seen(vec3 q) {
  float w = view.w - q.z;
  vec2 pixel = view.xy + view.z * q.xy / w;
  return vec4((pixel / screen * 2.0 - 1.0) * vec2(1, -1) * w, 0, w);
}`;

const MOVE = `${COMMON}
in vec3 place;
in vec3 speed;
uniform float shake, dance;
uniform uint turnNumber;
uniform vec3 finger; // where it touches the plate, and how hard
out vec3 newPlace;
out vec3 newSpeed;

uint state;
float random() {
  state = state * 747796405u + 2891336453u;
  uint word = ((state >> ((state >> 28u) + 4u)) ^ state) * 277803737u;
  return float((word >> 22u) ^ word) / 4294967295.0;
}
void main() {
  vec3 p = place, v = speed;
  state = uint(gl_VertexID) * 1973u;
  float own = random();
  state += turnNumber * 26699u;
  random();

  if (p.z <= 0.0) {
    v = vec3(0);
    vec4 f = texture(field, p.xy * 0.5 + 0.5);
    float off = max(abs(f.x) - 0.02 - 0.2 * own * own * own, 0.0);
    float push = shake * min(1.6 * off + 0.3 * step(0.0001, off), 1.0) + dance * random() * 0.3;
    if (push > 0.015 && random() < 0.5) {
      vec2 slope = f.yz * ${(SIZE / 4).toFixed(1)};
      vec2 home = -f.x * slope / max(dot(slope, slope), 0.02);
      home *= min(1.0, 0.28 / max(length(home), 0.0001));
      float angle = 6.2832 * random();
      v.z = sqrt(push) * (0.45 + 0.75 * random());
      float air = 2.0 * v.z / 6.0;
      v.xy = (home * random() * step(0.0001, off) + vec2(cos(angle), sin(angle)) * (0.012 + 0.09 * off * random())) / air;
    }
  }
  vec2 away = p.xy - finger.xy;
  float near = finger.z * smoothstep(0.17, 0.0, length(away));
  if (near > 0.02) v += vec3(normalize(away + 0.0001) * near * (0.3 + 0.6 * random()), near * random() * 1.1);

  v.z -= 6.0 * ${STEP};
  p += v * ${STEP};
  if (abs(p.x) > 0.975) { p.x = clamp(p.x, -0.975, 0.975); v.x *= -0.4; }
  if (abs(p.y) > 0.975) { p.y = clamp(p.y, -0.975, 0.975); v.y *= -0.4; }
  float middle = length(p.xy); // the bolt
  if (middle < 0.042) p.xy *= 0.042 / max(middle, 0.001);
  p.z = max(p.z, 0.0);
  newPlace = p;
  newSpeed = v;
}`;

const GRAIN = `${COMMON}
in vec3 place;
uniform float size, shadow;
uniform vec3 sand, alarm;
out vec4 colour;
void main() {
  uint id = uint(gl_VertexID) * 2654435769u;
  float own = float(id >> 16u) / 65535.0;
  vec4 f = texture(field, place.xy * 0.5 + 0.5);
  vec3 p = place;
  p.z += 0.02 * own * smoothstep(0.16, 0.0, abs(f.x)); // a small heap along each line
  if (shadow > 0.0) p = vec3(place.xy + vec2(0.35, 0.5) * p.z + 0.004, 0);
  gl_Position = seen(turned(p));
  gl_PointSize = size * (0.75 + 0.6 * own) * view.w / gl_Position.w;
  vec3 lit = mix(sand, alarm, smoothstep(0.12, 0.5, f.w)) * (0.72 + 0.6 * fract(own * 7.0)); // some grains catch more light, like metal powder
  colour = shadow > 0.0 ? vec4(0, 0, 0, shadow) : vec4(lit, 1);
}`;

const GRAIN_COLOUR = `#version 300 es
precision mediump float;
in vec4 colour;
uniform float amount;
out vec4 pixel;
void main() {
  float r = length(gl_PointCoord - 0.5);
  float a = colour.a * amount * smoothstep(0.5, 0.36, r);
  pixel = vec4(colour.rgb * (1.12 - 0.36 * gl_PointCoord.y), 1) * a;
}`;

const SLAB = `${COMMON}
in vec2 corner;
uniform vec2 layer; // how far below the top it is, and how much larger than the plate
out vec2 at;
out vec3 eye;
void main() {
  at = corner * (1.0 + layer.y);
  eye = turned(vec3(at, -layer.x));
  gl_Position = seen(eye);
}`;

const SLAB_COLOUR = `${COMMON}
in vec2 at;
in vec3 eye;
uniform vec2 layer;
uniform vec3 steel, room;
uniform float ripple, amount;
out vec4 pixel;
float box(vec2 p, float half_, float r) {
  vec2 d = abs(p) - half_ + r;
  return length(max(d, 0.0)) + min(max(d.x, d.y), 0.0) - r;
}
void main() {
  float edge = box(at, 1.0, 0.07);
  if (layer.y > 0.0) { // the shadow on the room
    float a = 0.34 * smoothstep(layer.y * 0.95, -layer.y, edge);
    pixel = vec4(vec3(0.08, 0.07, 0.09) * a, a);
    return;
  }
  float inside = clamp(0.5 - edge / fwidth(edge), 0.0, 1.0);
  if (layer.x > 0.0) {
    pixel = vec4(mix(steel * 0.42, room, 0.1 + 0.12 * step(0.9, layer.x / 0.07)), 1) * inside;
    return;
  }
  vec4 f = texture(field, at * 0.5 + 0.5);
  vec3 normal = normalize(turned(vec3(-f.yz * ripple, 1)));
  vec3 toEye = normalize(vec3(0, 0, view.w) - eye);
  vec3 bounce = reflect(-toEye, normal);
  float window = smoothstep(0.16, 0.3, bounce.x + 0.25 * bounce.y + 0.35) * smoothstep(0.74, 0.55, bounce.x + 0.25 * bounce.y + 0.35);
  float rim = pow(1.0 - max(dot(normal, toEye), 0.0), 3.0);
  vec3 lit = steel * (0.86 + 0.22 * normal.z - 0.12 * at.y);
  lit = mix(lit, room, amount * (0.13 * window + 0.55 * rim));
  lit += amount * 0.14 * smoothstep(-0.03, -0.004, edge); // a polished edge
  float middle = length(at);
  float bolt = amount * smoothstep(0.036, 0.034, middle);
  float slot = smoothstep(0.004, 0.006, abs(at.x + at.y * 0.4));
  lit *= 1.0 - 0.45 * amount * smoothstep(0.07, 0.03, middle);
  lit = mix(lit, vec3(0.78, 0.82, 0.9) * (0.75 + 6.0 * (at.x - at.y)) * mix(0.35, 1.0, slot), bolt);
  pixel = vec4(mix(steel, lit, amount), 1) * inside; // plain steel once it fills the screen, to match the page
}`;

const NOTHING = `#version 300 es
precision mediump float;
out vec4 pixel;
void main() { pixel = vec4(0); }`;

/** Ask the graphics card to compile a program. This returns before it is finished. */
function compile(gl, vertex, fragment, outputs) {
  const program = gl.createProgram();
  for (const [type, source] of [[gl.VERTEX_SHADER, vertex], [gl.FRAGMENT_SHADER, fragment]]) {
    const shader = gl.createShader(type);
    gl.shaderSource(shader, source);
    gl.compileShader(shader);
    gl.attachShader(program, shader);
  }
  gl.bindAttribLocation(program, 0, vertex === SLAB ? "corner" : "place");
  if (outputs) gl.bindAttribLocation(program, 1, "speed");
  if (outputs) gl.transformFeedbackVaryings(program, outputs, gl.INTERLEAVED_ATTRIBS);
  gl.linkProgram(program);
  return program;
}

function finish(gl, program) {
  if (!gl.getProgramParameter(program, gl.LINK_STATUS)) {
    throw new Error([...gl.getAttachedShaders(program).map((s) => gl.getShaderInfoLog(s)), gl.getProgramInfoLog(program)].join("\n"));
  }
  const places = {};
  for (let i = 0; i < gl.getProgramParameter(program, gl.ACTIVE_UNIFORMS); i++) {
    const { name } = gl.getActiveUniform(program, i);
    places[name] = gl.getUniformLocation(program, name);
  }
  return { program, places };
}

const ease = (x) => x * x * (3 - 2 * x);
const clamp = (x) => Math.min(Math.max(x, 0), 1);
const mix = (a, b, x) => a + (b - a) * x;
const channels = (css) => css.match(/[\d.]+/g).slice(0, 3).map((x) => x / 255);

/** Draw the plate on `canvas`. It moves between the page's `.stage` boxes as the visitor scrolls,
 *  and fills the screen before `floor` arrives. On a phone it sits in the stage instead, so scrolling
 *  moves it without drawing anything. Returns nothing if the browser can't draw it. */
export async function startPlate(canvas, stages, floor) {
  const gl = canvas.getContext("webgl2", { antialias: false, powerPreference: "low-power" });
  if (!gl) return null;
  const still = matchMedia("(prefers-reduced-motion: reduce)");
  const column = matchMedia(COLUMN);
  const home = canvas.parentNode;
  const count = innerWidth < 700 ? 42_000 : 90_000;

  const programs = [compile(gl, MOVE, NOTHING, ["newPlace", "newSpeed"]), compile(gl, GRAIN, GRAIN_COLOUR), compile(gl, SLAB, SLAB_COLOUR)];
  // Asking for the result too early would freeze the page until the graphics card is done
  const done = gl.getExtension("KHR_parallel_shader_compile")?.COMPLETION_STATUS_KHR;
  while (done && programs.some((program) => !gl.getProgramParameter(program, done))) await new Promise((resolve) => setTimeout(resolve, 16));
  const [move, grain, slab] = programs.map((program) => finish(gl, program));

  // Two copies of the sand: each step reads one and writes the other
  const start = new Float32Array(6 * count);
  for (let i = 0; i < count; i++) start.set([1.95 * Math.random() - 0.975, 1.95 * Math.random() - 0.975], 6 * i);
  const copies = [0, 1].map(() => {
    const buffer = gl.createBuffer();
    const layout = gl.createVertexArray();
    gl.bindVertexArray(layout);
    gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
    gl.bufferData(gl.ARRAY_BUFFER, start, gl.DYNAMIC_COPY);
    for (const i of [0, 1]) {
      gl.enableVertexAttribArray(i);
      gl.vertexAttribPointer(i, 3, gl.FLOAT, false, 24, 12 * i);
    }
    return { buffer, layout };
  });
  const shape = (corners) => {
    const layout = gl.createVertexArray();
    gl.bindVertexArray(layout);
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(corners.flat()), gl.STATIC_DRAW);
    gl.enableVertexAttribArray(0);
    gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
    return { layout, points: corners.length };
  };
  // A little larger than the plate, so the smooth edge has room
  const square = shape([[-1.01, -1.01], [1.01, -1.01], [-1.01, 1.01], [1.01, 1.01]]);
  // The top hides the middle of the layers below, so only their rim is drawn
  const rim = shape([[-1, -1], [1, -1], [1, 1], [-1, 1], [-1, -1]].flatMap(([x, y]) => [[1.01 * x, 1.01 * y], [0.8 * x, 0.8 * y]]));
  gl.bindBuffer(gl.ARRAY_BUFFER, null);

  gl.bindTexture(gl.TEXTURE_2D, gl.createTexture());
  gl.texStorage2D(gl.TEXTURE_2D, 1, gl.RGBA16F, SIZE, SIZE);
  for (const side of [gl.TEXTURE_WRAP_S, gl.TEXTURE_WRAP_T]) gl.texParameteri(gl.TEXTURE_2D, side, gl.CLAMP_TO_EDGE);
  gl.enable(gl.BLEND);
  gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);

  const styles = getComputedStyle(canvas);
  const paint = { steel: channels(styles.getPropertyValue("--steel-rgb")), sand: channels(styles.getPropertyValue("--sand-rgb")), alarm: channels(styles.getPropertyValue("--alarm-rgb")), room: channels(getComputedStyle(document.body).backgroundColor) };

  let shake = 1; // how hard the plate is moving
  let level = () => 0; // how loud the recording is now
  let turnNumber = 0;
  let quiet = 0; // seconds since anything moved
  let running = false;
  let before = 0;
  const finger = [0, 0, 0];
  const lean = [0, 0]; // the plate leans a little towards the pointer
  const wanted = [0, 0];
  const weights = stages.map(() => 0);
  let dive = 0;
  let pose;
  let onScreen = true;
  let stale = true; // the picture on the screen is out of date
  let quality = 0;
  let late = 0; // how many more frames were late than in time

  /** Put the canvas into the stage on the screen, or behind the whole page if that has two columns. */
  function settle(shown) {
    const place = column.matches ? stages[shown.indexOf(Math.max(...shown))] : home;
    onScreen = !column.matches || shown.some((x) => x > 0);
    if (!onScreen || canvas.parentNode === place) return;
    place.prepend(canvas);
    stale = true;
  }

  /** Work out where the plate belongs. Returns whether it moved. */
  function aim(seconds) {
    const boxes = stages.map((stage) => stage.getBoundingClientRect());
    const shown = boxes.map((box) => (box.width ? clamp((Math.min(box.bottom, innerHeight) - Math.max(box.top, 0)) / Math.min(box.height, innerHeight)) : 0));
    settle(shown);
    const width = canvas.clientWidth;
    const height = canvas.clientHeight;
    const corner = canvas.getBoundingClientRect();
    const follow = seconds ? 1 - Math.exp(-9 * seconds) : 1;
    let moved = 0;
    const towards = (from, to) => {
      const next = Math.abs(to - from) < 0.0005 ? to : mix(from, to, follow);
      moved = Math.max(moved, Math.abs(next - from));
      return next;
    };
    stages.forEach((stage, i) => (weights[i] = column.matches ? Number(stage === canvas.parentNode) : towards(weights[i], shown[i] ** 2)));
    const total = weights.reduce((a, b) => a + b);
    // With no stage on screen, the plate stays with the nearest one
    const nearest = boxes.reduce((best, box, i) => (box.width && Math.abs(box.top) < Math.abs(boxes[best].top) ? i : best), 0);
    const goal = { x: 0, y: 0, size: 0, tilt: 0, spin: 0 };
    boxes.forEach((box, i) => {
      const share = total > 0.001 ? weights[i] / total : Number(i === nearest);
      const { size, tilt, spin } = stages[i].dataset;
      const side = size * Math.min(box.width / 1.35, box.height / 0.95); // turned, it is wider than its side
      goal.x += share * (box.left - corner.left + box.width / 2);
      goal.y += share * (box.top - corner.top + box.height / 2 - 0.08 * side * Math.sin((tilt * Math.PI) / 180)); // the near corner looks larger
      goal.size += share * side;
      goal.tilt += share * tilt;
      goal.spin += share * spin;
    });
    dive = column.matches ? 0 : towards(dive, clamp((1.88 * height - floor.getBoundingClientRect().top) / (0.7 * height)));
    for (const i of [0, 1]) lean[i] = towards(lean[i], wanted[i]);
    const into = ease(dive);
    const radians = Math.PI / 180;
    const last = pose;
    pose = {
      x: mix(goal.x, width / 2, into),
      y: mix(goal.y, height / 2, into),
      size: goal.size * (2.3 * Math.max(width, height) / Math.max(goal.size, 1)) ** into,
      tilt: (goal.tilt + 5 * lean[1]) * (1 - into) * radians,
      spin: (goal.spin + 7 * lean[0]) * (1 - into) * radians,
    };
    return moved > 0 || !last || ["x", "y", "size"].some((key) => Math.abs(pose[key] - last[key]) > 0.01);
  }

  function use({ program, places }) {
    gl.useProgram(program);
    const { x, y, size, tilt, spin } = pose;
    gl.uniform2f(places.screen, canvas.clientWidth, canvas.clientHeight);
    gl.uniform4f(places.view, x, y, (size / 2) * DISTANCE, DISTANCE);
    gl.uniform4f(places.turn, Math.cos(tilt), Math.sin(tilt), Math.cos(spin), Math.sin(spin));
    return places;
  }

  const grains = () => Math.round(count * QUALITY[quality][1]);

  function moveSand(loud) {
    const places = use(move);
    gl.uniform1f(places.shake, Math.max(shake, loud ? 0.2 + 0.6 * loud : 0));
    gl.uniform1f(places.dance, loud);
    gl.uniform1ui(places.turnNumber, ++turnNumber);
    gl.uniform3f(places.finger, ...finger);
    gl.bindVertexArray(copies[0].layout);
    gl.bindBufferBase(gl.TRANSFORM_FEEDBACK_BUFFER, 0, copies[1].buffer);
    gl.enable(gl.RASTERIZER_DISCARD);
    gl.beginTransformFeedback(gl.POINTS);
    gl.drawArrays(gl.POINTS, 0, grains());
    gl.endTransformFeedback();
    gl.disable(gl.RASTERIZER_DISCARD);
    gl.bindBufferBase(gl.TRANSFORM_FEEDBACK_BUFFER, 0, null);
    copies.reverse();
    finger[2] = 0;
    shake = shake < 0.02 ? 0 : shake * Math.exp(-STEP / 1.1);
  }

  function draw(loud) {
    const scale = Math.min(devicePixelRatio, QUALITY[quality][0]);
    const width = Math.round(canvas.clientWidth * scale);
    const height = Math.round(canvas.clientHeight * scale);
    if (canvas.width !== width || canvas.height !== height) Object.assign(canvas, { width, height });
    gl.viewport(0, 0, width, height);
    gl.clear(gl.COLOR_BUFFER_BIT);
    const amount = 1 - ease(clamp(1.6 * dive - 0.6));

    let places = use(slab);
    gl.uniform3f(places.steel, ...paint.steel);
    gl.uniform3f(places.room, ...paint.room);
    gl.uniform1f(places.ripple, 1.6 * Math.max(0.5 * shake, loud) * Math.sin(turnNumber * 1.9));
    gl.uniform1f(places.amount, amount);
    const slice = ({ layout, points }, depth, larger) => {
      gl.bindVertexArray(layout);
      gl.uniform2f(places.layer, depth, larger);
      gl.drawArrays(gl.TRIANGLE_STRIP, 0, points);
    };
    if (dive < 1) {
      slice(square, 0.42, 0.22);
      for (let i = LAYERS; i > 0; i--) slice(rim, (0.07 * i) / LAYERS, 0);
    }
    slice(square, 0, 0);

    if (amount > 0) {
      places = use(grain);
      gl.bindVertexArray(copies[0].layout);
      gl.uniform3f(places.sand, ...paint.sand);
      gl.uniform3f(places.alarm, ...paint.alarm);
      gl.uniform1f(places.size, Math.max(1.3, 0.0034 * Math.min(pose.size, 1400)) * scale);
      gl.uniform1f(places.amount, amount);
      for (const shadow of [0.4, 0]) {
        gl.uniform1f(places.shadow, shadow);
        gl.drawArrays(gl.POINTS, 0, grains());
      }
    }
  }

  let left = 0; // time not yet used by a step
  function frame(time) {
    const seconds = Math.min((time - before) / 1000, 0.1);
    before = time;
    const loud = still.matches ? 0 : level();
    const moving = aim(still.matches ? 0 : seconds);
    const visible = onScreen && dive < 1;
    const active = visible && (shake > 0 || loud > 0 || finger[2] > 0);
    if (still.matches) {
      while (shake > 0) moveSand(0); // no dancing: go straight to the finished crest
      stale ||= active;
    }
    // At most two steps, because a slow device would only fall further behind
    for (left = Math.min(left + seconds, 2.5 * STEP); left >= STEP; left -= STEP) {
      if (!visible) continue;
      moveSand(loud);
      stale = true;
    }
    if (onScreen && (moving || stale)) {
      draw(loud);
      stale = false;
      late = Math.max(late + (seconds * QUALITY[quality][2] > 1 ? 1 : -1), 0);
      if (late > 20) [quality, late] = [quality + 1, 0];
    }
    quiet = active || moving ? 0 : quiet + seconds;
    running = quiet < 0.8; // the last grains land
    if (running) requestAnimationFrame(frame);
  }
  function wake() {
    quiet = 0;
    if (running) return;
    running = true;
    before = performance.now();
    requestAnimationFrame(frame);
  }

  /** The point of the plate under the pointer, or nothing if the pointer is beside it. */
  function under({ clientX, clientY }) {
    if (!pose || dive > 0.5) return null;
    const [cosTilt, sinTilt] = [Math.cos(pose.tilt), Math.sin(pose.tilt)];
    const [cosSpin, sinSpin] = [Math.cos(pose.spin), Math.sin(pose.spin)];
    const focal = (pose.size / 2) * DISTANCE;
    const corner = canvas.getBoundingClientRect();
    const [x, y] = [(clientX - corner.left - pose.x) / focal, (clientY - corner.top - pose.y) / focal];
    const far = (DISTANCE * cosTilt) / (y * sinTilt + cosTilt);
    const across = x * far;
    const down = y * far * cosTilt + (DISTANCE - far) * sinTilt;
    const point = [across * cosSpin + down * sinSpin, down * cosSpin - across * sinSpin];
    return point.every((p) => Math.abs(p) < 1) ? point : null;
  }
  addEventListener("pointermove", (event) => {
    if (still.matches || event.pointerType !== "mouse") return;
    wanted[0] = event.clientX / innerWidth - 0.5;
    wanted[1] = event.clientY / innerHeight - 0.5;
    touch(event, 0.55);
    wake();
  }, { passive: true });
  addEventListener("pointerdown", (event) => event.pointerType === "mouse" && touch(event, 1.6), { passive: true });
  // A finger that scrolls never sends this, so only a tap pushes the sand
  addEventListener("pointerup", (event) => event.pointerType !== "mouse" && touch(event, 1.6), { passive: true });
  function touch(event, strength) {
    if (still.matches || event.target.closest("a, button, input, label, [role=slider]")) return;
    const point = under(event);
    if (!point) return;
    finger.splice(0, 3, ...point, strength);
    shake = Math.max(shake, 0.45); // the plate keeps moving, so the crest repairs itself
    wake();
  }
  addEventListener("scroll", wake, { passive: true });
  const redraw = () => {
    stale = true;
    wake();
  };
  addEventListener("resize", redraw);
  new ResizeObserver(redraw).observe(document.body);

  return {
    wake,
    /** Send the sand into a new pattern. */
    show(field) {
      gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, 0, SIZE, SIZE, gl.RGBA, gl.FLOAT, field);
      for (const filter of [gl.TEXTURE_MIN_FILTER, gl.TEXTURE_MAG_FILTER]) gl.texParameteri(gl.TEXTURE_2D, filter, gl.LINEAR);
      shake = 1;
      wake();
    },
    /** `loudness` returns how loud the recording is at this moment, from 0 to 1. */
    listen(loudness) {
      level = loudness;
      wake();
    },
  };
}
