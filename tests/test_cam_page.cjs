// Run with: node --test tests/test_cam_page.cjs
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

const html = fs.readFileSync(path.join(__dirname, "../pages/cam.html"), "utf8");
const script = html.match(/<script>([\s\S]*?)<\/script>/)[1];

function fakeStream() {
  const listeners = {};
  const track = {
    stopped: false,
    stop() { this.stopped = true; },
    addEventListener(event, callback) { listeners[event] = callback; }
  };
  return { track, listeners, getTracks: () => [track], getVideoTracks: () => [track] };
}

function createPage({ secure = true, getUserMedia, playbackError, search = "" } = {}) {
  const elements = {};
  for (const id of ["preview", "status", "start", "stop"]) {
    elements[id] = { disabled: id === "stop", textContent: "", srcObject: null,
      addEventListener() {} };
  }
  elements.preview.play = async () => { if (playbackError) throw playbackError; };
  const listeners = {};
  const page = vm.createContext({
    document: { getElementById: id => elements[id] },
    window: { isSecureContext: secure,
      location: { search },
      addEventListener(event, callback) { listeners[event] = callback; } },
    navigator: { mediaDevices: { getUserMedia } },
    URLSearchParams
  });
  vm.runInContext(script, page);
  return { page, elements, listeners };
}

test("camera starts on request with no audio and stop releases the tracks", async () => {
  const stream = fakeStream();
  const requests = [];
  const { page, elements } = createPage({ getUserMedia: async constraints => {
    requests.push(constraints);
    return stream;
  }});
  assert.equal(requests.length, 0);
  await page.startCamera();
  assert.equal(requests.length, 1);
  assert.equal(requests[0].video, true);
  assert.equal(requests[0].audio, false);
  assert.equal(elements.preview.srcObject, stream);
  assert.equal(elements.status.textContent, "Camera is live.");
  assert.equal(elements.start.disabled, true);
  page.stopCamera();
  assert.equal(stream.track.stopped, true);
  assert.equal(elements.preview.srcObject, null);
  assert.equal(elements.start.disabled, false);
  assert.equal(elements.stop.disabled, true);
});

test("chatbot camera link requests permission and starts the preview", async () => {
  const stream = fakeStream();
  let requested = false;
  const { page, elements } = createPage({ search: "?autostart=1",
    getUserMedia: async () => { requested = true; return stream; } });
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(requested, true);
  assert.equal(elements.preview.srcObject, stream);
  assert.equal(elements.status.textContent, "Camera is live.");
  page.stopCamera();
  assert.equal(stream.track.stopped, true);
});

test("camera errors explain the failure and allow another attempt", async () => {
  for (const [name, expected] of [
    ["NotAllowedError", /permission was denied/],
    ["NotFoundError", /No webcam/],
    ["NotReadableError", /another app/]
  ]) {
    const { page, elements } = createPage({ getUserMedia: async () => {
      throw Object.assign(new Error("Camera failed"), { name });
    }});
    await page.startCamera();
    assert.match(elements.status.textContent, expected);
    assert.equal(elements.start.disabled, false);
    assert.equal(elements.stop.disabled, true);
    assert.equal(elements.preview.srcObject, null);
  }
});

test("insecure network origins explain HTTPS without opening a camera", async () => {
  let requested = false;
  const { page, elements } = createPage({ secure: false, getUserMedia: async () => {
    requested = true;
    return fakeStream();
  }});
  await page.startCamera();
  assert.equal(requested, false);
  assert.equal(elements.start.disabled, true);
  assert.match(elements.status.textContent, /localhost or HTTPS/);
});

test("unsupported browsers disable the start control", () => {
  const { elements } = createPage();
  assert.equal(elements.start.disabled, true);
  assert.match(elements.status.textContent, /does not support webcam/);
});

test("stopping while permission is pending releases a late camera stream", async () => {
  let grantPermission;
  const stream = fakeStream();
  const { page, elements } = createPage({ getUserMedia: () =>
    new Promise(resolve => { grantPermission = resolve; }) });
  const starting = page.startCamera();
  page.stopCamera();
  grantPermission(stream);
  await starting;
  assert.equal(stream.track.stopped, true);
  assert.equal(elements.preview.srcObject, null);
  assert.equal(elements.status.textContent, "Camera is off.");
});

test("leaving the page or losing the camera releases the active stream", async () => {
  for (const event of ["pagehide", "ended"]) {
    const stream = fakeStream();
    const { page, elements, listeners } = createPage({ getUserMedia: async () => stream });
    await page.startCamera();
    if (event === "pagehide") listeners.pagehide();
    else stream.listeners.ended();
    assert.equal(stream.track.stopped, true);
    assert.equal(elements.preview.srcObject, null);
    assert.equal(elements.start.disabled, false);
  }
});

test("playback failure releases the stream instead of leaving the camera on", async () => {
  const stream = fakeStream();
  const { page, elements } = createPage({
    getUserMedia: async () => stream, playbackError: new Error("Playback failed")
  });
  await page.startCamera();
  assert.equal(stream.track.stopped, true);
  assert.equal(elements.preview.srcObject, null);
  assert.equal(elements.start.disabled, false);
  assert.match(elements.status.textContent, /Could not start/);
});
