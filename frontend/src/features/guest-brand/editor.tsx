"use client";

import { Check, ImagePlus, Info, Trash2 } from "lucide-react";
import Link from "next/link";
import { useId, useMemo, useRef, useState } from "react";
import { toast } from "sonner";

import { FormActions, FormSection, FormSections, Field } from "@/components/shared/form-layout";
import { ErrorState, RowsSkeleton } from "@/components/shared/states";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { useCan } from "@/features/auth/me-context";
import { useStudio, type S } from "@/features/studio-data";
import { WhiteLabelSetting } from "@/features/studio/white-label";
import { ApiError } from "@/lib/api/errors";
import { showError } from "@/lib/notify";
import { cn } from "@/lib/utils";

import {
  IMAGE_LIMITS,
  IMAGE_TYPES,
  uploadBrandImage,
  useGuestBrand,
  useGuestBrandOptions,
  useResetGuestBrand,
  useSaveGuestBrand,
  type BrandOut,
  type ImageKind,
} from "./api";
import { GuestFonts } from "./guest-hero";
import {
  applyTemplate,
  contrastNotes,
  fontStack,
  isHex,
  MAX_OVERLAY,
  MIN_OVERLAY,
  palette,
  previewLook,
  type GuestLook,
} from "./look";
import { GuestPreview } from "./preview";

type Options = S["GuestBrandOptions"];

/** The preview takes a column, so sections stack their title above the fields until the page is wide. */
// Title above the controls at every width: beside the phone preview there is no room for a title column.
const STACK = "md:grid-cols-1 md:gap-5";

/**
 * The guest page look: a template, then any part of it (words, cover and logo, colours, fonts,
 * shape) with a live phone preview. Without `orderId` it is the studio's look; with one, that event's
 * own look (it starts from the studio's, and can go back to it).
 */
export function GuestBrandEditor({ orderId }: { orderId?: string }) {
  const brand = useGuestBrand(orderId);
  const options = useGuestBrandOptions();
  if (brand.isPending || options.isPending) return <RowsSkeleton rows={6} />;
  if (brand.isError) return <ErrorState error={brand.error} onRetry={() => brand.refetch()} />;
  if (options.isError) return <ErrorState error={options.error} onRetry={() => options.refetch()} />;
  // a fresh editor whenever the saved look changes underneath (saved, reset, another tab)
  return (
    <Editor
      key={`${brand.data.saved}-${brand.dataUpdatedAt}`}
      orderId={orderId}
      brand={brand.data}
      options={options.data}
    />
  );
}

type Images = { cover: string | null; logo: string | null };

function Editor({ orderId, brand, options }: { orderId?: string; brand: BrandOut; options: Options }) {
  const can = useCan();
  const readOnly = orderId ? !can("media.manage") : !can("studio.manage");
  const save = useSaveGuestBrand(orderId);
  const [look, setLook] = useState<GuestLook>(brand.look);
  const [keys, setKeys] = useState<Images>({ cover: brand.cover_key, logo: brand.logo_key });
  const [urls, setUrls] = useState<Images>({ cover: brand.cover_url, logo: brand.logo_url });
  const [dirty, setDirty] = useState(false);

  const change = (patch: Partial<GuestLook>) => {
    setLook((l) => ({ ...l, ...patch }));
    setDirty(true);
  };
  const p = useMemo(() => palette(look), [look]);
  const notes = useMemo(() => contrastNotes(look, p), [look, p]);
  const allFaces = useMemo(() => options.fonts.flatMap((f) => f.faces), [options.fonts]);
  const fonts = useMemo(() => {
    const wanted = new Set([`gb-${look.heading_font}`, `gb-${look.body_font}`]);
    return allFaces.filter((f) => wanted.has(f.family));
  }, [allFaces, look.heading_font, look.body_font]);

  async function submit() {
    try {
      await save.mutateAsync({ look, cover_key: keys.cover, logo_key: keys.logo });
      toast.success(orderId ? "Saved this event's Spotlight page" : "Saved your Spotlight page");
    } catch (e) {
      showError(e, "Couldn't save the Spotlight page.");
    }
  }

  const headingFonts = options.fonts.filter((f) => f.heading);
  const bodyFonts = options.fonts.filter((f) => f.body);
  const studioName = brand.studio_name;
  const title = brand.event_title ?? "Aanya & Kabir's wedding";

  return (
    <div className="grid gap-8 lg:grid-cols-[minmax(0,1fr)_19rem] lg:items-start">
      {/* every template's title face, for the thumbnails */}
      <GuestFonts
        faces={allFaces.filter((f) =>
          options.templates.some((t) => `gb-${t.look.heading_font}` === f.family),
        )}
      />
      <div className="lg:sticky lg:top-8 lg:order-2">
        <GuestPreview
          look={previewLook(look, { cover_url: urls.cover, logo_url: urls.logo, fonts })}
          studioName={studioName}
          title={title}
          logoUrl={urls.logo}
          whiteLabel={brand.white_label}
        />
      </div>

      <form
        className="min-w-0 lg:order-1"
        onSubmit={(e) => {
          e.preventDefault();
          void submit();
        }}
      >
        <fieldset disabled={readOnly} className="min-w-0">
          <FormSections>
            {orderId ? <EventScope orderId={orderId} saved={brand.saved} dirty={dirty} /> : null}

            <FormSection
              className={STACK}
              title="Template"
              description="A starting point. Change any part of it below."
            >
              <div
                role="radiogroup"
                aria-label="Template"
                className="grid grid-cols-[repeat(auto-fill,minmax(9.5rem,1fr))] gap-3"
              >
                {options.templates.map((t) => {
                  const on = look.template === t.id;
                  const card = (
                    <button
                      type="button"
                      role="radio"
                      aria-checked={on}
                      onClick={() => {
                        setLook((l) => applyTemplate(l, t));
                        setDirty(true);
                      }}
                      className={cn(
                        "group focus-visible:ring-burgundy/40 rounded-xl border p-1.5 text-left outline-none focus-visible:ring-3",
                        on ? "border-oxblood ring-oxblood ring-1" : "border-line hover:border-line-strong",
                      )}
                    >
                      <TemplateSwatch template={t} />
                      <span className="text-ink mt-2 flex items-center gap-1 px-1 pb-1 text-sm leading-snug font-medium">
                        {on ? <Check className="text-burgundy size-3.5" aria-hidden /> : null}
                        {t.name}
                      </span>
                      {/* read aloud with the name; shown to sighted users in the tooltip */}
                      <span className="sr-only">. {t.description}</span>
                    </button>
                  );
                  return (
                    <Tooltip key={t.id}>
                      <TooltipTrigger render={card} />
                      <TooltipContent className="max-w-60">{t.description}</TooltipContent>
                    </Tooltip>
                  );
                })}
              </div>
            </FormSection>

            <FormSection className={STACK} title="Words" description="What guests read first.">
              <Field
                label="Studio name on the page"
                htmlFor="gb-name"
                hint={`Leave empty to use "${studioName}".`}
              >
                <Input
                  id="gb-name"
                  maxLength={80}
                  value={look.display_name ?? ""}
                  placeholder={studioName}
                  onChange={(e) => change({ display_name: e.target.value || null })}
                />
              </Field>
              {orderId ? (
                <Field label="Event title" htmlFor="gb-title" hint="Leave empty to use the gallery's title.">
                  <Input
                    id="gb-title"
                    maxLength={160}
                    value={look.event_title ?? ""}
                    placeholder={brand.event_title ?? ""}
                    onChange={(e) => change({ event_title: e.target.value || null })}
                  />
                </Field>
              ) : null}
              <Field
                label="Welcome line"
                htmlFor="gb-welcome"
                hint="One short line under the title. Optional."
              >
                <Input
                  id="gb-welcome"
                  maxLength={200}
                  value={look.welcome ?? ""}
                  placeholder="Thank you for celebrating with us"
                  onChange={(e) => change({ welcome: e.target.value || null })}
                />
              </Field>
            </FormSection>

            <FormSection
              className={STACK}
              title="Cover photo and logo"
              description="The cover sits behind the title. Pick a photo without guests' faces up close."
            >
              <ImagePicker
                kind="cover"
                label="Cover photo"
                url={urls.cover}
                onPicked={(key, url) => {
                  setKeys((k) => ({ ...k, cover: key }));
                  setUrls((u) => ({ ...u, cover: url }));
                  setDirty(true);
                }}
              />
              {urls.cover ? (
                <>
                  <FocusPicker
                    url={urls.cover}
                    x={look.focal_x}
                    y={look.focal_y}
                    onChange={(focal_x, focal_y) => change({ focal_x, focal_y })}
                  />
                  <div className="grid gap-4 sm:grid-cols-2">
                    <Field label="Fit" htmlFor="gb-fit">
                      <NativeSelect
                        id="gb-fit"
                        value={look.cover_fit}
                        onChange={(e) => change({ cover_fit: e.target.value as GuestLook["cover_fit"] })}
                      >
                        <option value="cover">Fill the space (crops the edges)</option>
                        <option value="contain">Show the whole photo</option>
                      </NativeSelect>
                    </Field>
                    <Range
                      label="Darken behind the title"
                      value={look.overlay}
                      min={MIN_OVERLAY}
                      max={MAX_OVERLAY}
                      suffix="%"
                      onChange={(v) => change({ overlay: v })}
                    />
                  </div>
                </>
              ) : null}
              <ImagePicker
                kind="logo"
                label="Logo"
                url={urls.logo}
                hint="Without one, the logo from Studio details is used."
                onPicked={(key, url) => {
                  setKeys((k) => ({ ...k, logo: key }));
                  setUrls((u) => ({ ...u, logo: url }));
                  setDirty(true);
                }}
              />
            </FormSection>

            <FormSection
              className={STACK}
              title="Colours"
              description="Text colours are worked out for you and kept readable."
            >
              <Segmented
                label="Page"
                value={look.mode}
                options={[
                  ["light", "Light"],
                  ["dark", "Dark"],
                ]}
                onChange={(mode) => change({ mode })}
              />
              <Field label="Page colour" htmlFor="gb-tone">
                <NativeSelect
                  id="gb-tone"
                  value={look.tone}
                  onChange={(e) => {
                    const tone = e.target.value as GuestLook["tone"];
                    change({
                      tone,
                      background: tone === "custom" ? (look.background ?? p.bg) : look.background,
                    });
                  }}
                >
                  <option value="neutral">Neutral</option>
                  <option value="warm">Warm</option>
                  <option value="tinted">A tint of the accent</option>
                  <option value="custom">My own colour</option>
                </NativeSelect>
              </Field>
              {look.tone === "custom" ? (
                <ColourField
                  label="Your page colour"
                  value={look.background ?? p.bg}
                  onChange={(background) => change({ background })}
                />
              ) : null}
              <ColourField
                label="Accent colour"
                value={look.accent}
                onChange={(accent) => change({ accent })}
              />
              {notes.length ? (
                <div role="status" className="bg-info-subtle text-info flex gap-2 rounded-lg p-3 text-sm">
                  <Info className="mt-0.5 size-4 shrink-0" aria-hidden />
                  <ul className="space-y-1">
                    {notes.map((n) => (
                      <li key={n}>{n}</li>
                    ))}
                  </ul>
                </div>
              ) : (
                <p className="text-success text-sm" role="status">
                  Every text colour reads at 4.5:1 or better.
                </p>
              )}
            </FormSection>

            <FormSection
              className={STACK}
              title="Fonts"
              description="Bundled with the app: nothing loads from other sites."
            >
              <Field label="Title font" htmlFor="gb-heading">
                <NativeSelect
                  id="gb-heading"
                  value={look.heading_font}
                  onChange={(e) => change({ heading_font: e.target.value as GuestLook["heading_font"] })}
                >
                  {headingFonts.map((f) => (
                    <option key={f.id} value={f.id}>
                      {f.label}
                      {f.kind === "script" ? " (script, titles only)" : ""}
                    </option>
                  ))}
                </NativeSelect>
              </Field>
              <Field label="Text font" htmlFor="gb-body">
                <NativeSelect
                  id="gb-body"
                  value={look.body_font}
                  onChange={(e) => change({ body_font: e.target.value as GuestLook["body_font"] })}
                >
                  {bodyFonts.map((f) => (
                    <option key={f.id} value={f.id}>
                      {f.label}
                    </option>
                  ))}
                </NativeSelect>
              </Field>
            </FormSection>

            <FormSection className={STACK} title="Layout and shape">
              <Segmented
                label="Top of the page"
                value={look.hero}
                options={[
                  ["cover", "Photo behind title"],
                  ["framed", "Photo in an arch"],
                  ["minimal", "Title only"],
                ]}
                onChange={(hero) => change({ hero })}
              />
              <Segmented
                label="Photo grid"
                value={look.grid}
                options={[
                  ["square", "Even squares"],
                  ["masonry", "Natural shapes"],
                  ["editorial", "Featured + tiles"],
                ]}
                onChange={(grid) => change({ grid })}
              />
              <Segmented
                label="Corners"
                value={look.corners}
                options={[
                  ["square", "Sharp"],
                  ["soft", "Soft"],
                  ["round", "Round"],
                ]}
                onChange={(corners) => change({ corners })}
              />
              <Segmented
                label="Buttons"
                value={look.buttons}
                options={[
                  ["filled", "Filled"],
                  ["outline", "Outline"],
                  ["pill", "Pill"],
                ]}
                onChange={(buttons) => change({ buttons })}
              />
            </FormSection>

            {!orderId ? <Branding brand={brand} /> : null}
          </FormSections>
          {!readOnly ? (
            <FormActions className="border-line-strong bg-surface shadow-card sticky bottom-2 z-10 mt-4 rounded-xl border py-3 pr-16 pl-4 sm:px-5">
              {dirty ? <span className="text-ink-muted mr-auto text-sm">Unsaved changes</span> : null}
              <Button type="submit" state={save.status} disabled={save.isPending || !dirty}>
                {save.isPending ? "Saving…" : "Save Spotlight page"}
              </Button>
            </FormActions>
          ) : null}
        </fieldset>
      </form>
    </div>
  );
}

function TemplateSwatch({ template }: { template: S["GuestTemplate"] }) {
  const p = template.palette;
  // studio-chosen content: the template's own colours, like a gallery theme swatch
  return (
    <span
      aria-hidden
      className="relative flex aspect-[4/3] flex-col justify-end overflow-hidden rounded-lg p-2.5"
      style={{ background: p.bg, color: p.ink }}
    >
      <span
        className="absolute inset-x-0 top-0 h-1/2"
        style={{
          background:
            template.look.hero === "minimal" ? p.tint : `linear-gradient(160deg, ${p.tint}, ${p.accent})`,
          borderRadius: template.look.hero === "framed" ? "999px 999px 0 0" : undefined,
          margin: template.look.hero === "framed" ? "0.375rem 22% 0" : undefined,
        }}
      />
      <span
        className="relative truncate text-lg leading-tight"
        style={{ fontFamily: fontStack(template.look.heading_font) }}
      >
        Aa
      </span>
      <span
        className="relative mt-1.5 h-2.5 w-14"
        style={{
          background: template.look.buttons === "outline" ? "transparent" : p.accent,
          border: `1.5px solid ${p.accent}`,
          borderRadius: template.look.buttons === "pill" ? 999 : 3,
        }}
      />
    </span>
  );
}

function Segmented<T extends string>({
  label,
  value,
  options,
  onChange,
}: {
  label: string;
  value: T;
  options: [T, string][];
  onChange: (v: T) => void;
}) {
  const id = useId();
  return (
    <div className="space-y-1.5">
      <p id={id} className="text-ink text-sm font-medium">
        {label}
      </p>
      <div role="radiogroup" aria-labelledby={id} className="flex flex-wrap gap-2">
        {options.map(([v, text]) => (
          <button
            key={v}
            type="button"
            role="radio"
            aria-checked={value === v}
            onClick={() => onChange(v)}
            className={cn(
              "focus-visible:ring-burgundy/40 min-h-10 rounded-lg border px-3 text-sm outline-none focus-visible:ring-3",
              value === v
                ? "border-oxblood bg-oxblood text-paper"
                : "border-line-strong bg-surface text-ink hover:bg-champagne-subtle",
            )}
          >
            {text}
          </button>
        ))}
      </div>
    </div>
  );
}

/**
 * The part of the cover kept in view on narrow screens: drag the point on the photo, or tap where
 * it should be. The point is a focusable control too, so arrow keys move it (Shift for 10%).
 */
function FocusPicker({
  url,
  x,
  y,
  onChange,
}: {
  url: string;
  x: number;
  y: number;
  onChange: (x: number, y: number) => void;
}) {
  const hintId = useId();
  const pad = useRef<HTMLDivElement>(null);
  const clamp = (v: number) => Math.round(Math.min(100, Math.max(0, v)));

  function moveTo(event: React.PointerEvent<HTMLDivElement>) {
    const box = pad.current?.getBoundingClientRect();
    if (!box || box.width === 0 || box.height === 0) return;
    onChange(
      clamp(((event.clientX - box.left) / box.width) * 100),
      clamp(((event.clientY - box.top) / box.height) * 100),
    );
  }

  function onKeyDown(event: React.KeyboardEvent<HTMLButtonElement>) {
    const step = event.shiftKey ? 10 : 1;
    const moves: Record<string, [number, number]> = {
      ArrowLeft: [-step, 0],
      ArrowRight: [step, 0],
      ArrowUp: [0, -step],
      ArrowDown: [0, step],
    };
    const move = moves[event.key];
    if (!move) return;
    event.preventDefault();
    onChange(clamp(x + move[0]), clamp(y + move[1]));
  }

  return (
    <div className="space-y-1.5">
      <div className="text-ink flex justify-between text-sm font-medium">
        Keep in view
        <span className="text-ink-muted font-normal tabular-nums">
          {x}% across, {y}% down
        </span>
      </div>
      <div
        ref={pad}
        className="border-line-strong relative cursor-crosshair touch-none overflow-hidden rounded-lg border select-none"
        onPointerDown={(event) => {
          event.currentTarget.setPointerCapture(event.pointerId);
          moveTo(event);
        }}
        onPointerMove={(event) => {
          if (event.currentTarget.hasPointerCapture(event.pointerId)) moveTo(event);
        }}
      >
        {/* eslint-disable-next-line @next/next/no-img-element -- the studio's own upload, shown as picked */}
        <img src={url} alt="" draggable={false} className="block max-h-64 w-full object-contain" />
        <button
          type="button"
          aria-label={`Focus point: ${x}% across, ${y}% down`}
          aria-describedby={hintId}
          onKeyDown={onKeyDown}
          className="bg-surface/30 focus-visible:ring-burgundy border-surface shadow-overlay absolute size-7 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 outline-none focus-visible:ring-2"
          style={{ left: `${x}%`, top: `${y}%` }}
        />
      </div>
      <p id={hintId} className="text-ink-muted text-caption">
        Drag the point to the part that must stay on screen, such as the couple&apos;s faces. Arrow keys move
        it too.
      </p>
    </div>
  );
}

function Range({
  label,
  value,
  min,
  max,
  suffix,
  onChange,
}: {
  label: string;
  value: number;
  min: number;
  max: number;
  suffix: string;
  onChange: (v: number) => void;
}) {
  const id = useId();
  return (
    <div className="space-y-1.5">
      <label htmlFor={id} className="text-ink flex justify-between text-sm font-medium">
        {label}
        <span className="text-ink-muted font-normal tabular-nums">
          {value}
          {suffix}
        </span>
      </label>
      <input
        id={id}
        type="range"
        min={min}
        max={max}
        value={value}
        onChange={(e) => onChange(Number(e.target.value))}
        className="accent-oxblood h-10 w-full"
      />
    </div>
  );
}

/** A colour well plus its hex, kept in step; only full #rrggbb values are passed on. */
function ColourField({
  label,
  value,
  onChange,
}: {
  label: string;
  value: string;
  onChange: (v: string) => void;
}) {
  const id = useId();
  const [text, setText] = useState(value);
  const [shown, setShown] = useState(value);
  if (shown !== value) {
    // the picker or a template changed it: show the new value
    setShown(value);
    setText(value);
  }
  return (
    <Field label={label} htmlFor={id} hint={isHex(text) ? undefined : "Use a colour like #7a5a2f."}>
      <div className="flex items-center gap-2">
        <input
          type="color"
          aria-label={`${label} picker`}
          value={value}
          onChange={(e) => onChange(e.target.value)}
          className="border-line-strong size-10 shrink-0 cursor-pointer rounded-lg border bg-transparent p-1"
        />
        <Input
          id={id}
          value={text}
          maxLength={7}
          className="w-32 font-mono"
          onChange={(e) => {
            setText(e.target.value);
            if (isHex(e.target.value)) onChange(e.target.value.toLowerCase());
          }}
        />
      </div>
    </Field>
  );
}

function ImagePicker({
  kind,
  label,
  url,
  hint,
  onPicked,
}: {
  kind: ImageKind;
  label: string;
  url: string | null;
  hint?: string;
  onPicked: (key: string | null, url: string | null) => void;
}) {
  const input = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const limit = IMAGE_LIMITS[kind];

  async function pick(file: File) {
    setError(null);
    if (!(IMAGE_TYPES as readonly string[]).includes(file.type))
      return setError("Use a PNG, JPEG or WebP image.");
    if (file.size > limit.bytes) return setError(`The ${label.toLowerCase()} must be under ${limit.label}.`);
    setBusy(true);
    try {
      const key = await uploadBrandImage(kind, file);
      onPicked(key, URL.createObjectURL(file));
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "The upload didn't finish. Try again.");
    } finally {
      setBusy(false);
      if (input.current) input.current.value = "";
    }
  }

  return (
    <div className="flex items-center gap-4">
      <div
        className={cn(
          "border-line bg-surface-sunken flex shrink-0 items-center justify-center overflow-hidden rounded-lg border",
          kind === "cover" ? "h-16 w-24" : "size-16",
        )}
      >
        {url ? (
          // eslint-disable-next-line @next/next/no-img-element -- the studio's own upload (signed or local)
          <img
            src={url}
            alt=""
            className={cn("size-full", kind === "cover" ? "object-cover" : "object-contain")}
          />
        ) : (
          <ImagePlus className="text-ink-muted size-5" aria-hidden />
        )}
      </div>
      <div className="min-w-0 space-y-1.5">
        <p className="text-ink text-sm font-medium">{label}</p>
        <input
          ref={input}
          type="file"
          accept={IMAGE_TYPES.join(",")}
          className="sr-only"
          aria-label={`${label} file`}
          onChange={(e) => e.target.files?.[0] && pick(e.target.files[0])}
        />
        <div className="flex flex-wrap gap-2">
          <Button type="button" variant="outline" disabled={busy} onClick={() => input.current?.click()}>
            {busy ? "Uploading…" : url ? `Replace ${label.toLowerCase()}` : `Add ${label.toLowerCase()}`}
          </Button>
          {url ? (
            <Button
              type="button"
              variant="ghost"
              aria-label={`Remove ${label.toLowerCase()}`}
              onClick={() => onPicked(null, null)}
            >
              <Trash2 className="size-4" aria-hidden />
              Remove
            </Button>
          ) : null}
        </div>
        <p className="text-ink-muted text-caption">
          PNG, JPEG or WebP, up to {limit.label}. {hint}
        </p>
        {error ? (
          <p role="alert" className="text-danger text-sm">
            {error}
          </p>
        ) : null}
      </div>
    </div>
  );
}

/** Event scope: whether this event follows the studio's look, and the way back to it. */
function EventScope({ orderId, saved, dirty }: { orderId: string; saved: boolean; dirty: boolean }) {
  const reset = useResetGuestBrand(orderId);
  return (
    <div className="border-line bg-surface shadow-card flex flex-col gap-3 rounded-2xl border p-5 sm:flex-row sm:items-center sm:justify-between">
      <p className="text-ink-soft text-sm">
        {saved
          ? "This event has its own Spotlight page look."
          : dirty
            ? "Saving gives this event its own look. Other events keep the studio's."
            : "This event uses your studio's Spotlight page look. Change anything to give it its own."}
      </p>
      {saved ? (
        <Button
          type="button"
          variant="outline"
          state={reset.status}
          disabled={reset.isPending}
          onClick={() =>
            reset.mutate(undefined, {
              onSuccess: () => toast.success("This event uses the studio's look again"),
              onError: (e) => showError(e, "Couldn't change it."),
            })
          }
        >
          Use the studio&apos;s look
        </Button>
      ) : null}
    </div>
  );
}

/** "Made with Studio Slate" stays on free plans and trials; paid plans with white label can hide it. */
function Branding({ brand }: { brand: BrandOut }) {
  const studio = useStudio();
  if (brand.white_label_allowed && studio.data) return <WhiteLabelSetting studio={studio.data} />;
  return (
    <FormSection className={STACK} title="Our name on the page">
      <p className="text-ink-soft text-sm">
        Guest pages end with a small &ldquo;Made with Studio Slate&rdquo; credit. Paid plans with white label
        can hide it; free plans and trials always show it.{" "}
        <Link href="/settings/plan" className="text-burgundy underline-offset-2 hover:underline">
          See plans
        </Link>
      </p>
    </FormSection>
  );
}
