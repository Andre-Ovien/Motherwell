const assert = require("node:assert/strict");
const { randomUUID } = require("node:crypto");
const { EventEmitter } = require("node:events");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

const script = fs.readFileSync(path.join(__dirname, "../static/staff_dashboard/calls.js"), "utf8");

class Element {
  children = [];
  dataset = {};
  selectors = new Map();
  classList = { toggle() {} };
  get parentElement() { return this.parent; }
  get firstElementChild() { return this.children[0] ?? null; }
  querySelector(selector) {
    if (!this.selectors.has(selector)) this.selectors.set(selector, new Element());
    return this.selectors.get(selector);
  }
  setAttribute(key, value) { this[key] = value; }
  getAttribute(key) { return this[key] ?? null; }
  hasAttribute(key) { return this.getAttribute(key) !== null; }
  removeAttribute(key) { delete this[key]; }
  addEventListener(name, listener) { this[`on${name}`] = listener; }
  contains(node) { return node === this || this.children.some(child => child.contains(node)); }
  focus() {}
  showModal() { this.open = true; }
  close() { this.open = false; }
  append(...nodes) { for (const node of nodes) this.insertBefore(node, null); }
  insertBefore(node, next) {
    node.remove();
    this.children.splice(next ? this.children.indexOf(next) : this.children.length, 0, node);
    node.parent = this;
  }
  replaceChildren(...nodes) {
    for (const node of [...this.children]) node.remove();
    this.append(...nodes);
  }
  remove() {
    if (this.parent) this.parent.children.splice(this.parent.children.indexOf(this), 1);
    this.parent = null;
  }
}

test("group tiles follow admission and membership across mute, resubscribe and rejoin", async () => {
  const root = new Element();
  root.dataset = {group: "/group/", groupState: "lobby", mirrorCameras: "true"};
  root.closest = () => null;
  const waitingTrigger = new Element();
  const stage = root.querySelector("[data-video-stage]");
  const strip = root.querySelector("[data-video-strip]");
  const person = identity => ({ identity, sid: identity, kind: 0, permissions: {canSubscribe:true, canPublish:true} });
  const local = person("host");
  const phone = person("phone");
  const guest = person("guest");
  const waiting = { ...person("waiting"), permissions: {canSubscribe:false} };
  const recorder = { ...person("recorder"), kind: 2 };
  const room = Object.assign(new EventEmitter(), {
    localParticipant: local,
    remoteParticipants: new Map([phone, waiting, recorder].map(p => [p.identity, p])),
    async connect() { this.state = "connected"; },
    async startAudio() {},
    async disconnect() {},
  });
  vm.runInNewContext(script, {
    document: {
      querySelector: selector => ({"[data-call-room]": root, "[data-waiting-open]": waitingTrigger})[selector] ?? null,
      createElement: () => new Element(),
    },
    window: { addEventListener() {} },
    LivekitClient: {
      Room: function () { return room; },
      ParticipantKind: {STANDARD:0},
      RoomEvent: new Proxy({}, { get: (_, name) => name }),
      Track: {Source: {Camera: "camera", ScreenShare: "screen_share"}},
    },
    crypto: {randomUUID}, URL, setInterval() {},
    fetch: async () => ({ok: true, json: async () => ({
      admission: {id:"host",status:"admitted"},
      participants: [
        {participant_sid:"phone",display_name:"Jo",status:"admitted"},
        {participant_sid:"waiting",id:"waiting-admission",display_name:"Pat",status:"waiting",connected:true,version:1},
      ],
      credentials: { url: "wss://example.livekit.cloud", token: "test" },
    })}),
  });
  root.querySelector("[data-group-join]").onclick();
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(stage.children.length, 1);
  assert.equal(strip.children.length, 1);
  const hostTile = stage.children[0];
  const phoneTile = strip.children[0];
  assert.match(hostTile["aria-label"], /You · Host/);
  assert.match(phoneTile["aria-label"], /Jo, camera off/);
  assert.equal(waitingTrigger.querySelector("[data-waiting-count]").textContent, "1");
  waitingTrigger.onclick();
  assert.equal(root.querySelector("[data-waiting-dialog]").open, true);
  assert.equal(root.querySelector("[data-waiting]").children[0].textContent, "Admit Pat");

  function camera(sid, source = "camera") {
    return { trackSid: sid, source, track: {
      kind:"video", attach(node) { this.node = node; },
      detach() { this.node = null; return []; },
    }};
  }
  const subscribe = (p, participant) => room.emit("TrackSubscribed", p.track, p, participant);
  const hostCamera = camera("host video");
  room.emit("LocalTrackPublished", hostCamera, local);
  assert.equal(hostCamera.track.node.parent, hostTile);
  assert.equal(hostCamera.track.node.getAttribute("data-video-camera"), "");
  const screenShare = camera("remote share", "screen_share");
  subscribe(screenShare, phone);
  assert.equal(screenShare.track.node.parent, phoneTile);
  assert.equal(screenShare.track.node.getAttribute("data-video-camera"), null);
  phoneTile.onclick();
  assert.deepEqual(stage.children, [phoneTile]);
  assert.deepEqual(strip.children, [hostTile]);
  hostTile.onclick();
  assert.deepEqual(stage.children, [hostTile]);
  assert.deepEqual(strip.children, [phoneTile]);

  const mirror = root.querySelector("[data-group-mirror-toggle]");
  mirror.onclick();
  assert.equal(root.dataset.mirrorCameras, "false");
  assert.equal(mirror.getAttribute("aria-pressed"), "false");
  mirror.onclick();
  assert.equal(root.dataset.mirrorCameras, "true");
  assert.equal(hostCamera.track.node.parent, hostTile);

  room.remoteParticipants.set(guest.identity, guest);
  room.emit("ParticipantConnected", guest);
  const seat = strip.children[1];
  const cameraOne = camera("guest video");
  subscribe(cameraOne, guest);
  assert.equal(cameraOne.track.node.parent, seat);
  cameraOne.isMuted = true;
  room.emit("TrackMuted", cameraOne, guest);
  assert.equal(cameraOne.track.node.parent, null);
  assert.equal(strip.children.length, 2);
  cameraOne.isMuted = false;
  room.emit("TrackUnmuted", cameraOne, guest);
  assert.equal(cameraOne.track.node.parent, seat);

  const newer = camera("guest video");
  subscribe(newer, guest);
  room.emit("TrackUnsubscribed", cameraOne.track, cameraOne, guest);
  assert.equal(newer.track.node.parent, seat);
  newer.track.detach(); // the SDK can detach first
  room.remoteParticipants.delete(guest.identity);
  room.emit("ParticipantDisconnected", guest);
  assert.deepEqual(stage.children, [hostTile]);
  assert.deepEqual(strip.children, [phoneTile]);

  const returning = person("guest");
  room.remoteParticipants.set(returning.identity, returning);
  room.emit("ParticipantConnected", returning);
  const cameraTwo = camera("rejoined video");
  subscribe(cameraTwo, returning);
  subscribe(cameraTwo, returning);
  room.emit("ParticipantDisconnected", guest);
  assert.equal(strip.children.length, 2);
  assert.equal(cameraTwo.track.node.parent, strip.children[1]);
  assert.equal(strip.children[0], phoneTile);
  assert.deepEqual(stage.children, [hostTile]);
  root.querySelector("[data-end-call]").onclick();
  assert.equal(root.querySelector("[data-end-call-dialog]").open, true);
  assert.deepEqual(stage.children, [hostTile]);
  room.emit("Disconnected");
  assert.equal(stage.children.length, 0);
  assert.equal(strip.children.length, 0);
});
