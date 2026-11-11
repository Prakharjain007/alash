"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { Plus, Trash2 } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useMemo, useState } from "react";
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
import { DatePicker } from "@/components/shared/date-picker";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import { Textarea } from "@/components/ui/textarea";
import { useCan } from "@/features/auth/me-context";
import { METHOD_LABELS } from "@/features/billing/api";
import { ClientDialog } from "@/features/clients/client-dialog";
import { useClients, useCrew, useMembers, useRefreshBookings, type S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import { formatDate, rupeesToPaise } from "@/lib/format";
import { PhoneInput } from "@/components/shared/phone-input";
import { mobile, optionalMobile } from "@/lib/phone";
import { ChoiceSelect } from "@/components/shared/choice-select";
import { CONTACT_RELATIONS, PACKAGE_NAMES, WEDDING_FUNCTIONS } from "@/lib/choices";

import { ClashList, PeoplePicker } from "./parts";

const money = z.string().refine((v) => rupeesToPaise(v) !== null, "Enter an amount in rupees, e.g. 250000");

const functionSchema = z
  .object({
    name: z.string().trim().min(1, "Name the function").max(80),
    event_date: z.string().min(1, "Pick a date"),
    start_time: z.string(),
    end_time: z.string(),
    venue: z.string().max(300),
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
    status: z.enum(["confirmed", "quoted"]),
    package_name: z.string().max(120),
    couple_phone: optionalMobile,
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
  start_time: "",
  end_time: "",
  venue: "",
  crew_ids: [],
  staff_ids: [],
});

function toPayload(v: BookingValues, acknowledge: boolean): S["OrderCreate"] {
  return {
    client_id: v.client_id,
    title: v.title,
    status: v.status,
    package_name: v.package_name.trim() || null,
    couple_phone: v.couple_phone.trim() || null,
    total_amount_paise: rupeesToPaise(v.total) ?? 0,
    advance_paise: rupeesToPaise(v.advance) ?? 0,
    advance_method: v.advance_method,
    notes: v.notes.trim() || null,
    acknowledge_clashes: acknowledge,
    contacts: v.contacts.map((c) => ({ name: c.name, phone: c.phone, relation: c.relation.trim() || null })),
    functions: v.functions.map((f) => ({
      name: f.name,
      event_date: f.event_date,
      start_time: f.start_time || null,
      end_time: f.end_time || null,
      venue: f.venue.trim() || null,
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
    functions.filter((f) => f.event_date).map((f) => [f.name, f.event_date, f.crew_ids, f.staff_ids]),
  );
  useEffect(() => {
    const slots = JSON.parse(signature) as [string, string, string[], string[]][];
    if (slots.length === 0) return;
    const timer = setTimeout(() => {
      call(
        api.POST("/api/v1/bookings/availability", {
          body: {
            functions: slots.map(([name, event_date, crew_ids, staff_ids]) => ({
              name: name || null,
              event_date,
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

export function BookingForm({
  initialClientId,
  initialStage = "confirmed",
}: {
  /** From "Turn into booking" on Leads, or "New booking" on a client. */
  initialClientId?: string;
  initialStage?: "confirmed" | "quoted";
} = {}) {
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

  const form = useForm<BookingValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      client_id: initialClientId ?? "",
      title: "",
      status: initialStage,
      package_name: "Custom",
      couple_phone: "",
      total: "",
      advance: "",
      advance_method: "upi",
      notes: "",
      functions: [emptyFunction()],
      contacts: [],
    },
  });
  const fns = useFieldArray({ control: form.control, name: "functions" });
  const contacts = useFieldArray({ control: form.control, name: "contacts" });
  const watchedFunctions = useWatch({ control: form.control, name: "functions" }) ?? [];
  const liveClashes = useLiveClashes(watchedFunctions);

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
  const staffPeople = (members.data ?? []).map((m) => ({
    id: m.id,
    name: m.full_name ?? m.email ?? "Member",
    detail: m.role,
  }));

  /** One crew member can't cover two functions of this booking on the same date. */
  function crewTwiceOnADay(values: BookingValues): string | null {
    const seen = new Map<string, string>();
    for (const f of values.functions) {
      if (!f.event_date) continue;
      for (const id of f.crew_ids) {
        const key = `${f.event_date}|${id}`;
        const first = seen.get(key);
        if (first !== undefined) {
          const who = crew.data?.find((c) => c.id === id)?.name ?? "A crew member";
          return `${who} is on both ${first || "a function"} and ${f.name || "another function"} on ${formatDate(f.event_date)}. One crew member can't cover two functions on the same day.`;
        }
        seen.set(key, f.name);
      }
    }
    return null;
  }

  async function submit(values: BookingValues, acknowledge: boolean) {
    setError(null);
    const twice = crewTwiceOnADay(values);
    if (twice) {
      setError(twice);
      toast.error(twice);
      return;
    }
    try {
      const booking = await call(api.POST("/api/v1/bookings", { body: toPayload(values, acknowledge) }));
      refresh(booking);
      if (booking.status === "quoted") {
        // A query's next step is the quotation: open it straight away.
        toast.success("Query saved. Make or upload the quotation.");
        router.push(`/bookings/${booking.id}?tab=quotation`);
      } else {
        toast.success("Booking saved");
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
        {error ? (
          <Alert variant="destructive">
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        ) : null}

        <FormSections>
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

          <FormSection
            title="Booking and package"
            description="The name you'll see in lists and on the calendar."
          >
            <Field label="Booking name" required htmlFor="title" error={errors.title?.message}>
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
            <Field label="Package" htmlFor="package_name">
              <Controller
                control={form.control}
                name="package_name"
                render={({ field, fieldState }) => (
                  <ChoiceSelect
                    id="package_name"
                    options={PACKAGE_NAMES}
                    value={field.value}
                    onChange={field.onChange}
                    onBlur={field.onBlur}
                    invalid={!!fieldState.error}
                    placeholder="No package"
                  />
                )}
              />
            </Field>
            <Field
              label="Couple's mobile (WhatsApp)"
              htmlFor="couple_phone"
              error={errors.couple_phone?.message}
              hint="Their album selection link goes here. Leave empty to use the client's mobile."
            >
              <PhoneInput id="couple_phone" {...form.register("couple_phone")} />
            </Field>
            <Field label="Notes" htmlFor="notes" hint="Only your studio sees these.">
              <Textarea id="notes" rows={3} {...form.register("notes")} />
            </Field>
          </FormSection>

          <FormSection title="Money" description="The agreed total and any advance already received.">
            <div className="grid gap-4 sm:grid-cols-2">
              <Field label="Total (₹)" required htmlFor="total" error={errors.total?.message}>
                <Input id="total" inputMode="decimal" placeholder="250000" {...form.register("total")} />
              </Field>
              <Field label="Advance paid (₹)" htmlFor="advance" error={errors.advance?.message}>
                <Input id="advance" inputMode="decimal" placeholder="50000" {...form.register("advance")} />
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

          <FormSection
            title="Functions"
            description={`Each with its own date, venue and people. We'll warn you about clashes. ${fns.fields.length} of 20.`}
          >
            {frames.length > 0 ? (
              <FilmStrip frames={frames} size="sm" label="Functions in this booking" className="flex-wrap" />
            ) : null}
            <FieldError message={errors.functions?.root?.message ?? errors.functions?.message} />
            <ol className="space-y-4">
              {fns.fields.map((field, index) => {
                const fnErrors = errors.functions?.[index];
                const current = watchedFunctions[index];
                const clashes = liveClashes.filter(
                  (c) =>
                    c.event_date === current?.event_date && (c.function_name ?? "") === (current?.name ?? ""),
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
                    <div className="grid gap-4 sm:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)_minmax(0,1fr)]">
                      <Field
                        label="Date"
                        required
                        htmlFor={`fn-${index}-date`}
                        error={fnErrors?.event_date?.message}
                      >
                        <Controller
                          control={form.control}
                          name={`functions.${index}.event_date`}
                          render={({ field, fieldState }) => (
                            <DatePicker
                              id={`fn-${index}-date`}
                              value={field.value}
                              onChange={field.onChange}
                              onBlur={field.onBlur}
                              invalid={!!fieldState.error}
                            />
                          )}
                        />
                      </Field>
                      <Field label="Starts" htmlFor={`fn-${index}-start`}>
                        <Input
                          id={`fn-${index}-start`}
                          type="time"
                          {...form.register(`functions.${index}.start_time`)}
                        />
                      </Field>
                      <Field label="Ends" htmlFor={`fn-${index}-end`} error={fnErrors?.end_time?.message}>
                        <Input
                          id={`fn-${index}-end`}
                          type="time"
                          {...form.register(`functions.${index}.end_time`)}
                        />
                      </Field>
                    </div>
                    <Field label="Venue" htmlFor={`fn-${index}-venue`}>
                      <Input id={`fn-${index}-venue`} {...form.register(`functions.${index}.venue`)} />
                    </Field>
                    <Controller
                      control={form.control}
                      name={`functions.${index}.crew_ids`}
                      render={({ field: f }) => (
                        <PeoplePicker
                          label="Crew"
                          people={crewPeople}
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
            {fns.fields.length < 20 ? (
              <Button type="button" variant="outline" onClick={() => fns.append(emptyFunction())}>
                <Plus className="size-4" aria-hidden /> Add function
              </Button>
            ) : null}
          </FormSection>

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
