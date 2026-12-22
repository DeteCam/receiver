// The emulated head as a program: what arrives on standard input goes to its USB serial port, what the head says comes
// out on standard output. It runs no faster than real time, so a host program can be tested against the real firmware.
// Usage: node serial_bridge.mjs '{"angle": 1.7}'   (options of HeadEmulator)
import { startHead } from './head_emulator.mjs';

const SLICE_MS = 2;
const pico = startHead(JSON.parse(process.argv[2] ?? '{}'));
pico.onBytes = (bytes) => process.stdout.write(Buffer.from(bytes));
process.stdin.on('data', (bytes) => pico.write(bytes.toString('latin1')));
process.stdin.on('end', () => process.exit(0));

const offset = performance.now() - pico.ns / 1e6;
function slice() {
  pico.run(SLICE_MS);
  pico.lines.length = 0;
  const ahead = pico.ns / 1e6 + offset - performance.now();
  if (ahead > 1) setTimeout(slice, ahead);
  else setImmediate(slice);
}
slice();
