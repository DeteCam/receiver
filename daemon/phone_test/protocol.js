// The phone's side of the contract with the receiver (app repository: docs/앱_수신기_API_계약.md, section 3).
//
// Knows nothing of Bluetooth or of the page, so the app can carry it over to Kotlin as it stands. detecam/fragments.py
// and detecam/session.py are the receiver's side of the same rules.

export const SERVICE = "c26f9a51-8a82-4917-914d-1773758351cb";
export const REQUESTS = "a3bbace2-3c83-4253-8230-15d6bcb03559";     // the phone writes to this characteristic
export const ANSWERS = "b035f800-4984-40b8-a11c-3ae104c1562b";      // the receiver notifies from this one

const HEADER = 4;                       // request number, fragment number (2 bytes, high byte first), flags
const LAST = 0x01, ERROR = 0x02, ACK = 0x04;
const ALERT = 0;                        // request number of messages that nobody asked for
const LARGEST_ANSWER = 64_000;
const QUIET_LIMIT_MS = 20_000;          // no fragment in either direction for this long: as good as cut off

export const SMALLEST_FRAGMENT = 20;    // fits every connection: an MTU is at least 23, and 3 bytes of it are not ours

/** The receiver has answered with an error. `code` is what the app acts on, `message` is for people. */
export class Refused extends Error {
  name = "Refused";

  constructor({ error, message }) {
    super(message);
    this.code = error;
  }
}

/** The answer has not come. This connection is of no use any longer: make a new one and ask again. */
export class Interrupted extends Error {}

/** The connection has ended. While the receiver measures, that is how it should be. */
export class Gone extends Interrupted {
  name = "Gone";
}

/** The connection stands, but the receiver has stopped answering. */
export class Silent extends Interrupted {
  name = "Silent";
}

/** A fragment of the answer is missing. */
export class Broken extends Interrupted {
  name = "Broken";
}

export function split(number, payload, longest) {
  const room = longest - HEADER;
  const count = Math.max(1, Math.ceil(payload.length / room));
  return Array.from({ length: count }, (_, index) => {
    const part = payload.subarray(index * room, (index + 1) * room);
    const fragment = new Uint8Array(HEADER + part.length);
    fragment.set([number, index >> 8, index & 0xff, index === count - 1 ? LAST : 0]);
    fragment.set(part, HEADER);
    return fragment;
  });
}

export function ack(number) {
  return Uint8Array.of(number, 0, 0, ACK);
}

/** Takes fragments and gives back whole messages. The receiver never mixes the fragments of two messages. */
export class Joiner {
  #number = null;
  #parts = [];
  #size = 0;

  /** Returns {number, isError, payload, size} when a message is complete, otherwise null. */
  add(fragment) {
    if (fragment.length < HEADER) throw new Error("조각에 머리글이 없습니다");
    const [number, high, low, flags] = fragment;
    if ((high << 8 | low) === 0) {
      [this.#number, this.#parts, this.#size] = [number, [], 0];
    } else if (number !== this.#number || (high << 8 | low) !== this.#parts.length) {
      throw new Broken(`${number}번 답의 조각이 빠졌습니다`);
    }
    this.#parts.push(fragment.subarray(HEADER));
    this.#size += fragment.length - HEADER;
    if (this.#size > LARGEST_ANSWER) throw new Error(`${number}번 답이 64 kB를 넘었습니다`);
    if (!(flags & LAST)) return null;
    const payload = new Uint8Array(this.#size);
    let at = 0;
    for (const part of this.#parts) {
      payload.set(part, at);
      at += part.length;
    }
    this.#number = null;
    return { number, isError: Boolean(flags & ERROR), payload, size: this.#size };
  }
}

/**
 * One connection's worth of requests and answers, one after the other. Whoever owns the connection calls received() for
 * every notification and closed() when the connection has ended.
 */
export class Conversation {
  #joiner = new Joiner();
  #number = 0;
  #pin;
  #write;
  #waiting = null;                      // the request that has no answer yet: {number, resolve, reject, timer}

  /** write(bytes): one GATT write without response; resolves when the next one may follow. */
  constructor(write, pin, onAlert = () => {}) {
    this.#write = write;
    this.#pin = pin;                    // goes along with the first request only
    this.onAlert = onAlert;
    this.longest = SMALLEST_FRAGMENT;   // set it to min(MTU - 3, 512) once the MTU is known
  }

  /** Returns the body of the answer. Throws Refused or one kind of Interrupted. */
  async ask(method, path, body = {}) {
    return (await this.exchange(method, path, body)).body;
  }

  /**
   * Like ask(), with what a trial wants to know: {body, ms, sent, received}, the sizes in bytes.
   * confirm: tell the receiver that its answer is here. The contract wants it when a measurement begins. confirmedMs is
   * the time that takes, or null if it went wrong. That does no harm: the receiver begins without it after 3 s.
   */
  async exchange(method, path, body = {}, { confirm = false } = {}) {
    if (this.#waiting) throw new Error("앞 요청의 답을 받은 뒤에 보내야 합니다");
    const number = this.#number = this.#number % 255 + 1;
    const request = { method, path, body };
    if (this.#pin !== null) [request.pin, this.#pin] = [this.#pin, null];
    const payload = new TextEncoder().encode(JSON.stringify(request));
    const begun = performance.now();
    const answer = this.#answerTo(number);
    answer.catch(() => {});             // it may fail while we are still writing; the await below reports it
    try {
      for (const fragment of split(number, payload, this.longest)) {
        if (!this.#waiting) break;      // refused or cut off half-way
        await this.#write(fragment);
        this.#alive();
      }
    } catch (error) {
      this.#end((waiting) => waiting.reject(error));
    }
    const { body: answered, size, arrivedAt } = await answer;
    const result = { body: answered, ms: arrivedAt - begun, sent: payload.length, received: size };
    if (confirm) {
      result.confirmedMs = await this.#write(ack(number)).then(() => performance.now() - arrivedAt, () => null);
    }
    return result;
  }

  received(fragment) {
    this.#alive();
    let message;
    try {
      message = this.#joiner.add(fragment);
    } catch (error) {
      return this.#end((waiting) => waiting.reject(error));
    }
    if (!message) return;
    const body = JSON.parse(new TextDecoder().decode(message.payload));
    if (message.number === ALERT) return this.onAlert(body);
    if (message.number !== this.#waiting?.number) return;       // the late answer to a request that was given up
    const arrivedAt = performance.now();
    this.#end((waiting) => (message.isError ? waiting.reject(new Refused(body))
      : waiting.resolve({ body, size: message.size, arrivedAt })));
  }

  closed() {
    this.#end((waiting) => waiting.reject(new Gone("연결이 끊겼습니다")));
  }

  #answerTo(number) {
    return new Promise((resolve, reject) => {
      this.#waiting = { number, resolve, reject, timer: null };
      this.#alive();
    });
  }

  #alive() {
    if (!this.#waiting) return;
    clearTimeout(this.#waiting.timer);
    this.#waiting.timer = setTimeout(
      () => this.#end((waiting) => waiting.reject(new Silent("수신기가 답하지 않습니다"))), QUIET_LIMIT_MS);
  }

  #end(settle) {
    const waiting = this.#waiting;
    if (!waiting) return;
    this.#waiting = null;
    clearTimeout(waiting.timer);
    settle(waiting);
  }
}
