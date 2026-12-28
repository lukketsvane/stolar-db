// Decode the compressed geometry of the three pinned CMA files in a Node
// subprocess. Use only their embedded buffers. Ignore all textures.
const {readFileSync, writeFileSync} = require('node:fs');
const {createDecoderModule} = require('draco3dgltf');

async function decode() {
  const glb = readFileSync(0);
  const length = glb.readUInt32LE(12);
  const doc = JSON.parse(glb.toString('utf8', 20, 20 + length));
  const p = doc.meshes[0].primitives[0], node = doc.nodes[0];
  if (glb.toString('ascii', 0, 4) !== 'glTF' || glb.readUInt32LE(4) !== 2 ||
      glb.readUInt32LE(8) !== glb.length || glb.toString('ascii', 24+length, 28+length) !== 'BIN\0' ||
      doc.nodes.length !== 1 || doc.meshes.length !== 1 || node.mesh !== 0 ||
      Object.keys(node).some(k => !['mesh', 'name'].includes(k)) ||
      doc.meshes[0].primitives.length !== 1 || p.mode !== 4) throw Error('Unexpected CMA geometry');
  const ext = p.extensions.KHR_draco_mesh_compression, view = doc.bufferViews[ext.bufferView];
  const start = length + 28 + (view.byteOffset || 0);
  if (view.buffer !== 0 || start + view.byteLength > glb.length) throw Error('Bad buffer bounds');
  const d = await createDecoderModule({});
  const mesh = new d.Mesh(), decoder = new d.Decoder(), buffer = new d.DecoderBuffer();
  const coords = new d.DracoFloat32Array(), tri = new d.DracoInt32Array();
  buffer.Init(new Int8Array(glb.buffer, glb.byteOffset + start, view.byteLength), view.byteLength);
  const status = decoder.DecodeBufferToMesh(buffer, mesh);
  if (!status.ok() || !mesh.ptr) throw Error(status.error_msg());
  const positions = decoder.GetAttributeByUniqueId(mesh, ext.attributes.POSITION);
  const n = mesh.num_points(), m = mesh.num_faces();
  if (n !== doc.accessors[p.attributes.POSITION].count || 3*m !== doc.accessors[p.indices].count ||
      !decoder.GetAttributeFloatForAllPoints(mesh, positions, coords) || coords.size() !== n*3) {
    throw Error('Changed CMA geometry');
  }
  const data = Buffer.alloc(8 + 12*(n+m));
  data.writeUInt32LE(n, 0);
  data.writeUInt32LE(m, 4);
  for (let i = 0; i < 3*n; i++) data.writeFloatLE(coords.GetValue(i), 8 + 4*i);
  for (let i = 0; i < m; i++) {
    if (!decoder.GetFaceFromMesh(mesh, i, tri)) throw Error('Bad face');
    for (let k = 0; k < 3; k++) data.writeUInt32LE(tri.GetValue(k), 8 + 12*(n+i) + 4*k);
  }
  writeFileSync(1, data);
}
decode().catch(e => { console.error(e); process.exitCode = 1; });
