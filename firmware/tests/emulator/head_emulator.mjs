// The head around the firmware: an emulated Raspberry Pi Pico (rp2040js) that runs the real .uf2, with models of the
// flash chip, the ADXL345 tilt sensor, and the motor that turns the head.
//
// Nothing here replaces a bench test. The model is told how the head behaves (see `Head`); it does not measure it.
import { existsSync, readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { RP2040, USBCDC, GPIOPinState } from 'rp2040js';

const HERE = dirname(fileURLToPath(import.meta.url));
const FLASH_START = 0x10000000;
const CYCLE_NS = 8; // the SDK runs the Pico at 125 MHz

export const PIN = { switchFirst: 2, en: 11, step: 12, dir: 13, sda: 14, scl: 15, led: 25 };

function loadBootrom() {
  // The boot ROM is not part of the npm package. Take demo/bootrom.ts from the rp2040js source repository.
  const path = process.env.RP2040_BOOTROM ?? join(HERE, 'bootrom.ts');
  if (!existsSync(path)) throw new Error(`Boot ROM not found: ${path} (see firmware/README.md)`);
  const words = readFileSync(path, 'utf8').split('Uint32Array(')[1].match(/0x[0-9a-f]+/g).map(Number);
  return new Uint32Array(words);
}

export function uf2Path() {
  const path = process.env.HEAD_UF2 ?? join(HERE, '../../pico_head/build/detecam_head.uf2');
  if (!existsSync(path)) throw new Error(`Firmware not found: ${path} (build it, or set HEAD_UF2)`);
  return path;
}

function loadUf2(path, flash) {
  const file = readFileSync(path);
  for (let at = 0; at < file.length; at += 512) {
    const address = file.readUInt32LE(at + 12);
    const size = file.readUInt32LE(at + 16);
    flash.set(file.subarray(at + 32, at + 32 + size), address - FLASH_START);
  }
}

// ---------------------------------------------------------------- flash chip

// rp2040js maps the flash for reading but has no erase or program commands. The boot ROM sends them byte by byte
// through the SSI data register and moves the chip select by hand, so they are decoded from there.
function addFlashChip(mcu) {
  const CHIP_SELECT = 0x0c, FORCED_LOW = 2;                           // IO_QSPI: control register, OUTOVER field
  const SSIENR = 0x08, RXFLR = 0x24, SR = 0x28, DR0 = 0x60;           // SSI
  const TFNF = 2, TFE = 4, RFNE = 8;
  const io = mcu.findPeripheral(0x40018000);
  const ssi = mcu.findPeripheral(0x18000000);
  const readSsi = ssi.readUint32.bind(ssi);
  const writeSsi = ssi.writeUint32.bind(ssi);
  const registers = new Map();
  let selected = false, unlocked = false, sent = [], received = [];

  const answer = (byte) => {
    if (!selected) return 0;
    const n = sent.push(byte) - 1;
    return sent[0] === 0x4b && n >= 5 ? 0xd0 + n - 5 : 0;             // unique id; 0 as status means "not busy"
  };
  const run = ([command, a2, a1, a0, ...data]) => {
    const address = (a2 << 16) | (a1 << 8) | a0;
    if (unlocked && command === 0x20) mcu.flash.fill(0xff, address & ~0xfff, (address & ~0xfff) + 0x1000);
    if (unlocked && command === 0x02) data.forEach((byte, i) => { mcu.flash[address + i] &= byte; });
    if (command !== 0x05) unlocked = command === 0x06;                // "write enable" holds for one command
  };
  io.readUint32 = (offset) => registers.get(offset) ?? 0;
  io.writeUint32 = (offset, value) => {
    registers.set(offset, value);
    if (offset !== CHIP_SELECT) return;
    const low = ((value >> 8) & 3) === FORCED_LOW;
    if (selected && !low) run(sent);
    if (selected !== low) sent = [];
    selected = low;
  };
  ssi.writeUint32 = (offset, value) => {
    if (offset === SSIENR && value === 0) received = [];              // switching the SSI off empties its FIFOs
    if (offset === DR0) received.push(answer(value & 0xff));
    else writeSsi(offset, value);
  };
  ssi.readUint32 = (offset) => {
    if (offset === DR0) return received.shift() ?? 0;
    if (offset === RXFLR) return received.length;
    if (offset === SR) return TFNF | TFE | (received.length ? RFNE : 0);
    return readSsi(offset);
  };
}

// i2c_init() resets the bus controller through the RESETS block, which rp2040js does not pass on. Without this, a
// transfer that broke off would leave its flags and bytes behind for ever, unlike on the real chip.
function addI2cReset(mcu) {
  const resets = mcu.findPeripheral(0x4000c000);
  const write = resets.writeUint32.bind(resets);
  resets.writeUint32 = (offset, value) => {
    write(offset, value);
    if (offset !== 0 || !(value & (1 << 4))) return;                  // I2C1
    const i2c = mcu.i2c[1];
    i2c.rxFIFO.reset();
    i2c.txFIFO.reset();
    Object.assign(i2c, { state: 0, busy: false, stop: false, pendingRestart: false });
    Object.assign(i2c, { enable: 0, abortSource: 0, intRaw: 0 });
  };
}

// ---------------------------------------------------------------- the head: motor, worm gear, tilt sensor

export class Head {
  constructor(clock, options) {
    this.clock = clock;
    this.angle = options.angle ?? 0;           // degrees, + = the top leans toward the room
    this.gear = options.gear ?? 51;            // what the real gearbox turns out to be
    this.turns = options.turns ?? 1;           // -1: the motor turns the other way
    this.stuck = false;
    this.sensorPresent = options.sensorPresent ?? true;
    this.noise = options.noise ?? 0.8;         // LSB, roughly the datasheet noise at 200 Hz
    this.enabled = false;
    this.forward = false;
    this.steps = [];                           // {ns, forward} of every step while the driver was on
    this.fifo = [];
    this.registers = new Uint8Array(64);
    this.registers[0] = 0xe5;
    this.seed = 1;
    const sample = clock.createAlarm(() => {
      sample.schedule(5e6);
      this.sample();
    });
    sample.schedule(5e6);
  }

  random() {                                   // the same noise in every run
    this.seed = (Math.imul(this.seed, 1103515245) + 12345) & 0x7fffffff;
    return this.seed / 0x40000000 - 1;
  }

  step() {
    if (!this.enabled) return;
    this.steps.push({ ns: this.clock.nanos, forward: this.forward });
    if (!this.stuck) this.angle += ((this.forward ? 1 : -1) * this.turns * 360) / (1600 * this.gear);
  }

  sample() {
    if (this.registers[0x2d] !== 0x08) return; // standby
    const rad = (this.angle * Math.PI) / 180;
    const xyz = [-265 * Math.sin(rad) + 6.6, 0, 256 * Math.cos(rad) - 5.1];
    this.fifo.push(xyz.map((v) => Math.round(v + this.noise * (this.random() + this.random()))));
    if (this.fifo.length > 32) this.fifo.shift();
  }

  connect(i2c) {
    const later = (work) => this.clock.createAlarm(work).schedule(22500); // nine bits at 400 kHz
    let register = 0, first = true, reading = null;
    i2c.onConnect = (address, mode) => later(() => {
      if (mode === 0) first = true;
      reading = null;
      i2c.completeConnect(this.sensorPresent && address === 0x53);
    });
    i2c.onWriteByte = (value) => later(() => {
      if (first) register = value;
      else this.registers[register++ & 63] = value;
      first = false;
      i2c.completeWrite(this.sensorPresent);
    });
    i2c.onReadByte = () => later(() => {
      let value = this.registers[register & 63];
      if (register === 0x39) value = this.fifo.length;
      if (register >= 0x32 && register <= 0x37) {
        reading ??= this.fifo.shift() ?? [0, 0, 0];
        const at = register - 0x32;
        value = (reading[at >> 1] >> (at & 1 ? 8 : 0)) & 0xff;
      }
      register++;
      i2c.completeRead(value);
    });
  }
}

// ---------------------------------------------------------------- the board

export class HeadEmulator {
  // options: Head options, plus `flash` (the flash of an earlier run, to test a restart)
  constructor(options = {}) {
    this.mcu = new RP2040();
    this.clock = this.mcu.clock;
    this.mcu.logger = { debug() {}, warn() {}, info() {}, error() {} };
    this.mcu.loadBootrom(loadBootrom());
    if (options.flash) this.mcu.flash.set(options.flash);
    else {
      this.mcu.flash.fill(0xff);
      loadUf2(uf2Path(), this.mcu.flash);
    }
    addFlashChip(this.mcu);
    addI2cReset(this.mcu);
    this.head = new Head(this.clock, options);
    this.head.connect(this.mcu.i2c[1]);
    this.lines = [];
    this.next = 1;
    this.watchdogBites = 0;
    this.shorted = {};
    this.pinLog = [];                          // {ns, pin, state} of every change on the nine switch lines and EN
    const watchdog = this.mcu.findPeripheral(0x40058000);
    watchdog.onWatchdogTrigger = () => {       // the real chip would restart here
      this.watchdogBites++;
      watchdog.alarm.enable = false;
    };
    this.wirePins();
    this.wireUsb();
    this.mcu.core.PC = FLASH_START;
  }

  get ns() { return this.clock.nanos; }
  get us() { return this.clock.nanos / 1000; }

  level(pin) {
    const state = this.mcu.gpio[pin].value;
    return state === GPIOPinState.High ? 1 : state === GPIOPinState.Low ? 0 : null; // null: not driven
  }

  // Levels of GP2..GP10 (CTRL1..CTRL9) as in the wiring table, or null while a line is not driven.
  switchLines() {
    let bits = 0;
    for (let i = 0; i < 9; i++) {
      const level = this.level(PIN.switchFirst + i);
      if (level === null) return null;
      bits |= level << (PIN.switchFirst + i);
    }
    return bits;
  }

  wirePins() {
    const { gpio } = this.mcu;
    gpio.forEach((pin, number) => {
      const readBack = () => {
        const driven = this.level(number);
        const idle = number === PIN.sda || number === PIN.scl; // pulled up on the sensor board
        pin.setInputValue(Boolean(this.shorted[number] ?? driven ?? idle));
      };
      pin.addListener(readBack);
      pin.readBack = readBack;
      readBack();
    });
    const watched = [...Array(9).keys()].map((i) => i + PIN.switchFirst).concat(PIN.en);
    for (const pin of watched) gpio[pin].addListener((state) => this.pinLog.push({ ns: this.ns, pin, state }));
    gpio[PIN.en].addListener(() => { this.head.enabled = this.level(PIN.en) === 0; });
    gpio[PIN.dir].addListener(() => { this.head.forward = this.level(PIN.dir) === 1; });
    gpio[PIN.step].addListener(() => { if (this.level(PIN.step) === 1) this.head.step(); });
  }

  wireUsb() {
    this.usb = new USBCDC(this.mcu.usbCtrl);
    this.connected = false;
    this.usb.onDeviceConnected = () => { this.connected = this.news = true; };
    let text = '';
    this.usb.onSerialData = (bytes) => {
      this.onBytes?.(bytes);
      text += Buffer.from(bytes).toString('latin1');
      const parts = text.split('\n');
      text = parts.pop();
      this.lines.push(...parts);
      this.news = true;
    };
  }

  // Puts a voltage on one of the analog inputs: 0 = GP26 (pin 31), 3 = a third of the board's own supply.
  touch(input, volts) { this.mcu.adc.channelValues[input] = Math.round((volts / 3.3) * 4096); }

  // A wiring fault holds the pin at `level`, whatever the firmware drives.
  short(pin, level) {
    this.shorted[pin] = level;
    this.mcu.gpio[pin].readBack();
  }

  setPortOpen(open) { this.usb.cdcSetControlLineState(open ? 3 : 0); }

  // `done` is asked again whenever something arrived over USB.
  run(ms, done = () => false) {
    const { clock } = this;
    const { core } = this.mcu;
    const end = clock.nanos + ms * 1e6;
    if (done()) return true;
    while (clock.nanos < end) {
      if (core.waiting) {
        const next = clock.nanosToNextAlarm;
        clock.tick(next > 0 ? Math.min(next, end - clock.nanos) : CYCLE_NS);
      } else {
        clock.tick(core.executeInstruction() * CYCLE_NS);
      }
      if (this.news) {
        this.news = false;
        if (done()) return true;
      }
    }
    return false;
  }

  boot() {
    if (!this.run(3000, () => this.connected)) throw new Error('USB serial port did not come up');
    this.run(300);                             // the sensor needs 32 readings
    return this;
  }

  write(text) { for (const byte of Buffer.from(text, 'latin1')) this.usb.sendSerialByte(byte); }

  // Runs until a line starts with `start`; earlier lines are kept in `lines`.
  waitFor(start, ms) {
    const find = () => this.lines.findIndex((line) => line.startsWith(start));
    if (!this.run(ms, () => find() >= 0)) {
      throw new Error(`No "${start}" within ${ms} ms. Got: ${JSON.stringify(this.lines)}`);
    }
    return this.lines.splice(find(), 1)[0];
  }

  command(text, ms = 200) {
    const tag = `#${this.next++} `;
    this.write(tag + text + '\n');
    return this.waitFor(tag, ms).slice(tag.length);
  }

  // As a host does while a move runs: keeps talking, or the firmware takes it for lost.
  waitTalking(start, ms) {
    const end = this.ns + ms * 1e6;
    while (this.ns < end) {
      const at = this.lines.findIndex((line) => line.startsWith(start));
      if (at >= 0) return this.lines.splice(at, 1)[0];
      this.command('ping');
      this.run(50);
    }
    throw new Error(`No "${start}" within ${ms} ms. Got: ${JSON.stringify(this.lines)}`);
  }
}

export const startHead = (options) => new HeadEmulator(options).boot();

// "ok sw=3 deg=1.5" -> { sw: 3, deg: 1.5 }
export function fields(line) {
  return Object.fromEntries(line.split(' ').filter((w) => w.includes('=')).map((w) => {
    const [name, value] = w.split('=');
    return [name, value !== '' && Number.isFinite(Number(value)) ? Number(value) : value];
  }));
}
