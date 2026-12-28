#!/usr/bin/env node
// Bundle the renderer and both parts of the Draco decoder for local, offline use.
const fs = require('node:fs');
const path = require('node:path');
const esbuild = require('esbuild');
const root = __dirname;
const out = path.join(root, '..', 'nett', 'assets');
const libs = path.join(root, 'node_modules');
const draco = path.join(libs, 'three/examples/jsm/libs/draco/gltf');

async function bundle() {
  fs.mkdirSync(out, {recursive: true});
  const fonts = [
    ['@fontsource-variable/literata', 'literata', 'wght', ['normal', 'italic']],
    ['@fontsource-variable/ibm-plex-sans', 'ibm-plex-sans', 'wght', ['normal']],
    ['@fontsource/ibm-plex-mono', 'ibm-plex-mono', '400', ['normal']],
  ];
  for (const [dir, family, weight, styles] of fonts) {
    for (const style of styles) {
      for (const subset of ['latin', 'latin-ext']) {
        const file = [family, subset, weight, style].join('-') + '.woff2';
        fs.copyFileSync(path.join(libs, dir, 'files', file), path.join(out, file));
      }
    }
    fs.copyFileSync(path.join(libs, dir, 'LICENSE'), path.join(out, family + '-LICENSE.txt'));
  }
  fs.copyFileSync(path.join(libs, 'three', 'LICENSE'), path.join(out, 'three-LICENSE.txt'));
  fs.copyFileSync(path.join(libs, 'fflate', 'LICENSE'), path.join(out, 'fflate-LICENSE.txt'));
  await esbuild.build({
    entryPoints: [path.join(root, 'selection-zip.js')],
    outfile: path.join(out, 'selection.min.js'),
    format: 'iife', bundle: true, globalName: 'StolarZip', minify: true,
    legalComments: 'inline', target: 'es2021', charset: 'utf8',
    banner: {js: '/*! STOLAR · fflate (MIT). See fflate-LICENSE.txt. */'},
  });
  await esbuild.build({
    entryPoints: [path.join(root, 'viewer-3d.js')],
    outfile: path.join(out, 'viewer.min.js'),
    format: 'iife', bundle: true, globalName: 'Stolar3D', minify: true,
    legalComments: 'inline', target: 'es2021', charset: 'utf8',
    banner: {js: '/*! STOLAR · three.js (MIT) · Draco (Apache 2.0). See the accompanying licences. */'},
    plugins: [{
      name: 'offline-draco',
      setup(build) {
        build.onResolve({filter: /^stolar:draco$/}, () => ({path: 'decoder', namespace: 'stolar'}));
        build.onLoad({filter: /^decoder$/, namespace: 'stolar'}, () => {
          const get = (file, mode) => fs.readFileSync(path.join(draco, file)).toString(mode);
          return {loader: 'js', contents:
            'export const wrapper = ' + JSON.stringify(get('draco_wasm_wrapper.js', 'utf8')) + ';\n' +
            'export const binary = ' + JSON.stringify(get('draco_decoder.wasm', 'base64')) + ';'};
        });
      },
    }],
  });
}
bundle().catch(error => { console.error(error); process.exitCode = 1; });
