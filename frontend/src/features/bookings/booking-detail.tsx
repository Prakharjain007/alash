"use client";

import { CalendarDays, NotebookPen, Pencil, PhoneCall, Plus } from "lucide-react";
import { useQuery } from "@tanstack/react-query";
import { useSearchParams } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";

import { FilmStrip } from "@/components/film-strip";
import Link from "next/link";
import { PageContainer, PageHeader, Panel, Section } from "@/components/layout/page";
import styles from "@/features/bookings/booking-surface.module.css";
import { SubNav, type SubNavItem } from "@/components/layout/sub-nav";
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
import { Button, buttonVariants } from "@/components/ui/button";
import { useCan } from "@/features/auth/me-context";
import { BookingMoney } from "@/features/billing/booking-money";
import { BookingQuotation } from "@/features/billing/booking-quotation";
import { BookingLinks } from "@/features/gallery/booking-links";
import { StudioGalleryPanel } from "@/features/gallery/studio-gallery-panel";
import { PhotosPanel } from "@/features/media/photos-panel";
import { BookingShares } from "@/features/shares/booking-shares";
import { useBooking, useRefreshBookings, type S } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import { formatDisplayName, toIsoDate } from "@/lib/format";

import { BookingDetailsDialog, ContactsDialog } from "./booking-edit-dialogs";
import { CrewPickerDialog } from "./crew-picker-dialog";
import { CrewTermsDialog, type CrewTermsTarget } from "./crew-terms-dialog";
import { FunctionDialog } from "./function-dialog";
import { MarkBookedDialog } from "./mark-booked-dialog";
import { BookingFacts, eventSpan, HeroFacts } from "./detail/booking-facts";
import { BookingNextStep, bookingNextStep, stepHasAction } from "./detail/booking-next-step";
import { EventDays } from "./detail/event-days";
import { PaymentBadge, PaymentSummary } from "./detail/payment-summary";
import { StatusBadge } from "./parts";
import { DeliverablesPanel } from "./deliverables";
import { DeliveryPanel } from "./delivery-panel";
import { EditorsPanel } from "./editors-panel";
import { FilmsPanel } from "@/features/gallery/films-panel";
import { RenewalsPanel } from "@/features/gallery/renewals-panel";
import { ShareConfirmationDialog, takeJustSaved } from "./share-confirmation-dialog";
import { WhatsAppIcon } from "@/components/shared/whatsapp-icon";

type Tab = "functions" | "quotation" | "photos" | "gallery" | "insights" | "money";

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

function functionsSummary(booking: S["OrderOut"]): string {
  const n = booking.functions.length;
  const days = eventSpan(booking)?.days ?? 0;
  const fns = `${n} ${n === 1 ? "function" : "functions"}`;
  return days > 0 ? `${fns} over ${days} ${days === 1 ? "day" : "days"}.` : `${fns}, dates to be decided.`;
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
  const nextUp = booking.functions.find((f) => f.event_date && f.event_date >= today);
  const span = eventSpan(booking);
  const hasMoney = booking.total_amount_paise !== null;
  const step = bookingNextStep(booking, today, can);
  // The next step's button is the page's primary action while it shows.
  const stepLeads = stepHasAction(step);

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
            className="border-success/25 bg-success-subtle shadow-card flex flex-wrap items-center justify-between gap-3 rounded-xl border px-5 py-3"
          >
            <p className="text-ink text-sm">
              <span className="text-success font-semibold">Booking saved.</span> Send the details to the
              family and the crew on WhatsApp.
            </p>
            <div className="flex gap-2">
              <Button variant="ghost" size="sm" onClick={() => setJustSaved(false)}>
                Not now
              </Button>
              <Button size="sm" onClick={() => setSharing(true)}>
                <WhatsAppIcon className="size-4" aria-hidden /> Share now
              </Button>
            </div>
          </div>
        ) : null}
        <div className={`daisyui daisy-card ${styles.hero} p-5 sm:p-7`}>
          <PageHeader
            plain
            back={{ href: "/bookings", label: "Bookings" }}
            title={formatDisplayName(booking.title)}
            meta={
              <>
                <StatusBadge status={booking.status} />
                {hasMoney ? <PaymentBadge booking={booking} /> : null}
                <span className="tabular-nums">{booking.number}</span>
                {span ? (
                  <span className="text-ink tabular-nums">
                    {span.text}, {span.days} {span.days === 1 ? "day" : "days"} held
                  </span>
                ) : (
                  <span className="text-warning font-medium">Dates to be decided</span>
                )}
              </>
            }
            actions={
              writable ? (
                <>
                  <Button variant="outline" onClick={() => setEditing("details")}>
                    <Pencil className="size-4" aria-hidden /> Edit booking
                  </Button>
                  {can("studio.manage") &&
                    (booking.status === "confirmed" || booking.status === "completed") && (
                      <Link
                        href={`/invitations?booking=${booking.id}`}
                        className={buttonVariants({ variant: "outline" })}
                      >
                        Create invitation
                      </Link>
                    )}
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
                      <Button
                        variant={justSaved || stepLeads ? "outline" : "default"}
                        onClick={() => setSharing(true)}
                      >
                        <WhatsAppIcon className="size-4" aria-hidden /> Share booking
                      </Button>
                      <Button variant="outline" onClick={() => setStatus("completed")}>
                        Mark completed
                      </Button>
                      <Button
                        variant="ghost"
                        className="text-danger hover:text-danger"
                        onClick={() => setConfirm({ kind: "cancel" })}
                      >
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
          <HeroFacts booking={booking} />
        </div>
        <FilmStrip
          size="sm"
          className="w-full"
          label={`Functions of ${formatDisplayName(booking.title)}`}
          frames={booking.functions.map((f) => ({
            key: f.id,
            name: f.name,
            event_date: f.event_date,
            tentative: f.date_tentative,
            highlight: f.id === nextUp?.id,
          }))}
        />
      </div>

      {step ? (
        <BookingNextStep
          booking={booking}
          step={step}
          today={today}
          onEditDetails={() => setEditing("details")}
        />
      ) : null}

      {hasMoney ? <PaymentSummary booking={booking} onMoneyTab={tab === "money"} /> : null}

      <BookingLinks orderId={booking.id} bookingUrl={base} />

      {/* The section tabs sit below the gallery links, right above the content they switch (2026-12-11). */}
      <SubNav
        prominent
        className="[&_a]:min-h-11 [&_a]:text-sm [&_a]:font-medium [&>ul]:flex-wrap"
        label="Booking sections"
        items={tabs.map(({ href, label, match }) => ({ href, label, match }))}
      />

      <div className="space-y-8">
        {tab === "functions" ? (
          <>
            <BookingFacts booking={booking} />

            <Section
              icon={CalendarDays}
              id="functions"
              title="Functions"
              description={functionsSummary(booking)}
              actions={
                writable ? (
                  <Button variant="outline" onClick={() => setFnDialog({ open: true })}>
                    <Plus className="size-4" aria-hidden /> Add function
                  </Button>
                ) : null
              }
            >
              <EventDays
                booking={booking}
                nextDate={nextUp?.event_date ?? null}
                clashes={clashes}
                writable={writable}
                onEdit={(fn) => setFnDialog({ open: true, fn })}
                onRemove={(fn) => setConfirm({ kind: "delete-fn", fn })}
                onAddCrew={(fn) => setCrewFor(fn)}
                onCrewTerms={(fn, crew) => setCrewTerms({ booking, fn, crew })}
              />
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
            <BookingShares orderId={booking.id} />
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
