const amount = new Intl.NumberFormat("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const compact = new Intl.NumberFormat("en-US", { notation: "compact", maximumFractionDigits: 1 });
const day = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
const monthShort = new Intl.DateTimeFormat("en-GB", { month: "short", year: "2-digit", timeZone: "UTC" });
const monthLong = new Intl.DateTimeFormat("en-GB", { month: "long", year: "numeric", timeZone: "UTC" });

export const formatAmount = (value: number) => amount.format(value);
export const formatMoney = (value: number, currency: string) => `${amount.format(value)} ${currency}`;
export const formatCompact = (value: number) => compact.format(value);

export function formatDate(value: string) {
  const match = /^(\d{4})-(\d{2})-(\d{2})/.exec(value);
  if (!match) return value;
  return day.format(Date.UTC(Number(match[1]), Number(match[2]) - 1, Number(match[3])));
}

export function formatMonth(value: string, long = false) {
  const [year, month] = value.split("-").map(Number);
  if (!year || !month) return value;
  return (long ? monthLong : monthShort).format(Date.UTC(year, month - 1, 1));
}
