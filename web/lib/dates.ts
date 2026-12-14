const MONTHS = ["jan", "fev|feb", "mar", "avr|apr", "mai|may", "juin|jun", "juil|jul", "aou|aug", "sep", "oct", "nov", "dec"];

const pad = (value: number) => String(value).padStart(2, "0");

export const isoOf = (date: Date) => `${date.getUTCFullYear()}-${pad(date.getUTCMonth() + 1)}-${pad(date.getUTCDate())}`;

function build(year: number, month: number, day: number) {
  const date = new Date(Date.UTC(year, month - 1, day));
  const valid = date.getUTCFullYear() === year && date.getUTCMonth() === month - 1 && date.getUTCDate() === day;
  return valid ? date : null;
}

export function parseIso(value: string) {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value);
  return match ? build(Number(match[1]), Number(match[2]), Number(match[3])) : null;
}

export function todayIso() {
  const now = new Date();
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
}

export function addDays(value: string, amount: number) {
  const date = parseIso(value) ?? new Date();
  date.setUTCDate(date.getUTCDate() + amount);
  return isoOf(date);
}

export function addMonths(value: string, amount: number) {
  const date = parseIso(value) ?? new Date();
  const day = date.getUTCDate();
  date.setUTCDate(1);
  date.setUTCMonth(date.getUTCMonth() + amount);
  const last = new Date(Date.UTC(date.getUTCFullYear(), date.getUTCMonth() + 1, 0)).getUTCDate();
  date.setUTCDate(Math.min(day, last));
  return isoOf(date);
}

export const weekday = (value: string) => ((parseIso(value)?.getUTCDay() ?? 0) + 6) % 7;

export function monthGrid(value: string) {
  const first = `${value.slice(0, 7)}-01`;
  const start = addDays(first, -weekday(first));
  return Array.from({ length: 6 }, (_, week) => Array.from({ length: 7 }, (_, day) => addDays(start, week * 7 + day)));
}

export function guessIso(value: string) {
  const text = value
    .trim()
    .toLowerCase()
    .normalize("NFKD")
    .replace(/\p{M}/gu, "");
  if (parseIso(text)) return text;
  const numeric = /^(\d{1,2})\s*[-/.]\s*(\d{1,2})\s*[-/.]\s*(\d{4}|\d{2})$/.exec(text);
  const named = /^(\d{1,2})\s*(?:er|st|nd|rd|th)?[\s\-/.,]*([a-z]{3,9})[\s\-/.,]*(\d{4}|\d{2})$/.exec(text);
  const match = numeric ?? named;
  if (!match) return null;
  const month = numeric ? Number(match[2]) : MONTHS.findIndex((names) => new RegExp(`^(${names})`).test(match[2])) + 1;
  const year = Number(match[3].length === 2 ? `20${match[3]}` : match[3]);
  const date = build(year, month, Number(match[1]));
  return date ? isoOf(date) : null;
}
