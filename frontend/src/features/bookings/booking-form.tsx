"use client";

import Link from "next/link";
import { zodResolver } from "@hookform/resolvers/zod";
import { Plus, Trash2 } from "lucide-react";
import { useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { useEffect, useMemo, useRef, useState } from "react";
import { Controller, useFieldArray, useForm, useWatch } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { FilmStrip } from "@/components/film-strip";
import { Field, FormActions, FormSection, FormSections } from "@/components/shared/form-layout";
import { FieldError } from "@/components/shared/states";
import { Alert, AlertDescription } from "@/components/ui/alert";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { Button } from "@/components/ui/button";
import { useStudioPage } from "@/features/profile/api";
import { Checkbox } from "@/components/ui/checkbox";
import { DatePicker } from "@/components/shared/date-picker";
import { TimePicker } from "@/components/shared/time-picker";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import { Textarea } from "@/components/ui/textarea";
import { useCan } from "@/features/auth/me-context";
import { METHOD_LABELS } from "@/features/billing/api";
import { ClientDialog } from "@/features/clients/client-dialog";
import { useLeads } from "@/features/crm/api";
import { useClients, useCrew, useMembers, useRefreshBookings, type S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import { formatDate, formatPaise, paiseToRupeesInput, rupeesToPaise } from "@/lib/format";
import { usePackages } from "@/features/packages/api";
import { PhoneInput } from "@/components/shared/phone-input";
import { mobile, optionalMobile } from "@/lib/phone";
import { ChoiceSelect } from "@/components/shared/choice-select";
import { CONTACT_RELATIONS, WEDDING_FUNCTIONS } from "@/lib/choices";
import { useRegion } from "@/lib/region";

import { mapUrl, suggestedTitle } from "./api";
import { ClashList, PeoplePicker } from "./parts";
import { rememberJustSaved } from "./share-confirmation-dialog";

const money = z.string().refine((v) => rupeesToPaise(v) !== null, "Enter an amount in rupees, e.g. 250000");

const functionSchema = z
  .object({
    name: z.string().trim().min(1, "Name the function").max(80),
    // Empty while the date is to be decided; tentative = pencilled in, not fixed.
    event_date: z.string(),
    date_tentative: z.boolean(),
    start_time: z.string(),
    end_time: z.string(),
    venue: z.string().max(300),
    map_url: mapUrl,
    crew_ids: z.array(z.string()),
    staff_ids: z.array(z.string()),
  })
  .refine((f) => !f.start_time || !f.end_time || f.end_time > f.start_time, {
    message: "End time must be after the start time",
    path: ["end_time"],
  });

const schema = z
  .object({
    client_id: z.string().min(1, "Choose a client"),
    title: z.string().trim().min(2, "Give the booking a name").max(160),
    bride_name: z.string().trim().max(80),
    groom_name: z.string().trim().max(80),
    status: z.enum(["confirmed", "quoted"]),
    package_name: z.string().max(120),
    package_id: z.string(),
    couple_phone: optionalMobile,
    couple_phone_2: optionalMobile,
    total: money,
    advance: z
      .string()
      .refine((v) => v.trim() === "" || rupeesToPaise(v) !== null, "Enter an amount in rupees"),
    advance_method: z.enum(["cash", "upi", "bank_transfer", "card", "cheque", "other"]),
    notes: z.string().max(5000),
    functions: z.array(functionSchema).min(1, "Add at least one function").max(20),
    contacts: z
      .array(
        z.object({
          name: z.string().trim().min(1, "Enter a name").max(120),
          phone: mobile,
          relation: z.string().max(60),
        }),
      )
      .max(2),
  })
  .refine((v) => (rupeesToPaise(v.advance) ?? 0) <= (rupeesToPaise(v.total) ?? 0), {
    message: "Advance can't be more than the total",
    path: ["advance"],
  });

export type BookingValues = z.infer<typeof schema>;

const emptyFunction = (): BookingValues["functions"][number] => ({
  name: "",
  event_date: "",
  date_tentative: false,
  start_time: "",
  end_time: "",
  venue: "",
  map_url: "",
  crew_ids: [],
  staff_ids: [],
});

/** Sections of the form, for the jump bar on phones. */
const SECTIONS = [
  ["bf-client", "Client"],
  ["bf-booking", "Booking"],
  ["bf-money", "Money"],
  ["bf-functions", "Functions"],
  ["bf-contacts", "Contacts"],
] as const;

function toPayload(v: BookingValues, acknowledge: boolean): S["OrderCreate"] {
  return {
    client_id: v.client_id,
    title: v.title,
    bride_name: v.bride_name || null,
    groom_name: v.groom_name || null,
    status: v.status,
    package_name: v.package_name.trim() || null,
    package_id: v.package_id || null,
    couple_phone: v.couple_phone.trim() || null,
    couple_phone_2: v.couple_phone_2.trim() || null,
    total_amount_paise: rupeesToPaise(v.total) ?? 0,
    advance_paise: rupeesToPaise(v.advance) ?? 0,
    advance_method: v.advance_method,
    notes: v.notes.trim() || null,
    acknowledge_clashes: acknowledge,
    contacts: v.contacts.map((c) => ({ name: c.name, phone: c.phone, relation: c.relation.trim() || null })),
    functions: v.functions.map((f) => ({
      name: f.name,
      event_date: f.event_date || null,
      date_tentative: Boolean(f.event_date) && f.date_tentative,
      start_time: f.start_time || null,
      end_time: f.end_time || null,
      venue: f.venue.trim() || null,
      map_url: f.map_url.trim() || null,
      crew_ids: f.crew_ids,
      staff_ids: f.staff_ids,
    })),
  };
}

/** Debounced live availability check, so clashes show while the form is being filled. */
function useLiveClashes(functions: BookingValues["functions"]): S["Clash"][] {
  const [result, setResult] = useState<{ signature: string; clashes: S["Clash"][] }>({
    signature: "",
    clashes: [],
  });
  const signature = JSON.stringify(
    functions
      .filter((f) => f.event_date)
      .map((f) => [f.name, f.event_date, f.crew_ids, f.staff_ids, f.date_tentative]),
  );
  useEffect(() => {
    const slots = JSON.parse(signature) as [string, string, string[], string[], boolean][];
    if (slots.length === 0) return;
    const timer = setTimeout(() => {
      call(
        api.POST("/api/v1/bookings/availability", {
          body: {
            functions: slots.map(([name, event_date, crew_ids, staff_ids, date_tentative]) => ({
              name: name || null,
              event_date,
              date_tentative,
              crew_ids,
              staff_ids,
            })),
          },
        }),
      )
        .then((r) => setResult({ signature, clashes: r.clashes }))
        .catch(() => setResult({ signature, clashes: [] })); // advisory only; the server re-checks on save
    }, 450);
    return () => clearTimeout(timer);
  }, [signature]);
  // Results for an older set of functions are stale; show nothing until the new check returns.
  return result.signature === signature ? result.clashes : [];
}

/**
 * Which crew are already on another booking on each function's date, checked for every active crew
 * member, so the picker can say "busy" before anyone is chosen. Keyed by function index.
 */
function useBusyCrew(functions: BookingValues["functions"], crewIds: string[]): Map<string, string>[] {
  const dated = functions.map((f) => (/^\d{4}-\d{2}-\d{2}$/.test(f.event_date) ? f.event_date : ""));
  const dates = [...new Set(dated.filter(Boolean))].sort();
  const busy = useQuery({
    queryKey: ["crew-busy-new", dates.join(","), crewIds.join(",")],
    enabled: dates.length > 0 && crewIds.length > 0,
    staleTime: 30_000,
    queryFn: () =>
      call(
        api.POST("/api/v1/bookings/availability", {
          // At most 30 crew per item and 20 items per check (the API's limits).
          body: {
            functions: dates
              .flatMap((event_date) =>
                Array.from({ length: Math.ceil(crewIds.length / 30) }, (_, i) => ({
                  event_date,
                  date_tentative: false,
                  crew_ids: crewIds.slice(i * 30, i * 30 + 30),
                })),
              )
              .slice(0, 20),
          },
        }),
      ),
  });
  return dated.map((date) => {
    const found = new Map<string, string>();
    for (const c of busy.data?.clashes ?? []) {
      if (c.type === "crew" && c.crew_member_id && c.event_date === date && !found.has(c.crew_member_id))
        found.set(
          c.crew_member_id,
          `${c.other_function_name}: ${c.other_order_title}${c.tentative ? " (query)" : ""}`,
        );
    }
    return found;
  });
}

export function BookingForm({
  initialClientId,
  initialStage = "confirmed",
  initialLeadId,
}: {
  /** From "Turn into booking" on Leads, or "New booking" on a client. */
  initialClientId?: string;
  initialStage?: "confirmed" | "quoted";
  /** From "Turn into booking" on Leads: the lead's event date and message fill the form. */
  initialLeadId?: string;
} = {}) {
  const { symbol } = useRegion();
  const router = useRouter();
  const refresh = useRefreshBookings();
  const can = useCan();
  const clients = useClients("", 0, 100);
  const crew = useCrew(false);
  const members = useMembers();
  const [clientDialog, setClientDialog] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [pendingClashes, setPendingClashes] = useState<S["Clash"][] | null>(null);
  const [extraClients, setExtraClients] = useState<S["ClientOut"][]>([]);

  // The studio's time slots (Studio page settings), as one-tap start and end times.
  const studioPage = useStudioPage();
  const slots = studioPage.data?.slots ?? [];
  const form = useForm<BookingValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      client_id: initialClientId ?? "",
      title: "",
      bride_name: "",
      groom_name: "",
      status: initialStage,
      package_name: "Custom",
      package_id: "",
      couple_phone: "",
      couple_phone_2: "",
      total: "",
      advance: "",
      advance_method: "upi",
      notes: "",
      functions: [emptyFunction()],
      contacts: [],
    },
  });
  const fns = useFieldArray({ control: form.control, name: "functions" });
  const leads = useLeads(Boolean(initialLeadId));
  const lead = leads.data?.find((l) => l.id === initialLeadId);
  // Fill once from the lead, and only fields the studio hasn't typed in yet.
  useEffect(() => {
    if (!lead) return;
    if (
      lead.event_date &&
      /^\d{4}-\d{2}-\d{2}$/.test(lead.event_date) &&
      !form.getValues("functions.0.event_date")
    )
      form.setValue("functions.0.event_date", lead.event_date);
    if (lead.message && !form.getValues("notes")) form.setValue("notes", `From the enquiry: ${lead.message}`);
  }, [lead, form]);
  const contacts = useFieldArray({ control: form.control, name: "contacts" });
  const watchedFunctions = useWatch({ control: form.control, name: "functions" }) ?? [];
  const packages = usePackages();
  const packageNames = ["Custom", ...(packages.data ?? []).map((p) => p.name)];
  const liveClashes = useLiveClashes(watchedFunctions);
  const [bride, groom, watchedTotal] = useWatch({
    control: form.control,
    name: ["bride_name", "groom_name", "total"],
  });
  // The booking name follows the couple's names until the studio types its own.
  const lastSuggestion = useRef("");
  const lastClientTitle = useRef("");
  useEffect(() => {
    const next = suggestedTitle(bride ?? "", groom ?? "");
    const current = form.getValues("title");
    if (!next) return; // the client's name (below) fills it until couple names are typed
    if (current === "" || current === lastSuggestion.current || current === lastClientTitle.current) {
      if (next !== current) form.setValue("title", next, { shouldValidate: form.formState.isSubmitted });
    }
    lastSuggestion.current = next;
  }, [bride, groom, form]);

  const clientOptions = useMemo(() => {
    const all = [...extraClients, ...(clients.data?.items ?? [])];
    return all.filter((c, i) => all.findIndex((x) => x.id === c.id) === i);
  }, [clients.data, extraClients]);
  // Opened for a given client (from Leads or a client page): make sure they're in the list and chosen.
  useEffect(() => {
    if (!initialClientId) return;
    let live = true;
    call(api.GET("/api/v1/clients/{client_id}", { params: { path: { client_id: initialClientId } } }))
      .then((c) => {
        if (live) setExtraClients((prev) => (prev.some((x) => x.id === c.id) ? prev : [c, ...prev]));
      })
      .catch(() => undefined);
    return () => {
      live = false;
    };
  }, [initialClientId]);
  useEffect(() => {
    if (initialClientId && clientOptions.some((c) => c.id === initialClientId))
      form.setValue("client_id", initialClientId);
  }, [initialClientId, clientOptions, form]);
  const crewPeople = (crew.data ?? []).map((c) => ({ id: c.id, name: c.name, detail: c.role }));
  const busyCrew = useBusyCrew(
    watchedFunctions,
    crewPeople.map((p) => p.id),
  );
  // No couple names yet: name the booking after the chosen client until the studio types its own.
  const watchedClient = useWatch({ control: form.control, name: "client_id" });
  useEffect(() => {
    const client = clientOptions.find((c) => c.id === watchedClient);
    const next = client ? `${client.full_name} wedding` : "";
    const current = form.getValues("title");
    if (current === "" || current === lastClientTitle.current) {
      if (next && next !== current && !suggestedTitle(bride ?? "", groom ?? ""))
        form.setValue("title", next, { shouldValidate: form.formState.isSubmitted });
    }
    lastClientTitle.current = next;
  }, [watchedClient, clientOptions, bride, groom, form]);
  const staffPeople = (members.data ?? []).map((m) => ({
    id: m.id,
    name: m.full_name ?? m.email ?? "Member",
    detail: m.role,
  }));

  /**
   * A crew member can cover several functions on one day (Haldi in the morning, Mehendi in the
   * evening), but not two whose times overlap. Times are "HH:MM", so they compare as text.
   */
  function crewInTwoPlaces(values: Pick<BookingValues, "functions">): string | null {
    const overlaps = (a: BookingValues["functions"][number], b: BookingValues["functions"][number]) => {
      if (!a.start_time || !b.start_time) return false;
      if (a.start_time === b.start_time) return true;
      if (!a.end_time || !b.end_time) return false;
      return a.start_time < b.end_time && b.start_time < a.end_time;
    };
    const fns = values.functions;
    for (let i = 0; i < fns.length; i++) {
      for (let j = 0; j < i; j++) {
        const [f, g] = [fns[i], fns[j]];
        if (!f.event_date || f.event_date !== g.event_date || !overlaps(f, g)) continue;
        const shared = f.crew_ids.find((id) => g.crew_ids.includes(id));
        if (shared) {
          const who = crew.data?.find((c) => c.id === shared)?.name ?? "A crew member";
          return `${who} is on ${g.name || "another function"} at the same time as ${f.name || "this function"} on ${formatDate(f.event_date)}. Change a time or the crew.`;
        }
      }
    }
    return null;
  }

  // Shown while the functions are filled in, not only on saving.
  const liveTwice = crewInTwoPlaces({ functions: watchedFunctions });

  async function submit(values: BookingValues, acknowledge: boolean) {
    setError(null);
    const twice = crewInTwoPlaces(values);
    if (twice) {
      setError(twice);
      toast.error(twice);
      return;
    }
    try {
      const booking = await call(api.POST("/api/v1/bookings", { body: toPayload(values, acknowledge) }));
      refresh(booking);
      // Gaps worth filling later; they never stop the save.
      if ((booking.missing ?? []).length > 0)
        toast.message("Still to fill in", {
          description: (booking.missing ?? []).map((m) => m.message).join(". ") + ".",
        });
      if (booking.status === "quoted") {
        // A query's next step is the quotation: open it straight away.
        toast.success("Query saved. Make or upload the quotation.");
        router.push(`/bookings/${booking.id}?tab=quotation`);
      } else {
        toast.success("Booking saved");
        rememberJustSaved(booking.id);
        router.push(`/bookings/${booking.id}`);
      }
    } catch (e) {
      if (e instanceof ApiError && e.code === "booking_clash") {
        setPendingClashes(e.clashes());
        return;
      }
      const message = e instanceof ApiError ? e.message : "Couldn't save the booking.";
      setError(message);
      toast.error(message);
    }
  }

  const onSubmit = form.handleSubmit((values) => submit(values, false));
  const errors = form.formState.errors;
  const frames = watchedFunctions
    .map((f, i) => ({ key: String(i), name: f.name || "Function", event_date: f.event_date }))
    .filter((f) => /^\d{4}-\d{2}-\d{2}$/.test(f.event_date))
    .sort((a, b) => a.event_date.localeCompare(b.event_date));

  return (
    <>
      <form onSubmit={onSubmit} noValidate className="space-y-6">
        <nav
          aria-label="Jump to section"
          className="bg-paper/95 border-line sticky top-0 z-20 -mx-4 flex items-center gap-1 overflow-x-auto border-b px-4 py-2 md:hidden"
        >
          {SECTIONS.map(([id, label]) => (
            <a
              key={id}
              href={`#${id}`}
              className="text-ink-soft hover:bg-surface-sunken hover:text-ink shrink-0 rounded-md px-2.5 py-1.5 text-sm"
            >
              {label}
            </a>
          ))}
          {rupeesToPaise(watchedTotal ?? "") ? (
            <span className="text-ink ml-auto shrink-0 pl-2 text-sm font-medium tabular-nums">
              {formatPaise(rupeesToPaise(watchedTotal ?? ""))}
            </span>
          ) : null}
        </nav>
        {error ? (
          <Alert variant="destructive">
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        ) : null}

        <FormSections>
          <div id="bf-client" className="scroll-mt-16">
            <FormSection
              title="Client"
              description="Who the booking is for. Add a new client without leaving this page."
            >
              <Field label="Client" required htmlFor="client_id" error={errors.client_id?.message}>
                <div className="flex gap-2">
                  <NativeSelect id="client_id" {...form.register("client_id")}>
                    <option value="">{clients.isPending ? "Loading clients…" : "Choose a client"}</option>
                    {clientOptions.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.full_name}
                        {c.phone ? ` (${c.phone})` : ""}
                      </option>
                    ))}
                  </NativeSelect>
                  {can("clients.write") ? (
                    <Button
                      type="button"
                      variant="outline"
                      className="shrink-0"
                      onClick={() => setClientDialog(true)}
                    >
                      New client
                    </Button>
                  ) : null}
                </div>
              </Field>
            </FormSection>
          </div>

          <div id="bf-booking" className="scroll-mt-16">
            <FormSection
              title="Booking and package"
              description="The name you'll see in lists and on the calendar."
            >
              <div className="grid gap-4 sm:grid-cols-2">
                <Field label="Bride's name" htmlFor="bride_name" error={errors.bride_name?.message}>
                  <Input id="bride_name" autoComplete="off" {...form.register("bride_name")} />
                </Field>
                <Field label="Groom's name" htmlFor="groom_name" error={errors.groom_name?.message}>
                  <Input id="groom_name" autoComplete="off" {...form.register("groom_name")} />
                </Field>
              </div>
              <Field
                label="Booking name"
                required
                htmlFor="title"
                error={errors.title?.message}
                hint="Filled from the couple's names; change it if you like."
              >
                <Input id="title" placeholder="e.g. Priya & Arjun wedding" {...form.register("title")} />
              </Field>
              <fieldset className="space-y-2">
                <legend className="text-ink text-sm font-medium">Stage</legend>
                <div className="grid gap-2 sm:grid-cols-2">
                  {(
                    [
                      ["confirmed", "Booked", "The family has confirmed. Dates and crew are held."],
                      [
                        "quoted",
                        "Query",
                        "Not booked yet. Next, make or upload the quotation. Dates show as tentative.",
                      ],
                    ] as const
                  ).map(([value, title, help]) => (
                    <label
                      key={value}
                      className="border-line has-[:checked]:border-oxblood has-[:checked]:bg-champagne-subtle flex cursor-pointer gap-3 rounded-lg border p-3"
                    >
                      <input
                        type="radio"
                        value={value}
                        className="accent-oxblood mt-1"
                        {...form.register("status")}
                      />
                      <span>
                        <span className="text-ink block text-sm font-medium">{title}</span>
                        <span className="text-ink-soft text-caption block">{help}</span>
                      </span>
                    </label>
                  ))}
                </div>
              </fieldset>
              <Field
                label="Package"
                htmlFor="package_name"
                hint={
                  packages.data && packages.data.length === 0 ? (
                    <>
                      <Link href="/settings/packages" className="text-ink underline underline-offset-4">
                        Add your packages
                      </Link>{" "}
                      to pick them here with their price.
                    </>
                  ) : (
                    "Picking one of your packages fills the total; its quotation starts with what it includes."
                  )
                }
              >
                <Controller
                  control={form.control}
                  name="package_name"
                  render={({ field, fieldState }) => (
                    <NativeSelect
                      id="package_name"
                      value={field.value}
                      aria-invalid={!!fieldState.error || undefined}
                      onBlur={field.onBlur}
                      onChange={(e) => {
                        const name = e.target.value;
                        field.onChange(name);
                        const chosen = packages.data?.find((p) => p.name === name);
                        form.setValue("package_id", chosen?.id ?? "");
                        if (chosen?.price_paise)
                          form.setValue("total", paiseToRupeesInput(chosen.price_paise), {
                            shouldValidate: true,
                          });
                      }}
                    >
                      <option value="">No package</option>
                      {/* A package name from before (no longer in the list) still shows. */}
                      {field.value && !packageNames.includes(field.value) ? (
                        <option value={field.value}>{field.value}</option>
                      ) : null}
                      {packageNames.map((name) => (
                        <option key={name} value={name}>
                          {name}
                        </option>
                      ))}
                    </NativeSelect>
                  )}
                />
              </Field>
              <div className="grid gap-4 sm:grid-cols-2">
                <Field
                  label="Couple's mobile (WhatsApp)"
                  htmlFor="couple_phone"
                  error={errors.couple_phone?.message}
                  hint="Their album selection link goes here. Empty uses the client's mobile."
                >
                  <PhoneInput id="couple_phone" {...form.register("couple_phone")} />
                </Field>
                <Field
                  label="Second mobile (optional)"
                  htmlFor="couple_phone_2"
                  error={errors.couple_phone_2?.message}
                  hint="The partner's number, so both get the link."
                >
                  <PhoneInput id="couple_phone_2" {...form.register("couple_phone_2")} />
                </Field>
              </div>
              <Field label="Notes" htmlFor="notes" hint="Only your studio sees these.">
                <Textarea id="notes" rows={3} {...form.register("notes")} />
              </Field>
            </FormSection>
          </div>

          <div id="bf-money" className="scroll-mt-16">
            <FormSection title="Money" description="The agreed total and any advance already received.">
              <div className="grid gap-4 sm:grid-cols-2">
                <Field label={`Total (${symbol})`} required htmlFor="total" error={errors.total?.message}>
                  <Input
                    id="total"
                    inputMode="decimal"
                    placeholder="e.g. 250000"
                    {...form.register("total")}
                  />
                </Field>
                <Field label={`Advance paid (${symbol})`} htmlFor="advance" error={errors.advance?.message}>
                  <Input
                    id="advance"
                    inputMode="decimal"
                    placeholder="e.g. 50000"
                    {...form.register("advance")}
                  />
                </Field>
                <Field label="Advance paid by" htmlFor="advance_method">
                  <NativeSelect id="advance_method" {...form.register("advance_method")}>
                    {Object.entries(METHOD_LABELS).map(([value, label]) => (
                      <option key={value} value={value}>
                        {label}
                      </option>
                    ))}
                  </NativeSelect>
                </Field>
              </div>
            </FormSection>
          </div>

          <div id="bf-functions" className="scroll-mt-16">
            <FormSection
              title="Functions"
              description={`Each with its own date, venue and people. We'll warn you about clashes. ${fns.fields.length} of 20.`}
            >
              {frames.length > 0 ? (
                <FilmStrip
                  frames={frames}
                  size="sm"
                  label="Functions in this booking"
                  className="flex-wrap"
                />
              ) : null}
              <FieldError message={errors.functions?.root?.message ?? errors.functions?.message} />
              <ol className="space-y-4">
                {fns.fields.map((field, index) => {
                  const fnErrors = errors.functions?.[index];
                  const current = watchedFunctions[index];
                  const clashes = liveClashes.filter(
                    (c) =>
                      c.event_date === current?.event_date &&
                      (c.function_name ?? "") === (current?.name ?? ""),
                  );
                  return (
                    <li
                      key={field.id}
                      className="border-line bg-surface space-y-4 rounded-lg border p-4 sm:p-5"
                    >
                      <div className="flex items-start gap-2">
                        <Field
                          label="Function name"
                          required
                          htmlFor={`fn-${index}-name`}
                          error={fnErrors?.name?.message}
                          className="flex-1"
                        >
                          <Controller
                            control={form.control}
                            name={`functions.${index}.name`}
                            render={({ field, fieldState }) => (
                              <ChoiceSelect
                                id={`fn-${index}-name`}
                                options={WEDDING_FUNCTIONS}
                                value={field.value}
                                onChange={field.onChange}
                                onBlur={field.onBlur}
                                invalid={!!fieldState.error}
                                placeholder="Choose a function"
                              />
                            )}
                          />
                        </Field>
                        {fns.fields.length > 1 ? (
                          <Button
                            type="button"
                            variant="ghost"
                            size="icon"
                            className="mt-6.5"
                            aria-label={`Remove function ${index + 1}`}
                            onClick={() => fns.remove(index)}
                          >
                            <Trash2 className="size-4" />
                          </Button>
                        ) : null}
                      </div>
                      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)_minmax(0,1fr)]">
                        <Field
                          className="sm:col-span-2 xl:col-span-1"
                          label="Date"
                          htmlFor={`fn-${index}-date`}
                          hint="Leave empty if it's not decided yet."
                          error={fnErrors?.event_date?.message}
                        >
                          <Controller
                            control={form.control}
                            name={`functions.${index}.event_date`}
                            render={({ field, fieldState }) => (
                              <DatePicker
                                id={`fn-${index}-date`}
                                value={field.value}
                                placeholder="To be decided"
                                onChange={field.onChange}
                                onBlur={field.onBlur}
                                invalid={!!fieldState.error}
                              />
                            )}
                          />
                          <label className="text-ink-soft mt-2 flex items-center gap-2 text-sm">
                            <Controller
                              control={form.control}
                              name={`functions.${index}.date_tentative`}
                              render={({ field }) => (
                                <Checkbox
                                  checked={field.value}
                                  disabled={!watchedFunctions[index]?.event_date}
                                  onCheckedChange={(v) => field.onChange(Boolean(v))}
                                />
                              )}
                            />
                            Date is tentative
                          </label>
                        </Field>
                        <Field label="Starts" htmlFor={`fn-${index}-start`}>
                          <Controller
                            control={form.control}
                            name={`functions.${index}.start_time`}
                            render={({ field }) => (
                              <TimePicker
                                id={`fn-${index}-start`}
                                aria-label="Start time"
                                value={field.value}
                                onChange={(v) => {
                                  field.onChange(v);
                                  // Check the pair straight away, so a wrong end time shows (or clears) now.
                                  if (form.getValues(`functions.${index}.end_time`))
                                    void form.trigger(`functions.${index}.end_time`);
                                }}
                                onBlur={field.onBlur}
                              />
                            )}
                          />
                        </Field>
                        <Field label="Ends" htmlFor={`fn-${index}-end`} error={fnErrors?.end_time?.message}>
                          <Controller
                            control={form.control}
                            name={`functions.${index}.end_time`}
                            render={({ field, fieldState }) => (
                              <TimePicker
                                id={`fn-${index}-end`}
                                aria-label="End time"
                                value={field.value}
                                onChange={(v) => {
                                  field.onChange(v);
                                  void form.trigger(`functions.${index}.end_time`);
                                }}
                                onBlur={field.onBlur}
                                invalid={!!fieldState.error}
                              />
                            )}
                          />
                        </Field>
                      </div>
                      {slots.length ? (
                        <div
                          className="flex flex-wrap items-center gap-2"
                          role="group"
                          aria-label="Time slots"
                        >
                          <span className="text-ink-soft text-caption">Your slots:</span>
                          {slots.map((slot) => (
                            <Button
                              key={slot.id}
                              type="button"
                              size="sm"
                              variant="outline"
                              onClick={() => {
                                form.setValue(`functions.${index}.start_time`, slot.start);
                                // A slot past midnight keeps only its start: the end would read as earlier.
                                form.setValue(
                                  `functions.${index}.end_time`,
                                  slot.end > slot.start ? slot.end : "",
                                );
                                void form.trigger(`functions.${index}.end_time`);
                              }}
                            >
                              {slot.name} <span className="text-ink-soft tabular-nums">{slot.start}</span>
                            </Button>
                          ))}
                        </div>
                      ) : null}
                      <div className="grid gap-4 sm:grid-cols-2">
                        <Field label="Venue" htmlFor={`fn-${index}-venue`}>
                          <Input id={`fn-${index}-venue`} {...form.register(`functions.${index}.venue`)} />
                        </Field>
                        <Field
                          label="Venue map link"
                          htmlFor={`fn-${index}-map`}
                          error={fnErrors?.map_url?.message}
                          hint="Sent to the crew for directions."
                        >
                          <Input
                            id={`fn-${index}-map`}
                            type="url"
                            inputMode="url"
                            placeholder="https://maps.app.goo.gl/…"
                            {...form.register(`functions.${index}.map_url`)}
                          />
                        </Field>
                      </div>
                      <Controller
                        control={form.control}
                        name={`functions.${index}.crew_ids`}
                        render={({ field: f }) => (
                          <PeoplePicker
                            label="Crew"
                            people={crewPeople}
                            busy={busyCrew[index]}
                            selected={f.value}
                            onChange={f.onChange}
                            emptyText="No crew yet. Add freelancers on the Crew page."
                          />
                        )}
                      />
                      <Controller
                        control={form.control}
                        name={`functions.${index}.staff_ids`}
                        render={({ field: f }) => (
                          <PeoplePicker
                            label="Team"
                            people={staffPeople}
                            selected={f.value}
                            onChange={f.onChange}
                            emptyText="Invite your team to assign them."
                          />
                        )}
                      />
                      <ClashList clashes={clashes} />
                    </li>
                  );
                })}
              </ol>
              {liveTwice ? (
                <p
                  role="alert"
                  className="border-danger/30 bg-danger-subtle text-danger rounded-lg border px-3 py-2 text-sm"
                >
                  {liveTwice}
                </p>
              ) : null}
              {fns.fields.length < 20 ? (
                <Button type="button" variant="outline" onClick={() => fns.append(emptyFunction())}>
                  <Plus className="size-4" aria-hidden /> Add function
                </Button>
              ) : null}
            </FormSection>
          </div>

          <div id="bf-contacts" className="scroll-mt-16">
            <FormSection
              title="Contacts on the day"
              description="Up to two people the crew can call, e.g. the bride's brother."
            >
              {contacts.fields.map((field, index) => (
                <div
                  key={field.id}
                  className="grid items-start gap-3 sm:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_minmax(0,1fr)_auto]"
                >
                  <Field
                    label="Name"
                    required
                    htmlFor={`poc-${index}-name`}
                    error={errors.contacts?.[index]?.name?.message}
                  >
                    <Input id={`poc-${index}-name`} {...form.register(`contacts.${index}.name`)} />
                  </Field>
                  <Field
                    label="Mobile"
                    required
                    htmlFor={`poc-${index}-phone`}
                    error={errors.contacts?.[index]?.phone?.message}
                  >
                    <PhoneInput id={`poc-${index}-phone`} {...form.register(`contacts.${index}.phone`)} />
                  </Field>
                  <Field label="Relation" htmlFor={`poc-${index}-relation`}>
                    <Controller
                      control={form.control}
                      name={`contacts.${index}.relation`}
                      render={({ field, fieldState }) => (
                        <ChoiceSelect
                          id={`poc-${index}-relation`}
                          options={CONTACT_RELATIONS}
                          value={field.value}
                          onChange={field.onChange}
                          onBlur={field.onBlur}
                          invalid={!!fieldState.error}
                          placeholder="Choose"
                        />
                      )}
                    />
                  </Field>
                  <Button
                    type="button"
                    variant="ghost"
                    size="icon"
                    className="sm:mt-6.5"
                    aria-label={`Remove contact ${index + 1}`}
                    onClick={() => contacts.remove(index)}
                  >
                    <Trash2 className="size-4" />
                  </Button>
                </div>
              ))}
              {contacts.fields.length < 2 ? (
                <Button
                  type="button"
                  variant="outline"
                  onClick={() => contacts.append({ name: "", phone: "", relation: "" })}
                >
                  <Plus className="size-4" aria-hidden /> Add contact
                </Button>
              ) : null}
            </FormSection>
          </div>
        </FormSections>

        <FormActions>
          <Button type="button" variant="outline" onClick={() => router.back()}>
            Cancel
          </Button>
          <Button type="submit" disabled={form.formState.isSubmitting}>
            {form.formState.isSubmitting ? "Saving…" : "Save booking"}
          </Button>
        </FormActions>
      </form>
      <ClientDialog
        open={clientDialog}
        onOpenChange={setClientDialog}
        onSaved={(client) => {
          setExtraClients((prev) => [client, ...prev]);
          form.setValue("client_id", client.id, { shouldValidate: true });
          if (!form.getValues("title")) form.setValue("title", `${client.full_name} wedding`);
        }}
      />

      <AlertDialog open={pendingClashes !== null} onOpenChange={(open) => !open && setPendingClashes(null)}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>This booking overlaps other work</AlertDialogTitle>
            <AlertDialogDescription>Check the clashes below. You can still save it.</AlertDialogDescription>
          </AlertDialogHeader>
          <ClashList clashes={pendingClashes ?? []} />
          <AlertDialogFooter>
            <AlertDialogCancel>Go back and change</AlertDialogCancel>
            <AlertDialogAction
              onClick={() => {
                setPendingClashes(null);
                void form.handleSubmit((values) => submit(values, true))();
              }}
            >
              Save anyway
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </>
  );
}
