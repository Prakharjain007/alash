"use client";

import Link from "next/link";

import { SettingSwitch } from "@/components/shared/setting-row";
import { Label } from "@/components/ui/label";
import { NativeSelect } from "@/components/ui/native-select";
import type { S } from "@/features/studio-data";

type Ask = S["GuestDetailsAsk"];
type AskValue = Ask["name"];
export type GuestSize = S["GalleryDefaults"]["guest_download_size"];
export type ClientSize = S["GalleryDefaults"]["client_download_size"];

/**
 * Guests and growth settings (owner decisions 2026-11-29), shared by a gallery's settings sheet and
 * Settings > Gallery defaults. Each is off by default, shown to guests after the consent screen and
 * never to the couple or family choosing photos.
 */

const FIELDS: { key: keyof Ask; label: string }[] = [
  { key: "name", label: "Name" },
  { key: "mobile", label: "Mobile" },
  { key: "email", label: "Email" },
];

const ASK_LABEL: Record<AskValue, string> = { off: "Don't ask", optional: "Optional", required: "Required" };

/** "Asks name (required), mobile" for the closed group's summary. */
export function growthSummary(v: { instagram_step: boolean; guest_details: Ask }): string {
  const asked = FIELDS.filter((f) => v.guest_details[f.key] !== "off").map(
    (f) => `${f.label.toLowerCase()}${v.guest_details[f.key] === "required" ? " (required)" : ""}`,
  );
  const parts = [
    v.instagram_step ? "Follow card on" : null,
    asked.length ? `asks ${asked.join(", ")}` : null,
  ].filter(Boolean);
  return parts.length ? parts.join(", ") : "Off";
}

export function InstagramStepSetting({
  checked,
  instagram,
  onChange,
}: {
  checked: boolean;
  /** The studio profile's Instagram link; undefined when not known here. */
  instagram?: string | null;
  onChange: (value: boolean) => void;
}) {
  const missing = instagram === null;
  return (
    <SettingSwitch
      label="Invite guests to follow you on Instagram and Facebook"
      help={
        missing ? (
          <>
            Add your Instagram or Facebook link in{" "}
            <Link href="/settings/studio" className="text-burgundy underline-offset-2 hover:underline">
              Studio profile
            </Link>{" "}
            first.
          </>
        ) : (
          "A small card beside their photos with your Instagram and Facebook links. Optional: it never blocks the photos, and they can close it. We can't see who followed."
        )
      }
      checked={checked}
      disabled={missing && !checked}
      onChange={onChange}
    />
  );
}

export function GuestDetailsSetting({
  idPrefix,
  value,
  onChange,
}: {
  idPrefix: string;
  value: Ask;
  onChange: (value: Ask) => void;
}) {
  return (
    <fieldset className="space-y-3">
      <legend className="text-ink text-sm font-medium">Ask guests for their details</legend>
      <p className="text-ink-muted text-caption">
        After the consent screen, before they search. A required mobile is confirmed with a WhatsApp code.
        Guests can tick that you may contact them; details are deleted when the gallery expires.
      </p>
      <div className="grid gap-3 sm:grid-cols-3">
        {FIELDS.map((f) => (
          <div key={f.key} className="space-y-1.5">
            <Label htmlFor={`${idPrefix}-ask-${f.key}`}>{f.label}</Label>
            <NativeSelect
              id={`${idPrefix}-ask-${f.key}`}
              value={value[f.key]}
              onChange={(e) => onChange({ ...value, [f.key]: e.target.value as AskValue })}
            >
              {(Object.keys(ASK_LABEL) as AskValue[]).map((a) => (
                <option key={a} value={a}>
                  {ASK_LABEL[a]}
                </option>
              ))}
            </NativeSelect>
          </div>
        ))}
      </div>
    </fieldset>
  );
}

/** The largest copy each side may download. Uploads always keep the original in Drive. */
export function DownloadQualitySetting({
  idPrefix,
  guest,
  client,
  onGuest,
  onClient,
}: {
  idPrefix: string;
  guest: GuestSize;
  client: ClientSize;
  onGuest: (value: GuestSize) => void;
  onClient: (value: ClientSize) => void;
}) {
  return (
    <div className="grid gap-3 sm:grid-cols-2">
      <div className="space-y-1.5">
        <Label htmlFor={`${idPrefix}-client-size`}>Largest size for the couple and family</Label>
        <NativeSelect
          id={`${idPrefix}-client-size`}
          value={client}
          onChange={(e) => onClient(e.target.value as ClientSize)}
        >
          <option value="original">Original from Drive</option>
          <option value="web">High (2048 px)</option>
        </NativeSelect>
      </div>
      <div className="space-y-1.5">
        <Label htmlFor={`${idPrefix}-guest-size`}>Largest size for guests</Label>
        <NativeSelect
          id={`${idPrefix}-guest-size`}
          value={guest}
          onChange={(e) => onGuest(e.target.value as GuestSize)}
        >
          <option value="web">High (2048 px)</option>
          <option value="social">Social (1080 px)</option>
        </NativeSelect>
      </div>
    </div>
  );
}

export function downloadLabel(size: GuestSize | ClientSize): string {
  return { original: "original", web: "2048 px", social: "1080 px" }[size];
}
