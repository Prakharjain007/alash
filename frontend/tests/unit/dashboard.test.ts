import { describe, expect, it } from "vitest";

import {
  daysBetween,
  relativeDay,
  openTasksByUrgency,
  taskUrgency,
  unpaidInvoices,
} from "@/features/dashboard/derive";
import type { S } from "@/features/studio-data";

function task(over: Partial<S["TaskOut"]>): S["TaskOut"] {
  return {
    id: "t",
    title: "Call",
    notes: null,
    due_at: null,
    done: false,
    overdue: false,
    remind: false,
    client_id: null,
    client_name: null,
    order_id: null,
    order_title: null,
    assignees: [],
    priority: "normal",
    ...over,
  };
}

function invoice(over: Partial<S["InvoiceSummary"]>): S["InvoiceSummary"] {
  return {
    id: "i",
    number: "INV-1",
    issue_date: "2026-10-01",
    due_date: null,
    client_id: "c",
    client_name: "Priya Sharma",
    order_id: null,
    total_paise: 100_000,
    credited_paise: 0,
    paid_paise: 0,
    status: "issued",
    payment_state: "unpaid",
    ...over,
  };
}

describe("dates", () => {
  it("counts calendar days across month ends", () => {
    expect(daysBetween("2026-11-30", "2026-12-02")).toBe(2);
    expect(relativeDay("2026-11-10", "2026-11-10")).toBe("Today");
    expect(relativeDay("2026-11-10", "2026-11-11")).toBe("Tomorrow");
    expect(relativeDay("2026-11-10", "2026-11-15")).toBe("In 5 days");
    expect(relativeDay("2026-11-10", "2026-11-07")).toBe("3 days ago");
  });
});

describe("openTasksByUrgency", () => {
  it("lists every open task: overdue first, then by due date, undated last", () => {
    const result = openTasksByUrgency([
      task({ id: "undated" }),
      task({ id: "later", due_at: "2026-12-30T06:00:00Z" }),
      task({ id: "done", due_at: "2026-11-11T06:00:00Z", done: true }),
      task({ id: "soon", due_at: "2026-11-12T06:00:00Z" }),
      task({ id: "late", due_at: "2026-11-01T06:00:00Z", overdue: true }),
    ]);
    expect(result.map((t) => t.id)).toEqual(["late", "soon", "later", "undated"]);
  });

  it("labels urgency", () => {
    const now = new Date("2026-11-10T06:00:00Z");
    expect(taskUrgency(task({ overdue: true, due_at: "2026-11-01T06:00:00Z" }), now)).toBe("overdue");
    expect(taskUrgency(task({ due_at: "2026-11-13T06:00:00Z" }), now)).toBe("soon");
    expect(taskUrgency(task({ due_at: "2026-12-30T06:00:00Z" }), now)).toBe("later");
    expect(taskUrgency(task({}), now)).toBe("none");
  });
});

describe("unpaidInvoices", () => {
  it("lists issued invoices with a balance, overdue first", () => {
    const result = unpaidInvoices(
      [
        invoice({ id: "paid", payment_state: "paid", paid_paise: 100_000 }),
        invoice({ id: "cancelled", status: "cancelled", payment_state: "cancelled" }),
        invoice({ id: "undated" }),
        invoice({ id: "due-later", due_date: "2026-12-01", payment_state: "partial", paid_paise: 40_000 }),
        invoice({ id: "overdue", due_date: "2026-11-01" }),
      ],
      "2026-11-10",
    );
    expect(result.map((i) => i.id)).toEqual(["overdue", "due-later", "undated"]);
    expect(result[0].overdue).toBe(true);
    expect(result[1].balancePaise).toBe(60_000);
  });
});
