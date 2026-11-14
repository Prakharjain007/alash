import { FolderLock, IndianRupee, ShieldCheck, Users } from "lucide-react";
import Link from "next/link";

import { BrandLockup } from "@/components/layout/brand";
import { LegalLinks } from "@/components/layout/legal";
import { FilmStrip } from "@/components/film-strip";
import { buttonVariants } from "@/components/ui/button";

/**
 * Public landing page for studio owners (server component, no client JS).
 * One example wedding carries the page: its functions run across the film strip, and the
 * "How a wedding runs" sequence follows it from booking to the guests' photos.
 * No prices (undecided), no reviews or figures (none exist yet).
 */

const EXAMPLE = [
  { key: "haldi", name: "Haldi", event_date: "2026-12-10" },
  { key: "mehendi", name: "Mehendi", event_date: "2026-12-10" },
  { key: "sangeet", name: "Sangeet", event_date: "2026-12-11" },
  { key: "wedding", name: "Wedding", event_date: "2026-12-12", highlight: true },
  { key: "reception", name: "Reception", event_date: "2026-12-13" },
  { key: "vidaai", name: "Vidaai", event_date: "2026-12-13" },
];

const STAGES = [
  {
    when: "The booking",
    title: "Every function of the wedding, in one place",
    body: "Add the haldi, mehendi, sangeet, wedding and reception with their dates, venues and the family's contact people. The total and advance sit right beside them.",
    points: [
      "Date and crew clash warnings before you confirm",
      "1–2 contact people shown on every function",
      "Quotation PDF with a share link",
    ],
  },
  {
    when: "Function days",
    title: "Your crew knows where to be",
    body: "Assign freelancers and team members to each function and send them the details on WhatsApp. The calendar shows double-bookings at a glance.",
    points: [
      "Crew list with roles and day rates",
      "Team logins with the right access",
      "Month calendar and a phone agenda",
    ],
  },
  {
    when: "The morning after",
    title: "Upload once, originals land in your Drive",
    body: "Drop the photos in. Light web copies are made for the gallery, and the full-size originals are saved to your own Google Drive, folder by function.",
    points: [
      "Your originals stay yours",
      "Galleries load fast on any phone",
      "Selected photos exported to Drive",
    ],
  },
  {
    when: "Two weeks later",
    title: "The family picks their album",
    body: "Share a private gallery. The couple and family mark photos as selected, important or remove, within the pick limit and before the deadline you set.",
    points: [
      "Several family selectors, merged for you",
      "Daily WhatsApp reminders",
      "Selection report as PDF or Excel",
    ],
  },
  {
    when: "At the reception",
    title: "Guests find their own photos",
    body: "A QR poster at the venue. Guests take a selfie and get the photos they appear in, straight on WhatsApp.",
    points: [
      "Consent screen first",
      "Selfie deleted right after the search",
      "Each event searched on its own",
    ],
  },
];

const PROMISES = [
  {
    icon: FolderLock,
    title: "Your photos stay in your Drive",
    body: "Originals live in the studio's own Google Drive. We keep only the light copies the gallery needs.",
  },
  {
    icon: IndianRupee,
    title: "GST billing that matches how you work",
    body: "Invoices with 18, 12 or 5% GST, receipts, expenses and quotations, behind a billing passcode.",
  },
  {
    icon: Users,
    title: "The right access for each person",
    body: "Owners and managers see the money. Photographers and editors see only the functions they're on.",
  },
];

function Wordmark() {
  return <BrandLockup href="/register" />;
}

export function Landing() {
  return (
    <div className="bg-paper text-ink min-h-dvh">
      <header className="border-line border-b">
        <div className="max-w-page mx-auto flex items-center justify-between gap-4 px-4 py-4 sm:px-6 lg:px-10">
          <Wordmark />
          <nav aria-label="Main" className="flex items-center gap-1 sm:gap-2">
            <a
              href="#how"
              className="text-ink-soft hover:text-ink hidden rounded-md px-3 py-2 text-sm md:block"
            >
              How it works
            </a>
            <a
              href="#guests"
              className="text-ink-soft hover:text-ink hidden rounded-md px-3 py-2 text-sm md:block"
            >
              For guests
            </a>
            <Link href="/login" className={buttonVariants({ variant: "ghost" })}>
              Sign in
            </Link>
            <Link href="/register" className={buttonVariants()}>
              Start free trial
            </Link>
          </nav>
        </div>
      </header>

      <main id="main">
        {/* Hero */}
        <section
          aria-labelledby="hero-title"
          className="max-w-page mx-auto px-4 pt-16 pb-12 sm:px-6 lg:px-10 lg:pt-24"
        >
          <p className="text-champagne-deep text-sm font-medium">For Indian wedding photography studios</p>
          <h1
            id="hero-title"
            className="text-ink sm:text-display lg:text-hero mt-3 max-w-3xl text-4xl leading-[1.1] font-semibold text-balance"
          >
            Every wedding, from the first booking to the last photo.
          </h1>
          <p className="text-ink-soft mt-6 max-w-2xl text-base leading-7 text-pretty">
            Book functions and crew, bill with GST, let the family choose their album, and let guests find
            their own photos with a selfie. One calm place for the whole studio.
          </p>
          <div className="mt-8 flex flex-wrap items-center gap-3">
            <Link href="/register" className={buttonVariants({ size: "lg" })}>
              Start free trial
            </Link>
            <a href="#how" className={buttonVariants({ variant: "outline", size: "lg" })}>
              See how a wedding runs
            </a>
          </div>
        </section>

        {/* Signature: one wedding on a strip of film */}
        <section aria-label="An example wedding" className="bg-ink py-10">
          <div className="max-w-page mx-auto px-4 sm:px-6 lg:px-10">
            <div className="text-paper/70 mb-4 flex flex-wrap items-baseline justify-between gap-2 text-sm">
              <p>
                <span className="text-paper font-display text-xl font-semibold">Priya & Arjun</span>, an
                example wedding
              </p>
              <p>Six functions over four days</p>
            </div>
            <FilmStrip frames={EXAMPLE} size="xl" label="Example wedding functions" />
          </div>
        </section>

        {/* The sequence */}
        <section
          id="how"
          aria-labelledby="how-title"
          className="max-w-page mx-auto scroll-mt-8 px-4 py-20 sm:px-6 lg:px-10"
        >
          <div className="max-w-2xl">
            <h2 id="how-title" className="text-ink text-title font-semibold">
              How a wedding runs
            </h2>
            <p className="text-ink-soft mt-3 text-base leading-7">
              The same wedding, start to finish. Each stage hands over to the next, so nothing is typed twice.
            </p>
          </div>
          <ol className="border-line mt-12 border-t">
            {STAGES.map((s) => (
              <li
                key={s.when}
                className="border-line grid gap-4 border-b py-8 md:grid-cols-[12rem_minmax(0,1fr)_minmax(0,18rem)] md:gap-10"
              >
                <p className="text-champagne-deep font-display text-2xl leading-8 font-semibold">{s.when}</p>
                <div>
                  <h3 className="text-ink text-lg leading-7 font-semibold">{s.title}</h3>
                  <p className="text-ink-soft mt-2 max-w-prose text-sm leading-6">{s.body}</p>
                </div>
                <ul className="text-ink-soft space-y-2 text-sm">
                  {s.points.map((p) => (
                    <li key={p} className="flex gap-2.5">
                      <span aria-hidden className="bg-champagne mt-2 size-1.5 shrink-0 rounded-full" />
                      {p}
                    </li>
                  ))}
                </ul>
              </li>
            ))}
          </ol>
        </section>

        {/* Guests */}
        <section id="guests" aria-labelledby="guests-title" className="bg-oxblood text-paper scroll-mt-8">
          <div className="max-w-page mx-auto grid gap-12 px-4 py-20 sm:px-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)] lg:px-10">
            <div>
              <p className="text-champagne text-sm font-medium">At the reception</p>
              <h2 id="guests-title" className="text-title mt-2 font-semibold">
                Guests leave with their own photos.
              </h2>
              <p className="text-paper/80 mt-4 max-w-xl text-base leading-7">
                Put the QR poster at the venue. Each guest agrees to the privacy terms, takes a selfie, and
                gets every photo they appear in on WhatsApp. Families get their memories sooner, and your
                studio name travels with every photo.
              </p>
              <p className="text-paper/80 mt-6 flex max-w-xl gap-3 text-sm leading-6">
                <ShieldCheck className="text-champagne mt-0.5 size-5 shrink-0" aria-hidden />
                Built for India&apos;s DPDP Act: consent comes first, the selfie is deleted right after the
                search, and face data is removed when the event ends.
              </p>
            </div>
            <ol className="grid content-start gap-3">
              {[
                {
                  step: "Consent",
                  text: "A clear screen explains what happens to their photo before anything starts.",
                },
                {
                  step: "Selfie",
                  text: "A quick selfie with a blink check, matched only within this wedding.",
                },
                { step: "Photos", text: "Their photos appear right away and arrive on WhatsApp." },
              ].map((s, i) => (
                <li key={s.step} className="flex gap-4 rounded-xl border border-white/12 p-5">
                  <span className="font-display text-champagne text-3xl leading-none font-semibold">
                    {i + 1}
                  </span>
                  <div>
                    <p className="font-medium">{s.step}</p>
                    <p className="text-paper/75 mt-1 text-sm leading-6">{s.text}</p>
                  </div>
                </li>
              ))}
            </ol>
          </div>
        </section>

        {/* Promises */}
        <section aria-labelledby="promises-title" className="max-w-page mx-auto px-4 py-20 sm:px-6 lg:px-10">
          <h2 id="promises-title" className="text-ink text-title max-w-2xl font-semibold">
            Built around how studios already work
          </h2>
          <div className="divide-line mt-10 grid gap-8 md:grid-cols-3 md:gap-0 md:divide-x">
            {PROMISES.map((p) => (
              <div key={p.title} className="md:px-8 md:first:pl-0 md:last:pr-0">
                <p.icon className="text-burgundy size-5" aria-hidden />
                <h3 className="text-ink mt-4 text-base font-semibold">{p.title}</h3>
                <p className="text-ink-soft mt-2 text-sm leading-6">{p.body}</p>
              </div>
            ))}
          </div>
        </section>

        {/* Closing */}
        <section aria-labelledby="cta-title" className="max-w-page mx-auto px-4 pb-20 sm:px-6 lg:px-10">
          <div className="bg-surface border-line flex flex-col items-start gap-6 rounded-xl border p-8 md:flex-row md:items-center md:justify-between md:p-12">
            <div>
              <h2 id="cta-title" className="text-ink text-title font-semibold">
                Bring your next wedding here.
              </h2>
              <p className="text-ink-soft mt-2 max-w-xl text-base leading-7">
                Start with a free trial. Set up your studio, add a booking and share your first gallery the
                same day.
              </p>
            </div>
            <div className="flex flex-wrap gap-3">
              <Link href="/register" className={buttonVariants({ size: "lg" })}>
                Start free trial
              </Link>
              <Link href="/login" className={buttonVariants({ variant: "outline", size: "lg" })}>
                Sign in
              </Link>
            </div>
          </div>
        </section>
      </main>

      <footer className="border-line border-t">
        <div className="max-w-page text-ink-muted mx-auto flex flex-wrap items-center justify-between gap-4 px-4 py-8 text-sm sm:px-6 lg:px-10">
          <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
            <Wordmark />
            <span>Made for Indian wedding studios</span>
          </div>
          <div className="flex items-center gap-4">
            <Link href="/login" className="hover:text-ink">
              Sign in
            </Link>
            <Link href="/register" className="hover:text-ink">
              Create an account
            </Link>
          </div>
          <LegalLinks className="w-full" />
        </div>
      </footer>
    </div>
  );
}
