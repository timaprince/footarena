'use strict';

/* ==========================================================================
   FootArena — скрипты сайта
   1. Вспомогательные функции
   2. Бургер-меню
   3. Подсветка пункта меню при прокрутке
   4. Фильтр и карточки полей
   5. Модальные окна
   6. Валидация форм и маска телефона
   7. Данные с сервера
   8. Форма бронирования
   9. Список занятого времени
   10. Форма контактов
   ========================================================================== */


/* 1. Вспомогательные функции
   ========================================================================== */
const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => Array.from(root.querySelectorAll(selector));

const pad = (number) => String(number).padStart(2, '0');

function todayIso() {
  const now = new Date();
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
}

function formatDate(iso) {
  return iso ? iso.split('-').reverse().join('.') : '—';
}

function formatMoney(amount) {
  return `${amount.toLocaleString('ru-RU').replace(/[\u00a0\u202f]/g, ' ')} ₸`;
}

function endTime(start, hours) {
  const [h, m] = start.split(':').map(Number);
  const total = h * 60 + m + Math.round(hours * 60);
  return `${pad(Math.floor(total / 60) % 24)}:${pad(total % 60)}`;
}


/* 2. Бургер-меню
   ========================================================================== */
function initMenu() {
  const burger = $('#burger');
  const nav = $('#main-nav');

  function setOpen(isOpen) {
    nav.classList.toggle('is-open', isOpen);
    burger.setAttribute('aria-expanded', String(isOpen));
    burger.setAttribute('aria-label', isOpen ? 'Закрыть меню' : 'Открыть меню');
  }

  burger.addEventListener('click', () => {
    setOpen(!nav.classList.contains('is-open'));
  });

  nav.addEventListener('click', (event) => {
    if (event.target.closest('a')) {
      setOpen(false);
    }
  });

  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') {
      setOpen(false);
    }
  });

  window.matchMedia('(min-width: 901px)').addEventListener('change', (event) => {
    if (event.matches) {
      setOpen(false);
    }
  });
}


/* 3. Подсветка пункта меню при прокрутке
   ========================================================================== */
function initActiveNav() {
  const links = $$('.nav__link');
  const sections = links
    .map((link) => $(link.getAttribute('href')))
    .filter(Boolean);

  if (!('IntersectionObserver' in window)) {
    return;
  }

  const observer = new IntersectionObserver((entries) => {
    entries.forEach((entry) => {
      if (!entry.isIntersecting) {
        return;
      }
      links.forEach((link) => {
        const isActive = link.getAttribute('href') === `#${entry.target.id}`;
        link.classList.toggle('is-active', isActive);
        if (isActive) {
          link.setAttribute('aria-current', 'true');
        } else {
          link.removeAttribute('aria-current');
        }
      });
    });
  }, { rootMargin: '-40% 0px -55% 0px' });

  sections.forEach((section) => observer.observe(section));
}


/* 4. Фильтр и карточки полей
   ========================================================================== */
function initFilter() {
  const chips = $$('.chip');
  const cards = $$('.card');

  chips.forEach((chip) => {
    chip.addEventListener('click', () => {
      const filter = chip.dataset.filter;

      chips.forEach((item) => {
        const isActive = item === chip;
        item.classList.toggle('is-active', isActive);
        item.setAttribute('aria-pressed', String(isActive));
      });

      cards.forEach((card) => {
        card.hidden = filter !== 'all' && card.dataset.type !== filter;
      });
    });
  });
}

function initCatalog(bookingApi) {
  const modal = $('#modal-details');
  const bookButton = $('#details-book');

  $('#cards').addEventListener('click', (event) => {
    const button = event.target.closest('[data-action]');
    if (!button) {
      return;
    }

    const card = button.closest('.card');

    if (button.dataset.action === 'book') {
      bookingApi.selectField(card.dataset.id);
    }

    if (button.dataset.action === 'details') {
      $('#details-title').textContent = $('.card__title', card).textContent;
      $('#details-meta').textContent = $('.card__meta', card).textContent;
      $('#details-description').textContent = card.dataset.description;
      $('#details-price').textContent = $('.card__price', card).textContent;
      bookButton.dataset.id = card.dataset.id;
      openModal(modal);
    }
  });

  bookButton.addEventListener('click', () => {
    modal.close();
    bookingApi.selectField(bookButton.dataset.id);
  });
}


/* 5. Модальные окна
   ========================================================================== */
function openModal(dialog) {
  if (typeof dialog.showModal === 'function') {
    dialog.showModal();
    document.body.classList.add('is-locked');
  } else {
    dialog.setAttribute('open', '');
  }
}

function initModals() {
  $$('dialog.modal').forEach((dialog) => {
    // Закрытие по кнопкам с атрибутом data-close
    $$('[data-close]', dialog).forEach((button) => {
      button.addEventListener('click', () => dialog.close());
    });

    // Закрытие по клику на затемнённый фон
    dialog.addEventListener('click', (event) => {
      if (event.target === dialog) {
        dialog.close();
      }
    });

    // Снимаем блокировку прокрутки, когда окно закрылось
    dialog.addEventListener('close', () => {
      document.body.classList.remove('is-locked');
    });
  });
}

function showSuccess(title, text, rows) {
  const list = $('#success-summary');
  list.textContent = '';

  rows.forEach(([label, value]) => {
    const row = document.createElement('div');
    row.className = 'summary__row';

    const dt = document.createElement('dt');
    dt.textContent = label;

    const dd = document.createElement('dd');
    dd.textContent = value;

    row.append(dt, dd);
    list.append(row);
  });

  $('#success-title').textContent = title;
  $('#success-text').textContent = text;
  openModal($('#modal-success'));
}


/* 6. Валидация форм и маска телефона
   ========================================================================== */

// Каждое правило возвращает true или текст ошибки
const validators = {
  name: (value) =>
    value.trim().length >= 2 || 'Введите имя — минимум 2 буквы',

  phone: (value) =>
    value.replace(/\D/g, '').length === 11 || 'Введите номер полностью — 11 цифр',

  required: (value, control) =>
    value !== '' || control.dataset.error || 'Заполните поле',

  date: (value) => {
    if (value === '') {
      return 'Выберите дату';
    }
    return value >= todayIso() || 'Дата не может быть в прошлом';
  },

  players: (value) => {
    const count = Number(value);
    return (value !== '' && count >= 1 && count <= 30) || 'Укажите от 1 до 30 игроков';
  },

  message: (value) =>
    value.trim().length >= 5 || 'Напишите сообщение — минимум 5 символов'
};

function setError(control, message) {
  const field = control.closest('.field');
  const errorBox = $('.field__error', field);

  errorBox.textContent = message;
  field.classList.toggle('is-invalid', message !== '');
  control.setAttribute('aria-invalid', String(message !== ''));
}

function validateControl(control) {
  const rule = validators[control.dataset.rule];
  if (!rule) {
    return true;
  }

  const result = rule(control.value, control);
  setError(control, result === true ? '' : result);
  return result === true;
}

// Возвращает первое неверно заполненное поле или null
function validateForm(form) {
  let firstInvalid = null;

  $$('[data-rule]', form).forEach((control) => {
    const isValid = validateControl(control);
    if (!isValid && !firstInvalid) {
      firstInvalid = control;
    }
  });

  return firstInvalid;
}

// Проверка «по ходу»: при уходе из поля и при вводе, если ошибка уже показана
function bindLiveValidation(form) {
  form.addEventListener('focusout', (event) => {
    const control = event.target;
    if (control.matches('[data-rule]') && control.value !== '') {
      validateControl(control);
    }
  });

  form.addEventListener('input', (event) => {
    const control = event.target;
    if (control.matches('[data-rule]') && control.closest('.field').classList.contains('is-invalid')) {
      validateControl(control);
    }
  });

  form.addEventListener('reset', () => {
    $$('[data-rule]', form).forEach((control) => setError(control, ''));
  });
}

function formatPhone(rawValue) {
  let digits = rawValue.replace(/\D/g, '');

  if (digits.startsWith('7') || digits.startsWith('8')) {
    digits = digits.slice(1);
  }
  digits = digits.slice(0, 10);

  let result = digits ? `+7 (${digits.slice(0, 3)}` : '';
  if (digits.length >= 3) {
    result += `) ${digits.slice(3, 6)}`;
  }
  if (digits.length >= 6) {
    result += `-${digits.slice(6, 8)}`;
  }
  if (digits.length >= 8) {
    result += `-${digits.slice(8, 10)}`;
  }
  return result;
}

function initMasks() {
  $$('[data-mask="phone"]').forEach((input) => {
    input.addEventListener('input', () => {
      input.value = formatPhone(input.value);
    });
  });
}


/* 7. Данные с сервера: расписание и занятость
   ========================================================================== */
const schedule = {
  config: null,   // часы работы, цены (с сервера)
  busy: [],       // занятые слоты всех полей
  now: null,      // текущая дата и время на сервере
  listeners: [],

  async load() {
    try {
      if (!this.config) {
        this.config = await (await fetch('/api/config')).json();
      }
      const data = await (await fetch('/api/busy')).json();
      this.busy = data.busy;
      this.now = data.now;
      this.listeners.forEach((fn) => fn());
    } catch (e) {
      // нет связи с сервером — оставляем прошлые данные
    }
  },

  onChange(fn) { this.listeners.push(fn); },

  openHour(date) {
    const dow = new Date(`${date}T00:00:00Z`).getUTCDay();
    return dow === 0 || dow === 6 ? this.config.open.weekend : this.config.open.weekday;
  },

  slotsOf(field, date) {
    return this.busy.filter((b) => b.field === field && b.date === date);
  },

  // Свободен ли интервал [start, start + minutes) для поля в указанный день
  isFree(field, date, startMin, minutes) {
    const end = startMin + minutes;
    if (end > this.config.close * 60) return false;
    if (this.now && date === this.now.date && startMin <= this.now.minutes) return false;
    return !this.slotsOf(field, date).some((b) => {
      const bs = toMinutes(b.start);
      const be = toMinutes(b.end) || 24 * 60; // «00:00» в конце брони — это полночь
      return startMin < be && bs < end;
    });
  }
};

function toMinutes(hhmm) {
  const [h, m] = hhmm.split(':').map(Number);
  return h * 60 + m;
}

async function postJson(url, payload) {
  const response = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload)
  });
  let data = {};
  try { data = await response.json(); } catch (e) { /* пустой ответ */ }
  if (!response.ok) {
    throw new Error(data.error || 'Не удалось отправить. Попробуйте ещё раз.');
  }
  return data;
}


/* 8. Форма бронирования
   ========================================================================== */
function initBookingForm() {
  const form = $('#booking-form');
  const fieldSelect = $('#booking-field');
  const dateInput = $('#booking-date');
  const timeSelect = $('#booking-time');
  const durationSelect = $('#booking-duration');
  const hint = $('#booking-hint');
  const serverError = $('#booking-server-error');
  const submitButton = $('button[type="submit"]', form);
  const defaultHint = hint.textContent;

  dateInput.min = todayIso();

  function readBooking() {
    const fieldOption = fieldSelect.selectedOptions[0];
    const durationOption = durationSelect.selectedOptions[0];
    const price = Number(fieldOption.dataset.price || 0);
    const hours = Number(durationSelect.value);

    return {
      fieldTitle: fieldSelect.value ? fieldOption.textContent.split(' — ')[0] : '',
      date: dateInput.value,
      time: timeSelect.value,
      hours,
      durationLabel: durationOption.dataset.label,
      total: price * hours
    };
  }

  function timeRange(booking) {
    return booking.time ? `${booking.time} – ${endTime(booking.time, booking.hours)}` : '';
  }

  function updateSummary() {
    const booking = readBooking();

    $('#summary-field').textContent = booking.fieldTitle || '—';
    $('#summary-date').textContent = formatDate(booking.date);
    $('#summary-time').textContent = timeRange(booking) || '—';
    $('#summary-duration').textContent = booking.durationLabel;
    $('#summary-total').textContent = formatMoney(booking.total);
  }

  // Пересобирает список времени: занятые, прошедшие и не помещающиеся до закрытия слоты отключены
  function rebuildTimes() {
    const cfg = schedule.config;
    if (!cfg) { return; }

    const previous = timeSelect.value;
    const field = fieldSelect.value;
    const date = dateInput.value;
    const minutes = Math.round(Number(durationSelect.value) * 60);

    timeSelect.querySelectorAll('option:not([value=""])').forEach((option) => option.remove());

    if (!field || !date) {
      hint.textContent = 'Сначала выберите поле и дату — покажем свободное время.';
      return;
    }

    let freeCount = 0;
    for (let hour = schedule.openHour(date); hour <= cfg.lastStart; hour += 1) {
      const startMin = hour * 60;
      const free = schedule.isFree(field, date, startMin, minutes);
      const option = document.createElement('option');
      option.value = `${pad(hour)}:00`;
      option.textContent = free ? option.value : `${option.value} — занято`;
      option.disabled = !free;
      timeSelect.append(option);
      if (free) { freeCount += 1; }
    }

    if (previous && !timeSelect.querySelector(`option[value="${previous}"]:not(:disabled)`)) {
      if (previous) { setError(timeSelect, ''); }
    } else {
      timeSelect.value = previous;
    }

    hint.textContent = freeCount
      ? defaultHint
      : 'На эту дату свободного времени для выбранной длительности нет. Выберите другую дату.';

    rebuildDurations();
    updateSummary();
  }

  // Длительности, которые не помещаются (занято после начала или закрытие), отключаем
  function rebuildDurations() {
    const field = fieldSelect.value;
    const date = dateInput.value;
    const time = timeSelect.value;

    Array.from(durationSelect.options).forEach((option) => {
      option.disabled = Boolean(field && date && time) &&
        !schedule.isFree(field, date, toMinutes(time), Math.round(Number(option.value) * 60));
    });
  }

  fieldSelect.addEventListener('change', rebuildTimes);
  dateInput.addEventListener('change', rebuildTimes);
  durationSelect.addEventListener('change', rebuildTimes);
  timeSelect.addEventListener('change', () => { rebuildDurations(); updateSummary(); });
  schedule.onChange(rebuildTimes);

  ['change', 'input'].forEach((eventName) => {
    form.addEventListener(eventName, updateSummary);
  });
  form.addEventListener('reset', () => {
    setTimeout(() => { rebuildTimes(); updateSummary(); }, 0);
  });

  bindLiveValidation(form);

  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    serverError.textContent = '';

    const invalidControl = validateForm(form);
    if (invalidControl) {
      invalidControl.focus();
      return;
    }

    const booking = readBooking();
    const payload = {
      name: $('#booking-name').value.trim(),
      phone: $('#booking-phone').value,
      field: fieldSelect.value,
      date: booking.date,
      time: booking.time,
      duration: booking.hours,
      players: Number($('#booking-players').value)
    };

    submitButton.disabled = true;
    try {
      const result = await postJson('/api/bookings', payload);
      showSuccess(
        'Заявка отправлена',
        `Заявка № ${result.no}. Мы позвоним на ${payload.phone}, чтобы подтвердить бронь.`,
        [
          ['Имя', payload.name],
          ['Поле', booking.fieldTitle],
          ['Дата', formatDate(booking.date)],
          ['Время', timeRange(booking)],
          ['Игроков', String(payload.players)],
          ['Итого', formatMoney(booking.total)]
        ]
      );
      form.reset();
    } catch (error) {
      serverError.textContent = error.message;
    } finally {
      submitButton.disabled = false;
      schedule.load(); // актуализируем занятость (в том числе если слот заняли только что)
    }
  });

  updateSummary();

  return {
    selectField(id) {
      fieldSelect.value = id;
      rebuildTimes();
      setError(fieldSelect, '');
      $('#booking').scrollIntoView({ behavior: 'smooth' });
      window.setTimeout(() => $('#booking-name').focus({ preventScroll: true }), 500);
    }
  };
}


/* 9. Список занятого времени
   ========================================================================== */
function initBusyList() {
  const tabs = $('#busy-tabs');
  const list = $('#busy-list');
  const titles = {
    'futsal-small': 'Футзал малый',
    'futsal-large': 'Футзал большой',
    'grass-small': 'Газонное поле малое',
    'grass-large': 'Газонное поле большое'
  };
  let current = 'futsal-small';

  Object.entries(titles).forEach(([id, title]) => {
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'chip';
    button.dataset.id = id;
    button.textContent = title;
    button.addEventListener('click', () => { current = id; render(); });
    tabs.append(button);
  });

  function weekday(iso) {
    return new Date(`${iso}T00:00:00Z`)
      .toLocaleDateString('ru-RU', { weekday: 'short', timeZone: 'UTC' });
  }

  function render() {
    $$('.chip', tabs).forEach((chip) => {
      const active = chip.dataset.id === current;
      chip.classList.toggle('is-active', active);
      chip.setAttribute('aria-pressed', String(active));
    });

    list.textContent = '';
    const slots = schedule.busy.filter((slot) => slot.field === current);

    if (!slots.length) {
      const empty = document.createElement('p');
      empty.className = 'busy__empty';
      empty.textContent = 'Пока всё свободно — бронируйте любое время.';
      list.append(empty);
      return;
    }

    const byDate = new Map();
    slots.forEach((slot) => {
      if (!byDate.has(slot.date)) { byDate.set(slot.date, []); }
      byDate.get(slot.date).push(slot);
    });

    byDate.forEach((daySlots, date) => {
      const row = document.createElement('div');
      row.className = 'busy__row';

      const day = document.createElement('div');
      day.className = 'busy__date';
      day.textContent = `${formatDate(date)} · ${weekday(date)}`;

      const times = document.createElement('div');
      times.className = 'busy__times';
      daySlots.forEach((slot) => {
        const tag = document.createElement('span');
        tag.className = 'busy__slot';
        tag.textContent = `${slot.start} – ${slot.end}`;
        times.append(tag);
      });

      row.append(day, times);
      list.append(row);
    });
  }

  schedule.onChange(render);
  render();
}


/* 10. Форма контактов
   ========================================================================== */
function initContactForm() {
  const form = $('#contact-form');
  const serverError = $('#contact-server-error');

  bindLiveValidation(form);

  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    serverError.textContent = '';

    const invalidControl = validateForm(form);
    if (invalidControl) {
      invalidControl.focus();
      return;
    }

    try {
      await postJson('/api/messages', {
        name: $('#contact-name').value.trim(),
        phone: $('#contact-phone').value,
        message: $('#contact-message').value.trim()
      });
    } catch (error) {
      serverError.textContent = error.message;
      return;
    }

    showSuccess(
      'Сообщение отправлено',
      'Мы ответим вам в ближайшее время.',
      [
        ['Имя', $('#contact-name').value.trim()],
        ['Телефон', $('#contact-phone').value]
      ]
    );
    form.reset();
  });
}


/* Запуск
   ========================================================================== */
document.addEventListener('DOMContentLoaded', () => {
  initMenu();
  initActiveNav();
  initFilter();
  initModals();
  initMasks();

  const bookingApi = initBookingForm();
  initCatalog(bookingApi);
  initBusyList();
  initContactForm();

  schedule.load();
  setInterval(schedule.load.bind(schedule), 30000); // обновляем занятость каждые 30 секунд
});
