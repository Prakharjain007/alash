"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { Controller, useForm, useWatch } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { FieldError } from "@/components/shared/states";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { DatePicker } from "@/components/shared/date-picker";
import { TimePicker } from "@/components/shared/time-picker";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { useCrew, useMembers, useRefreshBookings, type S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { useFormDraft } from "@/lib/form-draft";
import { ApiError, call } from "@/lib/api/errors";
import { ChoiceSelect } from "@/components/shared/choice-select";
import { WEDDING_FUNCTIONS } from "@/lib/choices";

import { useCrewBusy } from "./availability-api";
import { ClashList, PeoplePicker } from "./parts";

const schema = z
  .object({
    name: z.string().trim().min(1, "Name the function").max(80),
    event_date: z
      .string()
      .refine(
        (value) => value === "" || z.iso.date().safeParse(value).success,
        "Enter a valid date in DD/MM/YYYY format",
      ),
    date_tentative: z.boolean(),
    start_time: z.string(),
    end_time: z.string(),
    venue: z.string().max(300),
    notes: z.string().max(5000),
    crew_ids: z.array(z.string()),
    staff_ids: z.array(z.string()),
  })
  .refine((f) => !f.start_time || !f.end_time || f.end_time > f.start_time, {
    message: "End time must be after the start time",
    path: ["end_time"],
  });
type Values = z.infer<typeof schema>;

const hhmm = (t: string | null | undefined) => (t ? t.slice(0, 5) : "");

function FunctionDialogBody({
  onOpenChange,
  orderId,
  fn,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  orderId: string;
  fn?: S["FunctionOut"];
}) {
  const crew = useCrew(false);
  const members = useMembers();
  const refresh = useRefreshBookings();
  const [error, setError] = useState<string | null>(null);
  const [clashes, setClashes] = useState<S["Clash"][] | null>(null);
  const form = useForm<Values>({
    defaultValues: {
      name: fn?.name ?? "",
      event_date: fn?.event_date ?? "",
      date_tentative: fn?.date_tentative ?? false,
      start_time: hhmm(fn?.start_time),
      end_time: hhmm(fn?.end_time),
      venue: fn?.venue ?? "",
      notes: fn?.notes ?? "",
      crew_ids: fn?.crew.map((c) => c.id) ?? [],
      staff_ids: fn?.staff.map((s) => s.membership_id) ?? [],
    },
    resolver: zodResolver(schema),
  });
  const draft = useFormDraft(`function:${orderId}:${fn?.id ?? "new"}`, form);
  const watchedDate = useWatch({ control: form.control, name: "event_date" });
  const watchedTentative = useWatch({ control: form.control, name: "date_tentative" });
  // Crew already on another booking that day, flagged on the chips before anyone is picked.
  const busyCrew = useCrewBusy({
    date: watchedDate,
    crewIds: (crew.data ?? []).map((c) => c.id),
    excludeOrderId: orderId,
    functionId: fn?.id,
    tentative: watchedTentative,
  });

  async function save(values: Values, acknowledge: boolean) {
    setError(null);
    const body = {
      name: values.name,
      event_date: values.event_date || null,
      date_tentative: Boolean(values.event_date) && values.date_tentative,
      start_time: values.start_time || null,
      end_time: values.end_time || null,
      venue: values.venue.trim() || null,
      notes: values.notes.trim() || null,
      crew_ids: values.crew_ids,
      staff_ids: values.staff_ids,
      acknowledge_clashes: acknowledge,
    };
    try {
      const booking = fn
        ? await call(
            api.PATCH("/api/v1/bookings/{order_id}/functions/{function_id}", {
              params: { path: { order_id: orderId, function_id: fn.id } },
              body,
            }),
          )
        : await call(
            api.POST("/api/v1/bookings/{order_id}/functions", {
              params: { path: { order_id: orderId } },
              body,
            }),
          );
      refresh(booking);
      toast.success(fn ? "Function updated" : "Function added");
      draft.saved();
      onOpenChange(false);
    } catch (e) {
      if (e instanceof ApiError && e.code === "booking_clash") setClashes(e.clashes());
      else setError(e instanceof ApiError ? e.message : "Couldn't save the function.");
    }
  }

  const errors = form.formState.errors;
  const crewPeople = (crew.data ?? []).map((c) => ({ id: c.id, name: c.name, detail: c.role }));
  const staffPeople = (members.data ?? []).map((m) => ({
    id: m.id,
    name: m.full_name ?? m.email ?? "Member",
    detail: m.role,
  }));

  return (
    <>
      <DialogHeader>
        <DialogTitle>{fn ? `Edit ${fn.name}` : "Add function"}</DialogTitle>
      </DialogHeader>
      <form
        id="function-form"
        noValidate
        className="space-y-4"
        onSubmit={form.handleSubmit((v) => save(v, false))}
      >
        {error ? (
          <Alert variant="destructive">
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        ) : null}
        <div>
          <Label required htmlFor="fd-name">
            Function name
          </Label>
          <Controller
            control={form.control}
            name="name"
            render={({ field, fieldState }) => (
              <ChoiceSelect
                id="fd-name"
                options={WEDDING_FUNCTIONS}
                value={field.value}
                onChange={field.onChange}
                onBlur={field.onBlur}
                invalid={!!fieldState.error}
                placeholder="Choose a function"
              />
            )}
          />
          <FieldError message={errors.name?.message} />
        </div>
        <div className="grid grid-cols-2 gap-4">
          <div className="col-span-2">
            <Label htmlFor="fd-date">Date</Label>
            <Controller
              control={form.control}
              name={"event_date"}
              render={({ field, fieldState }) => (
                <DatePicker
                  id="fd-date"
                  value={field.value}
                  placeholder="To be decided"
                  numeric
                  onChange={field.onChange}
                  onBlur={field.onBlur}
                  invalid={!!fieldState.error}
                />
              )}
            />
            <FieldError message={errors.event_date?.message} />
            <label className="text-ink-soft mt-2 flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                className="accent-oxblood size-4 shrink-0 disabled:opacity-50"
                disabled={!z.iso.date().safeParse(watchedDate).success}
                {...form.register("date_tentative")}
              />
              Date is tentative
            </label>
          </div>
          <div>
            <Label htmlFor="fd-start">Starts</Label>
            <Controller
              control={form.control}
              name="start_time"
              render={({ field }) => (
                <TimePicker
                  id="fd-start"
                  aria-label="Start time"
                  value={field.value}
                  onChange={(v) => {
                    field.onChange(v);
                    // Check the pair straight away, so a wrong end time shows (or clears) now.
                    if (form.getValues("end_time")) void form.trigger("end_time");
                  }}
                  onBlur={field.onBlur}
                />
              )}
            />
          </div>
          <div>
            <Label htmlFor="fd-end">Ends</Label>
            <Controller
              control={form.control}
              name="end_time"
              render={({ field, fieldState }) => (
                <TimePicker
                  id="fd-end"
                  aria-label="End time"
                  value={field.value}
                  onChange={(v) => {
                    field.onChange(v);
                    void form.trigger("end_time");
                  }}
                  onBlur={field.onBlur}
                  invalid={!!fieldState.error}
                />
              )}
            />
            <FieldError message={errors.end_time?.message} />
          </div>
        </div>
        <div>
          <Label htmlFor="fd-venue">Venue</Label>
          <Input id="fd-venue" {...form.register("venue")} />
        </div>
        <Controller
          control={form.control}
          name="crew_ids"
          render={({ field }) => (
            <PeoplePicker
              label="Crew"
              people={crewPeople}
              busy={busyCrew}
              selected={field.value ?? []}
              onChange={field.onChange}
              emptyText="No crew yet. Add freelancers on the Crew page."
            />
          )}
        />
        <Controller
          control={form.control}
          name="staff_ids"
          render={({ field }) => (
            <PeoplePicker
              label="Team"
              people={staffPeople}
              selected={field.value ?? []}
              onChange={field.onChange}
              emptyText="Invite your team to assign them."
            />
          )}
        />
        <div>
          <Label htmlFor="fd-notes">Notes for the crew</Label>
          <Textarea id="fd-notes" rows={2} {...form.register("notes")} />
        </div>
        {clashes ? <ClashList clashes={clashes} /> : null}
      </form>
      <DialogFooter>
        <Button
          type="button"
          variant="outline"
          onClick={() => {
            draft.discard();
            onOpenChange(false);
          }}
        >
          Cancel
        </Button>
        {clashes ? (
          <Button
            type="button"
            state={form.formState.isSubmitting ? "pending" : "idle"}
            disabled={form.formState.isSubmitting}
            onClick={() => void form.handleSubmit((v) => save(v, true))()}
          >
            Save anyway
          </Button>
        ) : (
          <Button
            type="submit"
            form="function-form"
            state={form.formState.isSubmitting ? "pending" : "idle"}
            disabled={form.formState.isSubmitting}
          >
            {form.formState.isSubmitting ? "Saving…" : fn ? "Save changes" : "Add function"}
          </Button>
        )}
      </DialogFooter>
    </>
  );
}

export function FunctionDialog(props: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  orderId: string;
  fn?: S["FunctionOut"];
}) {
  // The form mounts only while open, so each opening starts from fresh values.
  return (
    <Dialog open={props.open} onOpenChange={props.onOpenChange}>
      <DialogContent className="max-h-[90dvh] overflow-y-auto sm:max-w-xl">
        {props.open ? <FunctionDialogBody {...props} /> : null}
      </DialogContent>
    </Dialog>
  );
}
