"use client";

import { SlidersHorizontal, type LucideIcon } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { toast } from "sonner";

import { DateTimePicker } from "@/components/shared/date-picker";
import { SettingSwitch } from "@/components/shared/setting-row";
import { Accordion, AccordionItem, AccordionPanel, AccordionTrigger } from "@/components/ui/accordion";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { NativeSelect } from "@/components/ui/native-select";
import type { S } from "@/features/studio-data";
import { ApiError } from "@/lib/api/errors";

import { THEMES, useUpdateGallery } from "./api";
import { FIND_ME } from "./find-me";
import {
  type ClientSize,
  downloadLabel,
  type GuestSize,
  growthSummary,
  GuestDetailsSetting,
  InstagramStepSetting,
} from "./growth-settings";
import { MarksChoice, marksLabel } from "./marks-choice";
import { WatermarkLook } from "./watermark-designer";
import { themeSwatch } from "./client/shared";

/** Saves gallery settings and reports the result as a toast. */
export function useSaveGallery(orderId: string) {
  const update = useUpdateGallery(orderId);
  return async function save(body: Partial<S["GallerySettingsIn"]>, done?: string) {
    try {
      await update.mutateAsync(body);
      if (done) toast.success(done);
    } catch (e) {
      toast.error(
        e instanceof ApiError ? (Object.values(e.fieldErrors())[0] ?? e.message) : "Couldn't save.",
      );
    }
  };
}

/** One group under "More options": a title, a one-line summary of how it is set, and its controls. */
export type OptionGroup = {
  value: string;
  title: string;
  icon?: LucideIcon;
  summary: string;
  children: React.ReactNode;
};

/**
 * The settings of one flow, in two tiers on a recessed parchment surface, so configuration reads
 * apart from the day's work above it: the few controls people actually change, in a white
 * "Essentials" card, then everything else folded under "More options", each group with a one-line
 * summary of how it is set. Every control saves as soon as it changes.
 */
export function SettingsArea({
  id,
  title,
  description,
  essentials,
  more,
}: {
  id: string;
  title: string;
  description: string;
  essentials: React.ReactNode;
  more: OptionGroup[];
}) {
  const [open, setOpen] = useState<string[]>([]);
  return (
    <section
      aria-labelledby={`${id}-title`}
      className="border-line-strong bg-surface-sunken space-y-4 rounded-2xl border border-dashed p-4 sm:p-5"
    >
      <div className="flex items-start gap-3">
        <span
          aria-hidden
          className="bg-surface text-ink-soft ring-line flex size-9 shrink-0 items-center justify-center rounded-xl ring-1"
        >
          <SlidersHorizontal className="size-4.5" />
        </span>
        <div className="min-w-0">
          <h2 id={`${id}-title`} className="text-ink text-section font-bold">
            {title}
          </h2>
          <p className="text-ink-soft mt-0.5 max-w-prose text-sm">{description}</p>
        </div>
      </div>
      <div className="bg-surface border-line shadow-card space-y-5 rounded-2xl border p-4 sm:p-5">
        {essentials}
      </div>
      {more.length ? (
        <div>
          <h3 className="text-ink-soft text-caption mb-2 font-semibold">More options</h3>
          <Accordion
            value={open}
            onValueChange={(v) => setOpen(v as string[])}
            className="bg-surface border-line rounded-2xl border px-4 sm:px-5"
          >
            {more.map((g) => (
              <AccordionItem key={g.value} value={g.value}>
                <AccordionTrigger title={g.title} summary={g.summary} icon={g.icon} />
                <AccordionPanel>
                  <div className="space-y-4 pb-2">{g.children}</div>
                </AccordionPanel>
              </AccordionItem>
            ))}
          </Accordion>
        </div>
      ) : null}
    </section>
  );
}

type GroupProps = { g: S["GalleryOut"]; orderId: string };

const on = (v: boolean, yes: string, no: string) => (v ? yes : no);

/** One-line summaries for the "More options" groups. */
export const summaries = {
  access: (g: S["GalleryOut"]) =>
    g.access_mode === "pin" ? (g.pin_set ? "PIN set" : "No PIN set yet") : "Album ID and shoot date",
  look: (g: S["GalleryOut"]) =>
    [THEMES.find((t) => t.value === g.theme)?.label ?? g.theme, g.best_first ? "best first" : null]
      .filter(Boolean)
      .join(", "),
  buttons: (g: S["GalleryOut"]) =>
    [
      g.selection_enabled ? "Open" : "Closed",
      g.selection_marks === "all" ? null : marksLabel(g.selection_marks),
      g.daily_reminders ? "reminders on" : "no reminders",
    ]
      .filter(Boolean)
      .join(", "),
  familyDownloads: (g: S["GalleryOut"]) =>
    on(g.client_downloads, `On, ${downloadLabel(g.client_download_size)}`, "Off"),
  guestDownloads: (g: S["GalleryOut"]) =>
    on(g.guest_downloads, `On, ${downloadLabel(g.guest_download_size)}`, "Off"),
  protection: (g: S["GalleryOut"]) =>
    [
      g.watermark && "Watermark",
      g.screenshot_protection && (g.watermark ? "screenshot guard" : "Screenshot guard"),
    ]
      .filter(Boolean)
      .join(", ") || "Off",
  findMePage: (g: S["GalleryOut"]) => (g.on_studio_qr ? "On your studio QR" : "Not on your studio QR"),
  growth: (g: S["GalleryOut"]) => growthSummary(g),
};

/** How the couple and family get in: a PIN, or the album ID with the shoot date. */
export function AccessControl({ g, orderId, idPrefix = "g" }: GroupProps & { idPrefix?: string }) {
  const save = useSaveGallery(orderId);
  const [pin, setPin] = useState("");
  return (
    <div className="grid gap-4 sm:grid-cols-2">
      <div className="space-y-1.5">
        <Label htmlFor={`${idPrefix}-access`}>Clients open it with</Label>
        <NativeSelect
          id={`${idPrefix}-access`}
          value={g.access_mode}
          onChange={(e) => save({ access_mode: e.target.value as S["AccessMode"] })}
        >
          <option value="pin">A PIN</option>
          <option value="album_date">Album ID and shoot date</option>
        </NativeSelect>
      </div>
      {g.access_mode === "pin" ? (
        <div className="space-y-1.5">
          <Label htmlFor={`${idPrefix}-pin`}>
            {g.pin_set ? "Change PIN (6 digits)" : "Set a PIN (6 digits)"}
          </Label>
          <div className="flex gap-2">
            <Input
              id={`${idPrefix}-pin`}
              inputMode="numeric"
              value={pin}
              onChange={(e) => setPin(e.target.value.replace(/\D/g, ""))}
              maxLength={6}
              placeholder="e.g. 482915"
            />
            <Button
              variant="outline"
              disabled={pin.length !== 6}
              onClick={() => save({ pin }, "PIN saved").then(() => setPin(""))}
            >
              Save PIN
            </Button>
          </div>
          <p className="text-ink-muted text-caption">
            {g.pin_set ? "A PIN is set. Share it separately from the link." : "No PIN set yet."}
          </p>
        </div>
      ) : (
        <p className="text-ink-soft self-end text-sm">
          Album ID <span className="text-ink font-medium">{g.album_id}</span>, with the date of the first
          function. Share the album ID separately from the link.
        </p>
      )}
    </div>
  );
}

/** The two rules people set for album selection: how many photos, and by when. */
export function PickRules({ g, orderId }: GroupProps) {
  const save = useSaveGallery(orderId);
  const [limit, setLimit] = useState(g.pick_limit ? String(g.pick_limit) : "");
  const [deadline, setDeadline] = useState(g.selection_deadline ? g.selection_deadline.slice(0, 16) : "");
  return (
    <div className="grid gap-4 xl:grid-cols-2">
      <div className="space-y-1.5">
        <Label htmlFor="g-limit">Pick limit</Label>
        <div className="flex gap-2">
          <Input
            id="g-limit"
            inputMode="numeric"
            placeholder="No limit"
            value={limit}
            onChange={(e) => setLimit(e.target.value.replace(/\D/g, ""))}
          />
          <Button
            variant="outline"
            onClick={() =>
              save(limit ? { pick_limit: Number(limit) } : { clear_pick_limit: true }, "Pick limit saved")
            }
          >
            Save
          </Button>
        </div>
      </div>
      <div className="space-y-1.5">
        <Label htmlFor="g-deadline">Selection closes</Label>
        <div className="flex gap-2">
          <DateTimePicker
            id="g-deadline"
            value={deadline}
            onChange={setDeadline}
            timeLabel="Selection closes at"
            placeholder="No deadline"
          />
          <Button
            variant="outline"
            onClick={() =>
              save(
                deadline
                  ? { selection_deadline: new Date(deadline).toISOString() }
                  : { clear_deadline: true },
                "Deadline saved",
              )
            }
          >
            Save
          </Button>
        </div>
      </div>
    </div>
  );
}

/** Whether album selection is open, which buttons people get, and reminders. */
export function SelectionButtons({ g, orderId }: GroupProps) {
  const save = useSaveGallery(orderId);
  return (
    <>
      <SettingSwitch
        label="Album selection is open"
        checked={g.selection_enabled}
        onChange={(v) => save({ selection_enabled: v })}
      />
      <MarksChoice
        name="g-marks"
        value={g.selection_marks}
        onChange={(v) => save({ selection_marks: v }, "Buttons saved")}
      />
      <SettingSwitch
        label="WhatsApp reminders until they submit"
        help="Up to 5, spread over 3 weeks."
        checked={g.daily_reminders}
        onChange={(v) => save({ daily_reminders: v })}
      />
    </>
  );
}

/** Theme and photo order of the gallery the couple and family open. */
export function LookControl({ g, orderId }: GroupProps) {
  const save = useSaveGallery(orderId);
  return (
    <>
      <div className="space-y-1.5">
        <Label htmlFor="g-theme">Theme</Label>
        <div className="flex items-center gap-2">
          <NativeSelect
            id="g-theme"
            value={g.theme}
            onChange={(e) => save({ theme: e.target.value as S["Theme"] })}
          >
            {THEMES.map((t) => (
              <option key={t.value} value={t.value}>
                {t.label}
              </option>
            ))}
          </NativeSelect>
          {/* The theme's own colours (studio-chosen content), so the studio sees it before sharing. */}
          <span aria-hidden className="border-line flex h-10 shrink-0 overflow-hidden rounded-lg border">
            {themeSwatch(g.theme).map((c, i) => (
              <span key={i} className="w-5" style={{ background: c }} />
            ))}
          </span>
        </div>
      </div>
      <SettingSwitch
        label="Show the best photos first"
        help="Sharper photos lead each folder; the family's favourites show in a strip at the top."
        checked={g.best_first}
        onChange={(v) => save({ best_first: v }, v ? "Best photos first" : "Photos in upload order")}
      />
    </>
  );
}

export function FamilyDownloadsControl({ g, orderId }: GroupProps) {
  const save = useSaveGallery(orderId);
  return (
    <>
      <SettingSwitch
        label="Couple and family can download full-size"
        checked={g.client_downloads}
        onChange={(v) => save({ client_downloads: v })}
      />
      <div className="space-y-1.5">
        <Label htmlFor="g-client-size">Largest size for the couple and family</Label>
        <NativeSelect
          id="g-client-size"
          value={g.client_download_size}
          onChange={(e) =>
            save({ client_download_size: e.target.value as ClientSize }, "Download quality saved")
          }
        >
          <option value="original">Original from Drive</option>
          <option value="web">High (2048 px)</option>
        </NativeSelect>
      </div>
    </>
  );
}

/** Who sees what: every photo, or only the ones a guest appears in. */
export function VisibilityControl({ g, orderId }: GroupProps) {
  const save = useSaveGallery(orderId);
  return (
    <div className="space-y-1.5">
      <Label htmlFor="g-visibility">Who sees what</Label>
      <NativeSelect
        id="g-visibility"
        value={g.visibility}
        onChange={(e) => save({ visibility: e.target.value as S["Visibility"] })}
      >
        <option value="private">Everyone with access sees all photos</option>
        <option value="face_only">Guests see only photos they appear in</option>
      </NativeSelect>
    </div>
  );
}

export function GuestDownloadsControl({ g, orderId }: GroupProps) {
  const save = useSaveGallery(orderId);
  return (
    <div className="grid items-end gap-4 sm:grid-cols-2">
      <SettingSwitch
        label="Guests can download (2048 px)"
        checked={g.guest_downloads}
        onChange={(v) => save({ guest_downloads: v })}
      />
      <div className="space-y-1.5">
        <Label htmlFor="g-guest-size">Largest size for guests</Label>
        <NativeSelect
          id="g-guest-size"
          value={g.guest_download_size}
          onChange={(e) =>
            save({ guest_download_size: e.target.value as GuestSize }, "Download quality saved")
          }
        >
          <option value="web">High (2048 px)</option>
          <option value="social">Social (1080 px)</option>
        </NativeSelect>
      </div>
    </div>
  );
}

export function GrowthControl({ g, orderId }: GroupProps) {
  const save = useSaveGallery(orderId);
  return (
    <>
      <InstagramStepSetting
        checked={g.instagram_step}
        instagram={g.studio_instagram}
        onChange={(v) => save({ instagram_step: v }, v ? "Guests see your follow card" : "Follow card off")}
      />
      <GuestDetailsSetting
        idPrefix="g"
        value={g.guest_details}
        onChange={(v) => save({ guest_details: v }, "Guest details saved")}
      />
    </>
  );
}

export function ProtectionControl({ g, orderId }: GroupProps) {
  const save = useSaveGallery(orderId);
  return (
    <>
      <SettingSwitch
        label="Watermark for viewers and guests"
        help="Your studio name on photos shown to viewers and guests. The couple's downloads stay clean."
        checked={g.watermark}
        onChange={(v) => save({ watermark: v })}
      />
      <WatermarkLook />
      <SettingSwitch
        label="Discourage screenshots"
        help="Blocks right-click and blurs photos when the window loses focus. Phones can't fully stop screenshots."
        checked={g.screenshot_protection}
        onChange={(v) => save({ screenshot_protection: v })}
      />
    </>
  );
}

/** Turns Spotlight on for this event. It cannot be turned off again (it uses an AI event). */
export function FindMeSwitch({ g, orderId }: GroupProps) {
  const save = useSaveGallery(orderId);
  return (
    <SettingSwitch
      label={`${FIND_ME} for this event`}
      help={
        g.ai_enabled
          ? "On for this event."
          : "Uses one AI event from your plan. Turn it on before uploading for the best small-face matches."
      }
      checked={g.ai_enabled}
      disabled={g.ai_enabled}
      onChange={(v) => v && save({ ai_enabled: true }, `${FIND_ME} is on`)}
    />
  );
}

/** The studio QR listing and the look of this event's Spotlight page. */
export function FindMePageControl({ g, orderId }: GroupProps) {
  const save = useSaveGallery(orderId);
  return (
    <>
      <SettingSwitch
        label="List on your studio QR"
        help={
          g.ai_enabled
            ? "Guests who scan your studio QR find this event by the couple's name while it is shared."
            : `Turn on ${FIND_ME} first; only events with it appear on the studio QR.`
        }
        checked={g.on_studio_qr}
        disabled={!g.ai_enabled && !g.on_studio_qr}
        onChange={(v) =>
          save({ on_studio_qr: v }, v ? "Listed on your studio QR" : "Removed from your studio QR")
        }
      />
      <div className="flex items-start justify-between gap-4">
        <div className="min-w-0">
          <p className="text-ink text-sm font-medium">{FIND_ME} page look</p>
          <p className="text-ink-soft text-sm">
            Cover photo, title, colours and fonts of this event&apos;s page.
          </p>
        </div>
        <Link
          href={`/settings/guest-page?event=${orderId}`}
          className="text-burgundy shrink-0 text-sm font-medium underline-offset-2 hover:underline"
        >
          Design
        </Link>
      </div>
    </>
  );
}

export function LockUploadsControl({ g, orderId }: GroupProps) {
  const save = useSaveGallery(orderId);
  return (
    <SettingSwitch
      label="Delivered: lock uploads"
      help="Photographers and editors can no longer add photos. Owners and managers still can."
      checked={g.uploads_locked}
      onChange={(v) => save({ uploads_locked: v }, v ? "Uploads locked" : "Uploads open again")}
    />
  );
}
