// Antenna switch, commands, and settings, checked on the real .uf2 in an emulated Pico.
import assert from 'node:assert/strict';
import { readdirSync, readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { test } from 'node:test';
import { PIN, fields, startHead } from './head_emulator.mjs';

const HARDWARE = process.env.HARDWARE_DOCS ?? join(dirname(fileURLToPath(import.meta.url)), '../../../hardware');
const ALL_OFF = 0x08c;

// The truth table people wire and test by (hardware/배선표.md, 4.2). A row starts with the state and holds nine
// levels, CTRL1 to CTRL9: "| CH1 | H L H | H H H | L L L | `0x0F4` |". The row that is not a channel is "all off".
const asLevels = (lines) => lines.reduce((sum, level, i) => sum | (level << (PIN.switchFirst + i)), 0);

function documentedLevels() {
  const levels = new Map();
  for (const file of readdirSync(HARDWARE).filter((name) => name.endsWith('.md'))) {
    for (const line of readFileSync(join(HARDWARE, file), 'utf8').split('\n')) {
      const cells = line.split('|').map((cell) => cell.trim()).slice(1, -1);
      const lines = cells.slice(1).filter((cell) => /^[HL]( [HL])*$/.test(cell)).join(' ').split(' ');
      if (lines.length !== 9) continue;
      const state = Number(/^CH(\d+)$/.exec(cells[0])?.[1] ?? 0);
      const value = asLevels(lines.map((level) => (level === 'H' ? 1 : 0)));
      const written = cells.map((cell) => /^`(0x[0-9a-f]+)`$/i.exec(cell)?.[1]).find(Boolean);
      assert.equal(Number(written ?? value), value, `${file}: the number in the row of ${cells[0]} does not fit its levels`);
      assert.equal(levels.get(state) ?? value, value, `${file}: ${cells[0]} is documented twice, differently`);
      levels.set(state, value);
    }
  }
  return levels;
}

test('starts with the motor off and all antenna ports off', () => {
  const pico = startHead();
  assert.equal(pico.level(PIN.en), 1);
  assert.equal(pico.switchLines(), ALL_OFF);
  assert.equal(pico.head.steps.length, 0);
  const low = pico.pinLog.filter(({ pin, state }) => pin === PIN.en && state === 0);
  assert.deepEqual(low, [], 'EN must never be low, not even for a moment');
  const patterns = new Set();
  const seen = {};
  for (const { pin, state } of pico.pinLog) {
    if (pin === PIN.en) continue;
    seen[pin] = state;
    const lines = Array.from({ length: 9 }, (_, i) => seen[PIN.switchFirst + i]);
    if (lines.every((level) => level === 0 || level === 1)) patterns.add(asLevels(lines));
  }
  assert.deepEqual([...patterns], [ALL_OFF], 'no antenna port may open while the board starts');
});

test('reads the voltage of a loose wire and of its own supply', () => {
  const pico = startHead();
  pico.touch(3, 4.71 / 3);
  for (const volts of [0, 0.4, 0.51, 3.2]) {
    pico.touch(0, volts);
    const seen = fields(pico.command('volt'));
    assert.ok(Math.abs(seen.pin - volts) < 0.002, `${seen.pin} V instead of ${volts} V`);
    assert.ok(Math.abs(seen.supply - 4.71) < 0.02, `${seen.supply} V instead of 4.71 V`);
  }
  pico.touch(4, 0.706);                        // the chip's own sensor at 27 degrees
  assert.ok(Math.abs(fields(pico.command('stat')).temp - 27) < 0.5);
});

test('looks for a connection between two loose wires, and lets go of them', () => {
  const HIGH = 26, LOW = 27;
  const pico = startHead();
  const held = () => [pico.level(LOW), Boolean(pico.mcu.gpio[HIGH].pullupEnabled)];
  assert.deepEqual(held(), [null, false], 'nothing may drive the two pins before they are asked for');
  pico.touch(0, 0.004);
  assert.ok(fields(pico.command('touch')).pin < 0.05);
  assert.deepEqual(held(), [0, true]);
  pico.touch(0, 3.28);
  assert.ok(fields(pico.command('touch')).pin > 2.5);
  pico.command('volt');
  assert.deepEqual(held(), [null, false], 'a voltmeter does not pull at what it measures');
  pico.command('touch');
  pico.run(2500);                              // the host is gone
  assert.deepEqual(held(), [null, false]);
});

test('sets the documented control levels for all 17 states', () => {
  const documented = documentedLevels();
  assert.equal(documented.size, 17, 'truth table not found in hardware/*.md');
  const pico = startHead();
  for (let state = 16; state >= 0; state--) {
    const reply = fields(pico.command(`sw ${state}`));
    assert.equal(pico.switchLines(), documented.get(state), `state ${state}`);
    assert.equal(reply.pads, documented.get(state), `read-back of state ${state}`);
    assert.equal(reply.sw, state);
  }
});

test('changes all nine lines at the same moment and reports when', () => {
  const pico = startHead();
  let expected = 0;
  for (const state of [1, 9, 16, 8, 0, 12, 3]) {
    pico.pinLog.length = 0;
    const reply = fields(pico.command(`sw ${state}`));
    const times = new Set(pico.pinLog.map(({ ns }) => ns));
    assert.equal(times.size, 1, `state ${state}: lines changed at ${[...times]}`);
    assert.ok(Math.abs(reply.t - [...times][0] / 1000) <= 2, `reported ${reply.t} us, changed at ${[...times][0] / 1000} us`);
    assert.equal(reply.seq, ++expected);
  }
});

test('finds a control line that is shorted to ground', () => {
  const pico = startHead();
  pico.short(PIN.switchFirst + 1, 0);          // CTRL2
  const reply = fields(pico.command('sw 9'));  // wants CTRL2 high
  assert.equal(reply.pads, 0x700);
  assert.equal(pico.switchLines(), 0x708);
});

test('refuses what it cannot do', () => {
  const pico = startHead();
  const cases = {
    'sw 17': 'err value 0..16', 'sw -1': 'err value 0..16', 'sw 1x': 'err value 0..16', sw: 'err args 1',
    'sw 1 2': 'err args 1', 'swbits 0x800': 'err value 0x000..0x7fc', 'swbits 0x003': 'err value 0x000..0x7fc', 'nod 40.5': 'err value -40..40',
    'nod nan': 'err value -40..40', 'nod inf': 'err value -40..40', 'jog 361': 'err value -360..360', 'hold 2': 'err value 0..1',
    'set accel 3': 'err value 0.100000..2.00000', 'set dir 0': 'err value -1..1', 'set nothing 1': 'err name',
    open: 'err command',
  };
  for (const [line, reply] of Object.entries(cases)) {
    const got = pico.command(line);
    if (line.startsWith('set ')) assert.match(got, /^err (value|name)/, line);
    else assert.equal(got, reply, line);
  }
  assert.equal(pico.switchLines(), ALL_OFF);
  assert.equal(pico.head.steps.length, 0);
  pico.command('nod 20');
  assert.equal(pico.command('nod 0'), 'err busy');
  assert.equal(pico.command('set zero 1'), 'err busy');
  assert.equal(pico.command('save'), 'err busy');
});

test('drops a line that is too long instead of running a part of it', () => {
  const pico = startHead();
  pico.write(`${' '.repeat(90)}sw 5\n`);
  pico.write(`sw 3${' '.repeat(90)}\n`);
  pico.run(20);
  assert.equal(pico.switchLines(), ALL_OFF);
  assert.match(pico.command('ping'), /^ok/);
});

test('keeps saved settings over a restart and falls back to defaults if they are damaged', () => {
  const pico = startHead();
  assert.equal(fields(pico.command('get')).saved, 0);
  assert.match(pico.command('set zero 1.25'), /^ok zero=1\.25/);
  assert.equal(pico.command('save', 2000), 'ok');
  const flash = pico.mcu.flash.slice();
  const again = fields(startHead({ flash }).command('get'));
  assert.deepEqual([again.zero, again.saved], [1.25, 1]);
  flash[2 * 1024 * 1024 - 4096 + 8] ^= 1;
  const damaged = fields(startHead({ flash }).command('get'));
  assert.deepEqual([damaged.zero, damaged.saved], [0, 0]);
});
