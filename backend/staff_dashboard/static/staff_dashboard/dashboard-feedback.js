(() => {
  const stack = document.querySelector('[data-dashboard-toasts]');
  const template = document.querySelector('[data-dashboard-toast-template]');
  const announcer = document.querySelector('[data-dashboard-toast-announcer]');
  if (!stack || !template || !announcer || !Element.prototype.animate) return;

  const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
  const activeTimers = new Set();
  const durationFor = (text) => {
    const words = text.trim().split(/\s+/u).length;
    return Math.max(4500, Math.min(45000, 1400 + Math.max(words * 300, text.length * 45)));
  };

  function showToast({ title = '', message, level = 'info', trigger = null }) {
    const card = template.content.firstElementChild.cloneNode(true);
    const heading = card.querySelector('[data-toast-title]');
    const progress = card.querySelector('[data-toast-progress]');
    heading.textContent = title;
    heading.hidden = !title;
    card.querySelector('[data-toast-message]').textContent = message;
    card.dataset.level = level;
    stack.append(card);

    let timer;
    let closing = false;
    const updateTimer = () => {
      if (closing) return;
      if (document.hidden || card.matches(':hover, :focus-within')) timer.pause();
      else timer.play();
    };
    const dismiss = () => {
      if (closing) return;
      closing = true;
      activeTimers.delete(updateTimer);
      timer?.cancel();
      if (trigger && card.contains(document.activeElement)) trigger.focus();
      const remove = () => card.remove();
      if (reducedMotion.matches) remove();
      else card.animate([{ opacity: 1 }, { opacity: 0 }], {
        duration: 220, easing: 'ease-out', fill: 'forwards',
      }).finished.then(remove, remove);
    };

    card.querySelector('[data-toast-close]').addEventListener('click', dismiss);
    if (level === 'error') progress.parentElement.hidden = true;
    else {
      const barFrames = reducedMotion.matches
        ? [{ transform: 'scaleX(1)' }, { transform: 'scaleX(1)' }]
        : [{ transform: 'scaleX(1)' }, { transform: 'scaleX(0)' }];
      timer = progress.animate(barFrames, {
        duration: durationFor(`${title} ${message}`), fill: 'forwards',
      });
      timer.finished.then(dismiss, () => {});
      activeTimers.add(updateTimer);
      for (const event of ['pointerenter', 'pointerleave', 'focusin', 'focusout']) {
        card.addEventListener(event, () => queueMicrotask(updateTimer));
      }
      updateTimer();
    }
    return {
      get active() { return !closing; },
      restart() {
        if (!closing && timer) {
          timer.currentTime = 0;
          updateTimer();
        }
      },
    };
  }

  document.addEventListener('visibilitychange', () => {
    for (const update of activeTimers) update();
  });

  const bell = document.querySelector('[data-care-queue]');
  if (bell) {
    const badge = bell.querySelector('[data-care-count]');
    const panel = document.querySelector('[data-care-requests]:not([data-older-requests])');
    const notificationEmpty = document.querySelector('[data-notifications-empty]');
    let prior = null;
    let fingerprint = null;
    let fetching = false;
    let expired = false;

    function renderQueue(data) {
      badge.hidden = data.count === 0;
      if (notificationEmpty) notificationEmpty.hidden = data.count > 0;
      badge.textContent = data.count > 99 ? '99+' : String(data.count);
      bell.setAttribute('aria-label', data.count ? `Notifications, ${data.count} open care requests` : 'Notifications');
      if (!panel) return;
      const state = JSON.stringify(data.requests);
      if (fingerprint === state) return;
      fingerprint = state;
      const list = panel.querySelector('[data-care-list]');
      const nodes = data.requests.map(item => {
        const row = document.createElement('article');
        row.className = 'activity-entry';
        const copy = document.createElement('div');
        const title = document.createElement('h3');
        title.textContent = item.urgent ? 'Urgent care request' : 'Care requested';
        const name = document.createElement('p');
        name.textContent = item.name;
        const link = document.createElement('a');
        link.className = 'text-link';
        link.href = item.url;
        link.textContent = 'Open conversation';
        copy.append(title, name, link);
        row.append(copy);
        return row;
      });
      if (!nodes.length) {
        const empty = document.createElement('p');
        empty.textContent = 'No care requests awaiting a response.';
        nodes.push(empty);
      }
      list.replaceChildren(...nodes);
      const next = panel.querySelector('[data-care-next]');
      next.hidden = !data.next;
      if (data.next) next.href = '?' + new URLSearchParams({care_after: data.next});
      else next.removeAttribute('href');
    }

    async function poll() {
      if (fetching || document.hidden || expired) return;
      fetching = true;
      try {
        const response = await fetch(bell.dataset.careQueue, {
          cache: 'no-store', credentials: 'same-origin', redirect: 'manual',
          headers: {'X-MotherWell-Browser-Binding': bell.dataset.careBinding},
          signal: AbortSignal.timeout(10000),
        });
        if (!response.ok) {
          expired = response.type === 'opaqueredirect' || response.status === 401 || response.status === 403;
          throw new Error();
        }
        const data = await response.json();
        const current = new Map(data.requests.map(row => [row.id, row.urgent]));
        if (prior && (data.count > prior.count || [...current].some(([id, urgent]) =>
          !prior.rows.has(id) || (urgent && !prior.rows.get(id))))) {
          const message = 'A member requested care. Open Notifications to view the conversation.';
          showToast({message});
          announcer.textContent = message;
        }
        prior = {count: data.count, rows: current};
        renderQueue(data);
      } catch {
        badge.hidden = true;
        if (notificationEmpty) notificationEmpty.hidden = true;
        bell.setAttribute('aria-label', 'Notifications');
        if (panel) {
          panel.querySelector('[data-care-list]').textContent = expired ? 'Sign in again to see care requests.' : 'Care requests are temporarily unavailable.';
          panel.querySelector('[data-care-next]').hidden = true;
        }
        fingerprint = null;
      } finally { fetching = false; }
    }
    void poll();
    window.setInterval(poll, 10000);
    document.addEventListener('visibilitychange', poll);
  }

  const flashes = document.querySelector('[data-dashboard-flashes]');
  if (flashes) {
    const announced = [];
    for (const row of flashes.querySelectorAll('[data-level]')) {
      const message = row.textContent.trim();
      if (!message) continue;
      showToast({ message, level: row.dataset.level });
      announced.push(message);
    }
    flashes.hidden = true;
    announcer.textContent = announced.join(' ');
  }

  const guideLink = document.querySelector('[data-dashboard-guide]');
  const guide = document.getElementById('workspace-guide');
  if (guideLink && guide) {
    let currentGuide;
    guideLink.addEventListener('click', (event) => {
      if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      if (currentGuide?.active) {
        currentGuide.restart();
        return;
      }
      const title = guide.querySelector('h2').textContent.trim();
      const message = guide.querySelector('p').textContent.trim();
      currentGuide = showToast({ title, message, trigger: guideLink });
      announcer.textContent = `${title}. ${message}`;
    });
  }
})();
