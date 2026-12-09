const fs = require("fs");
const path = require("path");

const SOURCE = "https://www.craneland.ru/?page_id=8364";
const pagePath = path.join(__dirname, "..", "index.html");

function decode(html) {
  return html
    .replace(/<[^>]+>/g, " ")
    .replace(/&#8230;|&#x2026;|&hellip;/gi, "…")
    .replace(/&nbsp;|&#160;/gi, " ")
    .replace(/&amp;/gi, "&")
    .replace(/&quot;|&#34;/gi, "\"")
    .replace(/&#171;|&laquo;/gi, "«")
    .replace(/&#187;|&raquo;/gi, "»")
    .replace(/&#(\d+);/g, (_, code) => String.fromCharCode(Number(code)))
    .replace(/&[a-z]+;/gi, " ")
    .replace(/\s+/g, " ")
    .trim();
}

function escapeHtml(value) {
  return value
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}

function cleanBooked(raw) {
  const text = raw
    .replace(/[,\s]*…+\s*\.?\s*$/u, "")
    .replace(/^…+\s*\.?\s*$/u, "")
    .replace(/[,\s]+$/g, "")
    .replace(/\s+\.$/, "")
    .trim();
  if (!text || text === "." || text === "…") return "Пока никого";
  return text;
}

function readDays(html) {
  const paragraphs = html.match(/<p\b[^>]*>[\s\S]*?<\/p>/gi) || [];
  const days = new Map();
  for (const paragraph of paragraphs) {
    const dayMatch = paragraph.match(/<strong>\s*(\d+)\s+января\s*<\/strong>/i);
    if (!dayMatch || !/Записан/i.test(paragraph)) continue;
    const day = Number(dayMatch[1]);
    if (day < 3 || day > 9) continue;
    const afterLabel = paragraph.split(/Записаны:\s*<\/span>/i)[1] || "";
    const bookedHtml = afterLabel.split(/<strong\b/i)[0] || "";
    const booked = cleanBooked(decode(bookedHtml));
    const plain = decode(paragraph);
    const lunchClosed = /с\s+обедом\s+закрыт/i.test(plain);
    let status = "Запись открыта";
    let statusClass = "seat-open";
    if (lunchClosed) {
      const statusMatch = plain.match(/Запись\s+с\s+обедом\s+закрыта.*/i);
      status = statusMatch ? statusMatch[0].trim() : "Запись с обедом закрыта.";
      statusClass = "seat-limited";
    } else if (booked === "Пока никого") {
      status = "Запись открыта, свободно";
    }
    days.set(day, {
      day,
      booked,
      status,
      statusClass,
      lunch: lunchClosed ? "closed" : "open"
    });
  }
  for (let day = 3; day <= 9; day += 1) {
    if (!days.has(day)) throw new Error(`На странице заказника нет записи на ${day} января`);
  }
  return days;
}

function formatStamp(date) {
  const formatted = new Intl.DateTimeFormat("ru-RU", {
    timeZone: "Europe/Moscow",
    day: "numeric",
    month: "long",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit"
  }).format(date);
  return `Обновлено ${formatted} мск`;
}

function applyStamp(html, label) {
  const next = html.replace(
    /(<p class="seat-updated">)[\s\S]*?(<\/p>)/,
    `$1${escapeHtml(label)}$2`
  );
  if (!/<p class="seat-updated">/.test(html)) throw new Error("На странице нет подписи с датой обновления");
  return next;
}

function applyDays(html, days) {
  let next = html;
  for (const seat of days.values()) {
    const row = new RegExp(
      `(<tr data-date="${seat.day} января 2027, [^"]*" data-lunch=")(open|closed)(">` +
      `\\s*<th[\\s\\S]*?</th>\\s*<td\\b[^>]*>)[\\s\\S]*?(</td>\\s*<td\\b[^>]*>)[\\s\\S]*?(</td>)`
    );
    if (!row.test(next)) throw new Error(`В таблице нет строки ${seat.day} января`);
    next = next.replace(row, (_, start, _lunch, mid, between, end) =>
      `${start}${seat.lunch}${mid}${escapeHtml(seat.booked)}${between}` +
      `<span class="${seat.statusClass}">${escapeHtml(seat.status)}</span>${end}`
    );
  }
  return next;
}

async function main() {
  const response = await fetch(SOURCE, { redirect: "follow" });
  if (!response.ok) throw new Error(`Страница заказника ответила ${response.status}`);
  const days = readDays(await response.text());
  const current = fs.readFileSync(pagePath, "utf8");
  const updated = applyStamp(applyDays(current, days), formatStamp(new Date()));
  if (updated === current) {
    console.log("Список мест не изменился.");
    return;
  }
  fs.writeFileSync(pagePath, updated);
  for (const seat of days.values()) {
    console.log(`${seat.day}: ${seat.lunch} | ${seat.booked} | ${seat.status}`);
  }
}

main().catch((error) => {
  console.error(error.message);
  process.exit(1);
});
