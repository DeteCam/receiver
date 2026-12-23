// Stands in for navigator.bluetooth, with the limits that Chrome on Android has. The page has to cope with them.
//
// The test gives window.radio(command), which goes to receiver_bridge.py, and calls window.radioSays(event) with what
// comes back. window.phone holds what the test may set: {mtu, refusals, loses}.

(() => {
  const waiting = [];                       // promises of connection attempts
  const failure = (name, message) => new DOMException(message, name);
  const bytesOf = (text) => Uint8Array.from(atob(text), (letter) => letter.charCodeAt(0));
  const textOf = (bytes) => btoa(String.fromCharCode(...bytes));

  class Characteristic extends EventTarget {
    constructor(server, uuid) {
      super();
      this.server = server;
      this.uuid = uuid;
      this.connection = server.connection;
      this.busy = false;
    }

    #check() {
      if (this.connection !== this.server.connection || !this.server.connected) {
        throw failure("InvalidStateError", "Characteristic is no longer valid. Remember to retrieve it again.");
      }
      if (this.busy) throw failure("NetworkError", "GATT operation already in progress.");
    }

    async startNotifications() {
      this.#check();
      this.busy = true;
      await new Promise((resolve) => setTimeout(resolve, window.phone.paired ? 1 : 200));     // the user taps "pair"
      this.busy = false;
      if (window.phone.refusals > 0) {
        window.phone.refusals -= 1;
        throw failure("NotSupportedError", "GATT Error: Not paired.");
      }
      window.phone.paired = true;
      this.server.answers = this;
      return this;
    }

    async writeValueWithoutResponse(value) {
      this.#check();
      const bytes = new Uint8Array(value.buffer ?? value, value.byteOffset ?? 0, value.byteLength);
      if (bytes.length > 512) throw failure("InvalidModificationError", "Value can't exceed 512 bytes.");
      this.busy = true;
      const cut = bytes.slice(0, window.phone.mtu - 3);         // what does not fit is lost without a word
      if (this.server.answers) await window.radio({ op: "write", value: textOf(cut) });
      this.busy = false;
      if (this.connection !== this.server.connection || !this.server.connected) {
        throw failure("NetworkError", "GATT Server is disconnected. Cannot perform GATT operations.");
      }
    }
  }

  class Server {
    connected = false;
    connection = 0;
    answers = null;

    constructor(device) {
      this.device = device;
    }

    connect() {
      return new Promise((resolve, reject) => {
        waiting.push({ resolve, reject });
        window.radio({ op: "connect", mtu: window.phone.mtu });
      });
    }

    disconnect() {
      for (const { reject } of waiting.splice(0)) {
        reject(failure("AbortError", "The connection attempt was called off."));
      }
      window.radio({ op: "disconnect" });
      this.ended();
    }

    ended() {
      if (!this.connected) return;
      this.connected = false;
      this.answers = null;
      this.device.dispatchEvent(new Event("gattserverdisconnected"));
    }

    async getPrimaryService(uuid) {
      if (!this.connected) throw failure("NetworkError", "GATT Server is disconnected.");
      if (uuid !== "c26f9a51-8a82-4917-914d-1773758351cb") throw failure("NotFoundError", "No Services matching UUID.");
      return { getCharacteristic: async (name) => new Characteristic(this, name) };
    }
  }

  const device = Object.assign(new EventTarget(), { id: "1", name: "DeteCam DC-01" });
  device.gatt = new Server(device);
  window.phone = { mtu: 247, refusals: 0, loses: null, paired: false };      // loses: number of a fragment, just once

  window.radioSays = (events) => {
    for (const event of events) {
      if (event.is === "connected") {
        device.gatt.connected = true;
        device.gatt.connection += 1;
        waiting.splice(0).forEach(({ resolve }) => resolve(device.gatt));
      } else if (event.is === "closed") {
        device.gatt.ended();
      } else if (device.gatt.answers) {
        const answers = device.gatt.answers;
        answers.value = new DataView(bytesOf(event.value).buffer);
        if (answers.value.getUint16(1) === window.phone.loses) window.phone.loses = null;
        else answers.dispatchEvent(new Event("characteristicvaluechanged"));
      }
    }
  };

  const bluetooth = {
    async requestDevice({ filters }) {
      if (!navigator.userActivation.isActive) throw failure("SecurityError", "Must be handling a user gesture.");
      if (filters[0].services[0] !== "c26f9a51-8a82-4917-914d-1773758351cb") {
        throw failure("NotFoundError", "None found.");
      }
      return device;
    },
  };
  Object.defineProperty(navigator, "bluetooth", { value: bluetooth, configurable: true });
})();
