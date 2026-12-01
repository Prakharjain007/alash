"use client";

import { useQuery } from "@tanstack/react-query";

import { RowsSkeleton } from "@/components/shared/states";
import { buttonVariants } from "@/components/ui/button";
import { api } from "@/lib/api/client";
import { call } from "@/lib/api/errors";

/** Business data as CSV files for Excel or another tool: shows how many rows each file has first. */
export function BusinessExport() {
  const preview = useQuery({
    queryKey: ["exports", "business"],
    queryFn: () => call(api.GET("/api/v1/exports/business")),
  });
  return (
    <div className="space-y-4">
      <p className="text-ink-soft text-sm">
        One ZIP of CSV files that open in Excel or Google Sheets: names instead of codes, money in rupees.
      </p>
      {preview.isPending ? <RowsSkeleton rows={2} /> : null}
      {preview.data ? (
        <ul className="grid gap-x-6 gap-y-1 text-sm sm:grid-cols-2">
          {preview.data.files.map((f) => (
            <li key={f.name} className="border-line flex justify-between border-b py-1">
              <span className="text-ink">{f.label}</span>
              <span className="text-ink-soft tabular-nums">{f.rows}</span>
            </li>
          ))}
        </ul>
      ) : null}
      <a className={buttonVariants({ variant: "outline" })} href="/api/v1/exports/business.zip" download>
        Download CSV files
      </a>
    </div>
  );
}
