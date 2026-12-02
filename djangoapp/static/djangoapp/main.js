document.addEventListener('DOMContentLoaded', () => {
  const menuButton = document.querySelector('.menu-toggle');
  const navigation = document.querySelector('#primary-nav');
  if (menuButton && navigation) {
    menuButton.addEventListener('click', () => {
      const expanded = menuButton.getAttribute('aria-expanded') === 'true';
      menuButton.setAttribute('aria-expanded', String(!expanded));
      navigation.classList.toggle('is-open', !expanded);
    });
  }

  document.querySelectorAll('[data-confirm]').forEach((control) => {
    control.addEventListener('click', (event) => {
      const prompt = control.getAttribute('data-confirm') || 'Are you sure?';
      if (!window.confirm(prompt)) event.preventDefault();
    });
  });

  const fetchAvailability = async (element) => {
    const url = element.dataset.availabilityUrl;
    if (!url || element.dataset.loading === 'true') return;
    const lastFetch = Number(element.dataset.lastFetch || 0);
    if (Date.now() - lastFetch < 5000) return;

    element.dataset.loading = 'true';
    const count = element.querySelector('[data-availability-count]');
    const status = element.querySelector('[data-availability-status]');
    try {
      const response = await fetch(url, {
        method: 'GET',
        credentials: 'same-origin',
        headers: { Accept: 'application/json' },
      });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.error || 'Availability request failed.');
      if (count) count.textContent = `${payload.available_copies} available`;
      if (status) {
        status.textContent = payload.status === 'available' ? 'Available' : 'Unavailable';
        status.className = `status ${payload.status}`;
      }
      element.dataset.lastFetch = String(Date.now());
      element.dataset.state = 'ready';
    } catch (error) {
      if (count) count.textContent = 'Availability unavailable';
      if (status) {
        status.textContent = 'Could not load';
        status.className = 'status unavailable';
      }
      element.dataset.lastFetch = String(Date.now());
      element.dataset.state = 'error';
    } finally {
      element.dataset.loading = 'false';
    }
  };

  document.querySelectorAll('[data-live-availability]').forEach(fetchAvailability);

  document.querySelectorAll('[data-filter-target]').forEach((input) => {
    let searchTimer;
    input.addEventListener('input', () => {
      const table = document.querySelector(input.getAttribute('data-filter-target'));
      if (!table) return;
      const query = input.value.trim().toLocaleLowerCase();
      table.querySelectorAll('tbody tr').forEach((row) => {
        row.hidden = !row.textContent.toLocaleLowerCase().includes(query);
      });
      window.clearTimeout(searchTimer);
      searchTimer = window.setTimeout(() => {
        table.querySelectorAll('tbody tr:not([hidden]) [data-live-availability]')
          .forEach(fetchAvailability);
      }, 180);
    });
  });
});
