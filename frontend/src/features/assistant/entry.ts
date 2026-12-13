import type { components } from "@/lib/api/schema";

export type AssistantRecord = components["schemas"]["AssistantRecord"];

const starters = {
  dashboard: "Show pending deliverables",
  bookings: "What bookings are coming up?",
  calendar: "What bookings are coming up?",
  clients: "How many clients do I have?",
  leads: "Show recent leads",
  tasks: "List open tasks",
  billing: "Show overdue balances",
  booking: "Summarize this booking",
  client: "Summarize this client",
  invoice: "Summarize this invoice",
} as const;

export type AssistantEntry = {
  area: keyof typeof starters;
  record?: AssistantRecord;
};

export function assistantEntryForPath(pathname: string): AssistantEntry | undefined {
  const detail = pathname.match(/^\/(bookings|clients|billing\/invoices)\/([0-9a-f-]{36})\/?$/i);
  if (detail) {
    const kind = detail[1] === "bookings" ? "booking" : detail[1] === "clients" ? "client" : "invoice";
    return { area: kind, record: { kind, id: detail[2] } };
  }
  const area = pathname.slice(1);
  switch (area) {
    case "dashboard":
    case "bookings":
    case "calendar":
    case "clients":
    case "leads":
    case "tasks":
    case "billing":
      return { area };
    case "billing/invoices":
      return { area: "billing" };
    default:
      return undefined;
  }
}

export function assistantEntryHref(entry?: AssistantEntry) {
  if (!entry) return "/assistant";
  const query = new URLSearchParams({ from: entry.area });
  if (entry.record) query.set("record", entry.record.id);
  return `/assistant?${query}`;
}

export function parseAssistantEntry(
  from: string | string[] | undefined,
  record: string | string[] | undefined,
) {
  if (typeof from !== "string" || !Object.hasOwn(starters, from)) return undefined;
  const area = from as AssistantEntry["area"];
  if (area === "booking" || area === "client" || area === "invoice") {
    if (typeof record !== "string" || !/^[\da-f]{8}(?:-[\da-f]{4}){3}-[\da-f]{12}$/i.test(record))
      return undefined;
    return { prompt: starters[area], record: { kind: area, id: record } } as const;
  }
  return { prompt: starters[area], record: undefined };
}
