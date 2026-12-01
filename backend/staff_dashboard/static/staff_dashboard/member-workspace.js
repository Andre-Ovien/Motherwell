(() => {
  const workspace = document.querySelector(".member-workspace");
  const nav = workspace.querySelector(".member-tabs");
  const messagesLink = nav.querySelector('a[href="#care-messaging"]');
  const summaryLink = nav.querySelector('a[href="#care-activity"]');
  const messages = workspace.querySelector(".member-messages");
  const summary = workspace.querySelector("#care-activity");

  function selectPanel() {
    const showSummary = window.location.hash === summaryLink.hash;
    messages.hidden = showSummary;
    summary.hidden = !showSummary;
    const current = showSummary ? summaryLink : messagesLink;
    const other = showSummary ? messagesLink : summaryLink;
    current.setAttribute("aria-current", "location");
    other.removeAttribute("aria-current");
  }

  nav.addEventListener("click", event => {
    const link = event.target.closest("a");
    if (!link || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) {
      return;
    }
    event.preventDefault();
    if (window.location.hash !== link.hash) window.history.pushState(null, "", link.hash);
    selectPanel();
  });

  window.addEventListener("hashchange", selectPanel);
  selectPanel();
})();
