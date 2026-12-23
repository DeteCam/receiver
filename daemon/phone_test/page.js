// Puts the trial on the screen: what is going on, what has come back, and the numbers to keep.

import { ReceiverLink } from "./link.js";
import { Broken, Gone, Refused, Silent } from "./protocol.js";
import { NotFake, Stopped, Trial, median } from "./trial.js";

const $ = (selector) => document.querySelector(selector);
const show = (selector, wanted = true) => { $(selector).hidden = !wanted; };

let trial = null;
let results = null;
let wakeLock = null;

// ------------------------------------------------------------ messages, one line each

class Line {
  constructor(title) {
    this.item = document.createElement("li");
    this.item.innerHTML = `<details><summary><span class="mark"></span><span class="title"></span>
      <span class="time"></span></summary><pre></pre></details>`;
    this.title = title;
    this.times = 1;
    $("#messages ol").append(this.item);
    this.#look("going", "…", "");
  }

  again() {
    this.times += 1;
    this.#look("going", "…", "");
    return this;
  }

  done(ms, answer) {
    this.#look("good", "✓", ms === null ? "" : inWords(ms));
    this.#write(answer ? JSON.stringify(answer, null, 1) : "");
  }

  /** Something that may happen, and that the contract has an answer to. */
  lost(text) {
    this.#look("good", "↺", "");
    this.#write(text);
  }

  failed(error) {
    this.#look("bad", "✕", "실패");
    this.#write(error.code ? `${error.code}: ${error.message}` : error.message);
  }

  #look(state, mark, time) {
    this.item.className = state;
    this.item.querySelector(".mark").textContent = mark;
    this.item.querySelector(".title").textContent = this.times > 1 ? `${this.title} (${this.times}번째)` : this.title;
    this.item.querySelector(".time").textContent = time;
  }

  #write(text) {
    this.item.querySelector("pre").textContent = text;
  }
}

const screen = {
  last: null,

  step(title) {
    // The same question again and again (is the result ready?) stays one line.
    this.last = this.last?.title === title ? this.last.again() : new Line(title);
    return this.last;
  },

  doing(text, part) {
    $("#doing").textContent = text;
    show("#part", part !== undefined);
    if (part !== undefined) $("#part").value = part;
    showNumbers();
  },
};

/** A number keeps its unit on the same line: \u00a0 is a space where no line breaks. */
const inWords = (ms) => (ms < 1000 ? `${Math.round(ms)}\u00a0ms` : `${(ms / 1000).toFixed(1)}초`);
const atMost = (ms) => `가장\u00a0길\u00a0때\u00a0${inWords(ms)}`;

// ------------------------------------------------------------ the numbers

function showNumbers() {
  if (!trial) return;
  const { longest_fragment: longest, pairing_and_first_answer_s: first, confirm_ms: confirms, speed, reconnects,
    interruptions } = trial.results;
  const rows = [];
  if (first !== null) rows.push(["짝짓기부터 첫 답까지", inWords(first * 1000)]);
  if (longest !== null) rows.push(["조각 하나의 길이", `${longest}바이트`]);
  for (const { bytes, there_s: there, back_s: back, round_trip_s: total } of speed) {
    rows.push([`${bytes / 1000} kB 왕복`, inWords(total * 1000), `보내기\u00a0${inWords(there * 1000)}, `
      + `받기\u00a0${inWords(back * 1000)}, 초당\u00a0${(2 * bytes / 1000 / total).toFixed(1)}\u00a0kB`]);
  }
  if (confirms.length) {
    rows.push(["답을 다 받고 받음을 쓰기까지", inWords(median(confirms)),
      `${confirms.length}번의 가운데 값, ${atMost(Math.max(...confirms))}`]);
  }
  if (reconnects) {
    rows.push([`다시 붙기 실패`, `${reconnects.tries}번 가운데 ${reconnects.failed}번`, "", reconnects.failed > 0]);
    if (reconnects.median_s !== null) {
      rows.push(["다시 붙는 데 걸린 시간", inWords(reconnects.median_s * 1000),
        `가운데 값, ${atMost(reconnects.longest_s * 1000)}`]);
    }
  }
  if (interruptions.length) {
    rows.push(["답을 받다 끊긴 횟수", `${interruptions.length}번`, "일부러 끊은 것은 빼고 셉니다", true]);
  }
  $("#numbers tbody").replaceChildren(...rows.map(([name, value, detail, isBad]) => {
    const row = document.createElement("tr");
    const head = document.createElement("th");
    head.scope = "row";
    head.textContent = name;
    const cell = document.createElement("td");
    cell.className = isBad ? "bad" : "";
    cell.textContent = value;
    if (detail) cell.append(Object.assign(document.createElement("small"), { textContent: detail }));
    row.append(head, cell);
    return row;
  }));
  show("#numbers", rows.length > 0);
}

// ------------------------------------------------------------ what went wrong, and what to try

function explain(error) {
  if (error instanceof Stopped) return ["멈췄습니다", "여기까지 잰 값은 아래에 있습니다. 다시 하려면 새로 시작하세요."];
  if (error instanceof NotFake) {
    return ["가짜 수신기가 아닙니다", "이 시험은 가짜 수신기하고만 합니다. 진짜 수신기에는 시험용 요청이 없습니다."];
  }
  if (error instanceof Refused && error.code === "bad_pin") {
    return ["번호가 다릅니다", "가짜 수신기를 켤 때 정한 숫자 6자리를 다시 넣으세요. 틀리면 수신기가 5초 동안 쉬므로 조금 뒤에 하세요."];
  }
  if (error instanceof Refused) return ["수신기가 요청을 거절했습니다", `${error.code}: ${error.message}`];
  if (error instanceof Silent || error instanceof Broken) {
    return ["답이 끝까지 오지 않습니다", "가짜 수신기의 화면이나 기록에 오류가 있는지 보세요. 폰을 더 가까이 두고 새로 시작해 보세요."];
  }
  if (error instanceof Gone || error.name === "NetworkError") {
    return ["수신기에 붙지 못했습니다", `· 폰을 수신기 1 m 안에 두세요.
      · 가짜 수신기가 돌고 있는지 보세요.
      · 짝짓기 창이나 알림이 떴으면 ‘페어링’을 눌러야 합니다.
      · 전에 짝을 지었는데 안 되면, 폰의 블루투스 설정에서 DeteCam을 지우고 새로 시작하세요.
      · 그래도 안 되면 폰의 블루투스를 껐다 켜세요.
      (${error.message})`.replace(/\n +/g, "\n")];
  }
  return ["시험이 멈췄습니다", error.message];
}

function explainChoice(error) {
  if (error.name === "NotFoundError") {
    return ["수신기를 고르지 않았습니다", `목록에 DeteCam이 없었다면 이렇게 해 보세요.
      · 가짜 수신기가 돌고 있는지 봅니다.
      · 폰의 블루투스와 위치를 켭니다.
      · 다른 폰이 이미 붙어 있으면 끊습니다. 붙어 있는 동안에는 목록에 나오지 않습니다.`.replace(/\n +/g, "\n")];
  }
  return ["블루투스를 쓸 수 없습니다", error.message];
}

function report([title, text]) {
  $("#problem h2").textContent = title;
  $("#problem p").textContent = text;
  show("#problem");
  $("#problem").scrollIntoView({ block: "nearest" });
}

// ------------------------------------------------------------ running

async function run(event) {
  event.preventDefault();
  show("#problem", false);
  let link;
  try {
    link = await ReceiverLink.choose();     // first of all: the browser wants to see the tap
  } catch (error) {
    return report(explainChoice(error));
  }
  const wanted = (name) => $(`#do-${name}`).checked;
  trial = new Trial(link, $("#pin").value, screen);
  results = { about: "DeteCam BLE trial (docs U31)", began: localTime(), screen_was_hidden: false, ended_with: "done",
    ...trial.results };
  screen.last = null;
  $("#messages ol").replaceChildren();
  $("#now").classList.remove("over");
  show("#setup", false);
  show("#now");
  show("#stop");
  show("#again", false);
  show("#numbers", false);
  show("#messages");
  show("#keep", false);
  await keepScreenOn();
  try {
    await trial.connect();
    if (wanted("inspect")) await trial.inspect();
    if (wanted("speed")) await trial.speed();
    if (wanted("reconnect")) await trial.reconnect();
    if (wanted("power")) await trial.shutDown();
    screen.doing(wanted("power") ? "끝났습니다. 가짜 수신기도 꺼졌습니다." : "끝났습니다.");
  } catch (error) {
    if (!(error instanceof Stopped)) console.error(error);
    results.ended_with = error instanceof Stopped ? "stopped by the user" : `${error.name}: ${error.message}`;
    const [title, text] = explain(error);
    screen.doing(title);
    report([title, text]);
  }
  link.close();
  wakeLock?.release();
  wakeLock = null;
  Object.assign(results, trial.results);
  showNumbers();
  const isMeasured = results.messages.length > 0;       // if not, show only the reason, and the form to try again
  $("#now").classList.add("over");
  show("#now", isMeasured);
  show("#stop", false);
  show("#again", isMeasured);
  show("#keep", isMeasured);
  show("#setup", !isMeasured);
}

/** The form for one more trial. The results stay below it until that one begins. */
function again() {
  show("#problem", false);
  show("#now", false);
  show("#setup");
  window.scrollTo(0, 0);
}

/** Android stops the timers and may cut the connection when the screen goes off. */
async function keepScreenOn() {
  try {
    wakeLock = await navigator.wakeLock.request("screen");
  } catch {
    screen.doing("화면이 저절로 꺼지지 않게 하지 못했습니다. 시험하는 동안 화면을 가끔 만져 주세요.");
  }
}

document.addEventListener("visibilitychange", () => {
  if (wakeLock === null) return;                // no trial is running
  if (document.visibilityState === "hidden") results.screen_was_hidden = true;
  else keepScreenOn();                          // the lock is lost whenever the page is hidden
});

// ------------------------------------------------------------ keeping the results

function resultFile() {
  const phone = { model: $("#model").value, android: $("#android").value, chrome: $("#chrome").value };
  return JSON.stringify({ ...results, phone }, null, 2);
}

async function save() {
  const name = `ble_trial_${results.began.slice(0, 16).replace("T", "_").replace(":", "")}.json`;
  try {
    // open_on_phone.py takes the file and puts it on the laptop.
    const reply = await fetch(`results/${name}`, { method: "POST", body: resultFile() });
    if (!reply.ok) throw new Error();
    $("#kept").textContent = `노트북에 저장했습니다: ${await reply.text()}`;
  } catch {
    const link = Object.assign(document.createElement("a"), { download: name,
      href: URL.createObjectURL(new Blob([resultFile()], { type: "application/json" })) });
    link.click();
    $("#kept").textContent = `폰의 다운로드 폴더에 저장했습니다: ${name}`;
  }
}

async function copy() {
  await navigator.clipboard.writeText(resultFile());
  $("#kept").textContent = "복사했습니다.";
}

/** The phone's own time with its distance from UTC, like 2026-05-01T14:03:07+09:00. */
function localTime() {
  const now = new Date();
  const ahead = -now.getTimezoneOffset();
  const two = (value) => String(Math.trunc(Math.abs(value))).padStart(2, "0");
  return new Date(now.getTime() + ahead * 60_000).toISOString().slice(0, 19)
    + (ahead < 0 ? "-" : "+") + two(ahead / 60) + ":" + two(ahead % 60);
}

// ------------------------------------------------------------ the beginning

$("#setup").addEventListener("submit", run);
$("#stop").addEventListener("click", () => trial.stop());
$("#again").addEventListener("click", again);
$("#save").addEventListener("click", save);
$("#copy").addEventListener("click", copy);

if (!window.isSecureContext) {
  report(["이 주소로는 블루투스를 쓸 수 없습니다", "브라우저는 localhost나 https로 연 페이지에만 블루투스를 허락합니다. 노트북에서 open_on_phone.py로 여세요."]);
} else if (!navigator.bluetooth) {
  report(["이 브라우저로는 할 수 없습니다", "안드로이드의 크롬으로 여세요. 삼성 인터넷, 파이어폭스, 아이폰에서는 되지 않습니다."]);
}
