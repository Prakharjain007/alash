"use client";

import { useQueryClient } from "@tanstack/react-query";
import { Download } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { FileDrop } from "@/components/shared/file-drop";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button, buttonVariants } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import type { S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import { cn } from "@/lib/utils";

/** Adds clients from the studio's own Excel list. Duplicates (same mobile) and bad rows are skipped. */
export function ImportClientsDialog({
  open,
  onOpenChange,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
}) {
  const qc = useQueryClient();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<S["ClientImportOut"] | null>(null);

  async function upload(file: File) {
    setBusy(true);
    setError(null);
    setResult(null);
    try {
      const out = await call(
        api.POST("/api/v1/clients/import", {
          body: { file: file as unknown as string },
          bodySerializer: () => {
            const form = new FormData();
            form.append("file", file, file.name);
            return form;
          },
        }),
      );
      setResult(out);
      void qc.invalidateQueries({ queryKey: ["clients"] });
      if (out.added > 0) toast.success(out.added === 1 ? "1 client added" : `${out.added} clients added`);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Couldn't read the file.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Dialog
      open={open}
      onOpenChange={(next) => {
        if (!next) {
          setResult(null);
          setError(null);
        }
        onOpenChange(next);
      }}
    >
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>Import clients from Excel</DialogTitle>
          <DialogDescription>
            Download the template, fill one client per row, then upload it here. Only the name is needed. A
            mobile already in your list is skipped.
          </DialogDescription>
        </DialogHeader>
        <a
          href="/api/v1/clients/import-template.xlsx"
          download
          className={cn(buttonVariants({ variant: "outline" }), "w-fit")}
        >
          <Download aria-hidden /> Download Excel template
        </a>
        <FileDrop
          accept=".xlsx,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
          label="Drop the filled file here, or choose it"
          hint="Excel .xlsx, up to 2 MB and 2,000 rows."
          onFile={upload}
          busy={busy}
        />
        {error ? (
          <Alert variant="destructive">
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        ) : null}
        {result ? (
          <div role="status" className="border-line bg-surface space-y-2 rounded-lg border p-4 text-sm">
            <p className="text-ink">
              <span className="font-medium">{result.added}</span> added,{" "}
              <span className="font-medium">{result.duplicates}</span> already on file
              {result.problems.length > 0 ? (
                <>
                  , <span className="text-warning font-medium">{result.problems.length}</span> skipped
                </>
              ) : null}
              .
            </p>
            {result.problems.length > 0 ? (
              <ul className="text-ink-soft max-h-40 space-y-0.5 overflow-y-auto">
                {result.problems.map((p) => (
                  <li key={`${p.row}-${p.message}`}>
                    Row {p.row}: {p.message}
                  </li>
                ))}
              </ul>
            ) : null}
          </div>
        ) : null}
        <DialogFooter>
          <Button type="button" onClick={() => onOpenChange(false)}>
            Done
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
