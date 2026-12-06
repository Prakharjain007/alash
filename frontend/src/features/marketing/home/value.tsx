import {
  ArrowRight,
  BellRing,
  CalendarRange,
  Camera,
  FileText,
  FolderOpen,
  ImageIcon,
  MessageCircle,
  QrCode,
  ReceiptIndianRupee,
  ScanFace,
  TriangleAlert,
  Users,
  X,
} from "lucide-react";
import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

/**
 * "What it saves" as infographics. No invented figures: every count shown is a fact about how
 * the product works (one record, at most five reminders, the selfie deleted). Contrast comes from
 * the semantic colours: danger for the usual way, success for Studio Slate.
 */

function Tile({
  title,
  body,
  children,
  wide = false,
}: {
  title: string;
  body: string;
  children: ReactNode;
  /** Spans the row: text beside the graphic on wide screens. */
  wide?: boolean;
}) {
  return (
    <li
      className={cn(
        "glass lift flex flex-col rounded-2xl p-6 sm:p-8",
        wide &&
          "md:col-span-2 lg:col-span-3 lg:grid lg:grid-cols-[minmax(0,0.75fr)_minmax(0,1.25fr)] lg:items-center lg:gap-12",
      )}
    >
      <div aria-hidden className={cn("flex min-h-44 items-center justify-center", wide && "lg:order-2")}>
        {children}
      </div>
      <div className={cn("mt-6", wide && "lg:mt-0")}>
        <h3
          className={cn(
            "text-fg font-semibold",
            wide ? "font-display text-3xl leading-9" : "text-subsection",
          )}
        >
          {title}
        </h3>
        <p className="text-fg-soft mt-2 text-sm leading-6">{body}</p>
      </div>
    </li>
  );
}

const SCATTERED = [
  { icon: MessageCircle, label: "WhatsApp groups" },
  { icon: CalendarRange, label: "Date spreadsheet" },
  { icon: FileText, label: "Word quotation" },
  { icon: ReceiptIndianRupee, label: "GST calculator" },
  { icon: FolderOpen, label: "Drive links" },
  { icon: Camera, label: "Pen drives" },
];

function SixToOne() {
  return (
    <div className="grid w-full items-center gap-6 md:grid-cols-[minmax(0,1fr)_auto_minmax(0,16rem)]">
      <ul className="flex flex-wrap justify-center gap-2">
        {SCATTERED.map((s) => (
          <li
            key={s.label}
            className="bg-danger-subtle text-danger flex items-center gap-2 rounded-lg px-3 py-2 text-xs font-medium whitespace-nowrap"
          >
            <s.icon className="size-4 shrink-0" strokeWidth={1.8} />
            <span className="line-through decoration-1">{s.label}</span>
          </li>
        ))}
      </ul>
      <ArrowRight className="text-fg-muted mx-auto size-6 rotate-90 md:rotate-0" />
      <div className="tone-dark rounded-xl p-5 text-center">
        <p className="font-display text-fg text-2xl font-semibold">One record</p>
        <p className="text-fg-soft mt-1 text-xs">per wedding, for the whole team</p>
      </div>
    </div>
  );
}

const OUTPUTS = [
  { icon: FileText, label: "Quotation" },
  { icon: ReceiptIndianRupee, label: "GST invoice" },
  { icon: Users, label: "Crew message" },
  { icon: CalendarRange, label: "Calendar" },
  { icon: ImageIcon, label: "Gallery" },
  { icon: QrCode, label: "Guest QR" },
];

function TypedOnce() {
  return (
    <div className="relative grid size-52 place-items-center">
      <span className="border-canvas-line absolute inset-5 rounded-full border border-dashed" />
      <span className="bg-site-accent text-canvas relative z-10 grid size-20 place-items-center rounded-full text-center text-xs font-semibold">
        Booking
      </span>
      {OUTPUTS.map((o, i) => {
        const angle = (i / OUTPUTS.length) * Math.PI * 2 - Math.PI / 2;
        return (
          <span
            key={o.label}
            title={o.label}
            className="bg-success-subtle text-success absolute grid size-10 place-items-center rounded-full"
            style={{
              left: `calc(50% + ${Math.cos(angle) * 86}px - 20px)`,
              top: `calc(50% + ${Math.sin(angle) * 86}px - 20px)`,
            }}
          >
            <o.icon className="size-4" strokeWidth={1.8} />
          </span>
        );
      })}
    </div>
  );
}

/** Five reminders, the gaps growing over three weeks (positions are illustrative). */
const REMINDER_AT = [0, 12, 30, 56, 92];

function Reminders() {
  return (
    <div className="w-full max-w-72">
      <div className="relative h-12">
        <span className="bg-canvas-line absolute top-1/2 right-0 left-0 h-px" />
        {REMINDER_AT.map((x, i) => (
          <span
            key={x}
            className="bg-info-subtle text-info absolute top-1/2 grid size-8 -translate-x-1/2 -translate-y-1/2 place-items-center rounded-full"
            style={{ left: `${x + 4}%` }}
          >
            <BellRing className="size-3.5" strokeWidth={2} />
            <span className="sr-only">Reminder {i + 1}</span>
          </span>
        ))}
      </div>
      <div className="text-fg-muted mt-2 flex justify-between text-xs">
        <span>Day 1</span>
        <span>Week 3</span>
      </div>
    </div>
  );
}

function GuestsServe() {
  const steps = [
    { icon: QrCode, label: "Scan" },
    { icon: ScanFace, label: "Selfie" },
    { icon: ImageIcon, label: "Photos" },
  ];
  return (
    <div className="flex flex-col items-center gap-4">
      <ol className="flex items-center gap-2">
        {steps.map((s, i) => (
          <li key={s.label} className="flex items-center gap-2">
            <span className="flex flex-col items-center gap-1.5">
              <span className="bg-site-accent text-canvas grid size-11 place-items-center rounded-xl">
                <s.icon className="size-5" strokeWidth={1.8} />
              </span>
              <span className="text-fg-soft text-xs">{s.label}</span>
            </span>
            {i < steps.length - 1 ? <ArrowRight className="text-fg-muted mb-5 size-4" /> : null}
          </li>
        ))}
      </ol>
      <span className="bg-success-subtle text-success inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-medium">
        <X className="size-3.5" strokeWidth={2.4} />
        Selfie deleted after the search
      </span>
    </div>
  );
}

function ClashCaught() {
  return (
    <div className="w-full max-w-64 space-y-2">
      {[
        { who: "Mehta & Shah", tone: "border-canvas-line" },
        { who: "Ananya & Siddharth", tone: "border-warning bg-warning-subtle" },
      ].map((b) => (
        <div
          key={b.who}
          className={cn("flex items-center justify-between rounded-lg border px-3 py-2 text-xs", b.tone)}
        >
          <span className="text-fg font-medium">{b.who}</span>
          <span className="text-fg-soft tabular-nums">14 Feb, Rohan</span>
        </div>
      ))}
      <p className="text-warning flex items-center gap-1.5 text-xs font-medium">
        <TriangleAlert className="size-3.5" strokeWidth={2} />
        Rohan is already booked that day
      </p>
    </div>
  );
}

export function Value() {
  return (
    <ul className="grid gap-5 md:grid-cols-2 lg:grid-cols-3">
      <Tile
        wide
        title="Six places become one"
        body="Dates, quotes, money, crew and photos stop living in different apps. Everyone in the studio opens the same wedding."
      >
        <SixToOne />
      </Tile>
      <Tile
        title="Typed once, used everywhere"
        body="The couple, the functions and the venues fill the quotation, the invoice, the crew message, the gallery and the guest QR."
      >
        <TypedOnce />
      </Tile>
      <Tile
        title="Chasing, done for you"
        body="The family gets at most five WhatsApp reminders to finish their picks, spaced out over three weeks."
      >
        <Reminders />
      </Tile>
      <Tile
        title="Guests serve themselves"
        body="No more requests for weeks after the reception: guests scan, take a selfie and get their photos."
      >
        <GuestsServe />
      </Tile>
      <Tile
        wide
        title="Clashes caught before you say yes"
        body="Every booking save checks the date and the crew against your other weddings. You see the clash; you decide."
      >
        <ClashCaught />
      </Tile>
    </ul>
  );
}
