(() => {
  "use strict";

  const panel = document.querySelector("[data-space-audio]");
  if (!panel) return;

  const sdk = globalThis.LivekitClient;
  const endpoint = new URL(panel.dataset.endpoint, window.location.href);
  const csrf = panel.querySelector('input[name="csrfmiddlewaretoken"]').value;
  const status = panel.querySelector("[data-space-status]");
  const error = panel.querySelector("[data-space-error]");
  const joinButton = panel.querySelector("[data-space-join]");
  const micButton = panel.querySelector("[data-space-mic]");
  const playbackButton = panel.querySelector("[data-space-playback]");
  const leaveButton = panel.querySelector("[data-space-leave]");
  const playerList = panel.querySelector("[data-space-players]");
  const participants = panel.querySelector("[data-space-participants]");
  const roster = panel.querySelector("[data-space-roster]");
  const requestsList = panel.querySelector("[data-space-requests]");
  const peopleCount = panel.querySelector("[data-space-count]");
  const requestCount = panel.querySelector("[data-space-request-count]");
  const writes = new Map();
  const pollingInterval = 3000;
  const desktop = window.matchMedia("(min-width: 1024px)");
  const activeStatuses = new Set(["waiting", "admit_pending", "admitted", "revoke_pending"]);

  let own = null;
  let peerRows = [];
  let connection = null;
  let working = false;
  let initialized = false;
  let releaseRequested = false;
  let pageClosed = false;
  let playbackBlocked = false;
  let pollTimer;
  let rosterSignature;
  let ownConnected = false;
  let accessEnded = false;
  let backgroundRead = null;
  let readErrorVisible = false;

  function message(element, value) {
    if (element.textContent !== value) element.textContent = value;
  }

  function showError(value = "") {
    readErrorVisible = false;
    message(error, value);
    error.hidden = !value;
  }

  if (!sdk?.Room || !window.isSecureContext || endpoint.origin !== window.location.origin) {
    participants.hidden = true;
    message(status, "Audio unavailable in this browser.");
    showError("Open the staff dashboard on a secure connection in a supported desktop browser.");
    return;
  }

  class RequestError extends Error {
    constructor(code, statusCode) {
      super(code);
      this.statusCode = statusCode;
    }
  }

  async function request(action, fields = {}, keepalive = false) {
    const headers = {
      Accept: "application/json",
      "X-MotherWell-Browser-Binding": panel.dataset.binding,
    };
    const options = {
      method: action ? "POST" : "GET",
      credentials: "same-origin",
      redirect: "error",
      cache: "no-store",
      headers,
      keepalive,
    };
    let body;
    if (action) {
      body = JSON.stringify({ action, ...fields });
      if (!writes.has(body)) {
        if (writes.size >= 12) writes.delete(writes.keys().next().value);
        writes.set(body, crypto.randomUUID());
      }
      headers["X-CSRFToken"] = csrf;
      headers["Content-Type"] = "application/json";
      headers["Idempotency-Key"] = writes.get(body);
      options.body = body;
    }
    const controller = new AbortController();
    if (!keepalive) options.signal = controller.signal;
    const deadline = keepalive ? null : setTimeout(() => controller.abort(), 6500);
    try {
      const response = await fetch(endpoint, options);
      if (!response.ok) {
        if (body && response.status < 500 && response.status !== 429) writes.delete(body);
        throw new RequestError("audio_request_failed", response.status);
      }
      const result = await response.json();
      if (!result || typeof result !== "object" || Array.isArray(result)) {
        throw new RequestError("invalid_audio_response");
      }
      if (body) writes.delete(body);
      return result;
    } finally {
      clearTimeout(deadline);
    }
  }

  function requireOwn(row) {
    if (!row || typeof row.id !== "string" || row.session_id !== panel.dataset.session ||
        row.media_mode !== "audio" || row.is_host !== true || row.role !== "host" ||
        !Number.isSafeInteger(row.version)) {
      throw new RequestError("invalid_audio_admission");
    }
    return row;
  }

  function isActive(row) {
    return activeStatuses.has(row?.status);
  }

  function hasAdmission(c) {
    return Boolean(c && c === connection && c.connected && own?.id === c.admissionId &&
      own.status === "admitted" && own.permissions_pending === false &&
      Date.now() < c.confirmedUntil);
  }

  function mayListen(c) {
    return desktop.matches && hasAdmission(c) &&
      c.room.localParticipant.permissions?.canSubscribe === true;
  }

  function maySpeak(c) {
    if (!mayListen(c) || document.hidden) return false;
    const grant = c.room.localParticipant.permissions;
    // The LiveKit protocol enum uses 2 for the microphone source.
    return grant.canPublish === true && grant.canPublishData === false &&
      grant.canUpdateMetadata === false &&
      grant.canPublishSources?.length === 1 && grant.canPublishSources[0] === 2;
  }

  function releaseTrack(c, track) {
    track.stop();
    void c.room.localParticipant.unpublishTrack(track, true).catch(() => {});
  }

  function stopMicrophone(c) {
    c.micAttempt += 1;
    c.micPending = false;
    c.micLive = false;
    if (!c.mic) return;
    const track = c.mic;
    c.mic = null;
    releaseTrack(c, track);
  }

  function detachPlayer(c, track) {
    const player = c.players.get(track);
    if (!player) return;
    c.players.delete(track);
    track.detach(player);
    player.pause();
    player.remove();
  }

  function stopRoom() {
    const c = connection;
    connection = null;
    playbackBlocked = false;
    if (!c) return;
    clearTimeout(c.confirmationTimer);
    stopMicrophone(c);
    for (const track of c.players.keys()) detachPlayer(c, track);
    void c.room.disconnect(true).catch(() => {});
  }

  function syncMedia(c) {
    if (c !== connection) return;
    if (!maySpeak(c) && (c.mic || c.micPending)) stopMicrophone(c);
    const listen = mayListen(c);
    if (!listen) {
      for (const track of c.players.keys()) detachPlayer(c, track);
    }
    for (const peer of c.room.remoteParticipants.values()) {
      for (const publication of peer.audioTrackPublications.values()) {
        const subscribe = listen && publication.source === sdk.Track.Source.Microphone;
        if (publication.isDesired !== subscribe) publication.setSubscribed(subscribe);
      }
    }
    render();
  }

  function connectionForJoin() {
    const room = new sdk.Room({ stopLocalTrackOnUnpublish: true });
    const c = {
      room, connected: false, admissionId: null, provisionBy: Date.now() + 45000,
      confirmedUntil: 0, confirmationTimer: null, mic: null, micAttempt: 0,
      micPending: false, micLive: false,
      players: new Map(),
    };
    const events = sdk.RoomEvent;
    const interrupted = () => {
      if (c !== connection) return;
      stopRoom();
      showError("Audio disconnected. Leave audio to release this connection before rejoining.");
      render();
      schedulePoll();
    };
    room.on(events.Disconnected, interrupted);
    room.on(events.Reconnecting, interrupted);
    room.on(events.SignalReconnecting, interrupted);
    room.on(events.ParticipantPermissionsChanged, (_old, participant) => {
      if (participant === room.localParticipant) syncMedia(c);
    });
    room.on(events.TrackPublished, () => syncMedia(c));
    room.on(events.TrackSubscribed, (track, publication) => {
      if (!mayListen(c) || publication.source !== sdk.Track.Source.Microphone ||
          track.kind !== sdk.Track.Kind.Audio || c.players.has(track)) return;
      const player = document.createElement("audio");
      player.autoplay = true;
      player.setAttribute("playsinline", "");
      c.players.set(track, player);
      playerList.append(player);
      track.attach(player);
    });
    room.on(events.TrackUnsubscribed, (track) => detachPlayer(c, track));
    room.on(events.AudioPlaybackStatusChanged, () => {
      if (!mayListen(c)) return;
      playbackBlocked = !room.canPlaybackAudio;
      render();
    });
    room.on(events.LocalTrackUnpublished, (publication) => {
      if (c === connection && publication.track === c.mic) {
        stopMicrophone(c);
        render();
      }
    });
    return c;
  }

  function credentialUrl(value) {
    const url = new URL(value);
    const loopback = new Set(["localhost", "127.0.0.1", "[::1]"]);
    if (url.username || url.password || url.hash ||
        !(url.protocol === "wss:" || (url.protocol === "ws:" &&
          loopback.has(url.hostname) && loopback.has(window.location.hostname)))) {
      throw new RequestError("invalid_audio_endpoint");
    }
    return url.href;
  }

  function readSnapshot(result) {
    if (!Array.isArray(result.participants) || typeof result.admission_connected !== "boolean") {
      throw new RequestError("invalid_audio_status");
    }
    own = result.admission === null ? null : requireOwn(result.admission);
    ownConnected = result.admission_connected;
    peerRows = result.participants;
    initialized = true;
  }

  async function join(c) {
    const result = await request("join");
    if (result.admission) own = requireOwn(result.admission);
    if (c !== connection || pageClosed) return;
    if (!result.admission && result.room_status === "pending") return;
    if (own?.status !== "waiting" || own.credential_expires_at) {
      throw new RequestError("previous_audio_connection");
    }
    const admissionId = own.id;
    const { credentials: value } = await request("credentials", { admission_id: admissionId });
    if (!value || value.admission_id !== admissionId || value.media_mode !== "audio" ||
        value.media_enabled !== false || typeof value.token !== "string" ||
        !(Date.parse(value.expires_at) > Date.now() + 5000)) {
      throw new RequestError("invalid_audio_credentials");
    }
    if (c !== connection || pageClosed) {
      if (pageClosed) void request("leave", { admission_id: admissionId }, true).catch(() => {});
      return;
    }
    c.admissionId = admissionId;
    const snapshot = await request(null);
    if (c !== connection) return;
    readSnapshot(snapshot);
    if (own?.id !== c.admissionId || own.version !== value.admission_version ||
        own.status !== "waiting" || snapshot.admission_connected ||
        !(Date.parse(value.expires_at) > Date.now() + 5000)) {
      throw new RequestError("stale_audio_credentials");
    }
    await c.room.connect(credentialUrl(value.url), value.token, { autoSubscribe: false });
    if (c !== connection) {
      void c.room.disconnect(true).catch(() => {});
      return;
    }
    c.connected = true;
    await refresh();
  }

  async function refresh() {
    let snapshot;
    try {
      snapshot = await request(null);
    } catch (failure) {
      const temporary = failure.name === "AbortError" || failure.name === "TypeError" ||
        [429, 502, 503, 504].includes(failure.statusCode);
      // A missed read does not extend the last confirmed admission. The normal
      // poll can recover within its existing lifetime without dropping audio.
      if (temporary && hasAdmission(connection)) return;
      if ([401, 403, 404, 409].includes(failure.statusCode)) accessEnded = true;
      initialized = false;
      peerRows = [];
      ownConnected = false;
      throw failure;
    }
    if (pageClosed) return;
    if (readErrorVisible) showError();
    readSnapshot(snapshot);
    const c = connection;
    if (!c) return;
    if (!c.admissionId) {
      if (snapshot.room_status === "ready") await join(c);
      else if (Date.now() >= c.provisionBy) throw new RequestError("audio_room_not_ready");
      return;
    }
    if (own?.id !== c.admissionId || !isActive(own) || own.status === "revoke_pending") {
      stopRoom();
      return;
    }
    c.confirmedUntil = Date.now() + 10000;
    clearTimeout(c.confirmationTimer);
    c.confirmationTimer = setTimeout(() => syncMedia(c), 10000);
    if (own.status === "waiting" && c.connected && snapshot.admission_connected) {
      const result = await request("admit", { admission_id: own.id, expected_version: own.version });
      if (connection !== c) return;
      own = requireOwn(result.admission);
    }
    syncMedia(c);
  }

  function schedulePoll() {
    clearTimeout(pollTimer);
    if (!pageClosed && !accessEnded && desktop.matches &&
        (connection || own?.status === "revoke_pending" || !document.hidden)) {
      pollTimer = setTimeout(() => {
        backgroundRead = run(refresh).finally(() => { backgroundRead = null; });
      }, pollingInterval);
    }
  }

  async function run(task) {
    if (backgroundRead && task !== refresh) await backgroundRead;
    if (working || pageClosed) return;
    clearTimeout(pollTimer);
    working = true;
    render();
    try {
      await task();
    } catch (failure) {
      if (pageClosed) return;
      stopRoom();
      if ([401, 403, 404].includes(failure.statusCode) || accessEnded) {
        accessEnded = true;
        peerRows = [];
        ownConnected = false;
        initialized = false;
        own = null;
        showError("Hosting access ended. Reload the Space to see its current status.");
      } else if (failure.message === "previous_audio_connection") {
        showError("Use Leave audio to release the previous connection before joining again.");
      } else {
        showError("Audio could not be confirmed. Try again when the connection is ready.");
        readErrorVisible = task === refresh;
      }
    } finally {
      working = false;
      render();
      if (releaseRequested && !pageClosed) {
        releaseRequested = false;
        void run(release);
      } else schedulePoll();
    }
  }

  async function release() {
    showError();
    if (isActive(own) && own.status !== "revoke_pending") {
      const result = await request("leave", { admission_id: own.id });
      own = requireOwn(result.admission);
    }
    await refresh();
  }

  function personRow(name, role) {
    const item = document.createElement("li");
    const label = document.createElement("strong");
    label.textContent = name;
    const detail = document.createElement("span");
    detail.textContent = role;
    item.append(label, detail);
    return item;
  }

  function emptyRow(text) {
    const item = document.createElement("li");
    item.className = "space-empty";
    item.textContent = text;
    return item;
  }

  function micAction(row, action) {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = action === "promote" ? "Approve microphone" : "Move to listeners";
    button.className = action === "promote" ? "" : "secondary";
    button.setAttribute("aria-label", `${button.textContent} for ${row.display_name}`);
    button.addEventListener("click", () => void run(async () => {
      if (!initialized || accessEnded || !desktop.matches) return;
      showError();
      try {
        await request(action, { admission_id: row.id, expected_version: row.version });
      } catch (failure) {
        if (failure.statusCode !== 409) throw failure;
        showError("This participant’s microphone access changed. Check their current role.");
      }
      await refresh();
    }));
    return button;
  }

  function renderRoster() {
    const available = initialized && !accessEnded && !pageClosed && desktop.matches;
    const rows = available ? peerRows.filter(row => row.connected && row.id !== own?.id) : [];
    const includeHost = available && ownConnected && isActive(own);
    const signature = JSON.stringify([available, includeHost, rows, accessEnded]);
    if (signature === rosterSignature) return;
    rosterSignature = signature;
    const people = [];
    const pending = [];
    if (includeHost) people.push(personRow("You", "Host"));
    for (const row of rows) {
      const role = row.permissions_pending ? "Updating microphone…" :
        row.status === "waiting" ? "Joining" : row.status === "revoke_pending" ? "Leaving" :
        row.role === "host" ? "Host" : row.role === "speaker" ? "Speaker" : "Listener";
      const person = personRow(row.display_name, role);
      if (row.status === "admitted" && !row.permissions_pending && row.role === "speaker") {
        person.append(micAction(row, "demote"));
      } else if (row.status === "admitted" && !row.permissions_pending &&
                 row.role === "listener" && row.speaker_requested) {
        const requester = personRow(row.display_name, "Wants to speak");
        requester.append(micAction(row, "promote"));
        pending.push(requester);
      }
      people.push(person);
    }
    message(peopleCount, available ? String(people.length) : "");
    message(requestCount, available ? String(pending.length) : "");
    const unavailable = accessEnded ? "Live details are unavailable." : "Waiting for a connection…";
    roster.replaceChildren(...(people.length ? people : [emptyRow(available ? "No one has joined yet." : unavailable)]));
    requestsList.replaceChildren(...(pending.length ? pending : [emptyRow(available ? "No mic requests." : unavailable)]));
  }

  function render() {
    const c = connection;
    joinButton.disabled = pageClosed || accessEnded || !desktop.matches || Boolean(c) || isActive(own);
    joinButton.hidden = Boolean(c) || isActive(own);
    leaveButton.hidden = !c && !isActive(own);
    joinButton.textContent = initialized ? "Join audio" : "Check audio access";
    micButton.disabled = !maySpeak(c) || Boolean(c?.micPending);
    micButton.setAttribute("aria-pressed", String(Boolean(c?.micLive)));
    micButton.textContent = c?.micPending ? "Opening microphone…" : c?.micLive
      ? "Mute microphone" : "Enable microphone";
    playbackButton.hidden = !mayListen(c) || !playbackBlocked;
    leaveButton.disabled = pageClosed || (!c && (!isActive(own) || own.status === "revoke_pending"));

    let label = "Join to listen. Your microphone starts off.";
    if (own?.status === "revoke_pending") label = "Audio stopped. Releasing access…";
    else if (c?.micLive) label = "Microphone is on.";
    else if (mayListen(c)) label = playbackBlocked
      ? "Select Enable playback to hear the Space." : "Connected. Microphone is off.";
    else if (c?.connected) label = "Confirming your audio access…";
    else if (c) label = "Connecting to the Space…";
    else if (isActive(own)) label = "Previous audio connection found. Leave audio before rejoining.";
    else if (!initialized) label = "Check your audio access to continue.";
    if (accessEnded) label = "Live controls are unavailable.";
    message(status, label);
    renderRoster();
  }

  joinButton.addEventListener("click", async () => {
    if (backgroundRead) await backgroundRead;
    if (accessEnded || working || connection || pageClosed || !desktop.matches || isActive(own)) return;
    showError();
    if (!initialized) {
      void run(refresh);
      return;
    }
    const c = connectionForJoin();
    connection = c;
    // Unlock playback within the click gesture. A later browser rejection still
    // offers a dedicated playback button after actual admission.
    void c.room.startAudio().catch(() => {});
    void run(() => join(c));
  });

  playbackButton.addEventListener("click", async () => {
    const c = connection;
    if (!mayListen(c)) return;
    try {
      await c.room.startAudio();
      if (c !== connection) return;
      playbackBlocked = !c.room.canPlaybackAudio;
      showError();
    } catch (_) {
      if (c === connection) showError("Safari could not start playback. Check playback permissions and try again.");
    }
    render();
  });

  micButton.addEventListener("click", async () => {
    const c = connection;
    if (!c || !maySpeak(c) || c.micPending) return;
    showError();
    if (c.mic) {
      stopMicrophone(c);
      render();
      return;
    }
    const attempt = ++c.micAttempt;
    c.micPending = true;
    render();
    try {
      const track = await sdk.createLocalAudioTrack();
      if (c.micAttempt !== attempt || !maySpeak(c)) {
        track.stop();
        return;
      }
      c.mic = track;
      await c.room.localParticipant.publishTrack(track, { source: sdk.Track.Source.Microphone });
      if (c.micAttempt !== attempt || !maySpeak(c)) {
        releaseTrack(c, track);
        return;
      }
      c.micLive = true;
    } catch (_) {
      if (c === connection && c.micAttempt === attempt) {
        stopMicrophone(c);
        showError("Microphone unavailable. Check Safari’s microphone permission and try again.");
      }
    } finally {
      if (c.micAttempt === attempt) c.micPending = false;
      render();
    }
  });

  leaveButton.addEventListener("click", () => {
    stopRoom();
    render();
    if (working) releaseRequested = true;
    else void run(release);
  });

  document.addEventListener("visibilitychange", () => {
    if (connection && document.hidden) stopMicrophone(connection);
    if (!working) schedulePoll();
    render();
  });
  desktop.addEventListener("change", () => {
    if (connection && !desktop.matches) stopRoom();
    if (!working) schedulePoll();
    render();
  });
  window.addEventListener("pagehide", () => {
    pageClosed = true;
    clearTimeout(pollTimer);
    const admissionId = connection?.admissionId;
    stopRoom();
    if (admissionId && own?.id === admissionId && isActive(own) && own.status !== "revoke_pending") {
      void request("leave", { admission_id: admissionId }, true).catch(() => {});
    }
  });
  window.addEventListener("pageshow", (event) => {
    if (!event.persisted) return;
    pageClosed = false;
    accessEnded = false;
    ownConnected = false;
    own = null;
    peerRows = [];
    initialized = false;
    showError();
    void run(refresh);
  });

  void run(refresh);
})();
