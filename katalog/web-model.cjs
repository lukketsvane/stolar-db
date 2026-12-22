#!/usr/bin/env node
// Build compact, independently decodable copies for the web viewer.
// The archival files do not require a Draco decoder.
'use strict';

const fs = require('node:fs');
const path = require('node:path');
const {createHash} = require('node:crypto');
const {createEncoderModule, createDecoderModule} = require('draco3dgltf');

const EXT = 'KHR_draco_mesh_compression';
const sha = bytes => createHash('sha256').update(bytes).digest('hex');

function readGLB(blob) {
  if (blob.toString('ascii', 0, 4) !== 'glTF' || blob.readUInt32LE(4) !== 2 ||
      blob.readUInt32LE(8) !== blob.length) throw Error('Invalid GLB');
  const end = 20 + blob.readUInt32LE(12);
  if (end % 4 || end + 8 > blob.length || blob.toString('ascii', 16, 20) !== 'JSON' ||
      blob.toString('ascii', end + 4, end + 8) !== 'BIN\0' || blob.readUInt32LE(end) !== blob.length - end - 8) {
    throw Error('Invalid GLB chunks');
  }
  const doc = JSON.parse(blob.toString('utf8', 20, end));
  // The BIN chunk includes alignment padding. buffers[0].byteLength omits
  // it, and Draco must receive just the encoded bytes on a cache hit.
  const length = doc.buffers[0].byteLength;
  const data = blob.subarray(end + 8);
  if (!Number.isSafeInteger(length) || length < 1 || data.length !== Math.ceil(length / 4) * 4 ||
      data.subarray(length).some(b => b !== 0)) throw Error('Invalid buffer size');
  const binary = data.subarray(0, length);
  function extract(index) {
    const attr = doc.accessors[index];
    const view = doc.bufferViews[attr.bufferView];
    const pos = binary.byteOffset + (view.byteOffset || 0);
    if (attr.componentType === 5126) return new Float32Array(binary.buffer, pos, view.byteLength / 4);
    if (attr.componentType !== 5123) throw Error('Unsupported component type');
    const array = new Uint16Array(binary.buffer, pos, view.byteLength / 2);
    if (!attr.normalized) return Uint32Array.from(array);
    return Float32Array.from(array, v => v / 65535);
  }
  return {doc, extract, binary};
}

function writeGLB(doc, data) {
  const json = Buffer.from(JSON.stringify(doc));
  const padded = n => Math.ceil(n / 4) * 4;
  const end = 20 + padded(json.length);
  const buf = Buffer.alloc(end + 8 + padded(data.length));
  buf.write('glTF');
  buf.writeUInt32LE(2, 4);
  buf.writeUInt32LE(buf.length, 8);
  buf.writeUInt32LE(padded(json.length), 12);
  buf.write('JSON', 16);
  buf.fill(32, 20, end);
  json.copy(buf, 20);
  buf.writeUInt32LE(padded(data.length), end);
  buf.write('BIN\0', end + 4);
  data.copy(buf, end + 8);
  return buf;
}

function encode(e, doc, extract) {
  const mesh = new e.Mesh(), builder = new e.MeshBuilder(), codec = new e.Encoder();
  const result = new e.DracoInt8Array();
  try {
    const p = doc.meshes[0].primitives[0];
    const indices = extract(p.indices);
    builder.AddFacesToMesh(mesh, indices.length / 3, indices);
    const attrs = {};
    for (const [name, index] of Object.entries(p.attributes)) {
      const kind = name === 'COLOR_0' ? e.COLOR : e[name];
      const a = doc.accessors[index];
      const values = extract(index);
      attrs[name] = builder.AddFloatAttributeToMesh(mesh, kind, a.count, values.length / a.count, values);
      if (attrs[name] < 0) throw Error('Failed attribute ' + name);
      a.componentType = 5126;
      delete a.normalized;
    }
    codec.SetSpeedOptions(2, 4);
    codec.SetAttributeQuantization(e.POSITION, 14);
    codec.SetAttributeQuantization(e.NORMAL, 10);
    codec.SetAttributeQuantization(e.COLOR, 10);
    codec.SetEncodingMethod(e.MESH_EDGEBREAKER_ENCODING);
    const len = codec.EncodeMeshToDracoBuffer(mesh, result);
    if (len <= 0) throw Error('Draco encoding failed');
    const payload = Buffer.alloc(len);
    for (let i = 0; i < len; i++) payload[i] = result.GetValue(i);
    doc.extensionsRequired = doc.extensionsUsed = [EXT];
    doc.bufferViews = [{buffer: 0, byteLength: len}];
    doc.buffers = [{byteLength: len}];
    for (const a of doc.accessors) delete a.bufferView;
    p.extensions = {[EXT]: {bufferView: 0, attributes: attrs}};
    return payload;
  } finally {
    for (const item of [mesh, builder, codec, result]) e.destroy(item);
  }
}

function verify(d, doc, data, creating = false) {
  const mesh = new d.Mesh(), codec = new d.Decoder(), buf = new d.DecoderBuffer();
  const values = new d.DracoFloat32Array();
  try {
    buf.Init(new Int8Array(data.buffer, data.byteOffset, data.byteLength), data.byteLength);
    const status = codec.DecodeBufferToMesh(buf, mesh);
    if (!status.ok() || !mesh.ptr) throw Error(status.error_msg());
    const p = doc.meshes[0].primitives[0];
    if (mesh.num_faces() * 3 !== doc.accessors[p.indices].count) throw Error('Changed face count');
    for (const [name, id] of Object.entries(p.extensions[EXT].attributes)) {
      const attr = codec.GetAttributeByUniqueId(mesh, id);
      const a = doc.accessors[p.attributes[name]];
      const width = name === 'COLOR_0' ? 4 : 3;
      if (!attr || !attr.ptr || attr.num_components() !== width) throw Error('Bad ' + name);
      // EdgeBreaker can split coincident points. A compressed accessor must
      // describe the decoder's exact output, including these extra vertices.
      if (creating && Math.abs(a.count - mesh.num_points()) <= .03 * a.count) a.count = mesh.num_points();
      if (a.count !== mesh.num_points()) throw Error('Changed point count');
      if (!codec.GetAttributeFloatForAllPoints(mesh, attr, values) || values.size() !== width * a.count) {
        throw Error('Bad attribute array');
      }
      const min = Array(width).fill(Infinity), max = Array(width).fill(-Infinity);
      for (let i = 0; i < values.size(); i++) {
        const v = values.GetValue(i), j = i % width;
        if (!Number.isFinite(v)) throw Error('Nonfinite ' + name);
        min[j] = Math.min(min[j], v);
        max[j] = Math.max(max[j], v);
      }
      if (name === 'POSITION') {
        for (let i = 0; i < 3; i++) {
          if (Math.abs(a.min[i] - min[i]) > .0001 || Math.abs(a.max[i] - max[i]) > .0001) {
            throw Error('Scale drift above 0.1 mm');
          }
        }
        if (creating) {
          a.min = min;
          a.max = max;
        }
      }
    }
  } finally {
    for (const item of [values, mesh, codec, buf]) d.destroy(item);
  }
}

async function main() {
  const [input, output, ...ids] = process.argv.slice(2);
  if (!input || !output || path.resolve(input) === path.resolve(output)) {
    throw Error('Expected distinct input and output directories followed by optional IDs');
  }
  fs.mkdirSync(output, {recursive: true});
  const [encoder, decoder] = await Promise.all([createEncoderModule({}), createDecoderModule({})]);
  const keys = ids.length ? ids : fs.readdirSync(input).filter(f => f.endsWith('.glb')).sort().map(f => f.slice(0, -4));
  let errors = 0;
  for (const key of keys) {
    try {
      if (!/^[A-Za-z0-9][A-Za-z0-9_.-]{0,100}$/.test(key) || key.includes('..')) throw Error('Unsafe ID');
      const original = fs.readFileSync(path.join(input, key + '.glb'));
      const {doc, extract} = readGLB(original);
      if (doc.asset.extras.id !== key) throw Error('Mismatched source ID');
      const hash = sha(original);
      const destination = path.join(output, key + '.glb');
      let packed;
      if (fs.existsSync(destination)) {
        const old = fs.readFileSync(destination);
        const previous = readGLB(old);
        if (previous.doc.asset.extras.parent_sha256 === hash) {
          verify(decoder, previous.doc, previous.binary);
          packed = old;
        }
      }
      if (!packed) {
        doc.asset.extras.parent_sha256 = hash;
        const compressed = encode(encoder, doc, extract);
        verify(decoder, doc, compressed, true);
        packed = writeGLB(doc, compressed);
        fs.writeFileSync(destination + '.partial', packed);
        fs.renameSync(destination + '.partial', destination);
      }
      console.log(JSON.stringify({id: key, parent_sha256: hash, bytes: packed.length, sha256: sha(packed)}));
    } catch (error) {
      console.error(key, error.message);
      errors++;
    }
  }
  console.error('Processed %d meshes, %d errors', keys.length, errors);
  if (!keys.length || errors) process.exitCode = 1;
}

if (require.main === module) main().catch(error => { console.error(error.message); process.exitCode = 1; });
