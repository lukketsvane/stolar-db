#!/usr/bin/env node
// npm install --no-save --ignore-scripts gltf-validator@2.0.0-dev.3.10
// node katalog/validate-gltf.cjs /path/to/models > validator.jsonl
// One result per file. A broken asset never prevents a check of its neighbours.
'use strict';

const fs = require('node:fs/promises');
const path = require('node:path');
const crypto = require('node:crypto');
const validator = require('gltf-validator');

async function* files(dir) {
  const entries = await fs.readdir(dir, {withFileTypes: true});
  entries.sort((a, b) => (a.name < b.name ? -1 : a.name > b.name ? 1 : 0));
  for (const entry of entries) {
    const fullPath = path.join(dir, entry.name);
    if (entry.isDirectory()) yield* files(fullPath);
    if (entry.isFile() && entry.name.endsWith('.glb')) yield fullPath;
  }
}

async function check(filename) {
  const bytes = await fs.readFile(filename);
  const report = await validator.validateBytes(new Uint8Array(bytes), {
    format: 'glb',
    uri: path.basename(filename),
    maxIssues: 50,
    writeTimestamp: false,
    externalResourceFunction: async () => { throw Error('External resource'); },
  });
  const issues = report.issues;
  const messages = issues.messages.filter(m => m.severity <= 1);
  return {
    sha256: crypto.createHash('sha256').update(bytes).digest('hex'),
    bytes: bytes.byteLength,
    validator: report.validatorVersion,
    errors: issues.numErrors,
    warnings: issues.numWarnings,
    truncated: issues.truncated,
    ...(messages.length ? {messages} : {}),
  };
}

async function main() {
  const root = process.argv[2];
  if (!root || process.argv.length !== 3) throw Error('Expected a folder of GLB files');
  let count = 0, failed = 0;
  const ids = new Set();
  for await (const filename of files(root)) {
    const id = path.basename(filename, '.glb');
    let result;
    try {
      if (ids.has(id)) throw Error('Repeated object ID');
      ids.add(id);
      result = await check(filename);
    } catch (error) {
      result = {errors: 1, exception: String(error.message)};
    }
    console.log(JSON.stringify({id, ...result}));
    if (result.errors || result.warnings || result.truncated) failed++;
    count++;
  }
  console.error('Checked %d GLBs. %d need review.', count, failed);
  if (!count || failed) process.exitCode = 1;
}

main().catch(error => {
  console.error(error.message);
  process.exitCode = 1;
});
