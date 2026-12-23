// The Bluetooth connection to the receiver, through the browser (Web Bluetooth). An app does it with BluetoothGatt.
//
// The browser takes one operation at a time. It does not tell the MTU (the receiver does, see trial.js), and it cannot
// ask for a pairing (Android offers it by itself at the first contact with an encrypted characteristic).

import { ANSWERS, Gone, REQUESTS, SERVICE } from "./protocol.js";

const CONNECT_LIMIT_MS = 45_000;        // Android gives up by itself after about 30 s; pairing by hand may come on top

export class ReceiverLink {
  #device;
  #requests = null;
  #queue = Promise.resolve();           // the browser refuses a write while another one is under way
  #onClosed = null;

  /** Opens the browser's list of receivers. Works only from a tap on the page. */
  static async choose() {
    return new ReceiverLink(await navigator.bluetooth.requestDevice({ filters: [{ services: [SERVICE] }] }));
  }

  constructor(device) {
    this.#device = device;
    device.addEventListener("gattserverdisconnected", () => this.#closed());
  }

  get name() {
    return this.#device.name ?? "이름 없음";
  }

  get isOpen() {
    return this.#device.gatt.connected;
  }

  /** Connects and subscribes. No tap is needed: after the first choice the page may come back as often as it likes. */
  async open(onFragment, onClosed) {
    this.#onClosed = onClosed;
    let timer;
    const tooLong = new Promise((_, reject) => {
      timer = setTimeout(() => reject(new Gone("연결하는 데 너무 오래 걸립니다")), CONNECT_LIMIT_MS);
    });
    try {
      await Promise.race([this.#connect(onFragment), tooLong]);
    } catch (error) {
      this.close();                     // also calls off an attempt that is still going on
      throw error;
    } finally {
      clearTimeout(timer);
    }
  }

  async #connect(onFragment) {
    const server = await this.#device.gatt.connect();
    // Everything has to be looked up again: what was found in an earlier connection is no longer valid.
    const service = await server.getPrimaryService(SERVICE);
    const requests = await service.getCharacteristic(REQUESTS);
    const answers = await service.getCharacteristic(ANSWERS);
    answers.addEventListener("characteristicvaluechanged", ({ target: { value } }) =>
      onFragment(new Uint8Array(value.buffer, value.byteOffset, value.byteLength).slice()));
    // Before the first write: a write without response is dropped without a word while the connection is not encrypted,
    // but subscribing gets an answer, and "not encrypted" is the answer that makes Android pair.
    await answers.startNotifications();
    this.#requests = requests;
  }

  /** Resolves when the browser has handed the bytes on and takes the next ones. */
  write(bytes) {
    const characteristic = this.#requests;
    if (!characteristic) return Promise.reject(new Gone("연결이 끊겼습니다"));
    const written = this.#queue.then(() => characteristic.writeValueWithoutResponse(bytes)).catch((error) => {
      // Nobody knows how much of it went out, so this connection cannot be used any longer.
      throw new Gone(`폰이 보내지 못했습니다 (${error.message})`);
    });
    this.#queue = written.catch(() => {});
    return written;
  }

  close() {
    this.#device.gatt.disconnect();     // the browser reports it with the same event as a cut from the other side
    this.#closed();
  }

  #closed() {
    this.#requests = null;
    const onClosed = this.#onClosed;
    this.#onClosed = null;
    onClosed?.();
  }
}
