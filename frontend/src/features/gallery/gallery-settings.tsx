"use client";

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
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import type { S } from "@/features/studio-data";
import { ApiError } from "@/lib/api/errors";
import { formatDate } from "@/lib/format";

import { THEMES, useUpdateGallery } from "./api";
import {
  DownloadQualitySetting,
  downloadLabel,
  growthSummary,
  GuestDetailsSetting,
  InstagramStepSetting,
} from "./growth-settings";
import { MarksChoice, marksLabel } from "./marks-choice";
import { WatermarkLook } from "./watermark-designer";
import { themeSwatch } from "./client/shared";

export type SettingsGroup =
  "access" | "see" | "downloads" | "protection" | "guests" | "growth" | "selection" | "delivery";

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

const on = (v: boolean, yes: string, no: string) => (v ? yes : no);

/** A short line per group saying how it is set, so the closed list reads at a glance. */
export function settingsSummary(g: S["GalleryOut"]): Record<SettingsGroup, string> {
  const theme = THEMES.find((t) => t.value === g.theme)?.label ?? g.theme;
  const downloads = [
    g.client_downloads && `family ${downloadLabel(g.client_download_size)}`,
    g.guest_downloads && `guests ${downloadLabel(g.guest_download_size)}`,
  ].filter(Boolean);
  const protection = [g.watermark && "watermark", g.screenshot_protection && "screenshot guard"].filter(
    Boolean,
  );
  return {
    access: g.access_mode === "pin" ? (g.pin_set ? "PIN set" : "No PIN set yet") : "Album ID and shoot date",
    see: [
      g.visibility === "face_only" ? "Guests see only their photos" : "Everyone sees all photos",
      theme,
      g.best_first ? "best first" : null,
    ]
      .filter(Boolean)
      .join(", "),
    downloads: downloads.length ? `On: ${downloads.join(", ")}` : "Off",
    protection: protection.length ? `On: ${protection.join(", ")}` : "Off",
    guests: g.ai_enabled
      ? `Selfie search on${g.on_studio_qr ? ", on your studio QR" : ""}`
      : "Selfie search off",
    selection: g.selection_enabled
      ? [
          "Open",
          g.selection_marks === "all" ? null : marksLabel(g.selection_marks),
          g.pick_limit ? `up to ${g.pick_limit} each` : null,
          g.selection_deadline ? `closes ${formatDate(g.selection_deadline)}` : null,
          g.daily_reminders ? "reminders on" : null,
        ]
          .filter(Boolean)
          .join(", ")
      : "Closed",
    growth: growthSummary(g),
    delivery: on(g.uploads_locked, "Uploads locked", "Uploads open"),
  };
}

/**
 * Every setting of one gallery, in a side panel of groups that open one at a time. Each switch saves
 * at once. Opened from the gallery tab's status bar; the booking's daily work stays on the tab itself.
 */
export function GallerySettingsSheet({
  g,
  orderId,
  open,
  onOpenChange,
  group,
  onGroupChange,
}: {
  g: S["GalleryOut"];
  orderId: string;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  group: SettingsGroup | null;
  onGroupChange: (group: SettingsGroup | null) => void;
}) {
  const summary = settingsSummary(g);
  return (
    <Sheet open={open} onOpenChange={onOpenChange}>
      <SheetContent side="right" className="bg-paper w-full gap-0 p-0 sm:max-w-lg">
        <SheetHeader className="border-line border-b px-5 py-4 pr-12 sm:px-6">
          <SheetTitle>Gallery settings</SheetTitle>
          <SheetDescription className="text-ink-soft">
            For {g.title}. Changes save as you make them. New galleries start from your{" "}
            <Link href="/settings/gallery" className="text-burgundy underline-offset-2 hover:underline">
              gallery defaults
            </Link>
            .
          </SheetDescription>
        </SheetHeader>
        <div className="flex-1 overflow-y-auto p-4 sm:p-6">
          <Accordion
            value={group ? [group] : []}
            onValueChange={(v) => onGroupChange((v[0] as SettingsGroup | undefined) ?? null)}
          >
            <Group value="access" title="How clients get in" summary={summary.access}>
              <AccessGroup g={g} orderId={orderId} />
            </Group>
            <Group value="see" title="What people see" summary={summary.see}>
              <SeeGroup g={g} orderId={orderId} />
            </Group>
            <Group value="downloads" title="Downloads" summary={summary.downloads}>
              <DownloadsGroup g={g} orderId={orderId} />
            </Group>
            <Group value="protection" title="Protection" summary={summary.protection}>
              <ProtectionGroup g={g} orderId={orderId} />
            </Group>
            <Group value="guests" title="Guest selfie search" summary={summary.guests}>
              <GuestsGroup g={g} orderId={orderId} />
            </Group>
            <Group value="growth" title="Guests and growth" summary={summary.growth}>
              <GrowthGroup g={g} orderId={orderId} />
            </Group>
            <Group value="selection" title="Album selection rules" summary={summary.selection}>
              <SelectionGroup g={g} orderId={orderId} />
            </Group>
            <Group value="delivery" title="After delivery" summary={summary.delivery}>
              <DeliveryGroup g={g} orderId={orderId} />
            </Group>
          </Accordion>
        </div>
      </SheetContent>
    </Sheet>
  );
}

function Group({
  value,
  title,
  summary,
  children,
}: {
  value: SettingsGroup;
  title: string;
  summary: string;
  children: React.ReactNode;
}) {
  return (
    <AccordionItem value={value}>
      <AccordionTrigger title={title} summary={summary} />
      <AccordionPanel>{children}</AccordionPanel>
    </AccordionItem>
  );
}

type GroupProps = { g: S["GalleryOut"]; orderId: string };

function AccessGroup({ g, orderId }: GroupProps) {
  const save = useSaveGallery(orderId);
  const [pin, setPin] = useState("");
  return (
    <>
      <div className="space-y-1.5">
        <Label htmlFor="g-access">Clients open it with</Label>
        <NativeSelect
          id="g-access"
          value={g.access_mode}
          onChange={(e) => save({ access_mode: e.target.value as S["AccessMode"] })}
        >
          <option value="pin">A PIN</option>
          <option value="album_date">Album ID and shoot date</option>
        </NativeSelect>
      </div>
      {g.access_mode === "pin" ? (
        <div className="space-y-1.5">
          <Label htmlFor="g-pin">{g.pin_set ? "Change PIN (6 digits)" : "Set a PIN (6 digits)"}</Label>
          <div className="flex gap-2">
            <Input
              id="g-pin"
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
        <p className="text-ink-soft text-sm">
          Album ID <span className="text-ink font-medium">{g.album_id}</span>, with the date of the first
          function. Share the album ID separately from the link.
        </p>
      )}
    </>
  );
}

function SeeGroup({ g, orderId }: GroupProps) {
  const save = useSaveGallery(orderId);
  return (
    <>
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

function DownloadsGroup({ g, orderId }: GroupProps) {
  const save = useSaveGallery(orderId);
  return (
    <>
      <SettingSwitch
        label="Couple and family can download full-size"
        checked={g.client_downloads}
        onChange={(v) => save({ client_downloads: v })}
      />
      <SettingSwitch
        label="Guests can download (2048 px)"
        checked={g.guest_downloads}
        onChange={(v) => save({ guest_downloads: v })}
      />
      <DownloadQualitySetting
        idPrefix="g"
        guest={g.guest_download_size}
        client={g.client_download_size}
        onGuest={(v) => save({ guest_download_size: v }, "Download quality saved")}
        onClient={(v) => save({ client_download_size: v }, "Download quality saved")}
      />
    </>
  );
}

function GrowthGroup({ g, orderId }: GroupProps) {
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

function ProtectionGroup({ g, orderId }: GroupProps) {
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

function GuestsGroup({ g, orderId }: GroupProps) {
  const save = useSaveGallery(orderId);
  return (
    <>
      <SettingSwitch
        label="Selfie photo search for guests"
        help={
          g.ai_enabled
            ? "On for this event."
            : "Uses one AI event from your plan. Turn it on before uploading for the best small-face matches."
        }
        checked={g.ai_enabled}
        disabled={g.ai_enabled}
        onChange={(v) => v && save({ ai_enabled: true }, "Selfie search is on")}
      />
      <SettingSwitch
        label="List on your studio QR"
        help={
          g.ai_enabled
            ? "Guests who scan your studio QR find this event by the couple's name while it is shared."
            : "Turn on selfie search first; only events with it appear on the studio QR."
        }
        checked={g.on_studio_qr}
        disabled={!g.ai_enabled && !g.on_studio_qr}
        onChange={(v) =>
          save({ on_studio_qr: v }, v ? "Listed on your studio QR" : "Removed from your studio QR")
        }
      />
      <div className="flex items-start justify-between gap-4">
        <div className="min-w-0">
          <p className="text-ink text-sm font-medium">Guest page look</p>
          <p className="text-ink-soft text-sm">
            Cover photo, title, colours and fonts of this event&apos;s selfie search page.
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

function SelectionGroup({ g, orderId }: GroupProps) {
  const save = useSaveGallery(orderId);
  const [limit, setLimit] = useState(g.pick_limit ? String(g.pick_limit) : "");
  const [deadline, setDeadline] = useState(g.selection_deadline ? g.selection_deadline.slice(0, 16) : "");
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
    </>
  );
}

function DeliveryGroup({ g, orderId }: GroupProps) {
  const save = useSaveGallery(orderId);
  return (
    <>
      <SettingSwitch
        label="Delivered: lock uploads"
        help="Photographers and editors can no longer add photos. Owners and managers still can."
        checked={g.uploads_locked}
        onChange={(v) => save({ uploads_locked: v }, v ? "Uploads locked" : "Uploads open again")}
      />
      <p className="text-ink-muted text-caption">Links work until {formatDate(g.expires_at)}.</p>
    </>
  );
}
