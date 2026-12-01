(() => {
  const root = document.querySelector("[data-call-room]");
  if (!root) return;
  const el = selector => root.querySelector(selector);
  const chat = root.closest("#care-messaging");
  const group = root.dataset.group;
  const meeting = el("[data-meeting]");
  const callStatus = el("[data-call-status]");
  const privateCallStatus = chat ? el("[data-private-call-status]") : null;
  const tracks = el("[data-tracks]");
  const stage = el("[data-video-stage]");
  const strip = el("[data-video-strip]");
  const audio = el("[data-group-audio]");
  const microphone = el("[data-mic]");
  const camera = el("[data-camera]");
  const speaker = el("[data-play]");
  const recordingBadge = el("[data-video-recording]");
  const groupJoin = group ? el("[data-group-join]") : null;
  const waitingTrigger = group ? document.querySelector("[data-waiting-open]") : null;
  const waitingCount = waitingTrigger?.querySelector("[data-waiting-count]");
  const waitingDialog = group ? el("[data-waiting-dialog]") : null;
  const waitingStatus = waitingDialog?.querySelector("[data-waiting-status]");
  const endCall = group ? el("[data-end-call]") : null;
  const endCallDialog = group ? el("[data-end-call-dialog]") : null;
  const mirrorCameras = group ? el("[data-group-mirror-toggle]") : null;
  const pager = group ? el("[data-video-pagination]") : null;
  const previousPage = pager?.querySelector("[data-video-page-prev]");
  const nextPage = pager?.querySelector("[data-video-page-next]");
  const pageStatus = pager?.querySelector("[data-video-page-status]");
  const thumbnailsPerPage = 4;
  const mediaTiles = new Map();
  const videoSeats = new Map();
  let groupNames = new Map();
  let mainIdentity = null, mainLocked = false, recording = false, playbackMuted = false;
  let thumbnailPage = 0;
  let groupConfirmed = false, groupConfirmationDeadline = 0;

  let room, target, callId, admission, endpoint, device, busy = false, polling = null, epoch = 0, checkedAt = 0;
  const outreach = root.dataset.outreach;
  let external = false, invitation = null, pendingInvite = null;
  const delay = ms => new Promise(resolve => setTimeout(resolve, ms));
  let listKey = "", waitingKey = "";
  const notice = text => {
    callStatus.textContent = privateCallStatus && room ? "" : text;
    if (privateCallStatus) privateCallStatus.textContent = room ? text : "";
    if (waitingDialog?.open && waitingStatus) waitingStatus.textContent = text;
  };
  function setGroupState(state, label = "Join video session") {
    const moveFocus = state === "connected" && document.activeElement === groupJoin;
    root.dataset.groupState = state;
    groupJoin.setAttribute("aria-disabled", String(state !== "lobby"));
    if (groupJoin.textContent !== label) groupJoin.textContent = label;
    if (moveFocus) {
      const destination = stage.firstElementChild || meeting;
      destination.focus({preventScroll: true});
    }
  }
  function stop() {
    epoch++;
    const previous = room;
    room = target = callId = admission = null;
    external = false;
    mainIdentity = null;
    mainLocked = recording = playbackMuted = false;
    for (const sid of mediaTiles.keys()) removeTile(sid);
    if (previous) void previous.disconnect().catch(() => {});
    videoSeats.clear();
    stage.replaceChildren();
    strip.replaceChildren();
    audio.replaceChildren();
    thumbnailPage = 0;
    renderThumbnailPage();
    if (endCallDialog?.open) endCallDialog.close();
    tracks.hidden = !group;
    stage.hidden = strip.hidden = recordingBadge.hidden = true;
    if (group) {
      groupConfirmed = false;
      groupConfirmationDeadline = 0;
      groupNames.clear();
      el("[data-group-count]").textContent = "";
      setGroupState("lobby");
    } else {
      delete root.dataset.privateCallActive;
      meeting.hidden = true;
    }
  }
  async function api(body, background = false, requestId = null, url = group || endpoint) {
    const turn = epoch;
    const resp = await fetch(url, {method: body ? "POST":"GET", credentials:"same-origin", redirect:"error", cache:"no-store",
      headers: {"X-MotherWell-Browser-Binding":group ? root.dataset.binding : chat.dataset.renderBinding,
        ...(chat && device ? {"X-MotherWell-Device-ID":device}:{}), ...(background ? {"X-MotherWell-Background-Poll":"1"}:{}),
        ...(body ? {"Content-Type":"application/json","X-CSRFToken":(el("input[name=csrfmiddlewaretoken]") || document.querySelector("#e2ee-csrf")).value,
          "Idempotency-Key":requestId || crypto.randomUUID()}:{})}, body:body ? JSON.stringify(body):undefined}).catch(error => {
      if (error instanceof TypeError) error.callTransport = true;
      throw error;
    });
    if (!resp.ok) throw Object.assign(new Error("Call request failed"),{status:resp.status});
    const data = await resp.json();
    if (turn !== epoch) throw new Error("Call changed");
    return data;
  }
  function setCallIcon(control, label, muted) {
    control.setAttribute("aria-label", label);
    control.title = label;
    control.toggleAttribute("data-control-muted", muted);
  }
  function controls() {
    if (!room) return;
    const local = room.localParticipant;
    const allowed = room.state === "connected" && (!group || groupConfirmed) && !!local.permissions?.canPublish;
    microphone.disabled = !allowed;
    camera.disabled = !allowed;
    camera.hidden = target !== "video";
    const micLabel = local.isMicrophoneEnabled ? "Mute microphone" : "Turn on microphone";
    const cameraLabel = local.isCameraEnabled ? "Turn off camera" : "Turn on camera";
    if (chat) {
      setCallIcon(microphone, micLabel, !local.isMicrophoneEnabled);
      setCallIcon(camera, cameraLabel, !local.isCameraEnabled);
    } else {
      microphone.textContent = micLabel;
      camera.textContent = cameraLabel;
    }
    const audioCall = chat && target === "audio";
    speaker.hidden = !audioCall && room.canPlaybackAudio;
    speaker.disabled = Boolean(audioCall && room.state !== "connected");
    if (chat) {
      const label = !audioCall || !room.canPlaybackAudio ? "Enable sound" : playbackMuted ? "Unmute sound" : "Mute sound";
      setCallIcon(speaker, label, playbackMuted || !room.canPlaybackAudio);
    }
    const video = target === "video";
    tracks.hidden = !video;
    recordingBadge.hidden = !(video && room.state === "connected" && recording);
    syncVideo(room);
  }
  function createVideoSeat(identity) {
    const tile = document.createElement("button");
    tile.type = "button";
    tile.className = "group-video-seat";
    tile.addEventListener("click", () => {
      if (room?.state !== "connected" || identity === mainIdentity || tile.hidden) return;
      const focused = document.activeElement === tile;
      mainIdentity = identity;
      mainLocked = true;
      syncVideo(room);
      if (focused) tile.focus({preventScroll: true});
    });
    const avatar = document.createElement("span");
    avatar.className = "group-video-avatar";
    avatar.setAttribute("aria-hidden", "true");
    const label = document.createElement("span");
    label.className = "group-video-label";
    tile.append(avatar, label);
    return {tile, avatar, label};
  }

  function renderThumbnailPage() {
    if (!pager) return;
    const items = strip.children;
    const pageCount = Math.ceil(items.length / thumbnailsPerPage);
    thumbnailPage = Math.max(0, Math.min(thumbnailPage, pageCount - 1));
    const start = thumbnailPage * thumbnailsPerPage;
    const focused = document.activeElement;
    for (let index = 0; index < items.length; index++) {
      const hidden = index < start || index >= start + thumbnailsPerPage;
      if (items[index].hidden !== hidden) items[index].hidden = hidden;
    }
    previousPage.setAttribute("aria-disabled", String(thumbnailPage === 0));
    nextPage.setAttribute("aria-disabled", String(thumbnailPage >= pageCount - 1));
    const label = pageCount > 1 ? `${thumbnailPage + 1} of ${pageCount}` : "";
    if (pageStatus.textContent !== label) pageStatus.textContent = label;
    const focusLost = (pageCount <= 1 && pager.contains(focused)) ||
      (focused?.parentElement === strip && focused.hidden);
    pager.hidden = pageCount <= 1;
    if (focusLost) (items[start] || stage.firstElementChild)?.focus({preventScroll: true});
  }

  function pageBy(change) {
    const lastPage = Math.ceil(strip.children.length / thumbnailsPerPage) - 1;
    const page = thumbnailPage + change;
    if (page < 0 || page > lastPage) return;
    thumbnailPage = page;
    renderThumbnailPage();
  }
  previousPage?.addEventListener("click", () => pageBy(-1));
  nextPage?.addEventListener("click", () => pageBy(1));

  function syncVideo(active, departing) {
    if (target !== "video" || room !== active || active.state !== "connected" || (group && !groupConfirmed)) return;
    const local = active.localParticipant;
    const sdk = globalThis.LivekitClient;
    const people = [local, ...active.remoteParticipants.values()].filter(person =>
      person !== departing && person.kind === sdk.ParticipantKind.STANDARD &&
      (!group || person.permissions?.canSubscribe));
    const cameras = new Map();
    for (const item of mediaTiles.values()) {
      if (item.track.kind !== "video" || item.publication.isMuted) continue;
      const camera = item.publication.source !== sdk.Track.Source.ScreenShare;
      if (!cameras.has(item.participant) || camera) {
        cameras.set(item.participant, {camera, node: item.node});
      }
    }
    const present = new Set(people.map(person => person.identity));
    for (const [id, seat] of videoSeats) {
      if (!present.has(id)) {
        seat.tile.remove();
        videoSeats.delete(id);
      }
    }
    if (!present.has(mainIdentity)) mainLocked = false;
    if (!mainLocked) {
      if (group && present.has(local.identity)) {
        mainIdentity = local.identity;
      } else {
        const remoteCamera = people.find(person => person !== local && cameras.get(person)?.camera);
        const candidate = remoteCamera || people.find(person => person !== local) || people[0];
        mainIdentity = candidate?.identity ?? null;
        mainLocked = !!remoteCamera;
      }
    }
    let thumbIndex = 0;
    for (const person of people) {
      const id = person.identity;
      const primary = id === mainIdentity;
      const seat = videoSeats.get(id) || createVideoSeat(id);
      videoSeats.set(id, seat);
      const name = person === local ? (group ? "You · Host" : "You") : groupNames.get(person.sid) || "Member";
      const video = cameras.get(person)?.node;
      const label = person.isMicrophoneEnabled ? name : name + " · Muted";
      if (seat.label.textContent !== label) seat.label.textContent = label;
      if (seat.name !== name) {
        seat.name = name;
        seat.avatar.textContent = person === local ? "Y" :
          name.trim().split(/\s+/).slice(0, 2).map(word => Array.from(word)[0]).join("").toLocaleUpperCase();
      }
      seat.tile.classList.toggle("is-speaking", !!person.isSpeaking);
      seat.tile.tabIndex = primary ? -1 : 0;
      seat.tile.setAttribute("aria-pressed", String(primary));
      seat.tile.setAttribute("aria-label", [name, !video && "camera off",
        !person.isMicrophoneEnabled && "microphone off", person.isSpeaking && "speaking"].filter(Boolean).join(", "));
      if (seat.video !== video) {
        seat.video?.remove();
        if (video) seat.tile.insertBefore(video, seat.label);
        seat.video = video;
      }
      seat.avatar.hidden = !!video;
      if (primary) {
        seat.tile.hidden = false;
        if (seat.tile.parentElement !== stage) stage.append(seat.tile);
      } else {
        if (strip.children[thumbIndex] !== seat.tile) {
          strip.insertBefore(seat.tile, strip.children[thumbIndex] || null);
        }
        thumbIndex++;
      }
    }
    stage.hidden = !mainIdentity;
    strip.hidden = thumbIndex === 0;
    renderThumbnailPage();
    if (group) {
      const count = el("[data-group-count]");
      const label = people.length ? people.length + (people.length === 1 ? " participant" : " participants") : "";
      if (count.textContent !== label) count.textContent = label;
    }
  }

  function removeTile(sid) {
    const tile = mediaTiles.get(sid);
    if (!tile) return;
    mediaTiles.delete(sid);
    // LiveKit can detach the stream before notifying us. We own the DOM node.
    tile.node.remove();
    tile.track.detach(tile.node);
  }
  function attach(active, track, publication, participant) {
    const local = participant === active.localParticipant;
    if (room !== active || !track || (local && track.kind !== "video")) return;
    const sid = publication.trackSid;
    const previous = mediaTiles.get(sid);
    if (previous?.track === track) return;
    if (previous) removeTile(sid);
    const node = document.createElement(track.kind);
    node.autoplay = true; node.playsInline = true;
    node.muted = local || (track.kind === "audio" && playbackMuted);
    node.hidden = track.kind === "audio";
    if (group && track.kind === "video" &&
        publication.source === globalThis.LivekitClient.Track.Source.Camera) {
      node.setAttribute("data-video-camera", "");
    }
    node.setAttribute("aria-hidden", "true");
    track.attach(node);
    mediaTiles.set(sid, {node, track, participant, publication});
    if (track.kind === "audio") audio.append(node);
    else syncVideo(active);
  }
  function connectMedia(active, credentials) {
    const url = new URL(credentials.url);
    if (url.protocol !== "wss:" || !url.hostname.endsWith(".livekit.cloud") || url.username || url.password) {
      throw new Error("Unavailable media service");
    }
    return active.connect(url.href, credentials.token);
  }
  function retryablePrivateStartup(error) {
    if ([502, 503, 504].includes(error.status) || error.callTransport === true) return true;
    const {ConnectionError, ConnectionErrorReason} = globalThis.LivekitClient;
    return !!ConnectionError && error instanceof ConnectionError && [
      ConnectionErrorReason.ServerUnreachable, ConnectionErrorReason.Timeout, ConnectionErrorReason.WebSocket,
    ].includes(error.reason);
  }
  async function connect(mode, row, useOutreach = false) {
    if (room) return;
    const sdk = globalThis.LivekitClient;
    const active = new sdk.Room();
    // A request issued before Join may contain the lobby's old admission.
    const turn = group ? ++epoch : epoch;
    target = mode;
    external = useOutreach;
    room = active;
    let openingPrivateCall = !group;
    if (group) {
      setGroupState("joining", "Joining…");
      notice("");
    } else {
      root.dataset.privateCallActive = mode;
      el("[data-private-call-title]").textContent = mode === "video" ? "Video call" : "Audio call";
      meeting.hidden = false;
    }
    controls();
    active.on(sdk.RoomEvent.TrackSubscribed, (track, pub, participant) => attach(active, track, pub, participant));
    active.on(sdk.RoomEvent.TrackUnsubscribed, (track, pub) => {
      if (room === active && mediaTiles.get(pub.trackSid)?.track === track) {
        removeTile(pub.trackSid);
        syncVideo(active);
      }
    });
    active.on(sdk.RoomEvent.ParticipantDisconnected, participant => {
      if (room !== active) return;
      for (const [sid, tile] of mediaTiles) {
        if (tile.participant === participant) removeTile(sid);
      }
      syncVideo(active, participant);
    });
    active.on(sdk.RoomEvent.LocalTrackPublished, pub => attach(active, pub.track, pub, active.localParticipant));
    active.on(sdk.RoomEvent.LocalTrackUnpublished, pub => {
      if (room === active && mediaTiles.get(pub.trackSid)?.publication === pub) {
        removeTile(pub.trackSid);
        syncVideo(active);
      }
    });
    for (const event of [sdk.RoomEvent.ParticipantConnected, sdk.RoomEvent.TrackMuted,
      sdk.RoomEvent.TrackUnmuted, sdk.RoomEvent.ActiveSpeakersChanged]) {
      active.on(event, () => syncVideo(active));
    }
    active.on(sdk.RoomEvent.ConnectionStateChanged, () => {
      if (room !== active) return;
      if (active.state !== "connected") recording = false;
      controls();
      if (active.state === "connected") void poll();
    });
    active.on(sdk.RoomEvent.AudioPlaybackStatusChanged, controls);
    active.on(sdk.RoomEvent.ParticipantPermissionsChanged,controls);
    active.on(sdk.RoomEvent.Disconnected, () => {
      if (room === active && !openingPrivateCall) {
        stop();
        notice("Call disconnected.");
      }
    });
    try {
      let credentials;
      if (group) {
        let joined;
        for (let i=0;i<15 && !joined?.admission;i++) {
          if (turn!==epoch) return;
          joined=await api({action:"join"});
          if (!joined.admission) {
            setGroupState("joining", "Preparing video…");
            await delay(1500);
          }
        }
        if (!joined?.admission) throw Error("Room unavailable");
        admission=joined.admission.id;
        setGroupState("joining", "Preparing video…");
        credentials=(await api({action:"credentials",admission_id:admission})).credentials;
        if (turn !== epoch) return;
        await connectMedia(active, credentials);
      } else {
        callId=row.id;
        const detail = useOutreach ? outreach + row.id + "/" : endpoint;
        if (useOutreach) {
          let offer = row;
          notice("Calling member…");
          while (offer.state === "ringing" && turn === epoch) {
            await delay(900);
            if (turn !== epoch) return;
            offer = await api(null, true, null, detail);
          }
          if (turn !== epoch) return;
          if (offer.state !== "answered") {
            stop();
            notice(offer.state === "declined" ? "Call declined." : "Call ended.");
            return;
          }
        }
        notice("Waiting for the member to hear the recorded-line notice…");
        const deadline = Date.now() + 75000;
        const grant = useOutreach ? {action:"join"} : {action:"join",call_id:callId};
        for (let attempt = 0; ; attempt++) {
          credentials = undefined;
          try {
            while (turn === epoch && Date.now() < deadline) {
              credentials = await api(grant, true, null, detail);
              if (credentials.url && credentials.token) break;
              if (credentials.state === "ended") throw new Error("Call ended");
              await delay(1000);
            }
            if (turn !== epoch) return;
            if (!credentials?.token) throw new Error("Call unavailable");
            await connectMedia(active, credentials);
            break;
          } catch (error) {
            if (turn !== epoch) return;
            if (attempt > 0 || Date.now() + 500 >= deadline || !retryablePrivateStartup(error)) throw error;
            await active.disconnect().catch(() => {});
            if (turn !== epoch) return;
            for (const sid of mediaTiles.keys()) removeTile(sid);
            notice("Reconnecting…");
            await delay(500);
          }
        }
        openingPrivateCall = false;
      }
      if (turn!==epoch) { await active.disconnect(); return; }
      checkedAt = Date.now();
      if (group) groupConfirmationDeadline = checkedAt + 30_000;
      else {
        recording = credentials.state === "ready";
        notice("Connected");
      }
      controls();
      try { await active.startAudio(); } catch { controls(); }
    } catch (e) {
      if (turn===epoch) {
        if (group && admission) await api({action:"leave",admission_id:admission}).catch(()=>{});
        if (!group && callId) {
          await (external ? api({action:"hangup"}, false, null, outreach + callId + "/") :
            api({action:"end",call_id:callId})).catch(()=>{});
        }
        stop();
        throw e;
      }
    }
  }
  async function run(task) {
    if (busy) return;
    busy=true;
    try { await task(); } catch(e) {notice(e.status===409 ? "The call time or status has changed." : "The call couldn’t be completed. Try again.");}
    finally {busy=false; controls(); void poll();}
  }
  function button(label, action) {
    const b=document.createElement("button"); b.type="button"; b.textContent=label;
    b.onclick=()=>void run(action); return b;
  }
  function renderCalls(rows) {
    const now=Date.now();
    const key=JSON.stringify(rows.map(r=>[r.id, Date.parse(r.starts_at)<=now, r.creator_id]));
    if(key===listKey)return; listKey=key;
    const wrapper=el("[data-upcoming]"); wrapper.replaceChildren();
    for(const r of rows) {
      const line=document.createElement("div"), due=Date.parse(r.starts_at)<=now;
      line.append(document.createTextNode(due ? (r.creator_id===chat.dataset.renderActor ? "Your ":"Incoming ")+r.mode+" call" :
        r.mode+" call · "+new Date(r.starts_at).toLocaleString()));
      if(due) line.append(button("Join",()=>connect(r.mode,r)));
      line.append(button(due?"End":"Cancel",async()=>{await api({action:"end",call_id:r.id});if(callId===r.id)stop();}));
      wrapper.append(line);
    }
  }
  async function confirmGroupAdmission(result) {
    let own = result.admission;
    if (own && own.id !== admission) return false;
    if (!groupConfirmed && own?.status === "waiting" && result.admission_connected) {
      try {
        const updated = await api({action:"admit",admission_id:admission,expected_version:own.version}, true);
        own = updated.admission || own;
      } catch (error) {
        // The provider can advance the admission between this read and the
        // admit mutation. Let the next fresh poll reconcile the new version.
        if (error.status !== 409) throw error;
      }
    }
    if (own?.status === "admitted" && own.id === admission) {
      recording = result.recording === true;
      if (!groupConfirmed) {
        groupConfirmed = true;
        setGroupState("connected");
      }
      return true;
    }
    recording = false;
    if (own && (own.id !== admission || ["revoked", "revoke_pending"].includes(own.status))) return false;
    // An early empty/waiting snapshot is safe to retry while the stage still
    // shows Preparing. Loss of a previously confirmed admission is terminal.
    return !groupConfirmed && Date.now() < groupConfirmationDeadline;
  }
  async function poll() {
    const turn=epoch;
    if(polling===turn || busy || (!room && document.hidden) || (!group && !endpoint && !outreach))return;
    polling=turn;
    try {
      if (outreach) {
        const response = await api(null, true, null, outreach);
        invitation = response.call;
        el("[data-outreach-tools]").hidden = false;
        root.querySelectorAll("[data-mode]").forEach(b => {
          b.disabled = !!room || (!!invitation && invitation.mode !== b.dataset.mode);
          const mode = b.dataset.mode;
          const label = invitation?.mode === mode ? `Rejoin ${mode} call` : mode === "audio" ? "Audio call" : "Video call";
          b.setAttribute("aria-label", label);
          b.title = label;
        });
        if (external && callId && room?.state === "connected") {
          const access = await api({action:"check"}, true, null, outreach + callId + "/");
          if (access.state !== "ready") { stop(); notice("Call ended."); return; }
          recording = true;
          checkedAt = Date.now();
          controls();
          return;
        }
        if (!endpoint) return;
      }
      const result=await api(null,true);
      if(turn!==epoch)return;
      if(group){
        groupNames = new Map(result.participants.map(person => [person.participant_sid, person.display_name]));
        const waiting=result.participants.filter(p=>p.status==="waiting" && p.connected);
        const key=JSON.stringify(waiting);
        if (key !== waitingKey) {
          waitingKey = key;
          const list = el("[data-waiting]");
          const focused = waitingDialog?.open && list.contains(document.activeElement);
          list.replaceChildren(...waiting.map(p => button("Admit " + p.display_name,
            () => api({action:"admit",admission_id:p.id,expected_version:p.version}))));
          const count = String(waiting.length);
          if (waitingCount && waitingCount.textContent !== count) waitingCount.textContent = count;
          if (focused) waitingDialog.querySelector("[autofocus]").focus({preventScroll: true});
        }
        if (room?.state === "connected" && !await confirmGroupAdmission(result)) {
          const confirmed = groupConfirmed;
          stop();
          notice(confirmed ? "Call ended." : "The video room couldn’t open. Try joining again.");
          return;
        }
      }else{
        renderCalls(result.calls);
        if(!external && callId && room?.state==="connected"){
          const access = await api({action:"check",call_id:callId},true);
          if (access.state !== "ready") {stop(); notice("Call ended."); return;}
          recording = true;
        }
      }
      checkedAt=Date.now(); controls();
    }catch(e){
      if (turn !== epoch) return;
      if (e.status===401 || e.status===403 || e.status===404 || e.status===409 || (room?.state==="connected" && Date.now()-checkedAt>60000)) {
        stop(); notice("Call ended.");
      } else {
        recording = false;
        recordingBadge.hidden = true;
      }
    }
    finally{if(polling===turn)polling=null;}
  }
  if(chat){
    function context(){
      const id=chat.dataset.callConversation, nextDevice=chat.dataset.callDevice;
      const next=id && nextDevice ? new URL("../calls/"+id+"/",new URL(chat.dataset.bootstrapUrl,location.href)).href : null;
      if(next===endpoint && nextDevice===device)return;
      if(!external)stop(); endpoint=next;device=nextDevice;listKey="";notice("");
      const upcoming = el("[data-upcoming]");
      upcoming.hidden = !endpoint;
      upcoming.replaceChildren();
      const schedule = el("[data-private-tools]");
      schedule.hidden = !endpoint;
      if (!endpoint) schedule.open = false;
      if(endpoint || outreach)void poll();
    }
    new MutationObserver(context).observe(chat,{attributes:true,attributeFilter:["data-call-conversation","data-call-device"]});
    context();
    root.querySelectorAll("[data-mode]").forEach(b=>b.onclick=()=>void run(async()=>{const mode=b.dataset.mode; if(room)return;
      if (!pendingInvite || pendingInvite.mode !== mode) pendingInvite = {mode,key:crypto.randomUUID()};
      let row = invitation;
      if (!row) {
        try { row = await api({mode}, false, pendingInvite.key, outreach); }
        catch (e) { if (e.status && e.status < 500) pendingInvite = null; throw e; }
      }
      pendingInvite = null;
      await connect(row.mode,row,true);}));
    el("[data-schedule]").onsubmit=e=>{e.preventDefault();const form=e.currentTarget;
      void run(async()=>{const starts=new Date(form.elements.start.value); if(!(starts>Date.now())){notice("Choose a future time.");return;}
        await api({action:"create",mode:form.elements.mode.value,starts_at:starts.toISOString()});form.reset();form.closest("details").open=false;notice("Call scheduled.");});};
  } else groupJoin.onclick = () => {
    if (groupJoin.getAttribute("aria-disabled") !== "true") void run(() => connect("video"));
  };
  if (waitingTrigger && waitingDialog) waitingTrigger.onclick = () => {
    if (waitingDialog.open) return;
    if (waitingStatus) waitingStatus.textContent = "";
    waitingDialog.showModal();
  };
  if (endCall && endCallDialog) {
    endCall.onclick = () => {
      if (root.dataset.groupState !== "joining" && !endCallDialog.open) endCallDialog.showModal();
    };
    if (endCallDialog.hasAttribute("data-reopen")) endCallDialog.showModal();
  }
  if (mirrorCameras) mirrorCameras.onclick = () => {
    const enabled = root.dataset.mirrorCameras !== "true";
    root.dataset.mirrorCameras = String(enabled);
    mirrorCameras.setAttribute("aria-pressed", String(enabled));
  };
  microphone.onclick=()=>void run(()=>room.localParticipant.setMicrophoneEnabled(!room.localParticipant.isMicrophoneEnabled));
  el("[data-camera]").onclick=()=>void run(()=>room.localParticipant.setCameraEnabled(!room.localParticipant.isCameraEnabled));
  speaker.onclick = () => void run(async () => {
    const active = room;
    if (!active) return;
    if (!chat || target !== "audio") {
      await active.startAudio();
      return;
    }
    const mute = active.canPlaybackAudio && !playbackMuted;
    if (!active.canPlaybackAudio) await active.startAudio();
    if (room !== active) return;
    playbackMuted = mute;
    for (const node of audio.children) node.muted = mute;
  });
  el("[data-leave]").onclick=()=>{
    if (group && (!room || groupConfirmed)) return;
    const id = callId, currentAdmission = admission, wasExternal = external;
    stop(); notice(group ? "Join canceled." : "Call ended.");
    if (group) groupJoin.focus({preventScroll: true});
    const request = wasExternal && id ? api({action:"hangup"},false,null,outreach+id+"/") :
      group && currentAdmission ? api({action:"leave",admission_id:currentAdmission}) :
      id ? api({action:"end",call_id:id}) : Promise.resolve();
    void request.catch(()=>notice(group
      ? "Join canceled here. The server couldn’t confirm the cancellation."
      : "Disconnected here. The server couldn’t confirm the call ended.")).finally(poll);
  };
  const timer=setInterval(poll,5000);
  window.addEventListener("pagehide",()=>{clearInterval(timer);stop();},{once:true});
  void poll();
})();
