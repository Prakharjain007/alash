/**
 * Quotation totals, the same arithmetic as the server (billing/documents.py `quote_totals` and
 * schemas.QuoteContent), so the maker shows what the PDF will say. All amounts are integer paise.
 */
export type TaxMode = "exclusive" | "inclusive" | "none";

/** Percentage of the package price, rounded half up to the paisa. */
export function percentToAmount(pricePaise: number, percent: number): number {
  const hundredths = Math.round(percent * 100);
  return Math.floor((2 * pricePaise * hundredths + 10_000) / 20_000);
}

/** The discount as a percentage of the package price, to two decimals. */
export function amountToPercent(pricePaise: number, amountPaise: number): number {
  if (!pricePaise) return 0;
  return Math.round((amountPaise * 100 * 100) / pricePaise) / 100;
}

export type QuoteTotalsInput = {
  packagePaise: number;
  discountPaise: number;
  addOnsPaise: number; // add-ons the family chose
  gstRate: number;
  taxMode: TaxMode;
};

export type QuoteTotalsResult = {
  netPaise: number;
  taxablePaise: number;
  gstPaise: number;
  totalPaise: number;
};

export function quoteTotals({
  packagePaise,
  discountPaise,
  addOnsPaise,
  gstRate,
  taxMode,
}: QuoteTotalsInput): QuoteTotalsResult {
  const net = packagePaise - discountPaise + addOnsPaise;
  if (taxMode === "none" || gstRate === 0)
    return { netPaise: net, taxablePaise: net, gstPaise: 0, totalPaise: net };
  if (taxMode === "exclusive") {
    const gst = Math.floor((2 * net * gstRate + 100) / 200); // round half up
    return { netPaise: net, taxablePaise: net, gstPaise: gst, totalPaise: net + gst };
  }
  const taxable = Math.floor((2 * net * 100 + (100 + gstRate)) / (2 * (100 + gstRate)));
  return { netPaise: net, taxablePaise: taxable, gstPaise: net - taxable, totalPaise: net };
}

/** What the quotation still needs before it can be sent (mirrors documents.quote_problems). */
export function quoteProblems(c: { programs: { services: unknown[] }[]; packagePaise: number }): string[] {
  const out: string[] = [];
  if (c.programs.length === 0) out.push("Add at least one program");
  if (c.packagePaise <= 0) out.push("Set the package price");
  if (c.programs.some((p) => p.services.length === 0)) out.push("List what's included in every program");
  return out;
}
