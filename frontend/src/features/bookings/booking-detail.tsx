"use client";

import {
  CalendarDays,
  CircleCheck,
  Gem,
  Hourglass,
  IndianRupee,
  MessageCircle,
  NotebookPen,
  Pencil,
  PencilLine,
  PhoneCall,
  Plus,
  UserPlus,
} from "lucide-react";
import { useQuery } from "@tanstack/react-query";
import { useSearchParams } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";

import { FilmStrip } from "@/components/film-strip";
import { PageContainer, PageHeader, Panel, Section } from "@/components/layout/page";
import { SubNav, type SubNavItem } from "@/components/layout/sub-nav";
import { PhoneActions } from "@/components/shared/phone-actions";
import { RowActions } from "@/components/shared/row-actions";
import { Stat, StatGroup } from "@/components/shared/stat";
import { EmptyState, ErrorState, RowsSkeleton } from "@/components/shared/states";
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
import { Badge } from "@/components/ui/badge";
import { useCan } from "@/features/auth/me-context";
import { LetterheadBanner } from "@/features/billing/letterhead-banner";
import { BookingMoney } from "@/features/billing/booking-money";
import { BookingQuotation } from "@/features/billing/booking-quotation";
import { displayPhone } from "@/features/clients/people";
import { BookingLinks } from "@/features/gallery/booking-links";
import { StudioGalleryPanel } from "@/features/gallery/studio-gallery-panel";
import { PhotosPanel } from "@/features/media/photos-panel";
import { useBooking, useRefreshBookings, type S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import { formatDate, formatDateTime, formatPaise, formatTime, toIsoDate, whatsappLink } from "@/lib/format";

import { BookingDetailsDialog, ContactsDialog } from "./booking-edit-dialogs";
import { CrewPickerDialog } from "./crew-picker-dialog";
import { CrewTermsDialog, type CrewTermsTarget } from "./crew-terms-dialog";
import { FunctionDialog } from "./function-dialog";
import { MarkBookedDialog } from "./mark-booked-dialog";
import { ClashList, StatusBadge } from "./parts";
import { DeliverablesPanel } from "./deliverables";
import { DeliveryPanel } from "./delivery-panel";
import { EditorsPanel } from "./editors-panel";
import { FilmsPanel } from "@/features/gallery/films-panel";
import { RenewalsPanel } from "@/features/gallery/renewals-panel";
import { ShareConfirmationDialog, takeJustSaved } from "./share-confirmation-dialog";

type Tab = "functions" | "quotation" | "photos" | "gallery" | "insights" | "money";

function crewMessage(booking: S["OrderOut"], fn: S["FunctionOut"], crew?: S["CrewRef"]): string {
  const when = [
    fn.event_date
      ? formatDate(fn.event_date) + (fn.date_tentative ? " (tentative)" : "")
      : "Date to be decided",
    formatTime(fn.start_time),
  ]
    .filter(Boolean)
    .join(", ");
  const lines = [
    `${booking.title}: ${fn.name}`,
    when,
    fn.venue ? `Venue: ${fn.venue}` : "",
    fn.map_url ? `Map: ${fn.map_url}` : "",
    crew?.brief ? `Your brief: ${crew.brief}` : "",
    crew?.fee_paise != null ? `Your fee: ${formatPaise(crew.fee_paise)}` : "",
  ];
  const poc = booking.contacts[0];
  if (poc) lines.push(`Contact: ${poc.name}${poc.relation ? ` (${poc.relation})` : ""} ${poc.phone}`);
  return lines.filter(Boolean).join("\n");
}

/**
 * Clashes with other bookings, re-checked on the saved booking, so a double-booking stays visible
 * after saving (not only while the form is open). Keyed by function id.
 */
function useSavedClashes(booking: S["OrderOut"] | undefined): Map<string, S["Clash"][]> {
  const dated = (
    booking?.status === "quoted" || booking?.status === "confirmed" ? booking.functions : []
  ).filter((f) => f.event_date);
  const check = useQuery({
    queryKey: [
      "booking-clashes",
      booking?.id,
      dated.map((f) => [f.id, f.event_date, f.date_tentative, f.crew.map((c) => c.id), f.staff.length]),
    ],
    enabled: dated.length > 0,
    staleTime: 60_000,
    queryFn: () =>
      call(
        api.POST("/api/v1/bookings/availability", {
          body: {
            exclude_order_id: booking?.id,
            functions: dated.slice(0, 20).map((f) => ({
              function_id: f.id,
              name: f.name,
              event_date: f.event_date,
              date_tentative: f.date_tentative,
              crew_ids: f.crew.slice(0, 30).map((c) => c.id),
              staff_ids: f.staff.slice(0, 30).map((s) => s.membership_id),
            })),
          },
        }),
      ),
  });
  const byFunction = new Map<string, S["Clash"][]>();
  for (const f of dated) {
    const found = (check.data?.clashes ?? []).filter(
      (c) => c.event_date === f.event_date && (c.function_name ?? "") === f.name,
    );
    if (found.length > 0) byFunction.set(f.id, found);
  }
  return byFunction;
}

function FunctionRow({
  booking,
  fn,
  clashes,
  writable,
  onEdit,
  onRemove,
  onAddCrew,
  onCrewTerms,
}: {
  booking: S["OrderOut"];
  fn: S["FunctionOut"];
  clashes?: S["Clash"][];
  writable: boolean;
  onEdit: () => void;
  onRemove: () => void;
  onAddCrew: () => void;
  onCrewTerms: (crew: S["CrewRef"]) => void;
}) {
  const time = [formatTime(fn.start_time), formatTime(fn.end_time)].filter(Boolean).join(" to ");
  return (
    <li className="grid gap-x-6 gap-y-3 px-5 py-4 sm:grid-cols-[9rem_1fr_auto] sm:px-6">
      <div>
        {fn.event_date ? (
          <p className="font-display text-ink text-2xl leading-7 font-semibold">
            {formatDate(fn.event_date)}
          </p>
        ) : (
          <p className="text-warning text-base leading-7 font-semibold">Date to be decided</p>
        )}
        {fn.date_tentative ? <Badge variant="warning">Tentative</Badge> : null}
        <p className="text-ink-soft text-sm">{time || "Time not set"}</p>
      </div>
      <div className="min-w-0 space-y-1">
        <p className="text-ink text-subsection font-semibold">{fn.name}</p>
        {fn.venue ? <p className="text-ink-soft text-sm">{fn.venue}</p> : null}
        {fn.notes ? <p className="text-ink-muted text-sm">{fn.notes}</p> : null}
        <dl className="grid gap-x-6 gap-y-1 pt-1 text-sm sm:grid-cols-[auto_1fr]">
          <dt className="text-ink-soft">Crew</dt>
          <dd className="text-ink">
            {fn.crew.length === 0 ? <span className="text-ink-muted">None yet</span> : null}
            {fn.crew.map((c, i) => (
              <span key={c.id}>
                {i > 0 ? ", " : ""}
                {c.name}
                {c.fee_paise != null ? (
                  <span className="text-ink-muted tabular-nums"> ({formatPaise(c.fee_paise)})</span>
                ) : null}
                {writable ? (
                  <button
                    type="button"
                    onClick={() => onCrewTerms(c)}
                    className="text-burgundy ml-1 inline-flex items-center rounded-sm align-middle hover:underline"
                    aria-label={`Fee and brief for ${c.name} at ${fn.name}`}
                  >
                    <PencilLine className="size-3.5" aria-hidden />
                  </button>
                ) : null}
                {c.phone ? (
                  <a
                    href={whatsappLink(c.phone, crewMessage(booking, fn, c))}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-success ml-1 inline-flex items-center rounded-sm align-middle hover:underline"
                    aria-label={`Send ${fn.name} details to ${c.name} on WhatsApp`}
                  >
                    <MessageCircle className="size-3.5" aria-hidden />
                  </a>
                ) : null}
              </span>
            ))}
          </dd>
          <dt className="text-ink-soft">Team</dt>
          <dd className="text-ink">
            {fn.staff.length === 0 ? (
              <span className="text-ink-muted">None yet</span>
            ) : (
              fn.staff.map((s) => s.full_name ?? "Team member").join(", ")
            )}
          </dd>
        </dl>
        {clashes ? <ClashList clashes={clashes} className="mt-2" /> : null}
        {writable ? (
          <Button
            type="button"
            variant="outline"
            size="sm"
            className="mt-2"
            onClick={onAddCrew}
            aria-label={`Add crew to ${fn.name}`}
          >
            <UserPlus data-icon="inline-start" aria-hidden />
            Add crew
          </Button>
        ) : null}
      </div>
      {writable ? (
        <div className="sm:justify-self-end">
          <RowActions
            label={`Actions for ${fn.name}`}
            actions={[
              { label: "Edit", onSelect: onEdit },
              {
                label: "Remove",
                onSelect: onRemove,
                destructive: true,
                hidden: booking.functions.length <= 1,
              },
            ]}
          />
        </div>
      ) : null}
    </li>
  );
}

export function BookingDetail({ id }: { id: string }) {
  const can = useCan();
  const params = useSearchParams();
  const query = useBooking(id);
  const [sharing, setSharing] = useState(false);
  // Just saved: a notice offers the ready WhatsApp messages for the family and crew, once.
  // Read in the initializer: the booking loads in the browser, so the server never renders this part.
  const [justSaved, setJustSaved] = useState(() => typeof window !== "undefined" && takeJustSaved(id));
  const refresh = useRefreshBookings();
  const [editing, setEditing] = useState<"details" | "contacts" | null>(null);
  const [fnDialog, setFnDialog] = useState<{ open: boolean; fn?: S["FunctionOut"] }>({ open: false });
  const [crewFor, setCrewFor] = useState<S["FunctionOut"] | null>(null);
  const [crewTerms, setCrewTerms] = useState<CrewTermsTarget | null>(null);
  const [confirm, setConfirm] = useState<
    { kind: "cancel" } | { kind: "decline" } | { kind: "delete-fn"; fn: S["FunctionOut"] } | null
  >(null);
  const [markingBooked, setMarkingBooked] = useState(false);
  const clashes = useSavedClashes(query.data);

  if (query.isPending) return <RowsSkeleton rows={6} />;
  if (query.isError) return <ErrorState error={query.error} onRetry={() => query.refetch()} />;
  const booking = query.data;
  const writable = can("bookings.write");
  const today = toIsoDate(new Date());
  const eventDates = booking.functions.flatMap((fn) => (fn.event_date ? [fn.event_date] : [])).sort();
  const firstDate = eventDates[0];
  const lastDate = eventDates.at(-1);
  const nextDate = eventDates.find((date) => date >= today);
  const nextUp = nextDate && booking.functions.find((fn) => fn.event_date === nextDate)?.id;
  const hasMoney = booking.total_amount_paise !== null;

  const base = `/bookings/${id}`;
  const tabs: (SubNavItem & { tab: Tab; show: boolean })[] = [
    { tab: "functions" as const, href: base, label: "Functions", match: "query" as const, show: true },
    {
      tab: "quotation" as const,
      href: `${base}?tab=quotation`,
      label: "Quotation",
      match: "query" as const,
      show: can("finance.read"),
    },
    {
      tab: "photos" as const,
      href: `${base}?tab=photos`,
      label: "Photos",
      match: "query" as const,
      show: true,
    },
    {
      tab: "gallery" as const,
      href: `${base}?tab=gallery`,
      label: "Gallery",
      match: "query" as const,
      show: can("media.manage"),
    },
    {
      tab: "insights" as const,
      href: `${base}?tab=insights`,
      label: "Insights",
      match: "query" as const,
      show: can("media.manage"),
    },
    {
      tab: "money" as const,
      href: `${base}?tab=money`,
      label: "Money",
      match: "query" as const,
      show: hasMoney && can("finance.read"),
    },
  ].filter((t) => t.show);
  // Selection and Access used to be tabs of their own; their old links open that step of Gallery.
  const asked = params.get("tab");
  const requested = asked === "selection" || asked === "access" ? "gallery" : asked;
  const galleryStep = asked === "selection" || asked === "access" ? asked : params.get("step");
  const tab: Tab = tabs.find((t) => t.tab === requested)?.tab ?? "functions";

  async function setStatus(status: S["OrderStatus"]) {
    try {
      refresh(
        await call(
          api.PATCH("/api/v1/bookings/{order_id}", { params: { path: { order_id: id } }, body: { status } }),
        ),
      );
      toast.success(
        {
          cancelled: "Booking cancelled",
          declined: "Marked as declined. Its dates are free again.",
          completed: "Marked as completed",
          quoted: "Reopened as a query",
          confirmed: "Booking reopened",
        }[status],
      );
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Couldn't update the booking.");
    }
  }

  async function deleteFunction(fn: S["FunctionOut"]) {
    try {
      refresh(
        await call(
          api.DELETE("/api/v1/bookings/{order_id}/functions/{function_id}", {
            params: { path: { order_id: id, function_id: fn.id } },
          }),
        ),
      );
      toast.success(`${fn.name} removed`);
    } catch (e) {
      toast.error(e instanceof ApiError ? e.message : "Couldn't remove the function.");
    }
  }

  return (
    <PageContainer width="detail">
      <ShareConfirmationDialog
        booking={booking}
        open={sharing}
        onOpenChange={(open) => {
          setSharing(open);
          if (!open) setJustSaved(false);
        }}
      />
      <div className="space-y-6">
        {justSaved && writable ? (
          <div
            role="status"
            className="border-line bg-surface shadow-card flex flex-wrap items-center justify-between gap-3 rounded-2xl border px-5 py-3"
          >
            <p className="text-ink text-sm">
              <span className="font-medium">Booking saved.</span> Send the details to the family and the crew
              on WhatsApp.
            </p>
            <div className="flex gap-2">
              <Button variant="ghost" size="sm" onClick={() => setJustSaved(false)}>
                Not now
              </Button>
              <Button variant="outline" size="sm" onClick={() => setSharing(true)}>
                <MessageCircle className="size-4" aria-hidden /> Share now
              </Button>
            </div>
          </div>
        ) : null}
        <PageHeader
          back={{ href: "/bookings", label: "Bookings" }}
          title={booking.title}
          meta={
            <>
              <StatusBadge status={booking.status} />
              <span className="tabular-nums">{booking.number}</span>
            </>
          }
          actions={
            writable ? (
              <>
                <Button variant="outline" onClick={() => setEditing("details")}>
                  <Pencil className="size-4" aria-hidden /> Edit booking
                </Button>
                {booking.status === "quoted" ? (
                  <>
                    <Button variant="outline" onClick={() => setConfirm({ kind: "decline" })}>
                      Family declined
                    </Button>
                    <Button onClick={() => setMarkingBooked(true)}>Mark as booked</Button>
                  </>
                ) : booking.status === "declined" ? (
                  <Button variant="outline" onClick={() => setStatus("quoted")}>
                    Reopen as query
                  </Button>
                ) : booking.status === "confirmed" ? (
                  <>
                    <Button variant="outline" onClick={() => setSharing(true)}>
                      <MessageCircle className="size-4" aria-hidden /> Share booking
                    </Button>
                    <Button variant="outline" onClick={() => setStatus("completed")}>
                      Mark completed
                    </Button>
                    <Button variant="destructive" onClick={() => setConfirm({ kind: "cancel" })}>
                      Cancel booking
                    </Button>
                  </>
                ) : (
                  <Button variant="outline" onClick={() => setStatus("confirmed")}>
                    Reopen booking
                  </Button>
                )}
              </>
            ) : null
          }
        />
        <dl className="border-line grid gap-x-6 gap-y-4 border-y py-4 sm:grid-cols-3">
          <div className="min-w-0">
            <dt className="text-ink-muted text-sm">Client</dt>
            <dd className="text-ink flex flex-wrap items-center gap-x-2 gap-y-1 font-semibold break-words">
              <span className="min-w-0">{booking.client.full_name}</span>
              {booking.client.phone ? (
                <PhoneActions phone={booking.client.phone} display={displayPhone(booking.client.phone)} name={booking.client.full_name} />
              ) : null}
            </dd>
          </div>
          <div>
            <dt className="text-ink-muted text-sm">Booking created</dt>
            <dd className="text-ink font-semibold"><time dateTime={booking.created_at}>{formatDateTime(booking.created_at)}</time></dd>
          </div>
          <div>
            <dt className="text-ink-muted text-sm">Event dates</dt>
            <dd className="text-ink font-semibold">
              {firstDate ? formatDate(firstDate) : "To be decided"}
              {lastDate && lastDate !== firstDate ? ` – ${formatDate(lastDate)}` : null}
            </dd>
            {booking.functions.some((fn) => !fn.event_date || fn.date_tentative) ? (
              <dd className="text-ink-muted text-sm">Some dates are pending confirmation</dd>
            ) : null}
          </div>
        </dl>
      </div>

      {hasMoney ? (
        <section aria-labelledby="key-figures">
          <h2 id="key-figures" className="sr-only">
            Payment
          </h2>
          <StatGroup>
            <Stat icon={Gem} label="Package" value={booking.package_name ?? "—"} />
            <Stat featured icon={IndianRupee} label="Total" value={formatPaise(booking.total_amount_paise)} />
            <Stat
              icon={CircleCheck}
              label="Received"
              value={formatPaise(booking.paid_paise)}
              tone="success"
            />
            <Stat
              icon={Hourglass}
              label="Balance"
              value={formatPaise(booking.balance_paise)}
              tone={(booking.balance_paise ?? 0) > 0 ? "warning" : "default"}
            />
          </StatGroup>
        </section>
      ) : null}

      <BookingLinks orderId={booking.id} bookingUrl={base} />

      <div className="space-y-8">
        <SubNav
          prominent
          label="Booking sections"
          items={tabs.map(({ href, label, match, tab: itemTab }) => ({ href, label, match, active: itemTab === tab }))}
        />

        {tab === "functions" ? (
          <>
            <FilmStrip
              label={`Schedule for ${booking.title}`}
              frames={booking.functions.map((fn) => ({
                key: fn.id,
                name: fn.name,
                event_date: fn.event_date,
                tentative: fn.date_tentative,
                highlight: fn.id === nextUp,
              }))}
            />
            <Section
              icon={CalendarDays}
              id="functions"
              title="Functions"
              description="Each function with its date, venue and who is shooting it."
              actions={
                writable ? (
                  <Button onClick={() => setFnDialog({ open: true })}>
                    <Plus className="size-4" aria-hidden /> Add function
                  </Button>
                ) : null
              }
            >
              <Panel flush>
                <ol className="divide-line divide-y">
                  {booking.functions.map((fn) => (
                    <FunctionRow
                      key={fn.id}
                      booking={booking}
                      fn={fn}
                      clashes={clashes.get(fn.id)}
                      writable={writable}
                      onEdit={() => setFnDialog({ open: true, fn })}
                      onRemove={() => setConfirm({ kind: "delete-fn", fn })}
                      onAddCrew={() => setCrewFor(fn)}
                      onCrewTerms={(crew) => setCrewTerms({ booking, fn, crew })}
                    />
                  ))}
                </ol>
              </Panel>
            </Section>

            <Section
              icon={PhoneCall}
              id="contacts"
              title="Contacts on the day"
              description="People the crew can call at the venue."
              actions={
                writable ? (
                  <Button variant="outline" onClick={() => setEditing("contacts")}>
                    <Pencil className="size-4" aria-hidden /> Edit contacts
                  </Button>
                ) : null
              }
            >
              {booking.contacts.length === 0 ? (
                <EmptyState
                  title="No contacts yet"
                  body="Add someone the crew can call on the day, e.g. the bride's brother."
                />
              ) : (
                <Panel flush>
                  <ul className="divide-line divide-y">
                    {booking.contacts.map((c) => (
                      <li
                        key={c.id}
                        className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1 px-5 py-3 sm:px-6"
                      >
                        <span className="text-ink font-medium">
                          {c.name}
                          {c.relation ? (
                            <span className="text-ink-soft font-normal"> ({c.relation})</span>
                          ) : null}
                        </span>
                        <a
                          href={`tel:${c.phone}`}
                          className="text-ink-soft text-sm underline-offset-4 hover:underline"
                        >
                          {c.phone}
                        </a>
                      </li>
                    ))}
                  </ul>
                </Panel>
              )}
            </Section>

            {booking.notes ? (
              <Section icon={NotebookPen} id="notes" title="Notes">
                <Panel>
                  <p className="text-ink max-w-prose text-sm whitespace-pre-line">{booking.notes}</p>
                </Panel>
              </Section>
            ) : null}
          </>
        ) : null}

        {tab === "photos" ? (
          <section aria-labelledby="photos" className="space-y-4">
            <div>
              <h2 id="photos" className="text-ink text-section font-semibold">
                Photos
              </h2>
              <p className="text-ink-soft mt-0.5 max-w-prose text-sm">
                One folder per function. Originals go to the studio&apos;s Google Drive; the gallery uses web
                copies.
              </p>
            </div>
            <PhotosPanel orderId={booking.id} />
          </section>
        ) : null}

        {tab === "gallery" ? (
          <section aria-labelledby="gallery-tab" className="space-y-4">
            <div>
              <h2 id="gallery-tab" className="text-ink text-section font-semibold">
                Gallery and selection
              </h2>
              <p className="text-ink-soft mt-0.5 max-w-prose text-sm">
                Set how people get in, share the gallery, collect the album picks and download them. Open any
                step; the next one to do is marked.
              </p>
            </div>
            <StudioGalleryPanel
              view="gallery"
              orderId={booking.id}
              clientPhone={booking.client.phone}
              secondPhone={booking.couple_phone_2}
              focus={galleryStep}
            />
            <DeliverablesPanel
              orderId={booking.id}
              full={can("bookings.read_all") && can("bookings.write")}
            />
            {can("media.manage") ? <RenewalsPanel orderId={booking.id} /> : null}
            {can("media.manage") ? <FilmsPanel orderId={booking.id} /> : null}
            {can("bookings.read_all") && can("bookings.write") ? <EditorsPanel orderId={booking.id} /> : null}
            <DeliveryPanel booking={booking} writable={can("bookings.write")} />
          </section>
        ) : null}

        {tab === "insights" ? (
          <section aria-labelledby="insights">
            <h2 id="insights" className="sr-only">
              Gallery insights
            </h2>
            <StudioGalleryPanel view="insights" orderId={booking.id} clientPhone={booking.client.phone} />
          </section>
        ) : null}

        {tab === "quotation" || tab === "money" ? <LetterheadBanner /> : null}
        {tab === "quotation" ? <BookingQuotation booking={booking} /> : null}

        {tab === "money" ? (
          <section aria-labelledby="billing">
            <h2 id="billing" className="sr-only">
              Billing
            </h2>
            <BookingMoney booking={booking} />
          </section>
        ) : null}
      </div>

      <BookingDetailsDialog
        open={editing === "details"}
        onOpenChange={(o) => setEditing(o ? "details" : null)}
        booking={booking}
      />
      <ContactsDialog
        open={editing === "contacts"}
        onOpenChange={(o) => setEditing(o ? "contacts" : null)}
        booking={booking}
      />
      <CrewTermsDialog
        target={crewTerms}
        canSeeFees={can("finance.read")}
        onClose={() => setCrewTerms(null)}
      />
      <CrewPickerDialog
        open={crewFor !== null}
        onOpenChange={(open) => !open && setCrewFor(null)}
        orderId={id}
        fn={crewFor}
      />
      <FunctionDialog
        open={fnDialog.open}
        onOpenChange={(open) => setFnDialog((s) => ({ ...s, open }))}
        orderId={id}
        fn={fnDialog.fn}
      />

      <AlertDialog open={confirm !== null} onOpenChange={(open) => !open && setConfirm(null)}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>
              {confirm?.kind === "cancel"
                ? "Cancel this booking?"
                : confirm?.kind === "decline"
                  ? "Did the family decline?"
                  : `Remove ${confirm?.kind === "delete-fn" ? confirm.fn.name : ""}?`}
            </AlertDialogTitle>
            <AlertDialogDescription>
              {confirm?.kind === "cancel"
                ? "Its dates free up for other bookings. You can reopen it later."
                : confirm?.kind === "decline"
                  ? "The query closes and its tentative dates free up. It stays in your records as declined, apart from cancelled bookings, and you can reopen it."
                  : "The function and its crew assignments are removed from this booking."}
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>Keep it</AlertDialogCancel>
            <AlertDialogAction
              className="bg-danger hover:bg-danger/90 text-white"
              onClick={() => {
                const current = confirm;
                setConfirm(null);
                if (current?.kind === "cancel") void setStatus("cancelled");
                if (current?.kind === "decline") void setStatus("declined");
                if (current?.kind === "delete-fn") void deleteFunction(current.fn);
              }}
            >
              {confirm?.kind === "cancel"
                ? "Cancel booking"
                : confirm?.kind === "decline"
                  ? "Mark declined"
                  : "Remove function"}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
      <MarkBookedDialog
        booking={booking}
        open={markingBooked}
        onOpenChange={setMarkingBooked}
        onBooked={(b) => refresh(b)}
      />
    </PageContainer>
  );
}
