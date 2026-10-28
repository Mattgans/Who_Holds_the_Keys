// Run with: node --test tests/test_light_page.cjs
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

const html = fs.readFileSync(path.join(__dirname, "../pages/light.html"), "utf8");
const script = html.match(/<script>([\s\S]*?)<\/script>/)[1];

function createPage() {
  const calls = [];
  const replies = [];
  const light = { on: false, classList: {
    toggle(name, on) { light.on = on; }
  }};
  const status = { textContent: "" };
  let poll;
  const page = vm.createContext({
    document: { getElementById: id => id === "light" ? light : status },
    console: { error() {} },
    setInterval(callback) { poll = callback; },
    async fetch(url, options) {
      calls.push({ url, options });
      const reply = replies.shift() ?? {
        body: { on: false, message: "Light status retrieved" }
      };
      return { ok: reply.ok ?? true, status: reply.status ?? 200,
        json: async () => reply.body };
    }
  });
  vm.runInContext(script, page);
  return { page, calls, replies, light, status, poll: () => poll() };
}

test("initial status, polling, and both buttons use REST", async () => {
  const { page, calls, replies, light, status, poll } = createPage();
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(status.textContent, "Light is OFF");

  replies.push({ body: { on: true, message: "Light turned on" } });
  await page.controlLight("on");
  assert.equal(light.on, true);
  assert.equal(status.textContent, "Light is ON");

  await poll();
  assert.equal(light.on, false);

  await page.controlLight("off");
  assert.equal(status.textContent, "Light is OFF");
  assert.deepEqual(calls.map(call => [call.options.method ?? "GET", call.url]), [
    ["GET", "/api/light"], ["POST", "/light/on"],
    ["GET", "/api/light"], ["POST", "/light/off"]
  ]);
});

test("HTTP errors and malformed state never display a successful action", async () => {
  const { page, replies, light, status } = createPage();
  await new Promise(resolve => setImmediate(resolve));
  replies.push({ ok: false, status: 503 });
  await page.controlLight("on");
  assert.equal(light.on, false);
  assert.equal(status.textContent, "Failed to control light");

  replies.push({ body: { on: "false", message: "Invalid state" } });
  await page.updateLight();
  assert.equal(light.on, false);
  assert.equal(status.textContent, "Cannot connect to light API");
});
