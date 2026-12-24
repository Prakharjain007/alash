import { beforeEach, describe, expect, it } from "vitest";

import {
  applySaved,
  duplicateColumns,
  loadSaved,
  mappingProblem,
  storeSaved,
  toRequest,
  toSaved,
} from "@/features/imports/mapping";

describe("import mapping", () => {
  it("needs a client name for clients, and a name or mobile for bookings", () => {
    expect(mappingProblem("clients", { phone: 1 })).toMatch(/name/);
    expect(mappingProblem("clients", { full_name: 0 })).toBeNull();
    expect(mappingProblem("bookings", { total_amount: 3 })).toMatch(/name or mobile/);
    expect(mappingProblem("bookings", { phone: 1 })).toBeNull();
  });

  it("flags a column chosen twice", () => {
    expect(duplicateColumns({ full_name: 0, phone: 0, email: 2, city: null })).toEqual([0]);
    expect(mappingProblem("clients", { full_name: 0, phone: 0 })).toMatch(/two fields/);
  });

  it("sends only the fields that are matched", () => {
    expect(JSON.parse(toRequest({ full_name: 0, city: null, phone: 2 }))).toEqual({ full_name: 0, phone: 2 });
  });

  it("remembers headings, so a reordered sheet still maps", () => {
    const saved = toSaved({ full_name: 1, phone: 0, city: null }, ["Mobile No", "Customer"]);
    expect(saved).toEqual({ full_name: "Customer", phone: "Mobile No" });
    const next = applySaved(
      { full_name: 0, phone: null },
      saved,
      ["Customer", "Extra", "Mobile No"],
      ["full_name", "phone"],
    );
    expect(next).toEqual({ full_name: 0, phone: 2 });
  });

  it("lets a remembered choice win over the guess, and frees the column the guess had", () => {
    const next = applySaved(
      { full_name: 0, city: 1 },
      { full_name: "Place" },
      ["Name", "Place"],
      ["full_name", "city"],
    );
    expect(next).toEqual({ full_name: 1, city: null });
  });

  it("ignores a remembered heading that is gone", () => {
    const next = applySaved({ full_name: 0 }, { full_name: "Old heading" }, ["Name"], ["full_name"]);
    expect(next).toEqual({ full_name: 0 });
  });

  describe("storage", () => {
    beforeEach(() => window.localStorage.clear());
    it("keeps a mapping per studio and mode", () => {
      storeSaved("s1", "bookings", { full_name: "Name" });
      expect(loadSaved("s1", "bookings")).toEqual({ full_name: "Name" });
      expect(loadSaved("s2", "bookings")).toBeNull();
      expect(loadSaved("s1", "clients")).toBeNull();
    });
  });
});
