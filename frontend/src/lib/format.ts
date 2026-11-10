const rupees = new Intl.NumberFormat("en-IN", {
  style: "currency",
  currency: "INR",
  maximumFractionDigits: 2,
  minimumFractionDigits: 0,
});

/** Paise (integer) → "₹2,50,000". Money is always integer paise in the API (ADR 0009). */
export function formatPaise(paise: number | null | undefined): string {
  if (paise === null || paise === undefined) return "—";
  return rupees.format(paise / 100);
}

/** "2,50,000" or "250000.50" → paise. Returns null for blank or invalid input. */
export function rupeesToPaise(value: string): number | null {
  const cleaned = value.replace(/[,\s₹]/g, "");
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

/** wa.me link with a prefilled message. Phone numbers are stored in E.164 (+91...). */
export function whatsappLink(phone: string, message: string): string {
  return `https://wa.me/${phone.replace(/\D/g, "")}?text=${encodeURIComponent(message)}`;
}

const dateTimeIst = new Intl.DateTimeFormat("en-IN", {
  timeZone: "Asia/Kolkata",
  day: "numeric",
  month: "short",
  hour: "numeric",
  minute: "2-digit",
});

/** UTC timestamp → "9 Nov, 4:30 pm" in IST (dates are stored in UTC and shown in IST). */
export function formatDateTime(iso: string | null | undefined): string {
  return iso ? dateTimeIst.format(new Date(iso)) : "—";
}

/** "2026-11-09T16:30" (datetime-local input, read as IST) → UTC ISO string. */
export function istLocalToUtc(local: string): string | null {
  if (!local) return null;
  return new Date(`${local}:00+05:30`).toISOString();
}

/** UTC ISO → "YYYY-MM-DDTHH:mm" in IST for a datetime-local input. */
export function utcToIstLocal(iso: string | null | undefined): string {
  if (!iso) return "";
  const shifted = new Date(new Date(iso).getTime() + 330 * 60_000);
  return shifted.toISOString().slice(0, 16);
}
