const assert = require("node:assert/strict");
const { randomUUID } = require("node:crypto");
const { readFileSync } = require("node:fs");
const { join } = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

const code = readFileSync(join(__dirname, "../static/staff_dashboard/space-audio.js"), "utf8");
const flush = () => new Promise((resolve) => setImmediate(resolve));

class Element {
  constructor() {
    this.events = new Map();
    this.children = [];
  }
  addEventListener(event, callback) { this.events.set(event, callback); }
  fire(event, ...values) { return this.events.get(event)?.(...values); }
  append(...children) { this.children.push(...children); }
  replaceChildren(...children) { this.children = children; }
  setAttribute() {}
  pause() {}
  remove() { this.removed = true; }
}

function browser() {
  const controls = new Map();
  for (const key of ["status", "error", "join", "mic", "playback", "leave", "players", "participants", "roster", "requests", "count", "request-count"]) {
    controls.set(`[data-space-${key}]`, new Element());
  }
  controls.set('input[name="csrfmiddlewaretoken"]', { value: "csrf" });
  const panel = {
    dataset: { binding: "session-bound", endpoint: "/audio/", session: "demo" },
    querySelector: (selector) => controls.get(selector),
  };
  const control = (name) => controls.get(`[data-space-${name}]`);
  const document = new Element();
  document.hidden = false;
  document.querySelector = () => panel;
  document.createElement = () => new Element();
  const window = new Element();
  window.isSecureContext = true;
  window.location = new URL("https://staff.example.test/sessions/demo/");
  window.matchMedia = () => Object.assign(new Element(), { matches: true });

  let now = Date.now();
  let timerId = 0;
  const timers = new Map();
  const tick = async () => {
    now += 3000;
    for (const [id, timer] of [...timers]) {
      if (timer.at <= now) {
        timers.delete(id);
        timer.callback();
        await flush();
      }
    }
  };
  const permissions = {
    canSubscribe: true, canPublish: true, canPublishData: false,
    canUpdateMetadata: false, canPublishSources: [2],
  };
  const remoteMicrophone = {
    source: "microphone", isDesired: false,
    setSubscribed(value) { this.isDesired = value; },
  };
  const remoteScreenAudio = {
    ...remoteMicrophone, source: "screen_share_audio",
  };
  const microphone = { stop() { this.stopped = true; } };
  const room = new Element();
  room.on = room.addEventListener;
  room.canPlaybackAudio = true;
  room.localParticipant = {
    permissions: {},
    async publishTrack(track, options) {
      assert.deepEqual([track, options.source], [microphone, "microphone"]);
      room.published = track;
    },
    async unpublishTrack(track) {
      if (room.published === track) room.published = null;
    },
  };
  room.remoteParticipants = new Map([[
    "peer", { audioTrackPublications: new Map([["microphone", remoteMicrophone], ["screen", remoteScreenAudio]]) },
  ]]);
  room.connect = async (_endpoint, _token, options) => assert.equal(options.autoSubscribe, false);
  room.disconnect = async () => { room.disconnected = true; };
  room.startAudio = async () => { room.canPlaybackAudio = true; };
  const sdk = {
    Room: function () { return room; },
    RoomEvent: new Proxy({}, { get: (_target, event) => event }),
    Track: { Kind: { Audio: "audio" }, Source: { Microphone: "microphone" } },
    createLocalAudioTrack: async () => microphone,
  };
  const server = {
    own: null, signedCallback: false, readFailed: false, requests: [], peers: [],
    row(status, version) {
      return {
        id: "host", session_id: "demo", media_mode: "audio", is_host: true, role: "host",
        status, version, permissions_pending: status === "admit_pending", credential_expires_at: null,
      };
    },
    async fetch(_url, options) {
      const result = (data, code = 200) => ({ ok: code === 200, status: code, json: async () => data });
      assert.equal(options.headers["X-MotherWell-Browser-Binding"], "session-bound");
      if (options.method === "GET") {
        if (this.readFailed) return result({}, 403);
        if (this.readStatus) return result({}, this.readStatus);
        return result({ admission: this.own, admission_connected: this.signedCallback, room_status: "ready", participants: this.peers });
      }
      assert.equal(options.headers["X-CSRFToken"], "csrf");
      assert.ok(options.headers["Idempotency-Key"]);
      const body = JSON.parse(options.body);
      this.requests.push(body);
      if (body.action === "join") this.own = this.row("waiting", 1);
      if (body.action === "credentials") {
        this.own.version = 2;
        const expires = new Date(now + 90000).toISOString();
        return result({ credentials: {
          admission_id: "host", admission_version: 2, media_mode: "audio", media_enabled: false,
          expires_at: expires, token: "test-only", url: "wss://media.example.test/",
        } });
      }
      if (body.action === "admit") this.own = this.row("admit_pending", 4);
      if (body.action === "leave") this.own = this.row("revoke_pending", 6);
      return result({ admission: this.own });
    },
  };

  vm.runInNewContext(code, {
    LivekitClient: sdk, window, document, URL, AbortController, crypto: { randomUUID },
    Date: class extends Date { static now() { return now; } },
    setTimeout(callback, delay) {
      const id = ++timerId;
      timers.set(id, { callback, at: now + delay });
      return id;
    },
    clearTimeout(id) { timers.delete(id); },
    fetch: server.fetch.bind(server),
  });

  const connect = async () => {
    await flush();
    control("join").fire("click");
    await flush();
    server.signedCallback = true;
    server.own.version = 3;
    room.localParticipant.permissions = permissions;
    await tick();
    assert.deepEqual(server.requests.at(-1), { action: "admit", admission_id: "host", expected_version: 3 });
    assert.equal(control("mic").disabled, true);
    assert.equal(remoteMicrophone.isDesired, false);
    server.own = server.row("admitted", 5);
    await tick();
  };
  return { server, control, room, microphone, document, window, sdk, connect, tick, remoteMicrophone, remoteScreenAudio };
}

test("joined host waits for acknowledgement, subscribes to microphone only, and explicitly broadcasts and leaves", async () => {
  const page = browser();
  await page.connect();
  assert.equal(page.remoteMicrophone.isDesired, true);
  assert.equal(page.remoteScreenAudio.isDesired, false);
  assert.equal(page.room.published, undefined);
  assert.equal(page.control("mic").disabled, false);
  assert.match(page.control("status").textContent, /Microphone is off/);

  const peerTrack = { kind: "audio", attach(player) { this.player = player; }, detach() {} };
  page.room.fire("TrackSubscribed", peerTrack, { source: "microphone" });
  assert.equal(page.control("players").children[0], peerTrack.player);
  page.room.canPlaybackAudio = false;
  page.room.fire("AudioPlaybackStatusChanged");
  assert.equal(page.control("playback").hidden, false);
  await page.control("playback").fire("click");
  assert.equal(page.control("playback").hidden, true);

  await page.control("mic").fire("click");
  assert.equal(page.room.published, page.microphone);
  assert.match(page.control("status").textContent, /Microphone is on/);
  page.control("leave").fire("click");
  await flush();
  assert.equal(page.microphone.stopped, true);
  assert.equal(page.room.disconnected, true);
  assert.equal(peerTrack.player.removed, true);
  assert.equal(page.server.requests.at(-1).action, "leave");
});

test("mic permission resolved after tab hides cannot publish, and loss of access disconnects", async () => {
  const page = browser();
  await page.connect();
  let permissionResolved;
  page.sdk.createLocalAudioTrack = () => new Promise((resolve) => { permissionResolved = resolve; });
  const prompt = page.control("mic").fire("click");
  page.document.hidden = true;
  page.document.fire("visibilitychange");
  permissionResolved(page.microphone);
  await prompt;
  assert.equal(page.microphone.stopped, true);
  assert.equal(page.room.published, undefined);

  page.server.readFailed = true;
  await page.tick();
  assert.equal(page.room.disconnected, true);
  assert.match(page.control("error").textContent, /Hosting access ended/);
});

test("host can approve a verified participant's microphone request", async () => {
  const page = browser();
  await page.connect();
  page.server.peers = [{
    id: "peer", display_name: "Listener", version: 8, status: "admitted", role: "listener",
    permissions_pending: false, speaker_requested: true, connected: true,
  }];
  await page.tick();
  assert.equal(page.control("count").textContent, "2");
  assert.equal(page.control("request-count").textContent, "1");
  const approve = page.control("requests").children[0].children[2];
  assert.equal(approve.textContent, "Approve microphone");
  approve.fire("click");
  await flush();
  assert.deepEqual(page.server.requests.at(-1), { action: "promote", admission_id: "peer", expected_version: 8 });
});

test("a host can manage confirmed speakers without broadcasting or joining audio", async () => {
  const page = browser();
  await flush();
  assert.equal(page.control("count").textContent, "0");
  page.server.peers = [{
    id: "peer", display_name: "Susan", version: 9, status: "admitted", role: "speaker",
    permissions_pending: false, speaker_requested: false, connected: true,
  }];
  await page.tick();
  assert.equal(page.control("count").textContent, "1");
  assert.equal(page.control("request-count").textContent, "0");
  const demote = page.control("roster").children[0].children[2];
  assert.equal(demote.textContent, "Move to listeners");
  await page.tick();
  assert.equal(page.control("roster").children[0].children[2], demote);
  demote.fire("click");
  await flush();
  assert.deepEqual(page.server.requests, [{ action: "demote", admission_id: "peer", expected_version: 9 }]);
  assert.equal(page.room.published, undefined);
  page.server.readFailed = true;
  await page.tick();
  assert.equal(page.control("count").textContent, "");
  assert.equal(page.control("roster").children[0].children.length, 0);
  assert.equal(page.control("join").disabled, true);
});

test("a temporary missed roster poll can recover but cannot extend audio access", async () => {
  const page = browser();
  await page.connect();
  page.server.readStatus = 503;
  await page.tick();
  assert.notEqual(page.room.disconnected, true);
  page.server.readStatus = 0;
  await page.tick();
  assert.equal(page.control("mic").disabled, false);
  page.server.readStatus = 503;
  for (let i = 0; i < 4; i++) await page.tick();
  assert.equal(page.room.disconnected, true);
  assert.equal(page.control("mic").disabled, true);
});

test("closing a second host page leaves the first tab's audio connected", async () => {
  const observer = browser();
  observer.server.own = observer.server.row("admitted", 7);
  await flush();
  observer.window.fire("pageshow", { persisted: true });
  await flush();
  observer.window.fire("pagehide");
  await flush();
  assert.equal(observer.server.requests.filter(row => row.action === "leave").length, 0);

  const host = browser();
  await host.connect();
  host.window.fire("pagehide");
  await flush();
  assert.equal(host.room.disconnected, true);
  assert.deepEqual(host.server.requests.at(-1), { action: "leave", admission_id: "host" });
});
