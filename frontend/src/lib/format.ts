import { currentRegion } from "@/lib/region";

const moneyFormats = new Map<string, Intl.NumberFormat>();

function moneyFormat(fraction: boolean): Intl.NumberFormat {
  const { locale, currency } = currentRegion();
  const key = `${locale}:${currency}:${fraction}`;
  let fmt = moneyFormats.get(key);
  if (!fmt) {
    // Whole amounts drop the decimals ("₹2,50,000"); any paise show both digits ("₹25,000.50").
    fmt = new Intl.NumberFormat(locale, {
      style: "currency",
      currency,
      maximumFractionDigits: fraction ? 2 : 0,
      minimumFractionDigits: fraction ? 2 : 0,
    });
    moneyFormats.set(key, fmt);
  }
  return fmt;
}

/**
 * Minor units (integer) → "₹2,50,000" or "$2,500" in the studio's currency. Money is always integer
 * minor units in the API (ADR 0009): the `*_paise` fields hold paise for INR and cents for USD.
 */
export function formatPaise(paise: number | null | undefined): string {
  if (paise === null || paise === undefined) return "—";
  return moneyFormat(paise % 100 !== 0).format(paise / 100);
}

/** "2,50,000", "$2,500.50" or "250000.50" → minor units. Returns null for blank or invalid input. */
export function rupeesToPaise(value: string): number | null {
  const cleaned = value.replace(/[,\s₹$]/g, "");
  if (cleaned === "") return null;
  if (!/^\d+(\.\d{1,2})?$/.test(cleaned)) return null;
  const [whole, fraction = ""] = cleaned.split(".");
  return Number(whole) * 100 + Number(fraction.padEnd(2, "0"));
}

export function paiseToRupeesInput(paise: number | null | undefined): string {
  if (paise === null || paise === undefined) return "";
  return paise % 100 === 0 ? String(paise / 100) : (paise / 100).toFixed(2);
}

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const WEEKDAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];

/** Dates from the API are "YYYY-MM-DD" calendar dates; parse them without timezone shifts. */
export function parseDate(iso: string): { year: number; month: number; day: number } {
  const [year, month, day] = iso.slice(0, 10).split("-").map(Number);
  return { year, month, day };
}

export function formatDate(iso: string | null | undefined): string {
  if (!iso) return "—";
  const { year, month, day } = parseDate(iso);
  return `${day} ${MONTHS[month - 1]} ${year}`;
}

export function formatShortDate(iso: string): { day: string; month: string; weekday: string; year: string } {
  const { year, month, day } = parseDate(iso);
  const weekday = WEEKDAYS[new Date(Date.UTC(year, month - 1, day)).getUTCDay()];
  return { day: String(day), month: MONTHS[month - 1], weekday, year: String(year) };
}

export function formatTime(value: string | null | undefined): string {
  if (!value) return "";
  const [h, m] = value.split(":").map(Number);
  const suffix = h >= 12 ? "pm" : "am";
  const hour = h % 12 === 0 ? 12 : h % 12;
  return m === 0 ? `${hour} ${suffix}` : `${hour}:${String(m).padStart(2, "0")} ${suffix}`;
}

export function toIsoDate(date: Date): string {
  const y = date.getFullYear();
  const m = String(date.getMonth() + 1).padStart(2, "0");
  const d = String(date.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

/** wa.me link with a prefilled message. Phone numbers are stored in E.164 (+91…, +1…). */
export function whatsappLink(phone: string, message: string): string {
  return `https://wa.me/${phone.replace(/\D/g, "")}?text=${encodeURIComponent(message)}`;
}

const dateTimeFormats = new Map<string, Intl.DateTimeFormat>();

function dateTimeFormat(): Intl.DateTimeFormat {
  const { locale, timeZone } = currentRegion();
  const key = `${locale}:${timeZone}`;
  let fmt = dateTimeFormats.get(key);
  if (!fmt) {
    fmt = new Intl.DateTimeFormat(locale, {
      timeZone,
      day: "numeric",
      month: "short",
      hour: "numeric",
      minute: "2-digit",
    });
    dateTimeFormats.set(key, fmt);
  }
  return fmt;
}

/** UTC timestamp → "9 Nov, 4:30 pm" in the studio's time zone (dates are stored in UTC). */
export function formatDateTime(iso: string | null | undefined): string {
  return iso ? dateTimeFormat().format(new Date(iso)) : "—";
}

/** Minutes the time zone is ahead of UTC at that instant (330 for IST, -300 for New York in winter). */
export function zoneOffsetMinutes(timeZone: string, at: Date): number {
  const parts = new Intl.DateTimeFormat("en-US", {
    timeZone,
    hourCycle: "h23",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  }).formatToParts(at);
  const get = (type: string) => Number(parts.find((p) => p.type === type)?.value);
  const asUtc = Date.UTC(
    get("year"),
    get("month") - 1,
    get("day"),
    get("hour"),
    get("minute"),
    get("second"),
  );
  return Math.round((asUtc - Math.floor(at.getTime() / 1000) * 1000) / 60_000);
}

/** "2026-11-09T16:30" (datetime-local input, in the studio's time zone) → UTC ISO string. */
export function istLocalToUtc(local: string, timeZone = currentRegion().timeZone): string | null {
  if (!local) return null;
  const asUtc = new Date(`${local}:00Z`);
  // Two passes so a time next to a daylight-saving change lands on the right offset.
  let offset = zoneOffsetMinutes(timeZone, asUtc);
  offset = zoneOffsetMinutes(timeZone, new Date(asUtc.getTime() - offset * 60_000));
  return new Date(asUtc.getTime() - offset * 60_000).toISOString();
}

/** UTC ISO → "YYYY-MM-DDTHH:mm" in the studio's time zone, for a datetime-local input. */
export function utcToIstLocal(iso: string | null | undefined, timeZone = currentRegion().timeZone): string {
  if (!iso) return "";
  const at = new Date(iso);
  const shifted = new Date(at.getTime() + zoneOffsetMinutes(timeZone, at) * 60_000);
  return shifted.toISOString().slice(0, 16);
}

/** Normalizes user-entered record names and titles for display. */
export function formatDisplayName(value: string): string {
  return value
    .trim()
    .replace(/\s+/gu, " ")
    .toLocaleLowerCase("en-IN")
    .replace(
      /(^|[^\p{L}\p{M}\p{N}])(\p{L})/gu,
      (_, boundary: string, firstLetter: string) => boundary + firstLetter.toLocaleUpperCase("en-IN"),
    );
}
