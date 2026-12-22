// What stops the motor and switches the antennas off, checked on the real .uf2 in an emulated Pico.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { PIN, fields, startHead } from './head_emulator.mjs';

const ALL_OFF = 0x08c;

for (const [name, spoil] of [
  ['the head is stuck', (pico) => { pico.head.stuck = true; }],
  ['the motor turns the wrong way', (pico) => { pico.head.turns = -1; }],
]) {
  test(`cuts the motor off when ${name}`, () => {
    const pico = startHead();
    spoil(pico);
    pico.command('nod 40');
    const notice = pico.waitTalking('! fault', 4000);
    assert.match(notice, /^! fault track/);
    assert.equal(pico.level(PIN.en), 1);
    assert.ok(Math.abs(pico.head.angle) < 9, `head went to ${pico.head.angle.toFixed(1)}`);
    assert.equal(pico.command('nod 0'), 'err fault track');
    assert.equal(pico.command('clear'), 'ok');
    pico.head.stuck = false;
    pico.head.turns = 1;
    assert.match(pico.command('nod 0'), /^ok/);
    assert.match(pico.waitTalking('! nod', 8000), /^! nod done/);
  });
}

test('cuts the motor off beyond 45 degrees, but lets the head come back', () => {
  const pico = startHead({ angle: 43 });
  pico.command('jog 10');
  assert.match(pico.waitTalking('! fault', 4000), /^! fault limit/);
  assert.equal(pico.level(PIN.en), 1);
  assert.ok(pico.head.angle < 47, `head went to ${pico.head.angle.toFixed(1)}`);
  pico.command('clear');
  pico.run(200);
  pico.command('nod 40');
  assert.match(pico.waitTalking('! nod', 4000), /^! nod done/);
});

test('cuts a jog off when the sensor answers but its angle is frozen', () => {
  const pico = startHead();
  pico.head.sample();
  const frozen = pico.head.fifo.at(-1);
  pico.head.sample = () => { if (pico.head.fifo.push(frozen) > 32) pico.head.fifo.shift(); };
  pico.command('jog 60');
  assert.match(pico.waitTalking('! fault', 4000), /^! fault track/);
  assert.equal(pico.level(PIN.en), 1);
  assert.ok(Math.abs(pico.head.angle) < 9, `head went to ${pico.head.angle.toFixed(1)}`);
});

test('lets a jog find out that the motor turns the wrong way', () => {
  const pico = startHead();
  pico.head.turns = -1;
  pico.command('jog 8');
  const done = pico.waitTalking('! jog', 4000);
  assert.match(done, /^! jog done/);
  assert.ok(Math.abs(fields(done).deg + 8) < 0.5, done);
});

test('holds the motor for 0.18 s after the last step, then reports with the driver off', () => {
  const pico = startHead();
  pico.command('nod 5');
  const done = fields(pico.waitTalking('! nod', 4000));
  const last = pico.head.steps.at(-1).ns / 1000;
  const held = done.t - last;
  assert.ok(held > 175e3 && held < 195e3, `held for ${(held / 1000).toFixed(1)} ms`);
  assert.equal(pico.level(PIN.en), 1);
});

test('cuts the motor off when the tilt sensor falls silent', () => {
  const pico = startHead();
  pico.command('nod 40');
  pico.run(700);
  pico.head.sensorPresent = false;
  assert.match(pico.waitTalking('! fault', 500), /^! fault sensor/);
  assert.equal(pico.level(PIN.en), 1);
  pico.command('clear');
  assert.equal(pico.command('nod 0'), 'err sensor');
  pico.head.sensorPresent = true;
  pico.head.registers[0x2d] = 0;               // it lost its settings together with its power
  pico.waitTalking('! sensor found', 1500);
  pico.run(300);
  assert.match(pico.command('nod 0'), /^ok/);
});

test('will not move without a tilt sensor', () => {
  const pico = startHead({ sensorPresent: false });
  assert.equal(pico.command('nod 10'), 'err sensor');
  assert.equal(pico.command('jog 10'), 'err sensor');
  assert.equal(pico.command('ang'), 'err sensor');
  assert.equal(pico.head.steps.length, 0);
});

test('goes to the safe state when the host falls silent', () => {
  const pico = startHead();
  pico.command('sw 7');
  pico.command('hold 1');
  pico.command('nod 40');
  const silentFrom = pico.us;
  pico.waitFor('! host lost', 2500);
  assert.ok(pico.us - silentFrom > 1.9e6 && pico.us - silentFrom < 2.1e6);
  const change = fields(pico.waitFor('! switch', 10));
  assert.deepEqual([change.sw, change.before, change.pads], [0, 7, ALL_OFF]);
  assert.equal(pico.switchLines(), ALL_OFF);
  pico.run(1000);
  assert.equal(pico.level(PIN.en), 1);
  const steps = pico.head.steps.length;
  pico.run(1000);
  assert.equal(pico.head.steps.length, steps);
  assert.match(pico.command('stat'), /motor=off hold=0 .* lost=1/);
});

test('goes to the safe state when the host closes the port', () => {
  const pico = startHead();
  pico.command('sw 7');
  pico.command('hold 1');
  pico.command('jog 2');
  pico.waitTalking('! jog done', 3000);
  assert.equal(pico.level(PIN.en), 0, 'hold keeps the driver on');
  pico.setPortOpen(false);
  pico.run(20);
  assert.equal(pico.switchLines(), ALL_OFF);
  assert.equal(pico.level(PIN.en), 1);
  pico.setPortOpen(true);
  pico.run(20);
  assert.equal(fields(pico.command('stat')).lost, 1);
});

test('has a running watchdog that bites within a second when the program hangs', () => {
  const pico = startHead();
  pico.run(3000);
  assert.equal(pico.watchdogBites, 0, 'must not bite while the program runs');
  pico.clock.tick(1.05e9);                     // time passes, but no instruction is executed
  assert.ok(pico.watchdogBites >= 1);
});
