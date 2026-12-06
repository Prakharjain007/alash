"use client";

import Link from "next/link";
import { ConfigProvider, Select, type ThemeConfig } from "antd";
import { zodResolver } from "@hookform/resolvers/zod";
import { Plus, Search, Trash2 } from "lucide-react";
import { useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { useEffect, useMemo, useRef, useState } from "react";
import { Controller, useFieldArray, useForm, useWatch } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { FilmStrip } from "@/components/film-strip";
import { Field, FormActions, FormSection, FormSections } from "@/components/shared/form-layout";
import { FieldError } from "@/components/shared/states";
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
import { Button, buttonVariants } from "@/components/ui/button";
import { useStudioPage } from "@/features/profile/api";
import { DatePicker } from "@/components/shared/date-picker";
import { TimePicker } from "@/components/shared/time-picker";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { useCan } from "@/features/auth/me-context";
import { METHOD_LABELS } from "@/features/billing/api";
import { ClientDialog } from "@/features/clients/client-dialog";
import { useLeads } from "@/features/crm/api";
import {
  useClients,
  useCrew,
  useMembers,
  useRefreshBookings,
  useStudio,
  type S,
} from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import { formatDate, formatDisplayName, paiseToRupeesInput, rupeesToPaise } from "@/lib/format";
import { usePackages } from "@/features/packages/api";
import { PhoneInput } from "@/components/shared/phone-input";
import { mobile, optionalMobile, toLocalMobile } from "@/lib/phone";
import { ChoiceSelect } from "@/components/shared/choice-select";
import { CONTACT_RELATIONS, WEDDING_FUNCTIONS } from "@/lib/choices";
import { useRegion } from "@/lib/region";

import styles from "./booking-surface.module.css";
import { mapUrl, suggestedTitle } from "./api";
import { AvailabilityCalendar } from "./availability-calendar";
import { BookingReview, DayWarnings } from "./booking-review";
import { ClashList, PeoplePicker } from "./parts";
import { rememberJustSaved } from "./share-confirmation-dialog";

const bookingControlTheme: ThemeConfig = {
  token: {
    colorPrimary: "#65283d",
    colorBorder: "#cfc3b3",
    colorText: "#292421",
    colorBgContainer: "#ffffff",
    borderRadius: 8,
    controlHeight: 40,
    fontFamily: "var(--font-sans)",
  },
};

const money = z.string().refine((v) => rupeesToPaise(v) !== null, "Enter an amount in rupees, e.g. 250000");
const functionDate = z.iso.date();

const functionSchema = z
  .object({
    name: z.string().trim().min(1, "Name the function").max(80),
    // Empty while the date is to be decided; tentative = pencilled in, not fixed.
    event_date: z
      .string()
      .refine(
        (value) => value === "" || functionDate.safeParse(value).success,
        "Enter a valid date in DD/MM/YYYY format",
      ),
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

const STEPS = [
  {
    label: "Booking",
    heading: "Client and booking details",
    keys: [
      "client_id",
      "title",
      "bride_name",
      "groom_name",
      "status",
      "package_name",
      "package_id",
      "couple_phone",
      "couple_phone_2",
      "notes",
    ],
  },
  { label: "Functions", heading: "Dates, venues and crew", keys: ["functions"] },
  { label: "Payment", heading: "Booking price and advance", keys: ["total", "advance", "advance_method"] },
  { label: "Contacts", heading: "Day-of contacts", keys: ["contacts"] },
  { label: "Review", heading: "Review and save", keys: [] },
] as const satisfies readonly { label: string; heading: string; keys: readonly (keyof BookingValues)[] }[];

type FunctionTiming = Pick<BookingValues["functions"][number], "event_date" | "start_time" | "end_time">;

function overlappingFunctions(functions: FunctionTiming[]) {
  const pairs: [number, number][] = [];
  functions.forEach((a, i) => {
    if (!functionDate.safeParse(a.event_date).success || !a.start_time) return;
    for (let j = i + 1; j < functions.length; j++) {
      const b = functions[j];
      if (a.event_date !== b.event_date || !b.start_time) continue;
      const [earlier, later] = a.start_time <= b.start_time ? [a, b] : [b, a];
      if (
        earlier.start_time === later.start_time ||
        (earlier.end_time && later.start_time < earlier.end_time)
      ) {
        pairs.push([i, j]);
      }
    }
  });
  return pairs;
}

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
function useLiveClashes(functions: BookingValues["functions"]): {
  clashes: S["Clash"][];
  days: S["DayWarning"][];
} {
  const [result, setResult] = useState<{ signature: string; clashes: S["Clash"][]; days: S["DayWarning"][] }>(
    {
      signature: "",
      clashes: [],
      days: [],
    },
  );
  const signature = JSON.stringify(
    functions
      .filter((f) => functionDate.safeParse(f.event_date).success)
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
        .then((r) => setResult({ signature, clashes: r.clashes, days: r.days ?? [] }))
        .catch(() => setResult({ signature, clashes: [], days: [] })); // advisory only; the server re-checks on save
    }, 450);
    return () => clearTimeout(timer);
  }, [signature]);
  // Results for an older set of functions are stale; show nothing until the new check returns.
  return result.signature === signature ? result : { clashes: [], days: [] };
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
  const studio = useStudio();
  const [step, setStep] = useState(0);
  const stepHeading = useRef<HTMLHeadingElement>(null);
  const focusStep = useRef(false);
  useEffect(() => {
    if (focusStep.current) {
      stepHeading.current?.focus();
      focusStep.current = false;
    }
  }, [step]);

  const [clientDialog, setClientDialog] = useState(false);
  const [pendingClashes, setPendingClashes] = useState<S["Clash"][] | null>(null);
  const [extraClients, setExtraClients] = useState<S["ClientOut"][]>([]);

  // The studio's time slots (Studio page settings), as one-tap start and end times.
  const studioPage = useStudioPage();
  const slots = studioPage.data?.slots ?? [];
  const form = useForm<BookingValues>({
    resolver: zodResolver(schema),
    mode: "onTouched",
    shouldFocusError: false,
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
  const { replace: replaceContacts } = contacts;
  const contactsClientId = useRef<string | null>(null);
  const watchedFunctions = useWatch({ control: form.control, name: "functions" }) ?? [];
  const packages = usePackages();
  const packageNames = ["Custom", ...(packages.data ?? []).map((p) => p.name)];
  const { clashes: liveClashes, days: dayWarnings } = useLiveClashes(watchedFunctions);
  const [bride, groom] = useWatch({
    control: form.control,
    name: ["bride_name", "groom_name"],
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
  const crewPeople = (crew.data ?? []).map((c) => ({ id: c.id, name: c.name, detail: c.role }));
  const busyCrew = useBusyCrew(
    watchedFunctions,
    crewPeople.map((p) => p.id),
  );
  // No couple names yet: name the booking after the chosen client until the studio types its own.
  const watchedClient = useWatch({ control: form.control, name: "client_id" });
  const selectedClient = clientOptions.find((c) => c.id === watchedClient);
  useEffect(() => {
    if (!selectedClient || contactsClientId.current === selectedClient.id) return;
    contactsClientId.current = selectedClient.id;
    replaceContacts(
      (selectedClient.contacts ?? []).slice(0, 2).map((contact) => ({
        name: contact.name,
        phone: toLocalMobile(contact.phone),
        relation: contact.relation ?? "",
      })),
    );
  }, [selectedClient, replaceContacts]);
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

  function crewInTwoPlaces(values: Pick<BookingValues, "functions">): string | null {
    for (const [first, second] of overlappingFunctions(values.functions)) {
      const [a, b] = [values.functions[first], values.functions[second]];
      const shared = a.crew_ids.find((id) => b.crew_ids.includes(id));
      if (shared) {
        const who = crew.data?.find((c) => c.id === shared)?.name ?? "A crew member";
        return `${who} is on ${a.name || "another function"} at the same time as ${b.name || "this function"} on ${formatDate(a.event_date)}. Change a time or the crew.`;
      }
    }
    return null;
  }

  // Shown while the functions are filled in, not only on saving.
  const overlapping = overlappingFunctions(watchedFunctions);
  const liveTwice = crewInTwoPlaces({ functions: watchedFunctions });

  async function submit(values: BookingValues, acknowledge: boolean) {
    const twice = crewInTwoPlaces(values);
    if (twice) {
      goToStep(1);
      toast.error(twice, { position: "top-right" });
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
      toast.error(message, { position: "top-right" });
    }
  }

  function goToStep(index: number) {
    if (index === step) return;
    focusStep.current = true;
    setStep(index);
  }

  async function navigateStep(target: number) {
    for (let index = step; index < target; index += 1) {
      const { keys, heading } = STEPS[index];
      if (await form.trigger([...keys], { shouldFocus: index === step })) continue;
      goToStep(index);
      const messages = keys.flatMap((key) => form.getFieldState(key).error?.message ?? []);
      toast.error("Check the highlighted fields", {
        position: "top-right",
        description: messages.join(" · ") || heading,
        id: "booking-validation",
      });
      return;
    }

    goToStep(target);
  }

  const errors = form.formState.errors;
  const review = form.getValues();
  const frames = watchedFunctions
    .map((f, i) => ({ key: String(i), name: f.name || "Function", event_date: f.event_date }))
    .filter((f) => /^\d{4}-\d{2}-\d{2}$/.test(f.event_date))
    .sort((a, b) => a.event_date.localeCompare(b.event_date));

  return (
    <ConfigProvider theme={bookingControlTheme}>
      <form
        onSubmit={(event) => {
          if (step === STEPS.length - 1) {
            void form.handleSubmit(
              (values) => submit(values, false),
              (invalid) => {
                const affected = STEPS.filter(({ keys }) => keys.some((key) => invalid[key]));
                if (affected[0]) goToStep(STEPS.indexOf(affected[0]));
                toast.error("Check the highlighted fields before saving", {
                  position: "top-right",
                  description: affected.map(({ label }) => label).join(", "),
                  id: "booking-validation",
                });
              },
            )(event);
          } else {
            event.preventDefault();
            void navigateStep(step + 1);
          }
        }}
        noValidate
        className="[&_fieldset>div>legend]:text-burgundy space-y-6 [&_fieldset>div>legend]:text-xl"
      >
        <nav aria-label="Booking steps" className="border-line bg-surface rounded-xl border p-2">
          <div className="grid grid-cols-5 gap-1">
            {STEPS.map(({ label }, index) => (
              <button
                key={label}
                type="button"
                aria-current={index === step ? "step" : undefined}
                disabled={form.formState.isSubmitting}
                onClick={() => void navigateStep(index)}
                className={`flex min-h-12 min-w-0 flex-col items-center justify-center gap-1 rounded-lg px-1.5 py-1 text-xs font-bold sm:flex-row sm:gap-2 sm:text-sm ${index === step ? "bg-oxblood text-paper" : index < step ? "text-oxblood hover:bg-surface-sunken" : "text-ink-soft hover:bg-champagne-subtle"}`}
              >
                <span
                  className="rounded-full border border-current px-1.5 leading-5 tabular-nums"
                  aria-hidden
                >
                  {index + 1}
                </span>
                {label}
              </button>
            ))}
          </div>
        </nav>
        <div>
          <p className="text-ink-muted text-sm">
            Step {step + 1} of {STEPS.length}
          </p>
          <h2 ref={stepHeading} tabIndex={-1} className="text-ink text-section font-semibold">
            {STEPS[step].heading}
          </h2>
        </div>
        <FormSections>
          <div id="bf-client" hidden={step !== 0}>
            <FormSection
              title="Client"
              className="border-line-strong"
              description="Who the booking is for. Add a new client without leaving this page."
            >
              <Field label="Client" required htmlFor="client_id" error={errors.client_id?.message}>
                <div className="flex gap-2">
                  <Controller
                    control={form.control}
                    name="client_id"
                    render={({ field, fieldState }) => (
                      <Select
                        id={field.name}
                        ref={field.ref}
                        value={field.value || undefined}
                        onChange={field.onChange}
                        onBlur={field.onBlur}
                        status={fieldState.invalid ? "error" : undefined}
                        aria-required
                        aria-invalid={fieldState.invalid || undefined}
                        aria-describedby={fieldState.invalid ? "client_id-error" : undefined}
                        className="min-w-0 flex-1"
                        placeholder="Search name or mobile"
                        prefix={<Search className="text-burgundy size-4" aria-hidden />}
                        loading={clients.isPending}
                        showSearch={{ optionFilterProp: "label" }}
                        virtual={false}
                        notFoundContent={
                          clients.isError ? "Clients couldn't be loaded" : "No matching clients"
                        }
                        options={clientOptions.map((c) => ({
                          value: c.id,
                          label: c.phone
                            ? `${formatDisplayName(c.full_name)} (${c.phone})`
                            : formatDisplayName(c.full_name),
                        }))}
                      />
                    )}
                  />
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

          <div id="bf-booking" hidden={step !== 0}>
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
                <legend className="text-ink text-base font-semibold">Booking stage</legend>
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
                      className="border-line hover:border-line-strong has-[:checked]:border-oxblood has-[:checked]:bg-champagne-subtle has-[:checked]:ring-oxblood flex cursor-pointer gap-3 rounded-xl border p-3.5 has-[:checked]:ring-1"
                    >
                      <input
                        type="radio"
                        value={value}
                        className="accent-oxblood mt-1 size-4 shrink-0"
                        {...form.register("status")}
                      />
                      <span>
                        <span className="text-oxblood block text-base font-semibold">{title}</span>
                        <span className="text-ink-soft mt-0.5 block text-sm">{help}</span>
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
                    <Select
                      id="package_name"
                      value={field.value}
                      aria-invalid={!!fieldState.error || undefined}
                      onBlur={field.onBlur}
                      className="w-full"
                      ref={field.ref}
                      onChange={(name) => {
                        field.onChange(name);
                        const chosen = packages.data?.find((p) => p.name === name);
                        form.setValue("package_id", chosen?.id ?? "");
                        if (chosen?.price_paise)
                          form.setValue("total", paiseToRupeesInput(chosen.price_paise), {
                            shouldValidate: true,
                          });
                      }}
                      options={[
                        { value: "", label: "No package" },
                        ...[...new Set([field.value, ...packageNames].filter(Boolean))].map((name) => ({
                          value: name,
                          label: name,
                        })),
                      ]}
                    />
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

          <div id="bf-money" hidden={step !== 2}>
            <FormSection title="Money" description="The agreed total and any advance already received.">
              <div className="grid gap-4 sm:grid-cols-2">
                {(
                  [
                    { name: "total", label: "Total", placeholder: "e.g. 250000" },
                    { name: "advance", label: "Advance paid", placeholder: "e.g. 50000" },
                  ] as const
                ).map(({ name, label, placeholder }) => (
                  <Controller
                    key={name}
                    control={form.control}
                    name={name}
                    render={({ field, fieldState }) => (
                      <Field
                        label={`${label} (${symbol})`}
                        required={name === "total"}
                        htmlFor={name}
                        error={fieldState.error?.message}
                      >
                        <Input
                          {...field}
                          id={name}
                          inputMode="decimal"
                          placeholder={placeholder}
                          aria-invalid={fieldState.invalid || undefined}
                          aria-describedby={fieldState.invalid ? `${name}-error` : undefined}
                          onChange={(event) => field.onChange(event.target.value.replace(/[^0-9.,]/g, ""))}
                        />
                      </Field>
                    )}
                  />
                ))}
                <Field label="Advance paid by" htmlFor="advance_method">
                  <Controller
                    control={form.control}
                    name="advance_method"
                    render={({ field }) => (
                      <Select
                        {...field}
                        id={field.name}
                        className="w-full"
                        options={Object.entries(METHOD_LABELS).map(([value, label]) => ({ value, label }))}
                      />
                    )}
                  />
                </Field>
              </div>
            </FormSection>
          </div>

          <div id="bf-functions" hidden={step !== 1}>
            <FormSection
              title="Functions"
              className="border-line-strong from-surface to-champagne-subtle/65 bg-linear-to-br"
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
                  const conflicts = overlapping.flatMap(([first, second]) =>
                    index === first ? [second] : index === second ? [first] : [],
                  );
                  const clashes = liveClashes.filter(
                    (c) =>
                      c.event_date === current?.event_date &&
                      (c.function_name ?? "") === (current?.name ?? ""),
                  );
                  return (
                    <li key={field.id} className={`daisyui daisy-card ${styles.card} gap-4 p-4 sm:p-5`}>
                      <div className="border-line bg-champagne-subtle text-oxblood -mx-4 -mt-4 rounded-t-[inherit] border-b px-4 py-2.5 text-sm font-medium sm:-mx-5 sm:-mt-5 sm:px-5">
                        Function {index + 1}
                      </div>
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
                                numeric
                                renderCalendar={(selected, select) => (
                                  <AvailabilityCalendar selected={selected} onSelect={select} />
                                )}
                                onChange={field.onChange}
                                onBlur={field.onBlur}
                                invalid={!!fieldState.error}
                              />
                            )}
                          />
                          <label className="text-ink-soft mt-2 flex items-center gap-2 text-sm">
                            <input
                              type="checkbox"
                              className="accent-oxblood size-4 shrink-0 disabled:opacity-50"
                              disabled={!functionDate.safeParse(current?.event_date).success}
                              {...form.register(`functions.${index}.date_tentative`)}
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
                      {conflicts.length > 0 ? (
                        <p
                          role="status"
                          className="text-warning bg-warning-subtle rounded-lg px-3 py-2 text-sm"
                        >
                          Schedule overlap with{" "}
                          {conflicts
                            .map((other) => watchedFunctions[other].name || `Function ${other + 1}`)
                            .join(", ")}
                          . Check the date and times.
                        </p>
                      ) : null}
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
                      <DayWarnings
                        warnings={dayWarnings.filter((w) => w.event_date === current?.event_date)}
                      />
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
                <Button
                  type="button"
                  variant="outline"
                  className="border-oxblood/40 text-oxblood"
                  onClick={() => fns.append(emptyFunction())}
                >
                  <Plus className="size-4" aria-hidden /> Add function
                </Button>
              ) : null}
            </FormSection>
          </div>

          <div id="bf-contacts" hidden={step !== 3}>
            <FormSection
              title="Day-of contacts (optional)"
              description="Up to two people the crew can call. The first two family contacts are copied from the selected client. You can edit or remove them for this booking."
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

        {step === STEPS.length - 1 ? (
          <BookingReview
            values={review}
            clientName={clientOptions.find((client) => client.id === review.client_id)?.full_name}
            crewName={(id) => crewPeople.find((c) => c.id === id)?.name ?? "Crew member"}
            staffName={(id) => staffPeople.find((m) => m.id === id)?.name ?? "Team member"}
            soloMode={studio.data?.solo_mode ?? false}
            clashes={liveClashes}
            dayWarnings={dayWarnings}
            onEdit={goToStep}
          />
        ) : null}
        <FormActions className="border-line-strong bg-surface shadow-card sticky bottom-2 z-10 rounded-xl border px-4 py-3 sm:px-5">
          {step === 0 ? (
            <Link href="/bookings" className={buttonVariants({ variant: "outline" })}>
              Cancel
            </Link>
          ) : (
            <Button
              type="button"
              variant="outline"
              onClick={() => goToStep(step - 1)}
              disabled={form.formState.isSubmitting}
            >
              Back
            </Button>
          )}
          <Button type="submit" size="lg" disabled={form.formState.isSubmitting}>
            {step < STEPS.length - 1
              ? `Continue to ${STEPS[step + 1].label.toLowerCase()}`
              : form.formState.isSubmitting
                ? "Saving…"
                : "Save booking"}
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
    </ConfigProvider>
  );
}
