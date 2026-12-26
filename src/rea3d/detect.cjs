// One isolated inference per oriented RGB frame. No filenames or text are sent.
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const root = path.resolve(process.argv[2], 'node_modules');
const human = path.join(root, '@vladmandic/human');
const wasm = path.join(root, '@tensorflow/tfjs-backend-wasm');
const version = dir => JSON.parse(fs.readFileSync(path.join(dir, 'package.json'), 'utf8')).version;
if (version(human) !== '3.3.6' || version(wasm) !== '4.22.0') throw Error('unexpected model runtime');

globalThis.fetch = async url => {
  const filename = path.basename(String(url));
  if (!/^centernet\.(bin|json)$/.test(filename)) throw Error('unknown asset');
  return new Response(fs.readFileSync(path.join(human, 'models', filename)));
};
const {Human} = require(path.join(human, 'dist/human.node-wasm.js'));
const runtime = new Human({
  backend: 'wasm', wasmPath: path.join(wasm, 'dist') + path.sep, wasmPlatformFetch: false,
  modelBasePath: 'models/', cacheModels: false, debug: false,
  filter: {enabled: false}, body: {enabled: false}, face: {enabled: false}, gesture: {enabled: false},
  hand: {enabled: false}, object: {enabled: true, maxDetected: 12, minConfidence: .35}
});
async function main() {
  await runtime.load();
  if (!runtime.models.loaded().includes('centernet')) {
    throw Error('model missing');
  }
  if (process.argv[3] === 'check') return;
  const pixels = new Uint8Array(fs.readFileSync(0));
  const input = runtime.tf.tensor(pixels, [1, Number(process.argv[3]), Number(process.argv[4]), 3], 'float32');
  const result = await runtime.detect(input);
  input.dispose();
  if (result.error) throw Error('inference failed');
  const items = result.object.map(o => [o.label, o.score, o.boxRaw]);
  process.stdout.write(JSON.stringify(items));
}
main().catch(() => { process.exitCode = 1; });
