// What the page tries with the receiver: one whole inspection with all messages of the contract, and the numbers of
// docs U31.
//
// Needs the fake receiver (detecam/fake.py): only that one echoes, and goes through an inspection without the parts.

import { Conversation, Interrupted, Refused } from "./protocol.js";
import { CAMERA_SPOTS, HELPER, LODGING, POSE_ERROR } from "./sample_room.js";

export const RECONNECTS = 100;          // docs U31
const SPEED_SIZES = [10_000, 100_000];  // bytes, there and back
const LARGEST_ECHO = 50_000;            // an answer may have 64,000 bytes, so 100 kB come back in two

const HANG_UP_LIMIT_S = 10;             // the receiver lets go at once, or 3 s later if our "received" got lost
const SPARE_S = 10;                     // contract, section 4: gone for this much longer than max_s means failed
const FIRST_LIMIT_S = 60;               // for the first connection: the user may have to confirm the pairing
const RETRY_S = 1;
const MOST_ROUNDS = 6;                  // two spots by the wall and four close ones
const MOST_REPEATS = 2;                 // of a measurement that has failed, or of a request that was cut off
const GIVE_UP_AFTER = 5;                // reconnections that failed one after the other

const RING_HEIGHT = 0.24;               // centre of the antenna ring above the feet
const MOUNT_DEPTH = 0.175;              // ... and in front of the wall that the mount hangs on

/** The user has ended the trial. */
export class Stopped extends Error {
  name = "Stopped";
}

/** The page is not talking to the fake receiver. */
export class NotFake extends Error {
  name = "NotFake";
}

export class Trial {
  #link;
  #pin;
  #screen;
  #talk = null;                         // the Conversation of the present connection
  #stopped = false;
  #wake = () => {};                     // ends the pause that is going on
  #closed = Promise.resolve();          // settles when the present connection has ended
  #measureNumber = 0;

  /**
   * screen: what the page shows.
   *   step(title)      a line for one message; returns {done(ms, answer), failed(error)}
   *   doing(text, part)  what is going on now; part: 0 to 1 for a bar, or nothing
   */
  constructor(link, pin, screen) {
    this.#link = link;
    this.#pin = pin;
    this.#screen = screen;
    this.results = { longest_fragment: null, pairing_and_first_answer_s: null, messages: [], alerts: 0, confirm_ms: [],
      speed: [], reconnects: null, interruptions: [] };
  }

  stop() {
    this.#stopped = true;
    this.#wake();
    this.#link.close();
  }

  // ------------------------------------------------------------ the connection

  /** Connects, says the number, and learns how long a fragment may be. Everything else comes after this. */
  async #open() {
    this.#check();
    let ended;
    this.#closed = new Promise((resolve) => { ended = resolve; });
    const talk = new Conversation((bytes) => this.#link.write(bytes), this.#pin, () => { this.results.alerts += 1; });
    await this.#link.open((fragment) => talk.received(fragment), () => {
      talk.closed();
      ended();
    });
    this.#check();
    // The browser does not tell the MTU, and Android cuts a write that is too long without a word. So the first request
    // goes out in the smallest pieces, and the receiver says how long they may be.
    const { longest_fragment: longest } = await this.#echo(talk, 0, 0);
    talk.longest = longest;
    this.results.longest_fragment = longest;
    this.#talk = talk;
  }

  async #echo(talk, up, down) {
    try {
      const { body } = await talk.exchange("POST", "/test/v1/echo", { data: "x".repeat(up), answer_bytes: down });
      if (body.received !== up || body.data.length !== down) throw new Error("보낸 것과 받은 것의 크기가 다릅니다");
      return body;
    } catch (error) {
      if (error instanceof Refused && error.code === "unknown_path") throw new NotFake("가짜 수신기가 아닙니다");
      throw error;
    }
  }

  /** Tries again and again until the receiver is back. */
  async #openWithin(limitS) {
    const until = performance.now() + limitS * 1000;
    for (;;) {
      try {
        return await this.#open();
      } catch (error) {
        this.#check();
        if (error instanceof Refused || error instanceof NotFake || performance.now() > until) throw error;
        await this.#pause(RETRY_S);
      }
    }
  }

  async connect() {
    this.#screen.doing("수신기에 붙는 중입니다. 폰에 짝짓기 창이나 알림이 뜨면 ‘페어링’을 누르세요.");
    const line = this.#screen.step("연결하고 짝짓기");
    const begun = performance.now();
    try {
      await this.#openWithin(FIRST_LIMIT_S);
    } catch (error) {
      this.#check();
      line.failed(error);
      throw error;
    }
    this.results.pairing_and_first_answer_s = seconds(performance.now() - begun);
    line.done(performance.now() - begun, { longest_fragment: this.results.longest_fragment });
    this.results.receiver = await this.#ask("상태 묻기", "GET", "/api/v1/status");
  }

  // ------------------------------------------------------------ one whole inspection

  /** All messages but the last one, in the order of the contract's section 5. */
  async inspect() {
    const say = (text) => this.#screen.doing(text);
    say("판별 모델을 보내는 중입니다.");
    await this.#ask("판별 모델 보내기", "PUT", "/api/v1/model", await sampleModel());
    say("점검을 시작하고 방 지도를 보내는 중입니다.");
    await this.#ask("점검 시작", "POST", "/api/v1/inspection",
      { inspection_id: crypto.randomUUID(), phone_time_ms: Date.now() });
    await this.#ask("방 지도 보내기", "PUT", "/api/v1/room", LODGING);
    const camera = await this.#findCamera();
    const now = Date.now();
    await this.#ask("자극을 준 때 알리기", "POST", "/api/v1/stimulus", { kind: "light", start_ms: now - 5000, end_ms: now });

    let spot = 1;
    await this.#ask("1번 자리 등록", "POST", "/api/v1/spots", spotAt(1, CAMERA_SPOTS[0]));
    await this.#measure("현장 각도 맞춤", "/api/v1/calibrate",
      { spot, transmitters: [{ device_id: camera.other, ...HELPER }] });
    await this.#measure("1번 자리 재기", "/api/v1/measure", { spot, device_id: camera.id });
    await this.#ask("2번 자리 등록", "POST", "/api/v1/spots", spotAt(2, CAMERA_SPOTS[1]));
    await this.#measure("2번 자리 재기", "/api/v1/measure", { spot: spot = 2, device_id: camera.id });
    for (;;) {
      const next = await this.#ask("다음 자리 묻기", "GET", "/api/v1/next", { device_id: camera.id });
      if (next.stop || spot === MOST_ROUNDS) break;
      spot += 1;
      await this.#ask(`${spot}번 자리 등록`, "POST", "/api/v1/spots", spotAt(spot, ringAt(next.candidates[0])));
      await this.#measure(`${spot}번 자리 재기`, "/api/v1/measure", { spot, device_id: camera.id });
    }
    await this.#ask("결과 받기", "GET", "/api/v1/result", { device_id: camera.id });
    const alerts = this.#screen.step("새 카메라 경보 받기");
    if (this.results.alerts) alerts.done(null, { alerts: this.results.alerts });
    else alerts.failed(new Error("경보가 하나도 오지 않았습니다"));
  }

  async #findCamera() {
    for (;;) {
      const { scan, devices } = await this.#ask("주변 기기 찾기", "GET", "/api/v1/devices");
      if (scan.state === "done") {
        const suspect = devices.find((device) => device.judged === "camera");
        const other = devices.find((device) => device.judged === "other");
        if (!suspect || !other) throw new Error("이 시나리오에는 카메라와 다른 기기가 하나씩 있어야 합니다");
        return { id: suspect.device_id, other: other.device_id };
      }
      await this.#wait(`수신기가 주변 기기를 훑고 있습니다. 지금까지 ${devices.length}대 찾았습니다.`, scan.eta_s);
    }
  }

  /** One measurement after the contract's section 4, and once more if it has failed. */
  async #measure(title, path, request) {
    for (let repeat = 0; ; repeat += 1) {
      const result = await this.#measureOnce(repeat ? `${title} (다시 ${repeat})` : title, path, request);
      if (result.state === "done") return result;
      if (repeat === MOST_REPEATS) throw new Error(`${title}: ${repeat + 1}번 모두 실패했습니다`);
    }
  }

  async #measureOnce(title, path, request) {
    const number = this.#measureNumber += 1;
    const limits = await this.#start(title, path, { measure_id: number, ...request });
    if (limits) {
      await this.#wait(`${title}: 연결을 끊고 재는 중입니다. 끊긴 것이 정상입니다.`, limits.expected_s);
    }
    this.#screen.doing(`${title}: 다시 붙는 중입니다.`);
    const line = this.#screen.step(`${title}: 다시 붙기`);
    const begun = performance.now();
    try {
      // Without the answer we do not know max_s. Then only the user can tell when it has been long enough.
      await this.#openWithin(limits ? limits.max_s - limits.expected_s + SPARE_S : Infinity);
    } catch (error) {
      this.#check();
      line.failed(error);
      throw error;
    }
    line.done(performance.now() - begun, null);
    for (;;) {
      let state;
      try {
        state = await this.#ask(`${title}: 결과 묻기`, "GET", `/api/v1/measure/${number}`);
      } catch (error) {
        if (!(error instanceof Refused && error.code === "not_found")) throw error;
        this.#measureNumber -= 1;       // it has never begun, because our request got lost: the same number again
        return this.#measureOnce(title, path, request);
      }
      if (state.state === "done" || state.state === "failed") return state;
      await this.#wait(`${title}: 수신기가 계산하고 있습니다.`, state.eta_s);
    }
  }

  /** Returns the answer with the times, or null if the connection broke before it was here. */
  async #start(title, path, request) {
    const line = this.#screen.step(`${title}: 시작`);
    try {
      const answer = await this.#talk.exchange("POST", path, request, { confirm: true });
      this.#note("POST", path, answer);
      if (answer.confirmedMs !== null) this.results.confirm_ms.push(tenths(answer.confirmedMs));
      line.done(answer.ms, answer.body);
      await this.#hungUp();
      return answer.body;
    } catch (error) {
      this.#check();
      if (error instanceof Interrupted) {
        line.lost(`${error.message}. 다시 붙어서 측정 번호로 묻습니다.`);
        this.#link.close();
        return null;
      }
      line.failed(error);
      throw error;
    }
  }

  async #hungUp() {
    const tooLong = this.#pause(HANG_UP_LIMIT_S).then(() => "still there");
    if (await Promise.race([this.#closed, tooLong]) === "still there") {
      this.#check();
      throw new Error("받음을 보냈는데 수신기가 연결을 끊지 않았습니다");
    }
    this.#wake();
    this.#check();
  }

  // ------------------------------------------------------------ the numbers of U31

  async speed() {
    for (const size of SPEED_SIZES) {
      const kilobytes = size / 1000;
      this.#screen.doing(`${kilobytes} kB를 보내고 돌려받는 중입니다.`);
      const result = await this.#step(`${kilobytes} kB 왕복`, async () => {
        const begun = performance.now();
        await this.#echo(this.#talk, size, 0);
        const sent = performance.now();
        for (let left = size; left > 0; left -= LARGEST_ECHO) {
          await this.#echo(this.#talk, 0, Math.min(left, LARGEST_ECHO));
        }
        const ms = performance.now() - begun;
        return { ms, body: { bytes: size, there_s: seconds(sent - begun), back_s: seconds(ms - sent + begun),
          round_trip_s: seconds(ms) } };
      });
      this.results.speed.push(result);
    }
  }

  /** Lets go and comes back, over and over. A try fails if it ends in an error or lasts longer than link.js waits. */
  async reconnect(times = RECONNECTS) {
    const line = this.#screen.step(`끊고 다시 붙기 ${times}번`);
    const took = [], failures = [], first = performance.now();
    const summary = () => ({ tries: took.length + failures.length, failed: failures.length, median_s: median(took),
      longest_s: took.length ? Math.max(...took) : null, each_s: took, failures });
    let inARow = 0;
    while (took.length + failures.length < times) {
      const tries = took.length + failures.length;
      this.#screen.doing(`끊고 다시 붙는 중입니다. ${tries} / ${times}번, 실패 ${failures.length}번`, tries / times);
      const begun = performance.now();
      this.#link.close();
      try {
        await this.#open();
        took.push(seconds(performance.now() - begun));
        inARow = 0;
      } catch (error) {
        this.results.reconnects = summary();
        this.#check();
        failures.push({ after_tries: tries, reason: `${error.name}: ${error.message}` });
        inARow += 1;
        if (inARow === GIVE_UP_AFTER) {
          line.failed(new Error(`${GIVE_UP_AFTER}번을 잇달아 못 붙어서 그만둡니다`));
          this.results.reconnects = summary();
          throw error;
        }
        await this.#pause(RETRY_S);
      }
      this.results.reconnects = summary();
    }
    if (!this.#link.isOpen) await this.#openWithin(FIRST_LIMIT_S);
    line.done(performance.now() - first, { ...summary(), each_s: undefined });
  }

  // ------------------------------------------------------------ the end

  async shutDown() {
    this.#screen.doing("수신기를 끄는 중입니다.");
    return this.#ask("수신기 끄기", "POST", "/api/v1/power", { action: "shutdown" });
  }

  // ------------------------------------------------------------ inside

  async #ask(title, method, path, body) {
    return this.#step(title, async () => {
      const answer = await this.#talk.exchange(method, path, body);
      this.#note(method, path, answer);
      return answer;
    });
  }

  /** Shows one step. If it is interrupted, comes back and does it again: every request may be sent twice. */
  async #step(title, work) {
    for (let repeat = 0; ; repeat += 1) {
      const line = this.#screen.step(title);
      try {
        const { ms, body } = await work();
        line.done(ms, body);
        return body;
      } catch (error) {
        this.#check();
        if (!(error instanceof Interrupted) || repeat === MOST_REPEATS) {
          line.failed(error);
          throw error;
        }
        this.results.interruptions.push({ step: title, reason: `${error.name}: ${error.message}` });
        line.lost(`${error.message}. 다시 붙어서 한 번 더 합니다.`);
        this.#link.close();
        await this.#openWithin(FIRST_LIMIT_S);
      }
    }
  }

  #note(method, path, { ms, sent, received }) {
    this.results.messages.push(
      { message: `${method} ${path}`, ms: tenths(ms), sent_bytes: sent, received_bytes: received });
  }

  #check() {
    if (this.#stopped) throw new Stopped();
  }

  /** Counts the seconds down on the screen. */
  async #wait(text, forS) {
    const until = performance.now() + forS * 1000;
    for (;;) {
      const left = (until - performance.now()) / 1000;
      if (left <= 0) return;
      this.#screen.doing(`${text} 약\u00a0${Math.ceil(left)}초 남았습니다.`, 1 - left / forS);
      await this.#pause(Math.min(left, 0.5));
      this.#check();
    }
  }

  #pause(forS) {
    return new Promise((resolve) => {
      const timer = setTimeout(resolve, forS * 1000);
      this.#wake = () => {
        clearTimeout(timer);
        resolve();
      };
    });
  }
}

// ------------------------------------------------------------ what goes into the messages

/** Bytes that are no model. The fake receiver only looks at their size and their sum. */
async function sampleModel() {
  const content = crypto.getRandomValues(new Uint8Array(20_000));
  const sum = new Uint8Array(await crypto.subtle.digest("SHA-256", content));
  return { version: "trial", sha256: Array.from(sum, (byte) => byte.toString(16).padStart(2, "0")).join(""),
    data: btoa(String.fromCharCode(...content)) };
}

function spotAt(seq, { x, y, z, yaw, kind }) {
  return { seq, x, y, z, yaw, pitch: 0.6, roll: -0.4, pose_error: POSE_ERROR, kind, surface: "dielectric" };
}

/** Where the antenna ring is when the receiver stands at the place that it has asked for. */
function ringAt({ x, y, z, yaw, kind }) {
  if (kind === "furniture") return { x, y, z: z + RING_HEIGHT, yaw, kind };
  const turn = yaw * Math.PI / 180;
  return { x: x + MOUNT_DEPTH * Math.cos(turn), y: y + MOUNT_DEPTH * Math.sin(turn), z, yaw, kind };
}

// ------------------------------------------------------------ numbers

export function median(values) {
  if (!values.length) return null;
  const sorted = [...values].sort((a, b) => a - b);
  const middle = sorted.length >> 1;
  return sorted.length % 2 ? sorted[middle] : Math.round((sorted[middle - 1] + sorted[middle]) * 500) / 1000;
}

/** Milliseconds to seconds, to the millisecond. */
const seconds = (ms) => Math.round(ms) / 1000;
const tenths = (ms) => Math.round(ms * 10) / 10;
