// Goes through the page as a user does, with a fake Bluetooth in the browser and the receiver's own protocol code
// behind it.
//
//   PYTHON=python3 node --test page.test.mjs        needs Playwright with Chromium, and Python with numpy

import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { createServer } from "node:http";
import { readFile } from "node:fs/promises";
import { createRequire } from "node:module";
import { createInterface } from "node:readline";
import { extname, join } from "node:path";
import { after, before, describe, test } from "node:test";
import { fileURLToPath } from "node:url";

const { chromium } = createRequire(import.meta.url)("playwright");
const here = fileURLToPath(new URL(".", import.meta.url));
const folder = join(here, "..");
const scenario = join(folder, "..", "scenarios", "숙소_카메라_한_대.json");
const python = process.env.PYTHON ?? "python3";
const pictures = process.env.PICTURES;          // a folder: put pictures of the screen there, for the instructions
const MESSAGES = 14;                            // in the contract; the last two need no request of their own

let browser, server, address;

before(async () => {
  const types = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css" };
  server = createServer(async (request, response) => {
    const name = request.url === "/" ? "index.html" : request.url.slice(1);
    try {
      const content = await readFile(join(folder, name));
      response.writeHead(200, { "content-type": `${types[extname(name)]}; charset=utf-8` }).end(content);
    } catch {
      response.writeHead(404).end();
    }
  });
  await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
  address = `http://localhost:${server.address().port}/`;
  browser = await chromium.launch();
});

after(async () => {
  await browser.close();
  server.close();
});

/** A page with a receiver behind its Bluetooth. */
async function open(t, { mtu = 247, change = {}, flags = [], phone = {}, look = {} } = {}) {
  const receiver = spawn(python,
    [join(here, "receiver_bridge.py"), scenario, "--change", JSON.stringify(change), ...flags],
    { stdio: ["pipe", "pipe", "inherit"] });
  const context = await browser.newContext(
    { viewport: { width: 412, height: 915 }, isMobile: true, hasTouch: true, ...look });
  const page = await context.newPage();
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.exposeFunction("radio", (command) => { receiver.stdin.write(`${JSON.stringify(command)}\n`); });
  await page.addInitScript({ path: join(here, "fake_bluetooth.js") });
  await page.addInitScript(([size, more]) => Object.assign(window.phone, { mtu: size }, more), [mtu, phone]);
  // Handing over many notifications at once keeps the test fast. Their order stays the same.
  let queue = [], busy = false;
  const deliver = async () => {
    if (busy) return;
    busy = true;
    while (queue.length) await page.evaluate((events) => window.radioSays(events), queue.splice(0)).catch(() => {});
    busy = false;
  };
  const events = [];
  createInterface({ input: receiver.stdout }).on("line", (line) => {
    const event = JSON.parse(line);
    events.push(event.is);
    queue.push(event);
    deliver();
  });
  t.after(async () => {
    receiver.stdin.end();
    await context.close();
    assert.deepEqual(errors, []);
  });
  await page.goto(address);
  return { page, receiver, events, cut: () => receiver.stdin.write('{"op": "cut"}\n') };
}

async function start(page, { pin = "482913", without = [] } = {}) {
  await page.fill("#pin", pin);
  for (const name of without) await page.uncheck(`#do-${name}`);
  await page.tap("button.main[type=submit]");
}

/** Waits until the trial is over and returns its result file. */
async function results(page) {
  await page.waitForSelector("#keep:not([hidden])", { timeout: 50_000 });
  const download = page.waitForEvent("download");
  await page.tap("#save");
  return JSON.parse(await readFile(await (await download).path(), "utf8"));
}

const lines = (page, state) => page.locator(`#messages li.${state}`).count();

describe("the page", { concurrency: 4 }, () => {
  for (const mtu of [23, 247, 517]) {
    test(`the whole trial with an MTU of ${mtu}`, async (t) => {
      const { page, events } = await open(t, { mtu });
      await start(page);
      const result = await results(page);
      assert.equal(result.ended_with, "done");
      assert.equal(await lines(page, "bad"), 0);
      assert.equal(result.longest_fragment, Math.min(mtu - 3, 512));
      const kinds = new Set(result.messages.map(({ message }) => message.replace(/\d+$/, "{id}")));
      assert.equal(kinds.size + (result.alerts > 0), MESSAGES);
      assert.equal(result.confirm_ms.length, 5);          // one calibration and four spots
      assert.deepEqual(result.speed.map(({ bytes }) => bytes), [10_000, 100_000]);
      assert.equal(result.reconnects.tries, 100);
      assert.equal(result.reconnects.failed, 0);
      assert.deepEqual(result.interruptions, []);
      assert.ok(events.includes("off"));
    });
  }

  test("an answer that gets lost and measurements that fail do not end the inspection", async (t) => {
    const { page } = await open(t, { change: { lost_answers: [2], fail: { 3: "few_packets", 5: "compute" } } });
    await start(page, { without: ["speed", "reconnect"] });
    const result = await results(page);
    assert.equal(result.ended_with, "done");
    assert.equal(result.confirm_ms.length, 6);            // seven measurements, and one answer never came
    assert.equal(await page.locator("#messages .title", { hasText: "(다시 1)" }).count() > 0, true);
  });

  test("a cut in the middle is counted, and the trial goes on", async (t) => {
    const { page, cut } = await open(t, { mtu: 23 });
    await start(page, { without: ["inspect", "reconnect", "power"] });
    await page.locator("#messages .title", { hasText: "100 kB 왕복" }).waitFor();
    cut();
    const result = await results(page);
    assert.equal(result.ended_with, "done");
    assert.deepEqual(result.interruptions.map(({ step }) => step), ["100 kB 왕복"]);
    assert.equal(result.speed.length, 2);
  });

  test("an answer with a fragment missing is asked for again", async (t) => {
    const { page } = await open(t, { mtu: 23, phone: { loses: 100 } });
    await start(page, { without: ["inspect", "reconnect", "power"] });
    const result = await results(page);
    assert.equal(result.ended_with, "done");
    assert.match(result.interruptions[0].reason, /^Broken/);
    assert.equal(result.interruptions.length, 1);
  });

  test("pairing that fails at first is tried again", async (t) => {
    const { page } = await open(t, { phone: { refusals: 2 } });
    await start(page, { without: ["inspect", "speed", "reconnect", "power"] });
    assert.equal((await results(page)).ended_with, "done");
  });

  test("a wrong number is explained", async (t) => {
    const { page } = await open(t);
    await start(page, { pin: "000000" });
    await page.waitForSelector("text=번호가 다릅니다");
  });

  test("a receiver that is not the fake one is noticed", async (t) => {
    const { page } = await open(t, { flags: ["--real"] });
    await start(page);
    await page.waitForSelector("text=가짜 수신기가 아닙니다");
  });

  test("stopping keeps what has been measured", async (t) => {
    const { page } = await open(t);
    await start(page, { without: ["inspect", "speed"] });
    await page.waitForSelector("text=/[1-9][0-9] \\/ 100번/");
    await page.tap("#stop");
    const result = await results(page);
    assert.equal(result.ended_with, "stopped by the user");
    assert.ok(result.reconnects.tries >= 10 && result.reconnects.tries < 100);
  });

  test("a browser without Bluetooth is told so", async () => {
    const page = await browser.newPage();
    await page.addInitScript(() => Object.defineProperty(navigator, "bluetooth", { value: undefined }));
    await page.goto(address);
    await page.waitForSelector("text=이 브라우저로는 할 수 없습니다");
    await page.close();
  });

  for (const colorScheme of ["light", "dark"]) {
    test(`pictures of the screen, ${colorScheme}`, { skip: !pictures }, async (t) => {
      const { page } = await open(t, { look: { colorScheme, deviceScaleFactor: 2 } });
      const take = (name) => page.screenshot({ path: join(pictures, `${name}_${colorScheme}.png`) });
      await take("1_start");
      await start(page);
      await page.waitForSelector("text=연결을 끊고 재는 중입니다");
      await take("2_measuring");
      await results(page);
      await page.evaluate(() => window.scrollTo(0, 0));
      await take("3_results");
      await page.evaluate(() => window.scrollTo(0, document.querySelector("#messages").offsetTop - 200));
      await page.locator("#messages summary").last().tap();
      await take("4_messages");
      await page.tap("#again");
      await start(page, { pin: "000000" });
      await page.waitForSelector("text=번호가 다릅니다");
      await take("5_wrong_number");
    });
  }
});
