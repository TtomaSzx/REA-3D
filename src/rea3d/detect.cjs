// One model per batch, one inference per RGB frame. No filenames or text are sent.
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
  skipAllowed: false, backend: 'wasm', wasmPath: path.join(wasm, 'dist') + path.sep, wasmPlatformFetch: false,
  modelBasePath: 'models/', cacheModels: false, debug: false,
  filter: {enabled: false}, body: {enabled: false}, face: {enabled: false}, gesture: {enabled: false},
  hand: {enabled: false}, object: {enabled: true, skipFrames: 0, skipTime: 0, maxDetected: 12, minConfidence: .35}
});
async function main() {
  await runtime.load();
  if (!runtime.models.loaded().includes('centernet')) {
    throw Error('model missing');
  }
  process.stdout.write('"ready"\n');
  const chunks = process.stdin[Symbol.asyncIterator]();
  let pending = Buffer.alloc(0);
  async function read(size) {
    const bytes = Buffer.allocUnsafe(size);
    let offset = 0;
    while (offset < size) {
      if (!pending.length) {
        const chunk = await chunks.next();
        if (chunk.done) throw Error('end of input');
        pending = chunk.value;
      }
      const count = pending.copy(bytes, offset, 0, size - offset);
      offset += count;
      pending = pending.subarray(count);
    }
    return bytes;
  }
  for (;;) {
    const header = await read(8);
    const h = header.readUInt32BE(0), w = header.readUInt32BE(4);
    if (Math.min(h, w) < 32 || Math.max(h, w) > 1024) throw Error('invalid dimensions');
    const pixels = await read(h * w * 3);
    const input = runtime.tf.tensor(new Uint8Array(pixels.buffer, pixels.byteOffset, pixels.length),
                                    [1, h, w, 3], 'float32');
    try {
      const result = await runtime.detect(input);
      if (result.error) throw Error('inference failed');
      const items = result.object.map(o => [o.label, o.score, o.boxRaw]);
      process.stdout.write(JSON.stringify(items) + '\n');
    } finally {
      input.dispose();
    }
  }
}
main().catch(() => { process.exit(1); });
