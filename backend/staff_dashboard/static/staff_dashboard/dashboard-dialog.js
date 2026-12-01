const timeZone = document.querySelector('select[data-browser-time-zone]');
if (timeZone) {
  const browserZone = Intl.DateTimeFormat().resolvedOptions().timeZone;
  if (Array.from(timeZone.options).some(option => option.value === browserZone)) {
    timeZone.value = browserZone;
  }
}

for (const trigger of document.querySelectorAll('[data-open-dialog]')) {
  const dialog = document.getElementById(trigger.dataset.openDialog);
  if (!dialog || typeof dialog.showModal !== 'function') continue;
  const openDialog = () => {
    if (dialog.open) return;
    dialog.showModal();
    (dialog.querySelector('[aria-invalid="true"]') ?? dialog.querySelector('#id_title'))?.focus();
  };

  trigger.addEventListener('click', (event) => {
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    openDialog();
  });

  dialog.querySelectorAll('[data-close-dialog]').forEach((button) => {
    button.addEventListener('click', () => dialog.close());
  });

  dialog.addEventListener('close', () => trigger.focus());

  if (dialog.hasAttribute('data-reopen')) openDialog();
}
