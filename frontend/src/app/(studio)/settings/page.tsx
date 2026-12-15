"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  BellRing,
  CalendarCheck2,
  ChevronRight,
  CreditCard,
  Droplet,
  HardDrive,
  Globe,
  Images,
  ListChecks,
  MessageSquareText,
  Package,
  ReceiptText,
  ScanFace,
  ShieldCheck,
  Smartphone,
  Store,
  UsersRound,
  type LucideIcon,
} from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type ReactNode } from "react";
import { toast } from "sonner";

import { PageHeader } from "@/components/layout/page";
import { SettingSwitch } from "@/components/shared/setting-row";
import { Accordion, AccordionItem, AccordionPanel, AccordionTrigger } from "@/components/ui/accordion";
import { useCan, useMe, type Capability } from "@/features/auth/me-context";
import { MobilePinSetup } from "@/features/auth/mobile-pin-setup";
import { useWatermark } from "@/features/gallery/api";
import { WatermarkDesigner, watermarkSummary } from "@/features/gallery/watermark-designer";
import { useDriveStatus } from "@/features/media/api";
import { formatBytes, StorageBar } from "@/features/media/drive-space";
import { useStudio } from "@/features/studio-data";
import { api } from "@/lib/api/client";
import { call } from "@/lib/api/errors";
import { showError } from "@/lib/notify";

/**
 * Settings home: every setting as one row, grouped. A row opens its own page (big forms), opens in
 * place (a few switches), or opens a window (a focused tool such as the watermark designer).
 */
export default function SettingsHome() {
  const can = useCan();
  const studio = useStudio();
  const drive = useDriveStatus(can("media.manage"));
  const watermark = useWatermark(can("media.manage"));
  const [designing, setDesigning] = useState(false);
  const s = studio.data;
  const has = (c?: Capability) => !c || can(c);

  const activeDrives = (drive.data?.accounts ?? []).filter((a) => a.status === "active");
  const fullDrives = activeDrives.filter((a) => a.full).length;
  const driveSummary = !drive.data
    ? ""
    : !drive.data.connected
      ? "Not connected yet"
      : [
          `${activeDrives.length} ${activeDrives.length === 1 ? "account" : "accounts"}`,
          fullDrives ? `${fullDrives} full` : null,
          activeDrives.length === 1 &&
          activeDrives[0].free_bytes !== null &&
          activeDrives[0].free_bytes !== undefined
            ? `${formatBytes(activeDrives[0].free_bytes)} free`
            : null,
        ]
          .filter(Boolean)
          .join(", ");

  return (
    <>
      <PageHeader title="Settings" description="Your studio, galleries, money and data, in one place." />

      <MobileSignInSettings />

      {has("studio.manage") ? (
        <Group title="Studio">
          <PageRow
            href="/settings/studio"
            icon={Store}
            title="Studio details"
            summary={
              s ? [s.name, s.city].filter(Boolean).join(", ") : "Name, logo, contacts, region, studio QR"
            }
          />
          <PageRow
            href="/settings/availability"
            icon={CalendarCheck2}
            title="Booking capacity"
            summary="Functions per day, closed dates and days you take fewer bookings"
          />
          <PageRow
            href="/settings/plan"
            icon={CreditCard}
            title="Plan and Spotlight credits"
            summary="Your plan and trial, and the credits that turn on Spotlight for a wedding"
          />
          {has("team.manage") ? (
            <PageRow
              href="/team"
              icon={UsersRound}
              title="Team and roles"
              summary="Who can sign in and what each role can do"
            />
          ) : null}
          <AccordionItem value="alerts">
            <AccordionTrigger
              icon={BellRing}
              title="Alerts and team tools"
              summary={
                s
                  ? [
                      s.lead_whatsapp_alerts ? "Enquiry alerts on WhatsApp" : "Enquiry alerts in the app",
                      s.solo_mode ? "working on my own" : "team tools on",
                    ].join(", ")
                  : ""
              }
            />
            <AccordionPanel>{s ? <StudioSwitches studio={s} /> : null}</AccordionPanel>
          </AccordionItem>
        </Group>
      ) : null}

      {has("media.manage") ? (
        <Group title="Galleries and photos">
          <PageRow
            href="/settings/gallery"
            icon={Images}
            title="New gallery setup"
            summary="What every new gallery starts with: access, downloads, selection buttons"
          />
          <PageRow
            href="/settings/guest-page"
            icon={ScanFace}
            title="Spotlight page"
            summary="How the Spotlight page looks: template, cover photo, colours, fonts"
          />
          <DialogRow
            icon={Droplet}
            title="Watermark"
            summary={
              watermark.data
                ? watermarkSummary(watermark.data.style, watermark.data.studio_name)
                : "Text or logo"
            }
            action="Design watermark"
            onOpen={() => setDesigning(true)}
          />
          <AccordionItem value="drive">
            <AccordionTrigger icon={HardDrive} title="Google Drive" summary={driveSummary} />
            <AccordionPanel>
              {activeDrives.length ? (
                <ul className="space-y-3" aria-label="Google Drive accounts">
                  {activeDrives.map((a) => (
                    <li key={a.id} className="space-y-1">
                      <p className="text-ink text-sm font-medium">
                        {a.google_email}
                        {a.is_default ? <span className="text-ink-muted font-normal"> (default)</span> : null}
                        {a.full ? <span className="text-warning font-normal"> (full)</span> : null}
                      </p>
                      <StorageBar account={a} />
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-ink-soft text-sm">
                  Originals are kept until a Drive is connected, then saved there.
                </p>
              )}
              <Link
                href="/settings/drive"
                className="text-burgundy inline-block text-sm font-medium underline-offset-4 hover:underline"
              >
                {activeDrives.length ? "Manage Google Drive accounts" : "Connect Google Drive"}
              </Link>
            </AccordionPanel>
          </AccordionItem>
        </Group>
      ) : null}

      {has("billing.manage") ? (
        <Group title="Money">
          <PageRow
            href="/settings/billing"
            icon={ReceiptText}
            title="Quotes and invoices"
            summary="Letterheads, GST, numbering, UPI, quotation terms, billing passcode"
          />
          {has("studio.manage") ? (
            <PageRow
              href="/settings/packages"
              icon={Package}
              title="Packages"
              summary="Ready-made packages that fill a booking and its quotation"
            />
          ) : null}
          {has("studio.manage") ? (
            <PageRow
              href="/settings/services"
              icon={ListChecks}
              title="Services and rates"
              summary="What each service costs you and what you charge, for your margin on quotations"
            />
          ) : null}
        </Group>
      ) : null}

      <Group title="Getting enquiries">
        <PageRow
          href="/settings/page"
          icon={Globe}
          title="Studio website"
          summary="Your public one-page site with photos, services, reviews and an enquiry form; links for each channel"
        />
      </Group>

      <Group title="Messages">
        <PageRow
          href="/settings/messages"
          icon={MessageSquareText}
          title="Message wording"
          summary="Your wording for booking, crew, payment and gallery WhatsApp messages"
        />
      </Group>

      <Group title="Your data">
        <PageRow
          href="/settings/data"
          icon={ShieldCheck}
          title="Data and privacy"
          summary="Download your data, delete your account or studio"
        />
      </Group>

      {has("media.manage") ? <WatermarkDesigner open={designing} onOpenChange={setDesigning} /> : null}
    </>
  );
}

/** One group of rows in a card; rows that open in place do so one at a time. */
function MobileSignInSettings() {
  const { user } = useMe();
  const router = useRouter();
  const { data: methods } = useQuery({
    queryKey: ["auth", "methods"],
    queryFn: () => call(api.GET("/api/v1/auth/methods")),
    staleTime: Infinity,
  });
  if (!methods?.phone) return null;
  return (
    <Group title="Account">
      <AccordionItem value="mpin">
        <AccordionTrigger
          icon={Smartphone}
          title="Mobile sign-in"
          summary={
            user.has_mpin ? `Change your MPIN for ${user.phone}` : "Link your mobile and set a 6-digit MPIN"
          }
        />
        <AccordionPanel>
          <MobilePinSetup
            linkedPhone={user.phone}
            onComplete={() => {
              toast.success("MPIN saved");
              router.refresh();
            }}
          />
        </AccordionPanel>
      </AccordionItem>
    </Group>
  );
}

function Group({ title, children }: { title: string; children: ReactNode }) {
  const [open, setOpen] = useState<string[]>([]);
  return (
    <section aria-label={title} className="space-y-2">
      <h2 className="text-ink-soft font-sans text-sm font-medium">{title}</h2>
      <Accordion value={open} onValueChange={(v) => setOpen(v as string[])}>
        {children}
      </Accordion>
    </section>
  );
}

function RowBody({ icon: Icon, title, summary }: { icon: LucideIcon; title: string; summary: ReactNode }) {
  return (
    <>
      <span
        aria-hidden
        className="bg-rani-subtle text-rani-deep flex size-9 shrink-0 items-center justify-center rounded-lg"
      >
        <Icon className="size-4.5" />
      </span>
      <span className="min-w-0 flex-1">
        <span className="text-ink block text-sm font-semibold">{title}</span>
        <span className="text-ink-soft text-caption block">{summary}</span>
      </span>
    </>
  );
}

/** A row that opens its own settings page. */
function PageRow({ href, ...body }: { href: string; icon: LucideIcon; title: string; summary: ReactNode }) {
  return (
    <Link
      href={href}
      className="hover:bg-surface-sunken/40 focus-visible:ring-burgundy flex items-center gap-3 px-5 py-3.5 outline-none focus-visible:ring-2 focus-visible:ring-inset sm:px-6"
    >
      <RowBody {...body} />
      <ChevronRight aria-hidden className="text-ink-muted size-4 shrink-0" />
    </Link>
  );
}

/** A row whose tool opens in a window. */
function DialogRow({
  action,
  onOpen,
  ...body
}: {
  icon: LucideIcon;
  title: string;
  summary: ReactNode;
  action: string;
  onOpen: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onOpen}
      aria-label={action}
      className="hover:bg-surface-sunken/40 focus-visible:ring-burgundy flex w-full items-center gap-3 px-5 py-3.5 text-left outline-none focus-visible:ring-2 focus-visible:ring-inset sm:px-6"
    >
      <RowBody {...body} />
      <span className="text-burgundy hidden shrink-0 text-sm font-medium sm:inline">{action}</span>
      <ChevronRight aria-hidden className="text-ink-muted size-4 shrink-0 sm:hidden" />
    </button>
  );
}

/** Two studio-wide switches that save at once. */
function StudioSwitches({ studio }: { studio: { lead_whatsapp_alerts: boolean; solo_mode: boolean } }) {
  const qc = useQueryClient();
  async function save(body: { lead_whatsapp_alerts?: boolean; solo_mode?: boolean }, done: string) {
    try {
      await call(api.PATCH("/api/v1/studios/current", { body }));
      await qc.invalidateQueries({ queryKey: ["studio"] });
      toast.success(done);
    } catch (e) {
      showError(e, "Couldn't save.");
    }
  }
  return (
    <>
      <SettingSwitch
        label="New enquiries on WhatsApp"
        help="Also send each new enquiry to your studio's WhatsApp number, not only to the bell in the app."
        checked={studio.lead_whatsapp_alerts}
        onChange={(v) =>
          save({ lead_whatsapp_alerts: v }, v ? "Enquiries also go to WhatsApp" : "Enquiries only in the app")
        }
      />
      <SettingSwitch
        label="I work with a team"
        help="Shows crew, team members and assignments. Turn off if you shoot on your own."
        checked={!studio.solo_mode}
        onChange={(v) => save({ solo_mode: !v }, v ? "Team tools on" : "Team tools hidden")}
      />
    </>
  );
}
