// Source of nett/assets/viewer.min.js. Rebuild with npm --prefix katalog run viewer.
import {
  Box3, Color, DirectionalLight, DoubleSide, HemisphereLight, LoadingManager,
  Mesh, MeshStandardMaterial, OrthographicCamera, PCFSoftShadowMap, PlaneGeometry,
  Scene, ShadowMaterial, Vector3, WebGLRenderer,
} from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/addons/loaders/DRACOLoader.js';
import { wrapper, binary } from 'stolar:draco';
import { outline } from './outline.mjs';

let loader, renderer;
const vector = (x, y, z) => new Vector3(x, y, z);

function parser() {
  if (loader) return loader;
  const blobs = new Map([
    ['draco_wasm_wrapper.js', new Blob([wrapper], { type: 'application/javascript' })],
    ['draco_decoder.wasm', new Blob([Uint8Array.from(atob(binary), c => c.charCodeAt(0))],
      { type: 'application/wasm' })],
  ]);
  const urls = new Map();
  const manager = new LoadingManager();
  manager.setURLModifier(name => {
    if (!blobs.has(name)) throw Error('Unexpected external asset');
    if (!urls.has(name)) urls.set(name, URL.createObjectURL(blobs.get(name)));
    return urls.get(name);
  });
  const decoder = new DRACOLoader(manager).setDecoderConfig({ type: 'wasm' }).setWorkerLimit(2);
  loader = new GLTFLoader(manager).setDRACOLoader(decoder);
  return loader;
}

async function parse(bytes, row) {
  const data = bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength);
  const gltf = await parser().parseAsync(data, '');
  const extras = gltf.asset.extras;
  if (extras.id !== row.id || extras.archival_sha256 !== row.model_sha256) throw Error('Wrong model');
  const shape = gltf.scene.children[0];
  if (!shape?.isMesh || !shape.geometry.index || !shape.geometry.attributes.normal) {
    throw Error('Missing mesh or normals');
  }
  const size = new Box3().setFromObject(shape).getSize(new Vector3());
  const expected = [row.width_cm, row.height_cm, row.depth_cm];
  if (size.toArray().some((n, i) => !Number.isFinite(n) || Math.abs(n - expected[i] / 100) > .0002)) {
    throw Error('Model bounds differ from the catalogue');
  }
  const scene = new Scene();
  const radius = size.length();
  const material = new MeshStandardMaterial({ color: 0xcbbda9, roughness: .85, side: DoubleSide });
  shape.castShadow = true;
  shape.receiveShadow = true;
  const floor = new Mesh(new PlaneGeometry(radius * 4, radius * 4), new ShadowMaterial({opacity: .115}));
  floor.rotation.x = -Math.PI / 2;
  floor.position.y = -.001;
  floor.receiveShadow = true;
  const sunlight = new DirectionalLight(0xfff8ee, 2.35);
  sunlight.position.set(-radius * 1.6, radius * 3, radius * 1.75);
  sunlight.castShadow = true;
  sunlight.shadow.mapSize.set(1024, 1024);
  Object.assign(sunlight.shadow.camera, {
    top: radius * 1.15, bottom: -radius, left: -radius, right: radius,
    near: .01, far: 8 * radius,
  });
  sunlight.shadow.camera.updateProjectionMatrix();
  sunlight.shadow.bias = -.00015;
  sunlight.shadow.normalBias = .002;
  const rim = new DirectionalLight(0xf4f8ff, 1.65);
  rim.position.set(4, 3, -5);
  const fill = new HemisphereLight(0xf9fbff, 0xf1e4d4, 1.68);
  scene.add(shape, floor, sunlight, rim, fill);
  const camera = new OrthographicCamera(-1, 1, 1, -1, .01, radius * 10);
  const finish = shape.material;
  return {
    scene, camera, size, shape, finish, material, floor, sunlight, row,
    dispose() {
      sunlight.shadow.dispose();
      finish.dispose();
      material.dispose();
      floor.geometry.dispose();
      floor.material.dispose();
      shape.geometry.dispose();
    },
  };
}

const clamp = (value, low, high) => Math.max(low, Math.min(high, value));
const positions = { three: [.50, .21], front: [0, 0], profile: [Math.PI / 2, 0], top: [0, Math.PI / 2 - .0001] };
const svgNS = 'http://www.w3.org/2000/svg';

function project(point, camera, width, height) {
  point.project(camera);
  return [(point.x + 1) * width / 2, (1 - point.y) * height / 2];
}

// The review anchors use millimetres in the coordinate system of the full
// GLB. Project them after rendering so the marks follow every camera move,
// even when the repaired portion is behind another part of the chair.
function markRepairs(overlay, {camera, row}, width, height) {
  const pixelsPerMM = height / (camera.top - camera.bottom) / 1000;
  const pt = (x, y, z) => project(vector(x, y, z).multiplyScalar(.001), camera, width, height);
  for (const span of row.frame_repairs) {
    const [x1, y1] = pt(span.x1_mm, span.y1_mm, span.z1_mm);
    const [x2, y2] = pt(span.x2_mm, span.y2_mm, span.z2_mm);
    const thickness = clamp(span.radius_mm * 2 * pixelsPerMM, 5, 16);
    // For a quadratic Bézier, the control point is twice the midpoint
    // offset away from the chord. Orthographic projection preserves it.
    const [cx, cy] = pt((span.x1_mm + span.x2_mm) / 2,
                        (span.y1_mm + span.y2_mm) / 2 + 2 * (span.arc_y_mm || 0),
                        (span.z1_mm + span.z2_mm) / 2 + 2 * (span.arc_z_mm || 0));
    for (const border of [true, false]) {
      const line = document.createElementNS(svgNS, 'path');
      line.setAttribute('d', `M${x1} ${y1} Q${cx} ${cy} ${x2} ${y2}`);
      line.setAttribute('fill', 'none');
      line.setAttribute('stroke-linecap', 'round');
      line.setAttribute('stroke-width', border ? thickness + 3 : thickness);
      line.setAttribute('class', border ? 'repair-border' : 'repair-span');
      overlay.append(line);
    }
  }
}

function showShape(overlay, {camera, row, shape}, width, height) {
  const {position} = shape.geometry.attributes;
  const p = new Vector3(), projected = [];
  for (let i = 0; i < position.count; i++) {
    // The outline illustrates the displayed mesh. The numerical readout and
    // centroid always come from the uncompressed full-resolution GLB.
    p.fromBufferAttribute(position, i).applyMatrix4(shape.matrixWorld);
    projected.push(project(p, camera, width, height));
  }
  const drawing = (name, kind, attrs) => {
    const element = document.createElementNS(svgNS, name);
    element.setAttribute('class', kind);
    for (const [key,value] of Object.entries(attrs)) element.setAttribute(key, value);
    overlay.append(element);
  };
  const corners = [];
  for (let i = 0; i < 8; i++) {
    const corner = vector((i & 1 ? .5 : -.5) * row.width_cm, (i & 2 ? 1 : 0) * row.height_cm,
                          (i & 4 ? .5 : -.5) * row.depth_cm).multiplyScalar(.01);
    corners.push(project(corner, camera, width, height));
  }
  const edges = [];
  for (let i = 0; i < 8; i++) for (const axis of [1,2,4]) {
    if (!(i & axis)) edges.push('M' + corners[i] + 'L' + corners[i | axis]);
  }
  drawing('path', 'shape-box', {d:edges.join(''), 'stroke-width':1.1});
  drawing('polygon', 'shape-outline', {points:outline(projected).join(' ')});
  const centre = vector(row.model_centroid_x_cm, row.model_centroid_y_cm, row.model_centroid_z_cm);
  const [cx, cy] = project(centre.multiplyScalar(.01), camera, width, height);
  drawing('circle', 'shape-centre', {cx, cy, r:5.5});
}

function measure(overlay, item, width, height, angle, pitch, fmt) {
  const {camera, size, row} = item;
  const x = size.x / 2, y = size.y, z = size.z / 2;
  const side = Math.cos(angle) >= 0 ? 1 : -1;
  const front = Math.sin(angle) >= 0 ? 1 : -1;
  const pt = point => project(point, camera, width, height);
  function append(kind, attrs, text) {
    const tag = document.createElementNS(svgNS, kind);
    for (const [key, value] of Object.entries(attrs)) tag.setAttribute(key, value);
    if (text) tag.textContent = text;
    overlay.append(tag);
  }
  function mark(a, b, value, direction) {
    const [ax, ay] = pt(a), [bx, by] = pt(b);
    const dx = bx - ax, dy = by - ay, length = Math.hypot(dx, dy);
    if (length < 42) return;
    const nx = -dy / length * direction, ny = dx / length * direction;
    const x = ax + nx * 14, y = ay + ny * 14;
    append('path', {d: 'M' + x + ' ' + y + 'l' + dx + ' ' + dy +
      'M' + (x - nx * 4) + ' ' + (y - ny * 4) + 'l' + nx * 8 + ' ' + ny * 8 +
      'M' + (x + dx - nx * 4) + ' ' + (y + dy - ny * 4) + 'l' + nx * 8 + ' ' + ny * 8});
    const tx = x + dx / 2, ty = y + dy / 2;
    let deg = Math.atan2(dy, dx) * 180 / Math.PI;
    if (deg > 90) deg -= 180;
    if (deg < -90) deg += 180;
    append('text', { x: tx, y: ty, transform: 'rotate(' + deg + ' ' + tx + ' ' + ty + ')' }, fmt(value) + ' cm');
  }
  const bottom = pitch < 0 ? y : 0;
  if (Math.cos(pitch) > .28) {
    mark(vector(-x * side, 0, z * front), vector(-x * side, y, z * front), row.height_cm, -1);
  }
  const down = pitch < 0 ? -1 : 1;
  if (Math.abs(Math.cos(angle)) > .18) {
    mark(vector(-x * side, bottom, z * side), vector(x * side, bottom, z * side), row.width_cm, down);
  }
  if (Math.abs(Math.sin(angle)) > .18) {
    mark(vector(x * front, bottom, z * front), vector(x * front, bottom, -z * front), row.depth_cm, down);
  }
}

export async function open(container, rows, buffers, { signal, description, format, onLoss }) {
  if (!window.WebAssembly || !window.WebGL2RenderingContext) throw Error('WebGL 2 or WebAssembly unavailable');
  const result = await Promise.allSettled(rows.map((row, i) => parse(buffers[i], row)));
  const objects = result.filter(x => x.status === 'fulfilled').map(x => x.value);
  const failed = result.find(x => x.status === 'rejected');
  const free = () => objects.forEach(item => item.dispose());
  if (signal.aborted || failed) {
    free();
    if (failed) throw failed.reason;
    return null;
  }
  try {
    if (!renderer || renderer.getContext().isContextLost()) {
      renderer?.dispose();
      renderer = new WebGLRenderer({antialias: true, alpha: true, powerPreference: 'low-power'});
      renderer.shadowMap.enabled = true;
      renderer.shadowMap.type = PCFSoftShadowMap;
      renderer.setClearColor(new Color(0), 0);
    }
  } catch (e) { free(); throw e; }
  const canvas = renderer.domElement;
  canvas.tabIndex = 0;
  canvas.setAttribute('role', 'img');
  canvas.setAttribute('aria-label', description);
  const overlay = document.createElementNS(svgNS, 'svg');
  overlay.setAttribute('class', 'dimension-overlay');
  overlay.setAttribute('aria-hidden', 'true');
  container.replaceChildren(canvas, overlay);
  const count = objects.length;
  let [angle, pitch] = positions[count > 1 ? 'front' : 'three'];
  let zoom = 1, measurements = false, repairs = false, volumes = false, frame = null;
  let lastW = 0, lastH = 0;
  const mode = style => {
    for (const item of objects) {
      item.shape.material = style === 'original' ? item.finish : item.material;
      item.material.wireframe = style === 'wire';
      item.material.color.set(style === 'wire' ? 0x857869 : 0xcbbda9);
      item.floor.visible = style !== 'wire';
    }
    queue();
  };
  function draw() {
    frame = null;
    if (signal.aborted || !container.isConnected) return;
    const w = container.clientWidth, h = container.clientHeight;
    if (w < 2 || h < 2) return;
    if (w !== lastW || h !== lastH) {
      renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
      renderer.setSize(w, h, false);
      lastW = w; lastH = h;
    }
    const cell = w / count;
    const aspect = cell / h;
    const dir = vector(Math.cos(pitch) * Math.sin(angle), Math.sin(pitch), Math.cos(pitch) * Math.cos(angle));
    // All comparison cameras share an orthographic scale and one ground level.
    // Account for projected width so even a deep rocker fits in a narrow panel.
    const dims = objects.map(({size}) => {
      const x = Math.abs(Math.cos(angle)), z = Math.abs(Math.sin(angle));
      return {
        width: x * size.x + z * size.z,
        extra: Math.abs(Math.sin(pitch)) * (z * size.x + x * size.z),
        height: Math.cos(pitch) * size.y,
      };
    });
    const span = Math.max(...dims.map(d => d.height + d.extra / 2)) + Math.max(...dims.map(d => d.extra / 2));
    const visible = Math.max(span, ...dims.map(d => d.width / aspect));
    const margin = measurements ? 1.48 : count > 1 ? 1.15 : 1.28;
    const top = visible * margin / zoom / 2;
    const centreY = Math.max(...objects.map(item => item.size.y)) / 2;
    const centre = vector(0, centreY, 0);
    renderer.setScissorTest(true);
    for (const [i, item] of objects.entries()) {
      const camera = item.camera;
      Object.assign(camera, { top, bottom: -top, left: -top * aspect, right: top * aspect, far: 24 });
      camera.position.copy(centre).addScaledVector(dir, 8);
      camera.lookAt(centre);
      camera.updateProjectionMatrix();
      const left = Math.round(i * cell), width = Math.round((i + 1) * cell) - left;
      renderer.setViewport(left, 0, width, h);
      renderer.setScissor(left, 0, width, h);
      renderer.render(item.scene, camera);
    }
    renderer.setScissorTest(false);
    overlay.replaceChildren();
    if (volumes && count === 1) showShape(overlay, objects[0], w, h);
    if (repairs && count === 1) markRepairs(overlay, objects[0], w, h);
    if (measurements && count === 1) measure(overlay, objects[0], w, h, angle, pitch, format);
  }
  function queue() {
    if (frame === null && !signal.aborted) frame = requestAnimationFrame(draw);
  }
  function setView(name) {
    [angle, pitch] = positions[name] || positions.three;
    zoom = 1;
    queue();
  }
  function magnify(factor) {
    zoom = clamp(zoom * factor, .55, 4);
    queue();
  }
  function move(dx, dy) {
    angle -= dx * .009;
    pitch = clamp(pitch + dy * .009, -1.53, 1.5707);
    queue();
  }
  const touches = new Map();
  const pointerDistance = () => {
    const [a, b] = [...touches.values()];
    return Math.max(1, Math.hypot(a.clientX - b.clientX, a.clientY - b.clientY));
  };
  function listen(name, callback, extra) {
    canvas.addEventListener(name, callback, {signal, ...extra});
  }
  listen('webglcontextlost', e => { e.preventDefault(); onLoss(); });
  listen('pointerdown', e => {
    if (e.button !== 0) return;
    canvas.setPointerCapture(e.pointerId);
    touches.set(e.pointerId, e);
  });
  listen('pointermove', e => {
    const before = touches.get(e.pointerId);
    if (!before) return;
    const distance = touches.size === 2 && pointerDistance();
    touches.set(e.pointerId, e);
    if (distance) magnify(pointerDistance() / distance);
    else move(e.clientX - before.clientX, e.clientY - before.clientY);
  });
  for (const name of ['lostpointercapture', 'pointercancel', 'pointerup']) listen(name, e => touches.delete(e.pointerId));
  listen('wheel', e => {
    if (e.ctrlKey || e.metaKey) return;
    e.preventDefault();
    magnify(Math.exp(clamp(-e.deltaY * .0018, -.3, .3)));
  }, {passive:false});
  listen('keydown', e => {
    const directions = { ArrowLeft: [-13,0], ArrowRight: [13,0], ArrowUp: [0,10], ArrowDown: [0,-10] };
    if (directions[e.key]) move(...directions[e.key]);
    else if (e.key === '+' || e.key === '=') magnify(1.2);
    else if (e.key === '-') magnify(1 / 1.2);
    else if (e.key === 'Home') setView(count > 1 ? 'front' : 'three');
    else return;
    e.preventDefault();
    e.stopPropagation();
  });
  const watcher = new ResizeObserver(queue);
  watcher.observe(container);
  signal.addEventListener('abort', () => {
    watcher.disconnect();
    if (frame !== null) cancelAnimationFrame(frame);
    if (canvas.parentNode === container) container.replaceChildren();
    free();
    renderer.renderLists.dispose();
  }, {once:true});
  draw();
  return {
    setView, magnify, mode,
    measure(enabled) { measurements = enabled; queue(); },
    markRepairs(enabled) { repairs = enabled; queue(); },
    volumes(enabled) { volumes = enabled; queue(); },
  };
}
