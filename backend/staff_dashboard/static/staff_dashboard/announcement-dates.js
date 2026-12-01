(() => {
  function localDateTime(date) {
    const year = String(date.getFullYear()).padStart(4, '0');
    const twoDigits = (number) => String(number).padStart(2, '0');
    const day = `${year}-${twoDigits(date.getMonth() + 1)}-${twoDigits(date.getDate())}`;
    const time = [date.getHours(), date.getMinutes(), date.getSeconds()].map(twoDigits).join(':');
    return `${day}T${time}`;
  }

  function storedDateTime(value) {
    const parts = /^(\d{4}-\d{2}-\d{2})[T ](\d{2}:\d{2})(?::(\d{2})(?:[.,]\d+)?)?(Z|[+-]\d{2}(?::?\d{2})?)$/.exec(value.trim());
    if (!parts) return null;
    const [, day, time, seconds = '00', offset] = parts;
    const wallTime = `${day}T${time}:${seconds}`;
    const calendar = new Date(`${wallTime}Z`);
    if (Number.isNaN(calendar.getTime()) || calendar.toISOString().slice(0, 19) !== wallTime) {
      return null;
    }

    // The picker works in whole seconds. Keep the untouched value, including its precision.
    const offsetMinutes = offset.slice(3).replace(':', '') || '00';
    const zone = offset === 'Z' ? offset : `${offset.slice(0, 3)}:${offsetMinutes}`;
    const instant = new Date(`${wallTime}${zone}`);
    return Number.isNaN(instant.getTime()) ? null : instant;
  }

  function prepareControl(field) {
    const label = field.querySelector('[data-announcement-date-label]');
    const fallback = field.querySelector('[data-announcement-date-fallback]');
    const original = fallback?.querySelector('input[name]');
    const enhanced = field.querySelector('[data-announcement-date-picker]');
    const input = enhanced?.querySelector('[data-announcement-date-local]');
    const calendarButton = enhanced?.querySelector('[data-announcement-calendar]');
    if (!label || !original || input?.type !== 'datetime-local' || !input.id || !calendarButton) {
      return null;
    }

    const originalValue = original.value;
    if (originalValue) {
      const instant = storedDateTime(originalValue);
      if (!instant) return null;
      input.value = localDateTime(instant);
      if (!input.value) return null;
    }
    const initialValue = input.value;

    function sync() {
      input.setCustomValidity('');
      if (!input.validity.valid) return;
      if (input.value === initialValue) {
        original.value = originalValue;
        return;
      }
      if (!input.value) {
        original.value = '';
        return;
      }

      const wallTime = input.value.length === 16 ? `${input.value}:00` : input.value;
      const instant = new Date(wallTime);
      if (Number.isNaN(instant.getTime())) {
        input.setCustomValidity('Enter a valid date and time.');
      } else if (localDateTime(instant) !== wallTime) {
        input.setCustomValidity('That time does not exist in your time zone. Choose another time.');
      } else {
        original.value = instant.toISOString();
      }
    }

    function enable() {
      input.required = original.required;
      for (const attribute of ['aria-invalid', 'aria-required', 'aria-errormessage']) {
        const value = original.getAttribute(attribute);
        if (value !== null) input.setAttribute(attribute, value);
        original.removeAttribute(attribute);
      }
      const descriptions = (original.getAttribute('aria-describedby') || '').split(/\s+/);
      const visibleDescriptions = descriptions.filter((id) => id && id !== `${original.id}_helptext`);
      if (visibleDescriptions.length) input.setAttribute('aria-describedby', visibleDescriptions.join(' '));

      label.htmlFor = input.id;
      original.required = false;
      original.type = 'hidden';
      fallback.hidden = true;
      enhanced.hidden = false;

      input.addEventListener('input', sync);
      input.addEventListener('change', sync);
      calendarButton.addEventListener('click', () => {
        input.focus();
        if (typeof input.showPicker === 'function') {
          try {
            input.showPicker();
            return;
          } catch {
            // The input remains usable in browsers that restrict opening a picker from script.
          }
        }
        input.click();
      });
    }

    return { input, enable, sync };
  }

  for (const timezone of document.querySelectorAll('[data-announcement-timezone]')) {
    const form = timezone.closest('form');
    if (!form) continue;
    const controls = Array.from(form.querySelectorAll('[data-announcement-date]'), prepareControl);
    if (!controls.length || controls.some((control) => !control)) continue;

    controls.forEach((control) => control.enable());
    const zone = Intl.DateTimeFormat().resolvedOptions().timeZone;
    const place = zone?.split('/').at(-1).replace(/_/g, ' ');
    timezone.textContent = place ? `Local time (${place})` : 'Local time';
    timezone.hidden = false;

    form.addEventListener('submit', (event) => {
      for (const { input, sync } of controls) {
        sync();
        if (!input.validity.valid) {
          event.preventDefault();
          input.reportValidity();
          return;
        }
      }
    });
  }
})();
