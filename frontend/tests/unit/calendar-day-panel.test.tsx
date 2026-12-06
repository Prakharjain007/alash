import { fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";

import CalendarPage from "@/app/(studio)/calendar/page";

const fixture = vi.hoisted(() => {
  const date = "2026-12-12";
  const entries = [
    ["first", "Ceremony", "Sharma Wedding", "Asha Sharma", "Rose Hall", "09:00:00"],
    ["second", "Reception", "Patel Wedding", "Mira Patel", "Lotus Hall", "18:00:00"],
  ].map(([id, name, title, client, venue, time]) => ({
    function_id: `${id}-event`,
    order_id: id,
    function_name: name,
    order_title: title,
    client_name: client,
    event_date: date,
    start_time: time,
    end_time: null,
    venue,
    crew: [],
    staff: [],
    tentative: false,
  }));
  entries.push({
    ...entries[0],
    function_id: "single-event",
    order_id: "single",
    event_date: "2026-12-14",
    function_name: "Solo ceremony",
  });
  return { entries, canReadFinance: true };
});

vi.mock("@/features/auth/me-context", () => ({
  useCan: () => (capability: string) => capability === "finance.read" && fixture.canReadFinance,
}));
vi.mock("@/features/bookings/booking-edit-dialogs", () => ({
  BookingDetailsDialog: () => null,
  ContactsDialog: () => null,
}));
vi.mock("@/features/bookings/function-dialog", () => ({ FunctionDialog: () => null }));
vi.mock("@/features/studio-data", () => ({
  useCalendar: () => ({ data: fixture.entries }),
  useCalendarLayers: () => ({ data: { kinds: [], items: [] } }),
  useBooking: (id: string) => ({
    data: {
      id,
      status: id === "first" ? "confirmed" : "completed",
      functions: [{ id: `${id}-event`, event_date: fixture.entries[0].event_date }],
      client: { phone: "+919876543210" },
      contacts: [],
      total_amount_paise: 500_000,
      paid_paise: 400_000,
      balance_paise: 100_000,
    },
  }),
}));

afterEach(() => {
  vi.unstubAllGlobals();
  vi.useRealTimers();
  fixture.canReadFinance = true;
});

it("shows event summaries before opening one booking and keeps payment figures permission-gated", () => {
  vi.useFakeTimers();
  vi.setSystemTime(new Date(2026, 11, 12, 12));
  vi.stubGlobal("matchMedia", (query: string) => ({
    media: query,
    matches: true,
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
  }));
  const { rerender } = render(<CalendarPage />);
  expect(
    within(screen.getByRole("complementary", { name: "Day schedule" })).getByText("Select a date"),
  ).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: "13 Dec 2026" }));
  expect(
    within(screen.getByRole("complementary", { name: "Events for 13 Dec 2026" })).getByText(
      "Nothing scheduled",
    ),
  ).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: "Clear date" }));
  expect(screen.getByRole("complementary", { name: "Day schedule" })).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: "14 Dec 2026" }));
  const single = within(screen.getByRole("complementary", { name: "Events for 14 Dec 2026" }));
  expect(single.getByRole("article", { name: "Solo ceremony · Sharma Wedding" })).toBeVisible();
  expect(single.queryByRole("button", { name: "All events" })).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "12 Dec 2026" }));

  const panel = within(screen.getByRole("complementary", { name: "Events for 12 Dec 2026" }));
  expect(panel.queryByRole("article")).not.toBeInTheDocument();
  fireEvent.click(panel.getByRole("button", { name: /Ceremony.*Sharma Wedding/ }));
  const ceremony = within(panel.getByRole("article", { name: "Ceremony · Sharma Wedding" }));
  expect(ceremony.getByText("Asha Sharma")).toBeVisible();
  expect(ceremony.getByText("9 am")).toBeVisible();
  expect(ceremony.getByText("Rose Hall")).toBeVisible();
  expect(panel.getAllByRole("link", { name: "Open booking" })).toHaveLength(1);
  expect(panel.getByText("Balance")).toBeVisible();
  expect(ceremony.queryByText("+919876543210")).not.toBeInTheDocument();
  fireEvent.click(ceremony.getByRole("tab", { name: "Contacts" }));
  expect(ceremony.getByText("+919876543210")).toBeVisible();
  expect(ceremony.queryByText("Rose Hall")).not.toBeInTheDocument();
  fireEvent.click(ceremony.getByRole("tab", { name: "Crew & notes" }));
  expect(ceremony.getByText("None assigned")).toBeVisible();
  expect(ceremony.queryByText("+919876543210")).not.toBeInTheDocument();
  fireEvent.click(panel.getByRole("button", { name: "All events" }));
  expect(panel.queryByRole("article")).not.toBeInTheDocument();
  fireEvent.click(panel.getByRole("button", { name: /Reception.*Patel Wedding/ }));
  const reception = within(panel.getByRole("article", { name: "Reception · Patel Wedding" }));
  expect(reception.getByText("Mira Patel")).toBeVisible();
  expect(reception.getByText("6 pm")).toBeVisible();
  expect(reception.getByText("Lotus Hall")).toBeVisible();
  expect(reception.getByText("Completed")).toBeVisible();

  fixture.canReadFinance = false;
  rerender(<CalendarPage />);
  expect(panel.queryByText("Balance")).not.toBeInTheDocument();
  expect(panel.queryByRole("link", { name: "Payments" })).not.toBeInTheDocument();
});
