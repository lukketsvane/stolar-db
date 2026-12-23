/** Build a portable gallery selection. Full-resolution metadata stays intact. */
import {Zip, ZipDeflate, ZipPassThrough, strToU8} from 'fflate';

export async function build(rows, info, {signal, load, progress, csv}) {
  if (!rows.length || !info.terms) throw Error('Missing records or reuse terms');
  const parts = [], references = [];
  let finished = false;
  const zip = new Zip((error, chunk, final) => {
    if (error) throw error;
    parts.push(chunk);
    finished = final;
  });
  function add(file, bytes) {
    file.mtime = new Date(2000, 0, 1);
    zip.add(file);
    file.push(bytes, true);
  }
  function text(name, value) {
    add(new ZipDeflate(name, {level: 1}), strToU8(value));
  }

  // Load only a few files at once, even if the selection spans the entire
  // collection. Preserve gallery order regardless of network completion order.
  const seen = new Set();
  for (let start = 0; start < rows.length; start += 4) {
    signal.throwIfAborted();
    const batch = rows.slice(start, start + 4);
    const files = await Promise.all(batch.map(load));
    signal.throwIfAborted();
    batch.forEach((row, i) => {
      const {id, museum} = row;
      if (!/^[A-Z]{2,8}$/.test(museum) || !/^[A-Za-z0-9][\w.-]*$/.test(id) || id.includes('..') || seen.has(id)) {
        throw Error('Bad selection ID');
      }
      seen.add(id);
      const meta = info.models[id], web_path = 'web/' + museum + '/' + id + '.glb';
      if (!meta || files[i].byteLength !== meta.bytes) throw Error('Incomplete selection');
      add(new ZipPassThrough(web_path), files[i]);
      references.push({
        id, museum, accession: row.accession, title: row.title, web_path,
        web_bytes: meta.bytes, web_sha256: meta.sha256, model_units: row.model_units,
        model_up: row.model_up, image_credit: row.image_credit, image_rights: row.image_rights,
        museum_url: row.museum_url,
      });
    });
    progress(seen.size);
  }
  signal.throwIfAborted();
  text('models.csv', csv(references));
  text('stolar.jsonl', rows.map(r => JSON.stringify(r)).join('\n') + '\n');
  text('TERMS.md', info.terms);
  text('README.md', [
    '# STOLAR ' + info.version, '',
    'This selection contains ' + rows.length + ' photographic reconstructions from the STOLAR gallery.',
    'Read TERMS.md before reuse. Each record has its own image credit and rights link.', '',
    'Open the files under web/ in a glTF viewer with Draco support. Units are metres and Y points up.',
    'The meshes are approximations. Use the documented measurements when comparing sizes.', '',
    'Use models.csv for the paths, sizes and SHA-256 hashes of the included lightweight files.',
    'Join by id to stolar.jsonl for the full records. The model and preview fields there refer to the original release.', '',
    'To fetch the full GLBs and previews, extract stolar-tools.zip from the same release.',
    'Place stolar.jsonl beside the extracted katalog folder and run the following command.', '',
    '~~~sh', 'python3 -m katalog.download chairs --selection stolar.jsonl', '~~~', '',
    'https://github.com/lukketsvane/stolar-db/releases/tag/stolar-v' + info.version, '',
  ].join('\n'));
  zip.end();
  if (!finished) throw Error('Incomplete ZIP');
  return new Blob(parts, {type:'application/zip'});
}
