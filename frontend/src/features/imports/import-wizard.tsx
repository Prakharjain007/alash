"use client";

import { useQueryClient } from "@tanstack/react-query";
import { ArrowRight, FolderSync, ListChecks } from "lucide-react";
import Link from "next/link";
import { useMemo, useState } from "react";
import { toast } from "sonner";

import { NextStep } from "@/components/shared/next-step";
import { FileDrop } from "@/components/shared/file-drop";
import { Stepper } from "@/components/shared/stepper";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { NativeSelect } from "@/components/ui/native-select";
import { Panel } from "@/components/layout/page";
import { useMe } from "@/features/auth/me-context";
import type { S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";

import {
  applySaved,
  loadSaved,
  mappingProblem,
  storeSaved,
  toRequest,
  toSaved,
  type ImportMode,
  type Mapping,
} from "./mapping";

const STEPS = ["Upload", "Match columns", "Check", "Done"] as const;

function formData(file: File, fields: Record<string, string>) {
  const form = new FormData();
  form.append("file", file, file.name);
  for (const [k, v] of Object.entries(fields)) form.append(k, v);
  return form;
}

const rupees = (paise: number) => `₹${(paise / 100).toLocaleString("en-IN")}`;

/** Moves a studio from Excel or Google Sheets: upload, match columns, check every row, then import. */
export function ImportWizard() {
  const me = useMe();
  const studioId = me.active_studio?.id ?? "";
  const qc = useQueryClient();
  const [mode, setMode] = useState<ImportMode>("bookings");
  const [step, setStep] = useState(0);
  const [file, setFile] = useState<File | null>(null);
  const [info, setInfo] = useState<S["ImportInspectOut"] | null>(null);
  const [mapping, setMapping] = useState<Mapping>({});
  const [report, setReport] = useState<S["ImportReport"] | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fields = useMemo(() => (info?.fields ?? []).filter((f) => f.modes.includes(mode)), [info, mode]);
  const groups = useMemo(() => [...new Set(fields.map((f) => f.group))], [fields]);
  const problem = info ? mappingProblem(mode, mapping) : null;

  async function guard<T>(work: () => Promise<T>): Promise<T | null> {
    setBusy(true);
    setError(null);
    try {
      return await work();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Something went wrong. Try again.");
      return null;
    } finally {
      setBusy(false);
    }
  }

  async function inspect(chosen: File) {
    const out = await guard(() =>
      call(
        api.POST("/api/v1/imports/inspect", {
          body: { file: chosen as unknown as string, mode },
          bodySerializer: () => formData(chosen, { mode }),
        }),
      ),
    );
    if (!out) return;
    setFile(chosen);
    setInfo(out);
    const keys = out.fields.filter((f) => f.modes.includes(mode)).map((f) => f.key);
    setMapping(applySaved(out.suggested, loadSaved(studioId, mode), out.headers, keys));
    setStep(1);
  }

  async function send(path: "/api/v1/imports/preview" | "/api/v1/imports/run") {
    if (!file || !info) return null;
    return guard(() =>
      call(
        api.POST(path, {
          body: { file: file as unknown as string, mapping: toRequest(mapping), mode },
          bodySerializer: () => formData(file, { mapping: toRequest(mapping), mode }),
        }),
      ),
    );
  }

  async function check() {
    const out = await send("/api/v1/imports/preview");
    if (out) {
      setReport(out);
      setStep(2);
    }
  }

  async function finish() {
    const out = await send("/api/v1/imports/run");
    if (!out || !info) return;
    storeSaved(studioId, mode, toSaved(mapping, info.headers));
    setReport(out);
    setStep(3);
    for (const key of ["clients", "bookings", "calendar"]) void qc.invalidateQueries({ queryKey: [key] });
    toast.success(
      out.mode === "clients" ? `${out.clients_new} clients added` : `${out.bookings_new} bookings added`,
    );
  }

  function restart() {
    setStep(0);
    setFile(null);
    setInfo(null);
    setReport(null);
    setError(null);
  }

  const bookings = report?.bookings ?? [];
  const willSave = report ? report.clients_new + report.bookings_new : 0;

  return (
    <div className="space-y-section">
      <Stepper steps={STEPS} current={step} label="Import steps" />

      {error ? (
        <Alert variant="destructive" role="alert">
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      ) : null}

      {step === 0 ? (
        <Panel className="space-y-4">
          <div role="radiogroup" aria-label="What to import" className="grid gap-2 sm:grid-cols-2">
            {(
              [
                [
                  "bookings",
                  "Bookings",
                  "Clients with their weddings, functions, family contacts and payments received.",
                ],
                ["clients", "Clients only", "A client list. A mobile already on file is skipped."],
              ] as const
            ).map(([value, title, text]) => (
              <button
                key={value}
                type="button"
                role="radio"
                aria-checked={mode === value}
                onClick={() => setMode(value)}
                className={`min-h-11 rounded-xl border p-3 text-left text-sm transition-colors ${
                  mode === value ? "border-rani bg-surface-sunken" : "border-line hover:bg-surface-sunken"
                }`}
              >
                <span className="text-ink block font-medium">{title}</span>
                <span className="text-ink-soft block">{text}</span>
              </button>
            ))}
          </div>
          <FileDrop
            accept=".xlsx,.csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet,text/csv"
            label="Drop your Excel or CSV file here, or choose it"
            hint="From Excel, or Google Sheets (File, Download, .xlsx or .csv). First sheet, headings in row 1, up to 2 MB."
            onFile={inspect}
            busy={busy}
          />
          <p className="text-ink-soft text-sm">
            No file ready?{" "}
            <a
              className="text-rani-deep font-medium underline"
              href={`/api/v1/imports/template.xlsx?mode=${mode}`}
              download
            >
              Download the sample file
            </a>{" "}
            and paste your rows into it. Your own column names work too: you match them in the next step.
          </p>
        </Panel>
      ) : null}

      {step === 1 && info ? (
        <Panel className="space-y-5">
          <p className="text-ink-soft text-sm">
            {info.row_count} rows found in {file?.name}. Match each of your columns to a field. Leave a field
            on “Don&apos;t import” if your sheet doesn&apos;t have it. We remember your choices for next time.
          </p>
          {groups.map((group) => (
            <fieldset key={group} className="space-y-2">
              <legend className="text-ink mb-1 text-sm font-medium">{group}</legend>
              <div className="grid gap-3 sm:grid-cols-2">
                {fields
                  .filter((f) => f.group === group)
                  .map((f) => (
                    <div key={f.key} className="space-y-1">
                      <Label htmlFor={`map-${f.key}`}>{f.label}</Label>
                      <NativeSelect
                        id={`map-${f.key}`}
                        value={mapping[f.key] == null ? "" : String(mapping[f.key])}
                        onChange={(e) =>
                          setMapping({
                            ...mapping,
                            [f.key]: e.target.value === "" ? null : Number(e.target.value),
                          })
                        }
                      >
                        <option value="">Don&apos;t import</option>
                        {info.headers.map((h, i) => (
                          <option key={i} value={i}>
                            {h || `Column ${i + 1}`}
                          </option>
                        ))}
                      </NativeSelect>
                      {f.hint ? <p className="text-ink-muted text-xs">{f.hint}</p> : null}
                    </div>
                  ))}
              </div>
            </fieldset>
          ))}
          {info.sample.length > 0 ? (
            <div className="overflow-x-auto">
              <p className="text-ink-muted mb-1 text-xs">First rows of your file</p>
              <table className="text-ink-soft min-w-full text-xs">
                <thead>
                  <tr>
                    {info.headers.map((h, i) => (
                      <th key={i} className="border-line border-b px-2 py-1 text-left font-medium">
                        {h || `Column ${i + 1}`}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {info.sample.map((row, r) => (
                    <tr key={r}>
                      {row.map((c, i) => (
                        <td key={i} className="border-line border-b px-2 py-1">
                          {c}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : null}
          {problem ? <p className="text-warning text-sm">{problem}</p> : null}
          <div className="flex flex-wrap gap-2">
            <Button variant="outline" onClick={restart} disabled={busy}>
              Choose another file
            </Button>
            <Button onClick={check} disabled={busy || problem != null}>
              Check my rows <ArrowRight className="size-4" aria-hidden />
            </Button>
          </div>
        </Panel>
      ) : null}

      {(step === 2 || step === 3) && report ? (
        <Panel className="space-y-4">
          <ReportSummary report={report} />
          {report.rows.length > 0 ? (
            <ul className="border-line max-h-80 divide-y overflow-y-auto rounded-lg border text-sm">
              {report.rows.map((r) => (
                <li key={r.row} className="flex flex-wrap items-baseline gap-x-2 px-3 py-1.5">
                  <span className="text-ink-muted w-14 shrink-0">Row {r.row}</span>
                  <Badge
                    variant={
                      r.action === "error" ? "destructive" : r.action === "skip" ? "outline" : "secondary"
                    }
                  >
                    {r.action === "create" ? "Add" : r.action === "skip" ? "Skip" : "Problem"}
                  </Badge>
                  <span className="text-ink-soft min-w-0 flex-1">
                    {r.message}
                    {(r.warnings ?? []).map((w) => (
                      <span key={w} className="text-warning block text-xs">
                        {w}
                      </span>
                    ))}
                  </span>
                </li>
              ))}
            </ul>
          ) : null}
          {report.rows_truncated ? (
            <p className="text-ink-muted text-xs">Only the first 300 rows are listed, problems first.</p>
          ) : null}
          {step === 2 ? (
            <div className="flex flex-wrap gap-2">
              <Button variant="outline" onClick={() => setStep(1)} disabled={busy}>
                Back to columns
              </Button>
              <Button onClick={finish} disabled={busy || willSave === 0}>
                {willSave === 0
                  ? "Nothing to import"
                  : `Import ${report.mode === "clients" ? report.clients_new : report.bookings_new} ${
                      report.mode === "clients" ? "clients" : "bookings"
                    }`}
              </Button>
              {report.rows_with_problems > 0 ? (
                <p className="text-ink-soft self-center text-sm">
                  Rows with a problem are left out. Fix them in your sheet and import that file again: rows
                  already imported are skipped.
                </p>
              ) : null}
            </div>
          ) : null}
        </Panel>
      ) : null}

      {step === 3 && report ? (
        <>
          {bookings.length > 0 ? (
            <NextStep
              icon={FolderSync}
              tone="peacock"
              title="Link the photos from your Google Drive"
              body="Photos aren't copied from any other app. Open a booking, create its gallery, and pick the folder from your own Drive with Import from Drive. The bookings you just imported are ready for it."
              action={
                <Link href={`/bookings/${bookings[0].id}`} className={buttonVariants({ size: "sm" })}>
                  Open {bookings[0].number}
                </Link>
              }
            />
          ) : (
            <NextStep
              icon={ListChecks}
              title="Your clients are in"
              body="Next, add a booking for a client, or import a bookings sheet."
              action={
                <Link href="/clients" className={buttonVariants({ size: "sm" })}>
                  See clients
                </Link>
              }
            />
          )}
          <Button variant="outline" onClick={restart}>
            Import another file
          </Button>
        </>
      ) : null}
    </div>
  );
}

function ReportSummary({ report }: { report: S["ImportReport"] }) {
  const done = report.done;
  const items: [string, string | number][] =
    report.mode === "clients"
      ? [
          [done ? "Clients added" : "Clients to add", report.clients_new],
          ["Already on file, skipped", report.clients_skipped],
          ["Rows with a problem", report.rows_with_problems],
        ]
      : [
          [done ? "Bookings added" : "Bookings to add", report.bookings_new],
          ["New clients", report.clients_new],
          ["Clients already on file", report.clients_existing],
          ["Functions", report.functions],
          [`Payments (${rupees(report.payments_paise)})`, report.payments],
          ["Already on file, skipped", report.bookings_skipped],
          ["Rows with a problem", report.rows_with_problems],
        ];
  return (
    <div role="status" className="space-y-2">
      <p className="text-ink text-sm font-medium">{done ? "Import finished" : "Nothing is saved yet"}</p>
      <dl className="grid grid-cols-2 gap-2 sm:grid-cols-4">
        {items.map(([label, value]) => (
          <div key={label} className="border-line rounded-lg border p-2.5">
            <dd className="text-ink text-lg font-semibold">{value}</dd>
            <dt className="text-ink-muted text-xs">{label}</dt>
          </div>
        ))}
      </dl>
    </div>
  );
}
