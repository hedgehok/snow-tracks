document.documentElement.classList.add("js");

const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

function setupTabs() {
  const tabs = [...document.querySelectorAll("[role='tab']")];
  const panels = [...document.querySelectorAll("[role='tabpanel']")];
  function activate(next) {
    tabs.forEach((tab) => {
      const on = tab === next;
      tab.classList.toggle("is-active", on);
      tab.setAttribute("aria-selected", on ? "true" : "false");
      tab.tabIndex = on ? 0 : -1;
    });
    panels.forEach((panel) => {
      const on = panel.id === next.getAttribute("aria-controls");
      panel.classList.toggle("is-active", on);
      panel.hidden = !on;
    });
  }
  tabs.forEach((tab, index) => {
    tab.addEventListener("click", () => activate(tab));
    tab.addEventListener("keydown", (event) => {
      if (event.key !== "ArrowRight" && event.key !== "ArrowLeft") return;
      event.preventDefault();
      const shift = event.key === "ArrowRight" ? 1 : -1;
      const next = tabs[(index + shift + tabs.length) % tabs.length];
      activate(next);
      next.focus();
    });
  });
}

function setupLightbox() {
  const dialog = document.getElementById("lightbox");
  const image = document.getElementById("lightbox-img");
  const caption = document.getElementById("lightbox-cap");
  if (!dialog || !dialog.showModal) return;
  document.querySelectorAll(".shot-open").forEach((button) => {
    button.addEventListener("click", () => {
      const source = button.querySelector("img");
      if (!source) return;
      image.src = source.currentSrc || source.src;
      image.alt = source.alt;
      const figure = button.closest("figure");
      const text = figure ? figure.querySelector("figcaption") : null;
      caption.textContent = text ? text.textContent.replace(/\s+/g, " ").trim() : source.alt;
      dialog.showModal();
    });
  });
}

function setupPack() {
  const buttons = [...document.querySelectorAll("#pack-list button")];
  const count = document.getElementById("pack-count");
  function paint() {
    const on = buttons.filter((button) => button.getAttribute("aria-pressed") === "true").length;
    count.textContent = on === buttons.length
      ? "Рюкзак собран. Можно писать на Биостанцию."
      : `Собрано ${on} из ${buttons.length}`;
  }
  buttons.forEach((button) => {
    button.addEventListener("click", () => {
      const pressed = button.getAttribute("aria-pressed") === "true";
      button.setAttribute("aria-pressed", pressed ? "false" : "true");
      paint();
    });
  });
}

function readCount(id) {
  const value = Number.parseInt(document.getElementById(id).value, 10);
  if (!Number.isFinite(value) || value < 0) return 0;
  return Math.min(12, value);
}

function lunchLocked() {
  const date = document.getElementById("date").value;
  return date.startsWith("6 января");
}

function syncLunch() {
  const lunch = document.getElementById("want-lunch");
  const note = document.getElementById("lunch-note");
  const locked = lunchLocked();
  if (locked) lunch.checked = false;
  lunch.disabled = locked;
  note.hidden = !locked;
}

function buildLetter() {
  const date = document.getElementById("date").value;
  const adults = readCount("adults");
  const children = readCount("children");
  const nick = document.getElementById("nick").value.replace(/[\r\n\t]+/g, " ").trim().slice(0, 40);
  const notes = document.getElementById("notes").value.replace(/[\r\n\t]+/g, " ").trim().slice(0, 400);
  const tea = document.getElementById("want-tea").checked;
  const lunch = document.getElementById("want-lunch").checked && !lunchLocked();
  const lines = [
    "Добрый день!",
    "",
    "Прошу записать на рождественскую экскурсию «Следы на снегу».",
    "",
    `Псевдоним: ${nick || "—"}`,
    `Дата: ${date || "—"}, сбор на Биостанции с 11:00 до 11:20.`,
    `Взрослых: ${adults}`,
    `Детей: ${children}`,
    `Всего: ${adults + children}`,
    `Чай с плюшками (500 ₽): ${tea ? "да" : "не бронируем"}`,
    `Обед из русской печи (900 ₽): ${lunch ? "да" : "не бронируем"}`
  ];
  if (children > 0) lines.push("Дети от 7 лет и умеют ходить на лыжах.");
  if (lunchLocked()) lines.push("На 6 января обед уже закрыт, прошу записать без обеда.");
  if (notes) lines.push(`Примечания: ${notes}`);
  lines.push("", "ФИО и номер машины не указываю.", "", nick || "Участник");
  return lines.join("\n");
}

function validate() {
  const status = document.getElementById("form-status");
  const date = document.getElementById("date");
  const nick = document.getElementById("nick");
  const total = readCount("adults") + readCount("children");
  if (!date.value) {
    status.textContent = "Выберите день с 3 по 9 января.";
    date.focus();
    return false;
  }
  if (!nick.value.trim()) {
    status.textContent = "Укажите псевдоним: так заказник отмечает запись, без фамилии и номера машины.";
    nick.focus();
    return false;
  }
  if (total < 1) {
    status.textContent = "Нужен хотя бы один участник.";
    document.getElementById("adults").focus();
    return false;
  }
  status.textContent = "";
  return true;
}

async function copyText(text) {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch (error) {
    const area = document.createElement("textarea");
    area.value = text;
    area.setAttribute("readonly", "");
    area.style.position = "fixed";
    area.style.left = "-9999px";
    document.body.appendChild(area);
    area.select();
    let ok = false;
    try { ok = document.execCommand("copy"); } catch (err) { ok = false; }
    area.remove();
    return ok;
  }
}

function mailto(letter) {
  const date = document.getElementById("date").value || "январь 2027";
  const nick = document.getElementById("nick").value.replace(/[\r\n\t]+/g, " ").trim();
  const subject = `Запись: Следы на снегу, ${date}${nick ? " — " + nick : ""}`;
  return `mailto:info@craneland.ru?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(letter)}`;
}

function setupSeats() {
  const date = document.getElementById("date");
  const rows = [...document.querySelectorAll(".seat-table tbody tr")];
  function mark() {
    rows.forEach((row) => row.classList.toggle("is-picked", row.dataset.date === date.value));
    syncLunch();
  }
  rows.forEach((row) => {
    const choose = () => {
      date.value = row.dataset.date;
      mark();
      date.dispatchEvent(new Event("input", { bubbles: true }));
      const form = document.getElementById("booking");
      form.scrollIntoView({ behavior: reduceMotion ? "auto" : "smooth", block: "start" });
    };
    row.addEventListener("click", choose);
    row.querySelector("button").addEventListener("click", (event) => {
      event.stopPropagation();
      choose();
    });
  });
  date.addEventListener("change", mark);
}

function setupForm() {
  const form = document.getElementById("booking");
  const letter = document.getElementById("letter");
  const send = document.getElementById("send-mail");
  const copyBtn = document.getElementById("copy-mail");
  const status = document.getElementById("form-status");
  const paint = () => {
    syncLunch();
    letter.textContent = buildLetter();
  };
  form.addEventListener("input", paint);
  paint();
  send.addEventListener("click", async (event) => {
    event.preventDefault();
    if (!validate()) return;
    const text = buildLetter();
    letter.textContent = text;
    const href = mailto(text);
    send.href = href;
    const copied = await copyText(text);
    status.textContent = copied
      ? "Текст скопирован. Открываю почту на info@craneland.ru."
      : "Открываю почту. Если программа не запустилась, скопируйте письмо ниже.";
    window.location.href = href;
  });
  copyBtn.addEventListener("click", async () => {
    if (!validate()) return;
    const text = buildLetter();
    letter.textContent = text;
    const copied = await copyText(text);
    status.textContent = copied
      ? "Текст заявки скопирован. Вставьте его в письмо на info@craneland.ru."
      : "Не удалось скопировать автоматически. Выделите текст письма ниже.";
  });
}

function setupSnow() {
  const canvas = document.getElementById("snow");
  if (!canvas || !canvas.getContext) return;
  const ctx = canvas.getContext("2d");
  let flakes = [];
  let running = true;
  function resize() {
    const rect = canvas.getBoundingClientRect();
    const ratio = Math.min(window.devicePixelRatio || 1, 2);
    canvas.width = Math.max(1, rect.width * ratio);
    canvas.height = Math.max(1, rect.height * ratio);
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
    const count = reduceMotion ? 28 : Math.round(rect.width / 14);
    flakes = Array.from({ length: count }, () => ({
      x: Math.random() * rect.width,
      y: Math.random() * rect.height,
      r: Math.random() * 1.8 + 0.6,
      s: Math.random() * 0.7 + 0.25,
      w: Math.random() * 0.6 + 0.2
    }));
  }
  function frame() {
    if (!running) return;
    const rect = canvas.getBoundingClientRect();
    ctx.clearRect(0, 0, rect.width, rect.height);
    ctx.fillStyle = "rgba(255,255,255,0.82)";
    flakes.forEach((flake) => {
      ctx.beginPath();
      ctx.arc(flake.x, flake.y, flake.r, 0, Math.PI * 2);
      ctx.fill();
      if (!reduceMotion) {
        flake.y += flake.s;
        flake.x += Math.sin(flake.y * 0.02) * flake.w;
        if (flake.y > rect.height + 4) {
          flake.y = -4;
          flake.x = Math.random() * rect.width;
        }
      }
    });
    if (!reduceMotion) requestAnimationFrame(frame);
  }
  resize();
  frame();
  window.addEventListener("resize", () => { resize(); if (reduceMotion) frame(); });
  const hero = document.querySelector(".hero");
  if ("IntersectionObserver" in window) {
    const watcher = new IntersectionObserver((entries) => {
      running = entries[0].isIntersecting;
      if (running && !reduceMotion) requestAnimationFrame(frame);
    });
    watcher.observe(hero);
  }
}

function setupChrome() {
  const header = document.getElementById("header");
  const toggle = document.querySelector(".nav-toggle");
  const nav = document.getElementById("site-nav");
  const onScroll = () => header.classList.toggle("is-stuck", window.scrollY > 24);
  onScroll();
  window.addEventListener("scroll", onScroll, { passive: true });
  toggle.addEventListener("click", () => {
    const open = nav.classList.toggle("is-open");
    toggle.setAttribute("aria-expanded", open ? "true" : "false");
  });
  nav.querySelectorAll("a").forEach((link) => {
    link.addEventListener("click", () => {
      nav.classList.remove("is-open");
      toggle.setAttribute("aria-expanded", "false");
    });
  });
  if ("IntersectionObserver" in window && !reduceMotion) {
    const watcher = new IntersectionObserver((entries) => {
      entries.forEach((entry) => {
        if (!entry.isIntersecting) return;
        entry.target.classList.add("is-in");
        watcher.unobserve(entry.target);
      });
    }, { threshold: 0.16 });
    document.querySelectorAll("[data-animate]").forEach((node) => watcher.observe(node));
  } else {
    document.querySelectorAll("[data-animate]").forEach((node) => node.classList.add("is-in"));
  }
}

setupChrome();
setupSnow();
setupTabs();
setupLightbox();
setupPack();
setupSeats();
setupForm();
