import type { OcrLine, Scan } from "./api";

export type FieldKey = "vendor" | "date" | "total";

export type Rect = { x0: number; y0: number; x1: number; y1: number };

export type LocatedField = { key: FieldKey; value: string; rect: Rect };

type Piece = Rect & { text: string; height: number; middle: number };

type Hit = { pieces: Piece[]; rect: Rect; exact: boolean };

const fold = (text: string) => text.normalize("NFKD").replace(/\p{M}/gu, "").toUpperCase();

const compact = (text: string) => fold(text).replace(/[^\p{L}\p{N}]/gu, "");

const runs = (text: string) => (fold(text).match(/\p{N}+|\p{L}+/gu) ?? []).join("|");

const words = (text: string) => fold(text).replace(/\./g, "").replace(/-/g, " ");

const STRONG_TOTAL = /\bNET\b|\bTTC\b|\bPAYER\b|\bGRAND TOTAL\b|\bTOTAL DUE\b|\bAMOUNT DUE\b/;
const PLAIN_TOTAL = /\bTOTAL\b/;
const NOT_TOTAL = /\b(HT|TVA|SOUS|SUB ?TOTAL|BRUT|CASH|ESPECES?|RENDU|MONNAIE|CHANGE|REMISE|DISCOUNT|QTE|QTY|TAXE?)\b/;
const OTHER_DATE = /\b(ECHEANCE|VALIDITE|LIVRAISON|EXPIRATION)\b/;

const union = (rects: Rect[]): Rect => ({
  x0: Math.min(...rects.map((r) => r.x0)),
  y0: Math.min(...rects.map((r) => r.y0)),
  x1: Math.max(...rects.map((r) => r.x1)),
  y1: Math.max(...rects.map((r) => r.y1)),
});

function toPieces(lines: OcrLine[]): Piece[] {
  return lines
    .filter((line) => line.box?.length && compact(line.text))
    .map((line) => {
      const xs = line.box.map((point) => point[0]);
      const ys = line.box.map((point) => point[1]);
      const rect = { x0: Math.min(...xs), y0: Math.min(...ys), x1: Math.max(...xs), y1: Math.max(...ys) };
      return { ...rect, text: line.text, height: Math.max(rect.y1 - rect.y0, 1), middle: (rect.y0 + rect.y1) / 2 };
    })
    .sort((a, b) => a.y0 - b.y0 || a.x0 - b.x0);
}

const sameRow = (a: Piece, b: Piece) => Math.abs(a.middle - b.middle) <= 0.5 * Math.min(a.height, b.height);

function toRows(pieces: Piece[]) {
  const rows: Piece[][] = [];
  for (const piece of pieces) {
    const row = rows.at(-1);
    if (row && sameRow(row[row.length - 1], piece)) row.push(piece);
    else rows.push([piece]);
  }
  return rows.map((row) => row.sort((a, b) => a.x0 - b.x0));
}

function continues(neighbour: string, edge: string) {
  if (/\p{N}/u.test(edge)) return /\p{N}/u.test(neighbour);
  return /\p{L}/u.test(neighbour);
}

function matchSequence(sequence: Piece[], value: string, strictRuns: boolean): Hit | null {
  const needle = compact(value);
  const chars: { char: string; piece: number; at: number }[] = [];
  const originals = sequence.map((piece) => Array.from(fold(piece.text)));
  originals.forEach((original, piece) =>
    original.forEach((char, at) => {
      if (/[\p{L}\p{N}]/u.test(char)) chars.push({ char, piece, at });
    }),
  );
  const haystack = chars.map((c) => c.char).join("");
  for (let start = haystack.indexOf(needle); start !== -1; start = haystack.indexOf(needle, start + 1)) {
    const first = chars[start];
    const last = chars[start + needle.length - 1];
    if (!first || !last) continue;
    const before = originals[first.piece][first.at - 1] ?? "";
    const after = originals[last.piece][last.at + 1] ?? "";
    if (continues(before, first.char) || continues(after, last.char)) continue;
    const pieces = sequence.slice(first.piece, last.piece + 1);
    const segment = pieces
      .map((_, i) => {
        const index = first.piece + i;
        const from = index === first.piece ? first.at : 0;
        const to = index === last.piece ? last.at + 1 : originals[index].length;
        return originals[index].slice(from, to).join("");
      })
      .join(" ");
    if (strictRuns && runs(segment) !== runs(value)) continue;
    return { pieces, rect: union(pieces), exact: haystack === needle };
  }
  return null;
}

function findText(pieces: Piece[], rows: Piece[][], value: string, strictRuns: boolean): Hit[] {
  if (compact(value).length < 2) return [];
  const single = pieces.map((piece) => matchSequence([piece], value, strictRuns)).filter((hit) => hit !== null);
  if (single.length) return single;
  return rows.map((row) => matchSequence(row, value, strictRuns)).filter((hit) => hit !== null);
}

function findVendor(pieces: Piece[], rows: Piece[][], value: string): Rect | null {
  const whole = findText(pieces, rows, value, false).sort(
    (a, b) => Number(b.exact) - Number(a.exact) || a.rect.y0 - b.rect.y0,
  );
  if (whole.length) return whole[0].rect;
  const parts = value.trim().split(/\s+/);
  for (let split = parts.length - 1; split > 0; split -= 1) {
    const heads = findText(pieces, rows, parts.slice(0, split).join(" "), false);
    const tails = findText(pieces, rows, parts.slice(split).join(" "), false);
    for (const head of heads) {
      const tail = tails.find((candidate) => {
        const height = Math.max(head.rect.y1 - head.rect.y0, candidate.rect.y1 - candidate.rect.y0);
        return (
          candidate.rect.y0 > head.rect.y0 &&
          candidate.rect.y0 - head.rect.y1 <= 1.5 * height &&
          Math.min(head.rect.x1, candidate.rect.x1) > Math.max(head.rect.x0, candidate.rect.x0)
        );
      });
      if (tail) return union([head.rect, tail.rect]);
    }
  }
  return null;
}

function findDate(pieces: Piece[], rows: Piece[][], value: string): Rect | null {
  const score = (hit: Hit) => {
    const context = words(
      pieces
        .filter((piece) => hit.pieces.some((own) => sameRow(own, piece)))
        .map((piece) => piece.text)
        .join(" "),
    );
    return (/\bDATE\b/.test(context) ? 2 : 0) - (OTHER_DATE.test(context) ? 3 : 0);
  };
  const hits = findText(pieces, rows, value, true).sort((a, b) => score(b) - score(a) || a.rect.y0 - b.rect.y0);
  return hits[0]?.rect ?? null;
}

export function parseAmount(raw: string) {
  const text = raw.replace(/[^\d.,\s]/g, "").trim();
  const grouped = /\d \d{3}/.test(text);
  const digits = text.replace(/\s/g, "");
  if (!/\d/.test(digits)) return null;
  const marks = digits.match(/[.,]/g) ?? [];
  const last = Math.max(digits.lastIndexOf("."), digits.lastIndexOf(","));
  const tail = last === -1 ? 0 : digits.length - last - 1;
  const mixed = digits.includes(".") && digits.includes(",");
  const decimal = last !== -1 && (mixed || (marks.length === 1 && (tail !== 3 || grouped)));
  const whole = (decimal ? digits.slice(0, last) : digits).replace(/[.,]/g, "");
  const number = Number(decimal ? `${whole}.${digits.slice(last + 1)}` : whole);
  return Number.isFinite(number) ? Math.round(number * 100) / 100 : null;
}

const AMOUNT = /(?<![\d.,])(?:\d{1,3}(?:[ .,]\d{3})+|\d+)(?:[.,]\d{1,3})?(?!\d|[.,]\d)/g;

const amountsIn = (text: string) =>
  [text, text.replace(/(\d) (?=\d)/g, "$1|")].flatMap((variant) => variant.match(AMOUNT) ?? []);

function keywordScore(text: string) {
  const folded = words(text);
  if (NOT_TOTAL.test(folded)) return -3;
  if (STRONG_TOTAL.test(folded)) return 3;
  return PLAIN_TOTAL.test(folded) ? 2 : 0;
}

function totalContext(pieces: Piece[], hit: Piece) {
  const own = keywordScore(hit.text);
  if (own !== 0) return own * 2;
  const beside = pieces
    .filter((piece) => piece !== hit && sameRow(piece, hit) && piece.x0 < hit.x0)
    .map((piece) => keywordScore(piece.text));
  if (beside.some((score) => score < 0)) return -3;
  const best = Math.max(0, ...beside);
  if (best > 0) return best;
  const header = pieces.some(
    (piece) =>
      piece.middle < hit.middle - 0.6 * hit.height &&
      hit.middle - piece.middle <= 2.5 * hit.height &&
      Math.min(piece.x1, hit.x1) > Math.max(piece.x0, hit.x0) &&
      keywordScore(piece.text) > 0,
  );
  return header ? 1 : 0;
}

function findTotal(pieces: Piece[], value: string): Rect | null {
  const target = parseAmount(value);
  if (target === null) return null;
  const hits = pieces.filter((piece) => amountsIn(piece.text).some((token) => parseAmount(token) === target));
  if (hits.length < 2) return hits[0] ?? null;
  const scored = hits
    .map((hit) => ({ hit, score: totalContext(pieces, hit) }))
    .sort((a, b) => b.score - a.score || b.hit.y0 - a.hit.y0);
  return scored[0].score > 0 ? scored[0].hit : null;
}

export function locateFields(fields: Scan["fields"], lines: OcrLine[]): LocatedField[] {
  if (!fields) return [];
  const pieces = toPieces(lines);
  const rows = toRows(pieces);
  const found: LocatedField[] = [];
  const add = (key: FieldKey, locate: (value: string) => Rect | null) => {
    const value = fields[key];
    const match = value ? locate(value) : null;
    if (value && match) found.push({ key, value, rect: { x0: match.x0, y0: match.y0, x1: match.x1, y1: match.y1 } });
  };
  add("vendor", (value) => findVendor(pieces, rows, value));
  add("date", (value) => findDate(pieces, rows, value));
  add("total", (value) => findTotal(pieces, value));
  return found;
}
