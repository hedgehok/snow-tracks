document.documentElement.classList.add("js");

const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
const METRIKA_ID = 115165632;

function reach(goal, params) {
  if (typeof ym !== "function") return;
  if (params) ym(METRIKA_ID, "reachGoal", goal, params);
  else ym(METRIKA_ID, "reachGoal", goal);
}

function bookingParams() {
  const bill = quote();
  return {
    date: document.getElementById("date").value,
    adults: bill.adults,
    children: bill.children,
    small: bill.small,
    tea: bill.tea ? "да" : "нет",
    lunch: bill.lunch ? "да" : "нет"
  };
}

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
  const count = document.getElementById("lightbox-count");
  const closeBtn = document.getElementById("lightbox-close");
  const prevBtn = document.getElementById("lightbox-prev");
  const nextBtn = document.getElementById("lightbox-next");
  if (!dialog || !dialog.showModal) return;
  const shots = [...document.querySelectorAll("#meet .shot-open, #stories .shot-open")];
  let index = 0;
  let swipe = null;
  let suppressClick = false;

  function visibleShots() {
    return shots.filter((button) => !button.closest("[hidden]"));
  }

  function show(next) {
    const list = visibleShots();
    if (!list.length) return;
    index = (next + list.length) % list.length;
    const source = list[index].querySelector("img");
    if (!source) return;
    image.src = source.currentSrc || source.src;
    image.alt = source.alt;
    const figure = list[index].closest("figure");
    const text = figure ? figure.querySelector("figcaption") : null;
    caption.textContent = text ? text.textContent.replace(/\s+/g, " ").trim() : source.alt;
    count.textContent = `${index + 1} / ${list.length}`;
    if (!dialog.open) dialog.showModal();
    document.body.classList.add("lightbox-open");
  }

  shots.forEach((button) => {
    const source = button.querySelector("img");
    if (source && source.alt) button.setAttribute("aria-label", `Открыть фото: ${source.alt}`);
    button.addEventListener("click", () => {
      const list = visibleShots();
      show(Math.max(0, list.indexOf(button)));
    });
  });

  prevBtn.addEventListener("click", () => show(index - 1));
  nextBtn.addEventListener("click", () => show(index + 1));
  closeBtn.addEventListener("click", () => dialog.close());
  dialog.addEventListener("close", () => {
    document.body.classList.remove("lightbox-open");
  });
  dialog.addEventListener("click", (event) => {
    if (suppressClick) {
      suppressClick = false;
      return;
    }
    if (event.target.closest("button, img, figcaption, .lightbox-count")) return;
    dialog.close();
  });
  dialog.addEventListener("keydown", (event) => {
    if (event.key === "ArrowRight") {
      event.preventDefault();
      show(index + 1);
    } else if (event.key === "ArrowLeft") {
      event.preventDefault();
      show(index - 1);
    }
  });
  dialog.addEventListener("touchstart", (event) => {
    if (!dialog.open || event.touches.length !== 1) return;
    if (event.target.closest("button")) return;
    const touch = event.touches[0];
    swipe = { x: touch.clientX, y: touch.clientY };
  }, { passive: true });
  dialog.addEventListener("touchend", (event) => {
    if (!swipe) return;
    const touch = event.changedTouches[0];
    const dx = touch.clientX - swipe.x;
    const dy = touch.clientY - swipe.y;
    swipe = null;
    if (Math.abs(dx) < 48 || Math.abs(dx) <= Math.abs(dy)) return;
    suppressClick = true;
    show(dx < 0 ? index + 1 : index - 1);
    setTimeout(() => { suppressClick = false; }, 400);
  }, { passive: true });
}

function setupPack() {
  const buttons = [...document.querySelectorAll("#pack-list button")];
  const count = document.getElementById("pack-count");
  const pass = document.getElementById("grinch-pass");
  const passImg = document.getElementById("grinch-pass-img");
  const passLine = document.getElementById("grinch-pass-line");
  const passLines = [
    "Так-так! Опять городские в кедах с голыми лодыжками в мой заповедный лес собрались? Не пущу на лыжню, пока рюкзак не соберёте!",
    "Уже теплее, но варежек маловато. В Дмитровке январский мороз щиплется, это вам не у батареи сидеть!",
    "Почти готовы! Только собаку дома оставьте и термос не забудьте — в лесу кафешек нет!",
    "Одобрено лесным ворчуном! Снаряжение идеальное. Встречаемся у русской печки — но пирог с капустой чур мой!"
  ];
  function passText(on) {
    if (on === 0) return passLines[0];
    if (on <= 3) return passLines[1];
    if (on < buttons.length) return passLines[2];
    return passLines[3];
  }
  function paint() {
    const on = buttons.filter((button) => button.getAttribute("aria-pressed") === "true").length;
    count.textContent = on === buttons.length
      ? "Рюкзак собран. Можно писать на биостанцию."
      : `Собрано ${on} из ${buttons.length}`;
    if (!pass || !passImg || !passLine) return;
    const ready = on === buttons.length;
    pass.classList.toggle("is-ready", ready);
    passLine.textContent = passText(on);
    const nextSrc = ready ? "images/grinch-pies.png" : "images/grinch-inspector.png";
    const nextAlt = ready
      ? "Заповедный Гринч улыбается с пирогом из печки и кружкой чая"
      : "Заповедный Гринч в красном шарфе стоит на широких лыжах и смотрит в лупу";
    if (passImg.getAttribute("src") === nextSrc) return;
    const swap = () => {
      passImg.src = nextSrc;
      passImg.alt = nextAlt;
      passImg.style.opacity = "1";
    };
    if (reduceMotion) swap();
    else {
      passImg.style.opacity = "0";
      window.setTimeout(swap, 180);
    }
  }
  buttons.forEach((button) => {
    button.addEventListener("click", () => {
      const pressed = button.getAttribute("aria-pressed") === "true";
      button.setAttribute("aria-pressed", pressed ? "false" : "true");
      paint();
    });
  });
  paint();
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

function money(value) {
  return `${value.toLocaleString("ru-RU")} ₽`;
}

function quote() {
  const adults = readCount("adults");
  const children = readCount("children");
  const small = readCount("small");
  const regular = adults + children;
  const tea = document.getElementById("want-tea").checked;
  const lunch = document.getElementById("want-lunch").checked && !lunchLocked();
  const excursion = regular * 1500;
  const smallSum = small * 500;
  const teaSum = tea ? regular * 500 : 0;
  const lunchSum = lunch ? regular * 900 : 0;
  return {
    adults,
    children,
    small,
    regular,
    tea,
    lunch,
    excursion,
    smallSum,
    teaSum,
    lunchSum,
    prepay: teaSum + lunchSum,
    total: excursion + smallSum + teaSum + lunchSum
  };
}

function paintQuote(bill) {
  const lines = document.getElementById("quote-lines");
  const rows = [
    `Экскурсия, ${bill.regular} × 1 500 ₽: ${money(bill.excursion)}`
  ];
  if (bill.small > 0) rows.push(`Дети до 5 лет, ${bill.small} × 500 ₽: ${money(bill.smallSum)}`);
  rows.push(bill.tea
    ? `Чай, ${bill.regular} × 500 ₽: ${money(bill.teaSum)}`
    : "Чай: не бронируем");
  rows.push(bill.lunch
    ? `Обед, ${bill.regular} × 900 ₽: ${money(bill.lunchSum)}`
    : "Обед: не бронируем");
  lines.replaceChildren(...rows.map((text) => {
    const item = document.createElement("li");
    item.textContent = text;
    return item;
  }));
  document.getElementById("quote-total").textContent = money(bill.total);
  document.getElementById("quote-prepay").textContent = money(bill.prepay);
}

function readPhone() {
  const phone = document.getElementById("phone");
  if (!phone) return "";
  return phone.value.replace(/[\r\n\t]+/g, " ").trim().slice(0, 24);
}

function buildLetter() {
  const date = document.getElementById("date").value;
  const nick = document.getElementById("nick").value.replace(/[\r\n\t]+/g, " ").trim().slice(0, 40);
  const phone = readPhone();
  const notes = document.getElementById("notes").value.replace(/[\r\n\t]+/g, " ").trim().slice(0, 400);
  const bill = quote();
  const lines = [
    "Добрый день!",
    "",
    "Прошу записать на рождественскую экскурсию «Следы на снегу».",
    "",
    `Псевдоним: ${nick || "—"}`
  ];
  if (phone) lines.push(`Телефон для связи: ${phone}`);
  lines.push(
    `Дата: ${date || "—"}, сбор на биостанции с 11:00 до 11:20.`,
    `Взрослых: ${bill.adults}`
  );
  if (bill.children > 0) lines.push(`Детей от 6 лет: ${bill.children}`);
  if (bill.small > 0) lines.push(`Детей до 5 лет включительно (свои лыжи, 500 ₽ за всё): ${bill.small}`);
  lines.push(
    `Всего: ${bill.adults + bill.children + bill.small}`,
    `Экскурсия 1 500 ₽ × ${bill.regular}: ${money(bill.excursion)}`
  );
  if (bill.small > 0) lines.push(`Дети до 5 лет, 500 ₽ за экскурсию и еду × ${bill.small}: ${money(bill.smallSum)}`);
  lines.push(
    `Чай с плюшками (500 ₽): ${bill.tea ? `да, ${bill.regular} чел. — ${money(bill.teaSum)}` : "не бронируем"}`,
    `Обед из русской печи (900 ₽): ${bill.lunch ? `да, ${bill.regular} чел. — ${money(bill.lunchSum)}` : "не бронируем"}`,
    `Итого: ${money(bill.total)}`,
    `Предоплата за чай и обед: ${money(bill.prepay)}. Возвращается при отказе за 24 часа до экскурсии.`
  );
  if (bill.children > 0) lines.push("Дети от 6 лет умеют ходить на лыжах.");
  if (lunchLocked()) lines.push("На 6 января обед уже закрыт, прошу записать без обеда.");
  if (notes) lines.push(`Примечания: ${notes}`);
  lines.push("", "ФИО и номер машины не указываю.", "", nick || "Участник");
  return lines.join("\n");
}

function validate() {
  const status = document.getElementById("form-status");
  const date = document.getElementById("date");
  const nick = document.getElementById("nick");
  const total = readCount("adults") + readCount("children") + readCount("small");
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
  const phone = document.getElementById("phone");
  const phoneValue = readPhone();
  if (!phoneValue) {
    status.textContent = "Укажите телефон для связи.";
    phone.focus();
    return false;
  }
  if (phoneValue.replace(/\D/g, "").length < 10) {
    status.textContent = "В телефоне нужно хотя бы 10 цифр.";
    phone.focus();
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
  let pickedDate = "";
  function trackDate(value) {
    if (!value || value === pickedDate) return;
    pickedDate = value;
    reach("seat_date", { date: value });
  }
  function mark() {
    rows.forEach((row) => row.classList.toggle("is-picked", row.dataset.date === date.value));
    syncLunch();
  }
  rows.forEach((row) => {
    const choose = () => {
      date.value = row.dataset.date;
      mark();
      trackDate(date.value);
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
  date.addEventListener("change", () => {
    mark();
    trackDate(date.value);
  });
}

function setupForm() {
  const form = document.getElementById("booking");
  const letter = document.getElementById("letter");
  const send = document.getElementById("send-mail");
  const copyBtn = document.getElementById("copy-mail");
  const status = document.getElementById("form-status");
  const paint = () => {
    syncLunch();
    paintQuote(quote());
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
    reach("booking_mail", bookingParams());
    window.location.href = href;
  });
  copyBtn.addEventListener("click", async () => {
    if (!validate()) return;
    const text = buildLetter();
    letter.textContent = text;
    const copied = await copyText(text);
    reach("booking_copy", bookingParams());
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
    const count = reduceMotion ? 18 : Math.round(rect.width / 22);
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
    ctx.fillStyle = "rgba(255,255,255,0.55)";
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

function setupQuiz() {
  const card = document.getElementById("quiz-card");
  const options = document.getElementById("quiz-options");
  if (!card || !options) return;

  const rounds = [
    {
      photo: "images/real/lynx-tracks.jpg",
      width: 1200,
      height: 900,
      alt: "Цепочка круглых следов по заснеженной тропе среди сухого тростника",
      ask: "Кто оставил эти следы?",
      choices: ["Собака", "Рысь", "Заяц", "Лиса"],
      answer: "Рысь",
      note: "Круглые отпечатки без когтей. У лисы и собаки когти на снегу остаются."
    },
    {
      photo: "images/real/fox-ditch.jpg",
      width: 1200,
      height: 800,
      alt: "Прямая строчка следов вдоль заснеженной канавы",
      ask: "Кто прошёл вдоль канавы?",
      choices: ["Собака", "Лиса", "Волк", "Куница"],
      answer: "Лиса",
      note: "Прямая строчка: лиса держит лапу в комке. У собаки пальцы шире, след рыхлее."
    },
    {
      photo: "images/real/otter-tracks.jpg",
      width: 1200,
      height: 800,
      alt: "Цепочка следов по снегу замёрзшей поймы",
      ask: "Чья это цепочка по пойме?",
      choices: ["Норка", "Бобр", "Выдра", "Ондатра"],
      answer: "Выдра",
      note: "Такие следы ищут у кромки леса, где остаётся полынья."
    },
    {
      photo: "images/real/redpoll-tracks.jpg",
      width: 800,
      height: 600,
      alt: "Мелкие следы и тёмная шелуха у сухих стеблей на снегу",
      ask: "Кто кормился у стеблей?",
      choices: ["Большая синица", "Чечётка", "Серая куропатка", "Мышь"],
      answer: "Чечётка",
      note: "Мелкие птичьи лапки и шелуха семян. Зимой чечётки держатся так стайкой."
    },
    {
      photo: "images/real/hare-gnaw.jpg",
      width: 800,
      height: 535,
      alt: "Ветка со снятой корой лежит на снегу",
      credit: "Фото В. Конторщикова.",
      ask: "Кто снял кору?",
      choices: ["Лось", "Бобр", "Заяц", "Белка"],
      answer: "Заяц",
      note: "Резцы прошлись по коре на уровне снега. У бобра срез похож на карандаш, лось обламывает ветки выше."
    },
    {
      photo: "images/real/beaver-chips.jpg",
      width: 800,
      height: 600,
      alt: "Светлая щепа и поваленный ствол у кромки льда",
      ask: "Кто настругал щепу у проруби?",
      choices: ["Дятел", "Заяц", "Бобр", "Лось"],
      answer: "Бобр",
      note: "Светлая щепа у кромки льда. Самого бобра зимой видят реже, чем эту работу."
    },
    {
      photo: "images/real/beaver-lodge.jpg",
      width: 720,
      height: 540,
      alt: "Заснеженная куча веток среди сухого тростника",
      credit: "Фото В. Конторщикова и А. Макарова.",
      ask: "Кто сложил эту кучу?",
      choices: ["Ондатра", "Выдра", "Бобр", "Человек"],
      answer: "Бобр",
      note: "Хатка из веток под снегом. Зимой бобр почти не показывается и живёт внутри."
    },
    {
      photo: "images/grinch-tracks.jpg",
      width: 1280,
      height: 720,
      alt: "Цепочка крупных зелёных следов на заснеженной тропе ведёт к избе с тёплым светом, рядом лежит красный шарф",
      credit: "Рождественский бонус от зоологов: эти странные следы заметили накануне праздников прямо у тропы к Биостанции. Кто здесь прошёл?",
      ask: "Кто здесь прошёл?",
      stack: true,
      choices: [
        "Заповедный Гринч (шёл на запах пирогов из русской печки)",
        "Редкий талдомский йети в валенках",
        "Крупный барсук, перепутавший январь с апрелем",
        "Лось в вязаных носках"
      ],
      answer: "Заповедный Гринч (шёл на запах пирогов из русской печки)",
      note: "Верно! Это Заповедный Гринч — единственный в Подмосковье зелёный ворчун. В Красную книгу он не занесён, но каждый январь выходит из чащи на аромат солянки и пирогов с капустой. Охотничьи лыжи ему не нужны — он ходит по насту в своих мохнатых лапах!"
    }
  ];

  const photo = document.getElementById("quiz-photo");
  const credit = document.getElementById("quiz-credit");
  const ask = document.getElementById("quiz-ask");
  const progress = document.getElementById("quiz-progress");
  const reveal = document.getElementById("quiz-reveal");
  const note = document.getElementById("quiz-note");
  const next = document.getElementById("quiz-next");
  const result = document.getElementById("quiz-result");
  const scoreNode = document.getElementById("quiz-score");
  const verdict = document.getElementById("quiz-verdict");
  const again = document.getElementById("quiz-again");

  let index = 0;
  let score = 0;
  let locked = false;

  function render() {
    const round = rounds[index];
    locked = false;
    progress.textContent = `${index + 1} из ${rounds.length}`;
    photo.src = round.photo;
    photo.alt = round.alt;
    photo.width = round.width;
    photo.height = round.height;
    credit.textContent = round.credit || "";
    credit.hidden = !round.credit;
    ask.textContent = round.ask;
    options.classList.toggle("is-stack", Boolean(round.stack));
    options.replaceChildren();
    round.choices.forEach((choice) => {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "quiz-choice";
      button.textContent = choice;
      button.addEventListener("click", () => choose(choice, button));
      options.append(button);
    });
    reveal.hidden = true;
  }

  function choose(choice, button) {
    if (locked) return;
    locked = true;
    const round = rounds[index];
    if (choice === round.answer) score += 1;
    [...options.children].forEach((node) => {
      node.disabled = true;
      if (node.textContent === round.answer) node.classList.add("is-right");
      else if (node === button) node.classList.add("is-wrong");
    });
    note.textContent = round.note;
    next.textContent = index === rounds.length - 1 ? "Итог" : "Дальше";
    reveal.hidden = false;
    note.focus();
  }

  function showResult() {
    const total = rounds.length;
    scoreNode.textContent = `Угадано ${score} из ${total}.`;
    if (score === total) verdict.textContent = "Зоолог взял бы вас в голову группы.";
    else if (score >= 6) verdict.textContent = "На лыжне это как раз и разбирают.";
    else if (score >= 4) verdict.textContent = "Половину знаков уже видно. Остальное покажут на маршруте.";
    else verdict.textContent = "На экскурсии у каждого такого места останавливаются.";
    card.hidden = true;
    result.hidden = false;
    scoreNode.focus();
    reach("quiz_done", { score, total });
  }

  next.addEventListener("click", () => {
    if (index === rounds.length - 1) showResult();
    else {
      index += 1;
      render();
    }
  });

  again.addEventListener("click", () => {
    index = 0;
    score = 0;
    result.hidden = true;
    card.hidden = false;
    render();
    ask.focus();
  });

  const sticker = document.querySelector(".btn-telegram");
  if (sticker) sticker.addEventListener("click", () => reach("sticker_pack"));

  ask.tabIndex = -1;
  render();
}

function setupGrinch() {
  const float = document.getElementById("grinch-float");
  const line = document.getElementById("grinch-float-line");
  const face = document.getElementById("grinch-float-face");
  const close = document.getElementById("grinch-float-close");
  if (!float || !line || !face || !close) return;

  const sectionLines = new Map([
    ["meet", "Рысь и сычика они высматривают… А зелёного и пушистого в упор не видят!"],
    ["day", "В 14:30 обед из русской печки? Ладно, ради солянки я готов потерпеть туристов."],
    ["stories", "В −36 °C я сам из берлоги носа не кажу, а эти 45 куриных ножек съели!"],
    ["seats", "Только не занимайте все даты, мне тоже лыжи подгонять надо!"]
  ]);
  const jokes = [
    "Широкие лыжи — это хорошо. На узких я в первый же сугроб сажусь.",
    "Пирог с капустой уже в печи. Если опоздаете, останется только запах.",
    "В лесу тихо, пока кто-нибудь не достанет термос.",
    "Сычика видно. Меня — нет. Я за ёлкой.",
    "Наст держит. Городские кеды — нет.",
    "Солянка важнее маршрута. Это я как зоолог говорю.",
    "Шарф красный не для красоты. В сугробе меня иначе не найти."
  ];
  let lastJoke = -1;
  let sectionNow = "";

  function showLine(text) {
    if (text) line.textContent = text;
    line.hidden = false;
    close.hidden = false;
  }

  close.addEventListener("click", () => {
    line.hidden = true;
    close.hidden = true;
  });
  face.addEventListener("click", () => {
    let pick = Math.floor(Math.random() * jokes.length);
    if (pick === lastJoke) pick = (pick + 1) % jokes.length;
    lastJoke = pick;
    showLine(jokes[pick]);
  });

  const booking = document.getElementById("booking");
  if (!("IntersectionObserver" in window)) return;
  if (booking) {
    const bookWatch = new IntersectionObserver(([entry]) => {
      float.classList.toggle("is-aside", entry.isIntersecting);
    }, { threshold: 0.12 });
    bookWatch.observe(booking);
  }
  const seen = new Map();
  const sectionWatch = new IntersectionObserver((entries) => {
    entries.forEach((entry) => {
      seen.set(entry.target.id, entry.isIntersecting ? entry.intersectionRatio : 0);
    });
    let best = "";
    let bestRatio = 0.18;
    seen.forEach((ratio, id) => {
      if (ratio > bestRatio) {
        bestRatio = ratio;
        best = id;
      }
    });
    if (best !== sectionNow) {
      sectionNow = best;
      if (best) showLine(sectionLines.get(best));
    }
  }, { threshold: [0.2, 0.45, 0.7] });
  sectionLines.forEach((_, id) => {
    const section = document.getElementById(id);
    if (section) sectionWatch.observe(section);
  });
}

setupChrome();
setupSnow();
setupTabs();
setupLightbox();
setupPack();
setupSeats();
setupForm();
setupQuiz();
setupGrinch();
