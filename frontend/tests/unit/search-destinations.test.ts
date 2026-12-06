import { expect, it } from "vitest";

import { findDestinations } from "@/features/search/destinations";

it("ranks relevant settings for natural queries and respects capabilities", () => {
  const owner = () => true;
  expect(findDestinations("where can I see my storage", owner)[0]?.href).toBe("/settings/drive#how");
  expect(findDestinations("settings", owner)[0]?.href).toBe("/settings");
  expect(findDestinations("enquiries", owner)[0]?.href).toBe("/leads");
  expect(findDestinations("invoices", () => false)).toEqual([]);
  expect(findDestinations("clients", owner)[0]?.href).toBe("/clients");
  expect(findDestinations("clients", () => false)).toEqual([]);
  expect(findDestinations("drive", owner)[0]?.href).toBe("/settings/drive#connection");
  expect(findDestinations("terms and conditions", owner)[0]?.href).toBe("/settings/billing#terms-library");
  expect(findDestinations("studio page", owner)[0]?.href).toBe("/settings/page");
  expect(findDestinations("terms and conditions", () => false)).toEqual([]);
});
