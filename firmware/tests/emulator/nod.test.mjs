// Nodding and the angle that is reported with each switch state, checked on the real .uf2 in an emulated Pico.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { PIN, fields, startHead } from './head_emulator.mjs';

const STEPS_PER_DEGREE = (1600 * 51) / 360;
const steady = (head, target) => Math.abs(head.angle - target) <= 0.5;

test('nods to -40, 0 and +40 degrees and switches the motor driver off', () => {
  const pico = startHead({ angle: 1.7 });
  for (const target of [-40, 0, 40, 0]) {
    assert.match(pico.command(`nod ${target}`), /^ok from=/);
    const done = pico.waitTalking('! nod', 8000);
    assert.match(done, /^! nod done/, done);
    assert.ok(steady(pico.head, target), `head at ${pico.head.angle.toFixed(2)}, wanted ${target}`);
    assert.equal(pico.level(PIN.en), 1, 'the driver must be off when the nod is reported as done');
    assert.match(pico.command('stat'), /motor=off/);
  }
});

test('keeps to the speed and acceleration limits of the head', () => {
  const pico = startHead();
  pico.command('nod 40');
  pico.waitTalking('! nod', 8000);
  const times = pico.head.steps.slice(1).map(({ ns }) => ns / 1e9); // the first step only wakes the driver up
  const speed = [];
  for (let i = 100; i < times.length; i += 100) {
    speed.push({ at: (times[i] + times[i - 100]) / 2, deg: 100 / STEPS_PER_DEGREE / (times[i] - times[i - 100]) });
  }
  const top = Math.max(...speed.map(({ deg }) => deg));
  assert.ok(top <= 20.2 && top > 19, `top speed ${top.toFixed(1)} deg/s`);
  const limit = (2 * 180) / Math.PI;           // FR-8: 2 rad/s^2
  for (let i = 1; i < speed.length; i++) {
    const accel = Math.abs(speed[i].deg - speed[i - 1].deg) / (speed[i].at - speed[i - 1].at);
    assert.ok(accel <= limit * 1.05, `acceleration ${accel.toFixed(0)} deg/s^2 at step ${i * 100}`);
  }
});

test('corrects itself when the gear ratio is not quite the one it assumes', () => {
  const pico = startHead({ gear: 50 });
  pico.command('nod 40');
  const done = pico.waitTalking('! nod', 8000);
  assert.match(done, /^! nod done/);
  assert.ok(fields(done).moves >= 2);
  assert.ok(steady(pico.head, 40), `head at ${pico.head.angle}`);
});

test('slows down on "stop" instead of stopping dead', () => {
  const pico = startHead();
  pico.command('nod 40');
  pico.run(1200);
  const before = pico.head.angle;
  pico.command('stop');
  pico.waitTalking('! stopped', 1000);
  const slide = pico.head.angle - before;      // v^2 / 2a = 1.7 degrees from full speed
  assert.ok(slide > 0.5 && slide < 3, `slid ${slide.toFixed(2)} degrees`);
  assert.equal(pico.level(PIN.en), 1);
});

test('reports the head angle that belongs to the state that just ended', () => {
  const pico = startHead({ angle: -40 });
  pico.command('sw 1');
  pico.run(200);
  const first = fields(pico.command('sw 2'));
  assert.ok(first.n >= 39 && first.n <= 42, `n=${first.n}`);
  assert.ok(Math.abs(first.deg + 40) < 0.1, `deg=${first.deg}`);
  pico.head.angle = -39;                       // somebody pushes the head while state 2 is measured
  pico.run(200);
  const second = fields(pico.command('sw 3'));
  assert.ok(second.hi - first.deg > 0.6, 'the push must be visible in the highest reading');
});

test('runs a whole measurement: three nods with 17 switch states each', () => {
  const pico = startHead({ angle: -2 });
  let changes = 0;
  for (const target of [-40, 0, 40]) {
    pico.command(`nod ${target}`);
    assert.match(pico.waitTalking('! nod', 8000), /^! nod done/);
    const stepsBefore = pico.head.steps.length;
    for (let state = 0; state <= 16; state++) {
      const reply = fields(pico.command(`sw ${state}`));
      assert.equal(reply.seq, ++changes);
      pico.run(200);                           // five packets of a camera that sends 26 per second
    }
    pico.command('sw 0');
    changes++;
    assert.equal(pico.head.steps.length, stepsBefore, 'the motor must not move while the antennas are measured');
    assert.equal(pico.level(PIN.en), 1);
  }
});
