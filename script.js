document.documentElement.classList.add("js");

const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

const STATIONS = [
  {
    place: "У поля",
    title: "Ровная цепочка у поля",
    clue: "Ровная цепочка «ниточкой». В одном месте зверь прыгнул — и снова пошёл прямо.",
    options: ["Собака", "Волк", "Лисица", "Рысь"],
    answer: "Лисица",
    hint: "Собака петляет и оставляет когти. Здесь строчка прямая, а когтей нет.",
    image: "images/scene-fox-mouse.jpg",
    alt: "Рыжая лисица в зимней шерсти прислушивается к полёвке под снегом",
    facts: ["отпечаток 5–6 см", "ход след в след", "когти втянуты"],
    text: "Лисица зимой почти всегда идёт след в след: каждая лапа встаёт в отпечаток предыдущей, и цепочка выглядит тонкой ниточкой. Так она бережёт силы в глубоком снегу. Ровная строчка вдруг обрывается прыжком — зверь услышал полёвку под настом и мышкует. Отпечаток узкий, овальный. Когтей обычно не видно: они втянуты, как у кошки."
  },
  {
    place: "Осинник",
    title: "Два крупных впереди",
    clue: "Два крупных отпечатка впереди и два маленьких сзади. Рядом погрызена кора осины.",
    options: ["Белка", "Заяц-беляк", "Куница", "Лисица"],
    answer: "Заяц-беляк",
    hint: "Белка мельче, и передние лапы у неё стоят рядом, а не гуськом.",
    image: null,
    facts: ["задняя лапа 12–16 см", "задние обгоняют передние", "погрыз коры осины"],
    text: "У беляка в прыжке длинные задние лапы выносятся вперёд передних. Поэтому на снегу сначала видны два крупных продолговатых отпечатка, а позади — два маленьких, часто один за другим. Рядом ищите погрызы коры осины: заяц достаёт её, вставая на задние лапы. Беличья группа устроена иначе и вся умещается в ладонь."
  },
  {
    place: "Протока",
    title: "Борозда к открытой воде",
    clue: "Глубокая борозда тянется к незамерзающей протоке. У кромки льда лежат ветки, срезанные конусом.",
    options: ["Выдра", "Ондатра", "Бобр", "Кабан"],
    answer: "Бобр",
    hint: "Выдра оставляет лапы с перепонками, но не широкую борозду хвоста и не «карандаши» веток.",
    image: "images/scene-beaver-river.jpg",
    alt: "Бобр у незамерзающей зимней протоки среди погрызенных деревьев",
    facts: ["след хвоста", "ветки-«карандаши»", "полынья всю зиму"],
    text: "К незамерзающей протоке ведёт не цепочка лап, а широкая борозда: бобр волочит плоский хвост. У кромки льда — свежие «карандаши», ветки, срезанные под конус. Зимой бобры не спят. Они ходят подо льдом к кормовым запасам, а открытая вода выдаёт жилой ход."
  },
  {
    place: "Сугроб",
    title: "Дыра и веер крыльев",
    clue: "В глубоком сугробе круглая нора, а по сторонам — отпечаток распахнутых крыльев.",
    options: ["Ворона", "Сова", "Тетерев", "Сорока"],
    answer: "Тетерев",
    hint: "Ворона по снегу шагает и не ночует в сугробе. Ищите круглую камеру и веер маховых.",
    image: "images/scene-grouse-snow.jpg",
    alt: "Тетерев вылетает из круглой лунки в глубоком снегу",
    facts: ["снежная камера", "отпечаток крыльев", "так же ночует рябчик"],
    text: "Круглая дыра в сугробе и отпечаток крыльев — птица ночевала в снежной камере. Под снегом теплее, чем на ветру: тетерев ныряет в рыхлый сугроб и проводит там ночь. Утром вылетает, оставляя лунку и веер маховых. Рябчик устраивает такую же спальню, только лунка у него меньше."
  },
  {
    place: "Ивняк",
    title: "Копыта и ветки на двух метрах",
    clue: "Крупные парные копыта. На уровне около двух метров обломаны концы ив и молодых сосен.",
    options: ["Кабан", "Олень", "Медведь", "Лось"],
    answer: "Лось",
    hint: "Кабан роет снег пятачком и не обламывает ветки так высоко. Здесь копыта и корм на высоте головы.",
    image: null,
    facts: ["копыто около 12–16 см", "корм на высоте до 2 м", "зимний ивняк"],
    text: "Парные копыта крупные, каждое из двух половинок, шаг широкий. На высоте около двух метров обломаны концы ив и молодых сосен: лось кормился, не нагибаясь. Зимой он держится ивняков и сосняков заказника. Кабаний след округлее, а медведь в январе обычно спит."
  }
];

let svgSerial = 0;

function plateShell(w, h, marks, extras = "") {
  const id = "g" + (svgSerial++);
  return `<svg class="sketch-svg" viewBox="0 0 ${w} ${h}" role="img">
    <defs>
      <linearGradient id="${id}" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" stop-color="#f8fbfe"/>
        <stop offset="100%" stop-color="#d5e4f0"/>
      </linearGradient>
      <filter id="${id}s" x="-20%" y="-20%" width="140%" height="140%">
        <feDropShadow dx="0" dy="1.4" stdDeviation="1.2" flood-color="#6e8ea6" flood-opacity="0.4"/>
      </filter>
    </defs>
    <rect width="${w}" height="${h}" rx="18" fill="url(#${id})"/>
    <g filter="url(#${id}s)" fill="#24384c" stroke="#24384c">${marks}</g>
    ${extras}
  </svg>`;
}

function foxPaw() {
  return `<ellipse cx="0" cy="0.85" rx="1.35" ry="1.55"/>
    <ellipse cx="-1.35" cy="-1.15" rx="0.5" ry="0.66"/>
    <ellipse cx="-0.48" cy="-1.75" rx="0.44" ry="0.6"/>
    <ellipse cx="0.48" cy="-1.75" rx="0.44" ry="0.6"/>
    <ellipse cx="1.35" cy="-1.15" rx="0.5" ry="0.66"/>`;
}

function dogPaw() {
  return `<path d="M0 1.7 C1.7 1.6 1.9 0.2 1.25 -0.35 C0.75 0.45 -0.75 0.45 -1.25 -0.35 C-1.9 0.2 -1.7 1.6 0 1.7 Z"/>
    <ellipse cx="-1.55" cy="-1.05" rx="0.58" ry="0.72"/>
    <ellipse cx="-0.55" cy="-1.7" rx="0.52" ry="0.7"/>
    <ellipse cx="0.55" cy="-1.7" rx="0.52" ry="0.7"/>
    <ellipse cx="1.55" cy="-1.05" rx="0.58" ry="0.72"/>
    <line x1="-1.75" y1="-1.85" x2="-2.05" y2="-2.55" stroke-width="0.16" stroke-linecap="round"/>
    <line x1="-0.65" y1="-2.45" x2="-0.75" y2="-3.15" stroke-width="0.16" stroke-linecap="round"/>
    <line x1="0.7" y1="-2.45" x2="0.8" y2="-3.15" stroke-width="0.16" stroke-linecap="round"/>
    <line x1="1.8" y1="-1.85" x2="2.1" y2="-2.55" stroke-width="0.16" stroke-linecap="round"/>`;
}

function hareHind() {
  return `<ellipse cx="0" cy="0.2" rx="2.15" ry="6.1"/>
    <ellipse cx="-1.35" cy="-5.2" rx="0.72" ry="1.15"/>
    <ellipse cx="-0.45" cy="-6.15" rx="0.62" ry="1"/>
    <ellipse cx="0.5" cy="-6.15" rx="0.62" ry="1"/>
    <ellipse cx="1.4" cy="-5.15" rx="0.72" ry="1.15"/>`;
}

function hareFront() {
  return `<ellipse cx="0" cy="0.35" rx="1.05" ry="1.35"/>
    <ellipse cx="-0.7" cy="-1.05" rx="0.38" ry="0.5"/>
    <ellipse cx="0" cy="-1.4" rx="0.34" ry="0.46"/>
    <ellipse cx="0.7" cy="-1.05" rx="0.38" ry="0.5"/>`;
}

function squirrelHind() {
  return `<ellipse cx="0" cy="0.15" rx="1.15" ry="2.15"/>
    <ellipse cx="-0.7" cy="-1.7" rx="0.36" ry="0.5"/>
    <ellipse cx="-0.2" cy="-2.15" rx="0.3" ry="0.46"/>
    <ellipse cx="0.35" cy="-2.15" rx="0.3" ry="0.46"/>
    <ellipse cx="0.8" cy="-1.65" rx="0.34" ry="0.48"/>`;
}

function squirrelFront() {
  return `<ellipse cx="0" cy="0.2" rx="0.7" ry="0.85"/>
    <ellipse cx="-0.45" cy="-0.7" rx="0.24" ry="0.32"/>
    <ellipse cx="0" cy="-0.95" rx="0.22" ry="0.3"/>
    <ellipse cx="0.45" cy="-0.7" rx="0.24" ry="0.32"/>`;
}

function hoof() {
  return `<path d="M-0.4 5.8 C-0.4 1.2 -1.3 -2.2 -2.6 -5.8 C-3.8 -1.8 -3.4 2.2 -2.3 5.8 Z"/>
    <path d="M0.4 5.8 C0.4 1.2 1.3 -2.2 2.6 -5.8 C3.8 -1.8 3.4 2.2 2.3 5.8 Z"/>`;
}

function stamp(shape, xCm, yCm, px, rot) {
  return `<g transform="translate(${xCm * px} ${yCm * px}) rotate(${rot}) scale(${px})">${shape}</g>`;
}

function ruler(x, y, cm, px) {
  let s = `<g fill="#1d4e73" stroke="#1d4e73" font-family="Inter, sans-serif" font-size="11">`;
  s += `<line x1="${x}" y1="${y}" x2="${x + cm * px}" y2="${y}" stroke-width="1.2"/>`;
  for (let i = 0; i <= cm; i += 1) {
    const xx = x + i * px;
    const tall = i % 5 === 0;
    s += `<line x1="${xx}" y1="${y}" x2="${xx}" y2="${y + (tall ? 12 : 7)}" stroke-width="1"/>`;
    if (tall) s += `<text x="${xx}" y="${y + 24}" text-anchor="middle">${i}</text>`;
  }
  s += `<text x="${x + cm * px + 8}" y="${y + 12}">см</text></g>`;
  return s;
}

function birdToes(reach, drag) {
  const front = [-30, 0, 30].map((deg) => {
    const rad = ((deg - 90) * Math.PI) / 180;
    const len = deg === 0 ? reach : reach * 0.72;
    return `<line x1="0" y1="0" x2="${(Math.cos(rad) * len).toFixed(2)}" y2="${(Math.sin(rad) * len).toFixed(2)}" fill="none" stroke-width="0.28" stroke-linecap="round"/>`;
  }).join("");
  const back = `<line x1="0" y1="0" x2="0" y2="${(reach * 0.38).toFixed(2)}" fill="none" stroke-width="0.22" stroke-linecap="round"/>`;
  const trail = drag
    ? `<line x1="0" y1="${(reach * 0.38).toFixed(2)}" x2="0" y2="${(reach * 0.38 + 2.4).toFixed(2)}" fill="none" stroke-width="0.14" stroke-linecap="round" opacity="0.8"/>`
    : "";
  return front + back + trail;
}

function sceneFox() {
  const px = 6;
  let marks = "";
  [6, 16, 26, 36, 46].forEach((x) => {
    marks += stamp(foxPaw(), x, 18, px, 90);
  });
  marks += stamp(foxPaw(), 64, 15.5, px, 70);
  marks += stamp(foxPaw(), 68, 21, px, 100);
  marks += stamp(foxPaw(), 73, 16.2, px, 80);
  marks += `<ellipse cx="${68 * px}" cy="${24 * px}" rx="14" ry="8" fill="#1a3348"/>`;
  const straw = `<g stroke="#c4b496" stroke-width="2" opacity="0.75">
    <line x1="28" y1="36" x2="26" y2="92"/><line x1="44" y1="28" x2="40" y2="100"/>
    <line x1="60" y1="40" x2="56" y2="96"/></g>`;
  return plateShell(640, 250, marks, straw);
}

function sceneHare() {
  const px = 7;
  let marks = "";
  [[8, 7], [24, 8], [40, 6.5]].forEach(([x, y]) => {
    marks += stamp(hareHind(), x - 2.2, y, px, 8);
    marks += stamp(hareHind(), x + 2.4, y + 0.4, px, -6);
    marks += stamp(hareFront(), x - 0.4, y + 8.2, px, 0);
    marks += stamp(hareFront(), x + 1.1, y + 10.6, px, 4);
  });
  marks += `<g stroke="#8a5a32" stroke-width="6" fill="none" stroke-linecap="round">
    <path d="M470 40 C 500 80, 520 70, 540 120"/>
    <path d="M500 36 C 530 90, 510 100, 560 150"/>
  </g>`;
  return plateShell(640, 280, marks);
}

function sceneBeaver() {
  const drag = `<path d="M70 150 C 180 140, 300 200, 430 145" fill="none" stroke="#d5e2ec" stroke-width="34" stroke-linecap="round"/>
    <path d="M70 150 C 180 140, 300 200, 430 145" fill="none" stroke="#8eacbf" stroke-width="12" stroke-linecap="round"/>`;
  const water = `<ellipse cx="520" cy="145" rx="78" ry="40" fill="#16344c"/>
    <ellipse cx="520" cy="145" rx="86" ry="48" fill="none" stroke="#f7fbfe" stroke-width="8"/>`;
  const pencils = `<g stroke="#8a5a32" stroke-width="5" stroke-linecap="round">
    <line x1="455" y1="188" x2="530" y2="214"/>
    <line x1="470" y1="200" x2="545" y2="198"/>
    <line x1="448" y1="176" x2="500" y2="210"/>
  </g>`;
  return plateShell(640, 260, drag, water + pencils);
}

function sceneGrouse() {
  const mound = `<ellipse cx="330" cy="190" rx="210" ry="42" fill="#f7fbfe"/>
    <ellipse cx="230" cy="168" rx="36" ry="24" fill="#24384c"/>
    <ellipse cx="230" cy="162" rx="20" ry="12" fill="#0f1d2e"/>`;
  let wings = "";
  for (let i = 0; i < 6; i += 1) {
    wings += `<path d="M250 ${150 - i * 8} C 310 ${112 - i * 8}, 380 ${124 - i * 5}, 450 ${156 - i * 3}" fill="none" stroke="#24384c" stroke-width="2.2" opacity="${0.35 + i * 0.1}"/>`;
    wings += `<path d="M210 ${156 - i * 6} C 160 ${130 - i * 7}, 120 ${140 - i * 4}, 80 ${168 - i * 2}" fill="none" stroke="#24384c" stroke-width="2" opacity="${0.28 + i * 0.08}"/>`;
  }
  return plateShell(640, 260, mound + wings);
}

function sceneMoose() {
  const px = 8;
  let marks = "";
  [[6, 16, -8], [12, 15.2, 6], [18, 16.4, -4], [24, 15.6, 8], [30, 16.2, 0]].forEach(([x, y, rot]) => {
    marks += stamp(hoof(), x, y, px, rot);
  });
  const browse = `<g stroke="#6b4a32" fill="none" stroke-width="4" stroke-linecap="round">
    <path d="M470 36 C 500 70, 490 90, 530 120"/>
    <path d="M500 28 C 540 78, 520 96, 570 130"/>
    <path d="M530 24 C 560 60, 575 80, 590 48"/>
  </g>
  <g fill="#1d4e73" font-family="Inter, sans-serif" font-size="13">
    <line x1="430" y1="30" x2="430" y2="150" stroke="#1d4e73" stroke-width="1.4"/>
    <line x1="424" y1="30" x2="436" y2="30" stroke="#1d4e73"/>
    <line x1="424" y1="150" x2="436" y2="150" stroke="#1d4e73"/>
    <text x="438" y="96">≈ 2 м</text>
  </g>`;
  return plateShell(640, 270, marks, browse);
}

const SCENES = [sceneFox, sceneHare, sceneBeaver, sceneGrouse, sceneMoose];

const state = {
  index: 0,
  solved: new Set(),
  seen: new Set(),
  wrong: STATIONS.map(() => new Set())
};

const plate = document.getElementById("plate");
const clue = document.getElementById("clue");
const choices = document.getElementById("choices");
const hint = document.getElementById("hint");
const answer = document.getElementById("answer");
const askBtn = document.getElementById("ask-btn");
const nextBtn = document.getElementById("next-btn");
const pins = [...document.querySelectorAll(".pin")];

function renderStation(index, scroll) {
  state.index = index;
  const station = STATIONS[index];
  document.getElementById("case-kicker").textContent = `Точка ${index + 1} · ${station.place}`;
  document.getElementById("case-title").textContent = station.title;
  clue.textContent = station.clue;
  plate.innerHTML = SCENES[index]();
  hint.textContent = "";
  pins.forEach((pin, i) => {
    pin.classList.toggle("is-active", i === index);
    pin.classList.toggle("is-solved", state.solved.has(i) || state.seen.has(i));
    pin.setAttribute("aria-pressed", i === index ? "true" : "false");
  });
  choices.innerHTML = "";
  station.options.forEach((label) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "choice";
    button.textContent = label;
    const known = state.solved.has(index);
    if (known && label === station.answer) button.classList.add("is-correct");
    if (known || state.wrong[index].has(label)) button.disabled = true;
    if (state.wrong[index].has(label)) button.classList.add("is-wrong");
    button.addEventListener("click", () => guess(label, button));
    choices.appendChild(button);
  });
  if (state.solved.has(index) || state.seen.has(index)) showAnswer(state.solved.has(index));
  else answer.hidden = true;
  askBtn.disabled = state.solved.has(index) || state.seen.has(index);
  nextBtn.textContent = index === STATIONS.length - 1 ? "К записи на экскурсию" : "Дальше по тропе";
  updateProgress();
  if (scroll && window.matchMedia("(max-width: 979px)").matches) {
    document.getElementById("case").scrollIntoView({ behavior: reduceMotion ? "auto" : "smooth", block: "start" });
  }
}

function guess(label, button) {
  const index = state.index;
  const station = STATIONS[index];
  if (state.solved.has(index)) return;
  if (label === station.answer) {
    state.solved.add(index);
    button.classList.add("is-correct");
    hint.textContent = "";
    showAnswer(true);
    updateProgress();
    pins[index].classList.add("is-solved");
    [...choices.children].forEach((el) => { el.disabled = true; });
    askBtn.disabled = true;
    return;
  }
  state.wrong[index].add(label);
  button.disabled = true;
  button.classList.remove("is-shake");
  void button.offsetWidth;
  button.classList.add("is-wrong", "is-shake");
  hint.textContent = station.hint;
  if (state.wrong[index].size >= station.options.length - 1) showAnswer(false);
}

function showAnswer(correct) {
  const station = STATIONS[state.index];
  state.seen.add(state.index);
  answer.hidden = false;
  answer.classList.toggle("has-photo", Boolean(station.image));
  answer.replaceChildren();
  if (station.image) {
    const img = document.createElement("img");
    img.src = station.image;
    img.alt = station.alt;
    answer.appendChild(img);
  }
  const copy = document.createElement("div");
  const kicker = document.createElement("p");
  kicker.className = "answer-kicker";
  kicker.textContent = correct ? "Верно" : "Комментарий зоолога";
  const title = document.createElement("h3");
  title.textContent = station.answer;
  const text = document.createElement("p");
  text.textContent = station.text;
  const facts = document.createElement("ul");
  facts.className = "facts";
  station.facts.forEach((fact) => {
    const li = document.createElement("li");
    li.textContent = fact;
    facts.appendChild(li);
  });
  copy.append(kicker, title, text, facts);
  answer.appendChild(copy);
  askBtn.disabled = true;
  pins[state.index].classList.add("is-solved");
  updateProgress();
}

function updateProgress() {
  const done = new Set([...state.solved, ...state.seen]).size;
  document.getElementById("progress-label").textContent = `Разобрано следов: ${done} из 5`;
  document.getElementById("progress-fill").style.width = `${(done / 5) * 100}%`;
  document.getElementById("done").hidden = done < 5;
}

pins.forEach((pin) => {
  pin.addEventListener("click", () => renderStation(Number(pin.dataset.station), true));
});

askBtn.addEventListener("click", () => showAnswer(false));

nextBtn.addEventListener("click", () => {
  if (state.index === STATIONS.length - 1) {
    document.getElementById("signup").scrollIntoView({ behavior: reduceMotion ? "auto" : "smooth" });
    return;
  }
  renderStation(state.index + 1, true);
});

function gaitAndPrint(gaitMarks, printMarks, caption, printW, printH, rulerCm, px, printOffset) {
  const gait = plateShell(640, 180, gaitMarks);
  const close = plateShell(printW, printH, printMarks, ruler(18, printH - 46, rulerCm, px));
  return `<figure>${gait}<figcaption>${caption}<span class="scale-note">Верх — аллюр без масштаба. Крупный отпечаток с линейкой: 1 деление = 1 см.</span></figcaption>${close}</figure>`;
}

function renderDuels() {
  const foxGait = [5, 14, 23, 32, 41, 50].map((x) => stamp(foxPaw(), x, 12, 5.5, 90)).join("");
  const dogGait = [[6, 7, 18], [16, 14, -22], [24, 6, 28], [34, 13, -12], [44, 8, 16], [54, 14, -24]]
    .map(([x, y, rot]) => stamp(dogPaw(), x, y, 5.5, rot)).join("");
  document.getElementById("duel-0").innerHTML = [
    gaitAndPrint(foxGait, stamp(foxPaw(), 5.2, 6.2, 16, 0), "Лисица", 280, 230, 8, 16),
    gaitAndPrint(dogGait, stamp(dogPaw(), 5.4, 6.6, 16, 0), "Собака", 280, 240, 8, 16)
  ].join("");

  let hareGait = "";
  [[10, 8], [28, 8.3], [46, 7.8]].forEach(([x, y]) => {
    hareGait += stamp(hareHind(), x - 2.2, y, 4.2, 6);
    hareGait += stamp(hareHind(), x + 2.4, y + 0.4, 4.2, -4);
    hareGait += stamp(hareFront(), x - 0.3, y + 8.4, 4.2, 0);
    hareGait += stamp(hareFront(), x + 1.2, y + 10.8, 4.2, 0);
  });
  let squirrelGait = "";
  [[8, 5], [20, 5.3], [32, 4.8], [44, 5.2]].forEach(([x, y]) => {
    squirrelGait += stamp(squirrelHind(), x - 1.3, y, 6, 4);
    squirrelGait += stamp(squirrelHind(), x + 1.3, y + 0.2, 6, -4);
    squirrelGait += stamp(squirrelFront(), x - 0.7, y + 3.6, 6, 0);
    squirrelGait += stamp(squirrelFront(), x + 0.7, y + 3.6, 6, 0);
  });
  document.getElementById("duel-1").innerHTML = [
    gaitAndPrint(hareGait, stamp(hareHind(), 6, 9.2, 10, 0), "Заяц-беляк", 300, 280, 16, 10),
    gaitAndPrint(squirrelGait, stamp(squirrelHind(), 5.2, 6.4, 16, 0), "Белка", 280, 230, 8, 16)
  ].join("");

  let crow = "";
  [4, 10, 16, 22, 28].forEach((x, i) => {
    crow += stamp(birdToes(4.4, true), x, 8, 7, 80 + (i % 2 ? 8 : -6));
  });
  let magpie = "";
  [6, 16, 26].forEach((x) => {
    magpie += stamp(birdToes(3.1, false), x - 1.3, 7.2, 8, 86);
    magpie += stamp(birdToes(3.1, false), x + 1.3, 7.6, 8, 94);
  });
  document.getElementById("duel-2").innerHTML = [
    gaitAndPrint(crow, stamp(birdToes(4.6, true), 6.5, 6.4, 14, 0), "Ворона", 280, 250, 10, 14),
    gaitAndPrint(magpie, stamp(birdToes(3.2, false), 5.2, 6.2, 16, -8) + stamp(birdToes(3.2, false), 9.4, 6.6, 16, 8), "Сорока", 320, 250, 10, 16)
  ].join("");
}

function setupTabs() {
  const tabs = [...document.querySelectorAll(".tab")];
  const panels = [...document.querySelectorAll(".tab-panel")];
  function activate(index) {
    tabs.forEach((tab, i) => {
      const on = i === index;
      tab.classList.toggle("is-active", on);
      tab.setAttribute("aria-selected", on ? "true" : "false");
      tab.tabIndex = on ? 0 : -1;
      panels[i].classList.toggle("is-active", on);
      panels[i].hidden = !on;
    });
  }
  tabs.forEach((tab, i) => {
    tab.addEventListener("click", () => activate(i));
    tab.addEventListener("keydown", (event) => {
      if (event.key !== "ArrowRight" && event.key !== "ArrowLeft") return;
      event.preventDefault();
      const next = event.key === "ArrowRight" ? (i + 1) % tabs.length : (i + tabs.length - 1) % tabs.length;
      activate(next);
      tabs[next].focus();
    });
  });
}

function setupPack() {
  const buttons = [...document.querySelectorAll("#pack-list button")];
  const count = document.getElementById("pack-count");
  function paint() {
    const on = buttons.filter((button) => button.getAttribute("aria-pressed") === "true").length;
    count.textContent = on === buttons.length
      ? "Рюкзак собран. Можно писать на биостанцию."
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

function buildLetter() {
  const date = document.getElementById("date").value;
  const adults = readCount("adults");
  const children = readCount("children");
  const nick = document.getElementById("nick").value.replace(/[\r\n\t]+/g, " ").trim().slice(0, 40);
  const tea = document.getElementById("want-tea").checked;
  const lunch = document.getElementById("want-lunch").checked;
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
    `Обед из русской печи (900 ₽): ${lunch ? "да" : "не бронируем"}`,
    "",
    "ФИО и номер машины не указываю.",
    "",
    nick || "Участник"
  ];
  if (children > 0) {
    lines.splice(8, 0, "Дети от 7 лет и умеют ходить на лыжах.");
  }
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

function setupForm() {
  const form = document.getElementById("booking");
  const letter = document.getElementById("letter");
  const send = document.getElementById("send-mail");
  const copyBtn = document.getElementById("copy-mail");
  const status = document.getElementById("form-status");
  const paint = () => { letter.textContent = buildLetter(); };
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
renderDuels();
setupTabs();
setupPack();
setupForm();
renderStation(0, false);
