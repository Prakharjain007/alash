"use client";

import { useState } from "react";
import { toast } from "sonner";

import { PageHeader } from "@/components/layout/page";
import { SettingSwitch } from "@/components/shared/setting-row";
import { ErrorState, RowsSkeleton } from "@/components/shared/states";
import { Accordion, AccordionItem, AccordionPanel, AccordionTrigger } from "@/components/ui/accordion";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { NativeSelect } from "@/components/ui/native-select";
import { useCan } from "@/features/auth/me-context";
import { THEMES, useGalleryDefaults, useSaveGalleryDefaults } from "@/features/gallery/api";
import {
  DownloadQualitySetting,
  downloadLabel,
  growthSummary,
  GuestDetailsSetting,
  InstagramStepSetting,
} from "@/features/gallery/growth-settings";
import { MarksChoice, marksLabel } from "@/features/gallery/marks-choice";
import { WatermarkLook } from "@/features/gallery/watermark-designer";
import type { S } from "@/features/studio-data";

/** Studios saved before the guest form existed have no defaults for it: ask for nothing. */
const NO_GUEST_DETAILS: S["GuestDetailsAsk"] = { name: "off", mobile: "off", email: "off" };
import { ApiError } from "@/lib/api/errors";
import { formatPaise } from "@/lib/format";

type D = S["GalleryDefaults"];

export default function GalleryDefaultsPage() {
  const q = useGalleryDefaults();
  return (
    <>
      <PageHeader
        title="New gallery setup"
        description="Every new gallery starts with these. Galleries you already have keep their own settings; change those on the booking."
      />
      {q.isPending ? (
        <RowsSkeleton rows={4} />
      ) : q.isError ? (
        <ErrorState error={q.error} onRetry={() => q.refetch()} />
      ) : (
        <Defaults d={q.data} />
      )}
    </>
  );
}

function Defaults({ d }: { d: D }) {
  const can = useCan();
  const mutation = useSaveGalleryDefaults();
  const [group, setGroup] = useState<string | null>("access");
  const readOnly = !can("studio.manage");

  async function save(change: Partial<D>, done = "Saved") {
    try {
      await mutation.mutateAsync({ ...d, ...change });
      toast.success(done);
    } catch (e) {
      toast.error(
        e instanceof ApiError ? (Object.values(e.fieldErrors())[0] ?? e.message) : "Couldn't save.",
      );
    }
  }

  const theme = THEMES.find((t) => t.value === d.theme)?.label ?? d.theme;
  const downloads = [
    d.client_downloads && `family ${downloadLabel(d.client_download_size)}`,
    d.guest_downloads && `guests ${downloadLabel(d.guest_download_size)}`,
  ].filter(Boolean);
  const protection = [d.watermark && "watermark", d.screenshot_protection && "screenshot guard"].filter(
    Boolean,
  );
  const selection = d.selection_enabled
    ? [
        "Open",
        d.selection_marks === "all" ? null : marksLabel(d.selection_marks),
        d.pick_limit ? `up to ${d.pick_limit} each` : null,
        d.selection_days ? `closes after ${d.selection_days} days` : "no deadline",
        d.daily_reminders ? "reminders on" : null,
      ]
        .filter(Boolean)
        .join(", ")
    : "Closed";

  return (
    <fieldset disabled={readOnly} className="space-y-3">
      {readOnly ? <p className="text-ink-soft text-sm">Only the owner can change these.</p> : null}
      <Accordion value={group ? [group] : []} onValueChange={(v) => setGroup((v[0] as string) ?? null)}>
        <AccordionItem value="access">
          <AccordionTrigger
            title="How clients get in"
            summary={d.access_mode === "pin" ? "A PIN you set on each gallery" : "Album ID and shoot date"}
          />
          <AccordionPanel>
            <div className="space-y-1.5">
              <Label htmlFor="d-access">Clients open new galleries with</Label>
              <NativeSelect
                id="d-access"
                value={d.access_mode}
                onChange={(e) => save({ access_mode: e.target.value as D["access_mode"] })}
              >
                <option value="pin">A PIN (you set it on each gallery)</option>
                <option value="album_date">Album ID and shoot date</option>
              </NativeSelect>
            </div>
          </AccordionPanel>
        </AccordionItem>

        <AccordionItem value="see">
          <AccordionTrigger
            title="What people see"
            summary={[
              d.visibility === "face_only" ? "Guests see only their photos" : "Everyone sees all photos",
              theme,
              d.best_first ? "best first" : null,
            ]
              .filter(Boolean)
              .join(", ")}
          />
          <AccordionPanel>
            <div className="space-y-1.5">
              <Label htmlFor="d-visibility">Who sees what</Label>
              <NativeSelect
                id="d-visibility"
                value={d.visibility}
                onChange={(e) => save({ visibility: e.target.value as D["visibility"] })}
              >
                <option value="private">Everyone with access sees all photos</option>
                <option value="face_only">Guests see only photos they appear in</option>
              </NativeSelect>
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="d-theme">Theme</Label>
              <NativeSelect
                id="d-theme"
                value={d.theme}
                onChange={(e) => save({ theme: e.target.value as D["theme"] })}
              >
                {THEMES.map((t) => (
                  <option key={t.value} value={t.value}>
                    {t.label}
                  </option>
                ))}
              </NativeSelect>
            </div>
            <SettingSwitch
              label="Show the best photos first"
              help="Sharper photos lead each folder; the family's favourites show in a strip at the top."
              checked={d.best_first}
              onChange={(v) => save({ best_first: v })}
            />
          </AccordionPanel>
        </AccordionItem>

        <AccordionItem value="downloads">
          <AccordionTrigger
            title="Downloads"
            summary={downloads.length ? `On: ${downloads.join(", ")}` : "Off"}
          />
          <AccordionPanel>
            <SettingSwitch
              label="Couple and family can download full-size"
              checked={d.client_downloads}
              onChange={(v) => save({ client_downloads: v })}
            />
            <SettingSwitch
              label="Guests can download (2048 px)"
              checked={d.guest_downloads}
              onChange={(v) => save({ guest_downloads: v })}
            />
            <DownloadQualitySetting
              idPrefix="d"
              guest={d.guest_download_size}
              client={d.client_download_size}
              onGuest={(v) => save({ guest_download_size: v }, "Download quality saved")}
              onClient={(v) => save({ client_download_size: v }, "Download quality saved")}
            />
          </AccordionPanel>
        </AccordionItem>

        <AccordionItem value="protection">
          <AccordionTrigger
            title="Protection"
            summary={protection.length ? `On: ${protection.join(", ")}` : "Off"}
          />
          <AccordionPanel>
            <SettingSwitch
              label="Watermark for viewers and guests"
              help="Your studio name on photos shown to viewers and guests. The couple's downloads stay clean."
              checked={d.watermark}
              onChange={(v) => save({ watermark: v })}
            />
            <WatermarkLook />
            <SettingSwitch
              label="Discourage screenshots"
              help="Blocks right-click and blurs photos when the window loses focus. Phones can't fully stop screenshots."
              checked={d.screenshot_protection}
              onChange={(v) => save({ screenshot_protection: v })}
            />
          </AccordionPanel>
        </AccordionItem>

        <AccordionItem value="growth">
          <AccordionTrigger
            title="Guests and growth"
            summary={growthSummary({ ...d, guest_details: d.guest_details ?? NO_GUEST_DETAILS })}
          />
          <AccordionPanel>
            <InstagramStepSetting checked={d.instagram_step} onChange={(v) => save({ instagram_step: v })} />
            <GuestDetailsSetting
              idPrefix="d"
              value={d.guest_details ?? NO_GUEST_DETAILS}
              onChange={(v) => save({ guest_details: v }, "Guest details saved")}
            />
          </AccordionPanel>
        </AccordionItem>

        <AccordionItem value="selection">
          <AccordionTrigger title="Album selection" summary={selection} />
          <AccordionPanel>
            <SettingSwitch
              label="Album selection is open"
              checked={d.selection_enabled}
              onChange={(v) => save({ selection_enabled: v })}
            />
            <MarksChoice
              name="d-marks"
              value={d.selection_marks}
              onChange={(v) => save({ selection_marks: v }, "Buttons saved")}
            />
            <SettingSwitch
              label="WhatsApp reminders until they submit"
              help="Up to 5, spread over 3 weeks."
              checked={d.daily_reminders}
              onChange={(v) => save({ daily_reminders: v })}
            />
            <NumberSetting
              id="d-limit"
              label="Pick limit per person"
              placeholder="No limit"
              value={d.pick_limit}
              onSave={(v) => save({ pick_limit: v }, "Pick limit saved")}
            />
            <NumberSetting
              id="d-days"
              label="Selection closes after (days)"
              placeholder="No deadline"
              value={d.selection_days}
              onSave={(v) => save({ selection_days: v }, "Deadline saved")}
            />
          </AccordionPanel>
        </AccordionItem>

        <AccordionItem value="links">
          <AccordionTrigger title="How long links work" summary={`${d.validity_days} days`} />
          <AccordionPanel>
            <NumberSetting
              id="d-validity"
              label="Links work for (days)"
              placeholder="365"
              value={d.validity_days}
              required
              onSave={(v) => save({ validity_days: v ?? 365 }, "Saved")}
              hint="Between 7 and 365 days. Your plan may keep shared galleries live for less."
            />
          </AccordionPanel>
        </AccordionItem>

        <AccordionItem value="renewal">
          <AccordionTrigger
            title="Paid renewal by the family"
            summary={
              d.renewal_price_paise
                ? `${formatPaise(d.renewal_price_paise)} for ${d.renewal_days ?? 365} days`
                : "Off"
            }
          />
          <AccordionPanel>
            <div className="space-y-4">
              <p className="text-ink-soft text-sm">
                45 days before a gallery closes, the family sees an offer to keep it open longer. They pay you
                directly (your UPI link for the exact amount), you confirm, and the date moves and the payment
                is recorded.
              </p>
              <NumberSetting
                id="d-renewal-price"
                label="Renewal price (rupees)"
                placeholder="No offer"
                value={d.renewal_price_paise ? Math.round(d.renewal_price_paise / 100) : null}
                onSave={(v) => save({ renewal_price_paise: v ? v * 100 : null }, "Saved")}
                hint="Leave empty to not offer renewals."
              />
              <NumberSetting
                id="d-renewal-days"
                label="Keeps the gallery open for (days)"
                placeholder="365"
                value={d.renewal_days ?? 365}
                required
                onSave={(v) => save({ renewal_days: v ?? 365 }, "Saved")}
                hint="Between 30 and 730 days. Your plan may allow less."
              />
            </div>
          </AccordionPanel>
        </AccordionItem>
      </Accordion>
    </fieldset>
  );
}

function NumberSetting({
  id,
  label,
  placeholder,
  value,
  required,
  hint,
  onSave,
}: {
  id: string;
  label: string;
  placeholder: string;
  value: number | null | undefined;
  required?: boolean;
  hint?: string;
  onSave: (value: number | null) => void;
}) {
  const [text, setText] = useState(value ? String(value) : "");
  return (
    <div className="space-y-1.5">
      <Label htmlFor={id}>{label}</Label>
      <div className="flex gap-2">
        <Input
          id={id}
          inputMode="numeric"
          placeholder={placeholder}
          value={text}
          onChange={(e) => setText(e.target.value.replace(/\D/g, ""))}
        />
        <Button
          variant="outline"
          disabled={required && !text}
          onClick={() => onSave(text ? Number(text) : null)}
        >
          Save
        </Button>
      </div>
      {hint ? <p className="text-ink-muted text-caption">{hint}</p> : null}
    </div>
  );
}
