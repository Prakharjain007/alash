"use client";

import Image from "next/image";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";

import { Clapperboard, Globe } from "lucide-react";

import { TONE_TILE } from "@/components/shared/tone";
import { cn } from "@/lib/utils";

import { InviteMaker } from "./invite-maker";
import styles from "./makers.module.css";

const looks = [
  { name: "Nightfall", paper: "#19233f", accent: "#d6b88a", ink: "#fff3dc" },
  { name: "Saffron", paper: "#702f35", accent: "#ffcc8c", ink: "#fff5e5" },
  { name: "Evergreen", paper: "#203d34", accent: "#cad899", ink: "#f9f1df" },
] as const;
const start = {
  look: 0,
  title: "",
  subtitle: "",
  color: "#fff3dc",
  y: 50,
  size: 64,
  duration: 10,
  motion: "still",
  photo: "",
  photoX: 25,
  photoY: 12,
  photoWidth: 50,
  photoHeight: 24,
  mask: false,
  maskColor: "#ffffff",
};
type Design = typeof start;
type Template = { design: Design; artwork: File | null; music: File | null };

async function savedTemplate(id: string, write?: Template): Promise<Template | undefined> {
  const database = await new Promise<IDBDatabase>((resolve, reject) => {
    const request = indexedDB.open("slate-video-invitations", 1);
    request.onupgradeneeded = () => request.result.createObjectStore("templates");
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  });
  try {
    return await new Promise((resolve, reject) => {
      const tx = database.transaction("templates", write ? "readwrite" : "readonly");
      const store = tx.objectStore("templates");
      const request = write ? store.put(write, id) : store.get(id);
      tx.oncomplete = () => resolve(write ? undefined : request.result);
      tx.onabort = () => reject(tx.error);
      tx.onerror = () => reject(tx.error);
    });
  } finally {
    database.close();
  }
}

async function serverTemplate(name: string, write?: Template): Promise<Template | undefined> {
  const url = "/api/v1/invitation-video/template?name=" + encodeURIComponent(name);
  if (write) {
    const body = new FormData();
    body.set("design", JSON.stringify(write.design));
    if (write.artwork) body.set("artwork", write.artwork);
    if (write.music) body.set("music", write.music);
    const token = document.cookie
      .split("; ")
      .find((x) => x.startsWith("csrf_token="))
      ?.slice(11);
    const response = await fetch(url, {
      method: "PUT",
      body,
      headers: token ? { "X-CSRF-Token": decodeURIComponent(token) } : {},
    });
    if (!response.ok) throw new Error("Save failed");
    return;
  }
  const response = await fetch(url, { cache: "no-store" });
  if (response.status === 404) return;
  if (!response.ok) throw new Error("Load failed");
  const parts = await response.formData();
  return {
    design: { ...start, ...JSON.parse(String(parts.get("design"))) },
    artwork: parts.get("artwork") as File | null,
    music: parts.get("music") as File | null,
  };
}

function paint(canvas: HTMLCanvasElement, design: Design, backdrop: boolean, photo?: HTMLImageElement) {
  canvas.width = 720;
  canvas.height = 1280;
  const context = canvas.getContext("2d");
  if (!context) return;
  const look = looks[design.look];
  if (backdrop) {
    context.fillStyle = look.paper;
    context.fillRect(0, 0, 720, 1280);
    context.strokeStyle = look.accent;
    context.lineWidth = 2;
    context.strokeRect(38, 38, 644, 1204);
    context.strokeRect(52, 52, 616, 1176);
    for (const y of [220, 1060]) {
      context.beginPath();
      context.ellipse(360, y, 125, 52, 0, 0, Math.PI * 2);
      context.stroke();
    }
    return;
  }
  if (photo) {
    const width = design.photoWidth * 7.2,
      height = design.photoHeight * 12.8;
    const scale = Math.max(width / photo.naturalWidth, height / photo.naturalHeight);
    const sw = width / scale,
      sh = height / scale;
    context.drawImage(
      photo,
      (photo.naturalWidth - sw) / 2,
      (photo.naturalHeight - sh) / 2,
      sw,
      sh,
      design.photoX * 7.2,
      design.photoY * 12.8,
      width,
      height,
    );
  }
  const y = design.y * 12.8;
  if (design.mask) {
    context.fillStyle = design.maskColor;
    context.fillRect(24, y - design.size * 0.7, 672, design.size * 2.2 + 16);
  }
  context.textAlign = "center";
  context.textBaseline = "middle";
  context.fillStyle = design.color;
  context.font = `${design.size}px Georgia, serif`;
  context.fillText(design.title, 360, y, 620);
  context.font = `${Math.floor(design.size / 2)}px system-ui, sans-serif`;
  context.fillText(design.subtitle, 360, y + design.size + 12, 620);
}

function canvasFile(canvas: HTMLCanvasElement, name: string) {
  return new Promise<File>((resolve, reject) =>
    canvas.toBlob(
      (blob) =>
        blob
          ? resolve(new File([blob], name, { type: "image/png" }))
          : reject(new Error("Unable to prepare artwork.")),
      "image/png",
    ),
  );
}

function VideoMaker({ studioId }: { studioId: string }) {
  const [design, setDesign] = useState(start);
  const [asset, setAsset] = useState<{ artwork: File; source: string } | null>(null);
  const { artwork = null, source = "" } = asset ?? {};
  const [music, setMusic] = useState<File | null>(null);
  const [result, setResult] = useState("");
  const [templateName, setTemplateName] = useState("Wedding invitation");
  const [status, setStatus] = useState("");
  const [busy, setBusy] = useState(false);
  const overlay = useRef<HTMLCanvasElement>(null);
  const background = useRef<HTMLCanvasElement>(null);
  const artworkInput = useRef<HTMLInputElement>(null);
  const musicInput = useRef<HTMLInputElement>(null);
  const isVideo = Boolean(artwork && (artwork.type === "video/mp4" || /\.mp4$/i.test(artwork.name)));

  useEffect(
    () => () => {
      if (source) URL.revokeObjectURL(source);
    },
    [source],
  );
  useEffect(
    () => () => {
      if (result) URL.revokeObjectURL(result);
    },
    [result],
  );

  useEffect(() => {
    if (overlay.current) paint(overlay.current, design, false);
    if (background.current) paint(background.current, design, true);
    if (!design.photo) return;
    let active = true;
    const image = new window.Image();
    image.onload = () => {
      if (active && overlay.current) paint(overlay.current, design, false, image);
    };
    image.src = design.photo;
    return () => {
      active = false;
    };
  }, [design, artwork]);

  function update(next: Partial<Design>) {
    setDesign({ ...design, ...next });
    setResult("");
  }

  function setArtwork(file: File | null) {
    setAsset(file ? { artwork: file, source: URL.createObjectURL(file) } : null);
    setResult("");
  }

  async function renderVideo() {
    if (!overlay.current) return;
    setBusy(true);
    setResult("");
    setStatus("Rendering video on the server…");
    try {
      const payload = new FormData();
      if (design.photo) {
        const photo = new window.Image();
        photo.src = design.photo;
        await photo.decode();
        paint(overlay.current, design, false, photo);
      }
      const visual = artwork ?? (background.current && (await canvasFile(background.current, "artwork.png")));
      if (!visual) throw new Error("Choose a design or upload artwork.");
      payload.append("artwork", visual);
      payload.append("overlay", await canvasFile(overlay.current, "overlay.png"));
      payload.append("artwork_kind", isVideo ? "video" : "image");
      payload.append("motion", design.motion);
      payload.append("duration", String(design.duration));
      if (music) payload.append("music", music);
      const token = document.cookie
        .split("; ")
        .find((entry) => entry.startsWith("csrf_token="))
        ?.slice(11);
      const response = await fetch("/api/v1/invitation-video/render", {
        method: "POST",
        body: payload,
        headers: token ? { "X-CSRF-Token": decodeURIComponent(token) } : {},
      });
      if (!response.ok) {
        const error = await response.json().catch(() => null);
        throw new Error(error?.error?.message ?? `Video export failed (${response.status}).`);
      }
      setResult(URL.createObjectURL(await response.blob()));
      setStatus("Your MP4 is ready.");
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Video export failed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className={styles.workspace}>
      <nav className={styles.mobilePreviewNav} aria-label="Builder navigation">
        <a href="#video-invitation-preview-editor">Edit</a>
        <a href="#video-invitation-preview">Preview</a>
      </nav>
      <form
        id="video-invitation-preview-editor"
        className={styles.editor}
        onSubmit={(event) => {
          event.preventDefault();
          void renderVideo();
        }}
      >
        <nav className={styles.row} aria-label="Video options">
          <a href="#video-invitation-art" className={styles.link}>
            Artwork
          </a>
          <a href="#video-invitation-content" className={styles.link}>
            Names and photos
          </a>
          <a href="#video-invitation-motion" className={styles.link}>
            Motion and music
          </a>
          <a href="#video-invitation-templates" className={styles.link}>
            Saved templates
          </a>
        </nav>
        <fieldset disabled={busy} id="video-invitation-art">
          <legend>Artwork</legend>
          <div className={styles.options}>
            {looks.map((look, index) => (
              <label key={look.name}>
                <input
                  type="radio"
                  name="video-look"
                  checked={!artwork && index === design.look}
                  onChange={() => {
                    setArtwork(null);
                    if (artworkInput.current) artworkInput.current.value = "";
                    update({ look: index, color: look.ink });
                  }}
                />
                {look.name}
              </label>
            ))}
          </div>
          <label>
            Use your existing invitation
            <input
              ref={artworkInput}
              type="file"
              accept="image/png,image/jpeg,image/webp,video/mp4"
              onChange={(event) => {
                setArtwork(event.target.files?.[0] ?? null);
              }}
            />
          </label>
          {artwork && <p>{artwork.name}</p>}
          <p>
            PNG, JPEG, WebP or MP4 up to 20 MB. The full upload fits inside the portrait frame. Add optional
            text on top.
          </p>
        </fieldset>
        <fieldset disabled={busy} id="video-invitation-content">
          <legend>Names, date and photo</legend>
          <label>
            <input
              type="checkbox"
              checked={design.mask}
              onChange={(event) => update({ mask: event.target.checked })}
            />
            Cover existing text
          </label>
          {design.mask && (
            <label>
              Cover colour
              <input
                type="color"
                value={design.maskColor}
                onChange={(event) => update({ maskColor: event.target.value })}
              />
            </label>
          )}
          <label>
            Replacement photo
            <input
              type="file"
              accept="image/jpeg,image/png,image/webp"
              onChange={async (event) => {
                const file = event.target.files?.[0];
                if (!file) return;
                try {
                  const bitmap = await createImageBitmap(file);
                  const canvas = document.createElement("canvas");
                  const scale = Math.min(1, 1280 / Math.max(bitmap.width, bitmap.height));
                  canvas.width = Math.max(1, Math.round(bitmap.width * scale));
                  canvas.height = Math.max(1, Math.round(bitmap.height * scale));
                  canvas.getContext("2d")?.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
                  bitmap.close();
                  const photo = canvas.toDataURL("image/jpeg", 0.9);
                  setDesign((previous) => ({ ...previous, photo }));
                  setResult("");
                } catch {
                  setStatus("This photo could not be opened.");
                }
              }}
            />
          </label>
          {design.photo && (
            <div className={styles.fields}>
              {(["photoX", "photoY", "photoWidth", "photoHeight"] as const).map((key, i) => (
                <label key={key}>
                  {["Photo left", "Photo top", "Photo width", "Photo height"][i]} (%)
                  <input
                    type="range"
                    min={i < 2 ? 0 : 1}
                    max={100}
                    value={design[key]}
                    onChange={(event) => update({ [key]: Number(event.target.value) })}
                  />
                </label>
              ))}
              <button type="button" onClick={() => update({ photo: "" })}>
                Remove photo layer
              </button>
            </div>
          )}
          <label>
            Title
            <input
              value={design.title}
              maxLength={90}
              onChange={(event) => update({ title: event.target.value })}
            />
          </label>
          <label>
            Details
            <input
              value={design.subtitle}
              maxLength={140}
              onChange={(event) => update({ subtitle: event.target.value })}
            />
          </label>
          <div className={styles.fields}>
            <label>
              Text colour
              <input
                type="color"
                value={design.color}
                onChange={(event) => update({ color: event.target.value })}
              />
            </label>
            <label>
              Vertical position
              <input
                type="range"
                min={8}
                max={85}
                value={design.y}
                onChange={(event) => update({ y: Number(event.target.value) })}
              />
            </label>
            <label>
              Title size
              <input
                type="range"
                min={28}
                max={100}
                value={design.size}
                onChange={(event) => update({ size: Number(event.target.value) })}
              />
            </label>
          </div>
        </fieldset>
        <fieldset disabled={busy} id="video-invitation-motion">
          <legend>Motion and soundtrack</legend>
          <div className={styles.fields}>
            <label>
              Animation
              <select value={design.motion} onChange={(event) => update({ motion: event.target.value })}>
                <option value="still">Keep artwork as-is</option>
                <option value="fade">Fade in</option>
                <option value="zoom">Slow zoom</option>
                <option value="rise">Text rises</option>
              </select>
            </label>
            <label>
              Duration (seconds)
              <input
                type="number"
                min={5}
                max={20}
                required
                value={design.duration}
                onChange={(event) => update({ duration: Number(event.target.value) })}
              />
            </label>
          </div>
          <label>
            Upload music (MP3, WAV or M4A)
            <input
              ref={musicInput}
              type="file"
              accept=".mp3,.wav,.m4a"
              onChange={(event) => {
                setMusic(event.target.files?.[0] ?? null);
                setResult("");
              }}
            />
          </label>
          {music && (
            <p>
              {music.name}{" "}
              <button
                type="button"
                onClick={() => {
                  setMusic(null);
                  setResult("");
                  if (musicInput.current) musicInput.current.value = "";
                }}
              >
                Remove song
              </button>
            </p>
          )}
        </fieldset>
        <fieldset id="video-invitation-templates" disabled={busy}>
          <legend>Saved templates</legend>
          <label>
            Template name
            <input
              maxLength={80}
              value={templateName}
              onChange={(event) => setTemplateName(event.target.value)}
            />
          </label>
          <div className={styles.row}>
            <button
              type="button"
              disabled={busy || !templateName.trim()}
              onClick={async () => {
                try {
                  await serverTemplate(templateName.trim(), { design, artwork, music });
                  setStatus("Template saved to your studio.");
                } catch {
                  setStatus("The template could not be saved to your studio.");
                }
              }}
            >
              Save reusable template
            </button>
            <button
              type="button"
              disabled={busy || !templateName.trim()}
              onClick={async () => {
                try {
                  const saved =
                    (await serverTemplate(templateName.trim())) ??
                    (await savedTemplate(`${studioId}:${templateName.trim()}`));
                  if (!saved) {
                    setStatus("No template found with this name.");
                    return;
                  }
                  setDesign({ ...start, ...saved.design });
                  setArtwork(saved.artwork);
                  setMusic(saved.music);
                  if (artworkInput.current) artworkInput.current.value = "";
                  if (musicInput.current) musicInput.current.value = "";
                  setStatus("Template loaded.");
                } catch {
                  setStatus("The saved template could not be opened.");
                }
              }}
            >
              Load saved template
            </button>
          </div>
        </fieldset>
        <button type="submit" className={styles.primary} disabled={busy}>
          Create video (MP4)
        </button>
        <p role="status">{status}</p>
      </form>
      <aside id="video-invitation-preview" aria-label="Video invitation preview">
        {result && (
          <>
            <video src={result} controls playsInline className={styles.videoFrame} />
            <a href={result} download="slate-video-invitation.mp4">
              Download MP4
            </a>
          </>
        )}
        <div className={styles.videoFrame} hidden={Boolean(result)}>
          {artwork ? (
            source &&
            (isVideo ? (
              <video src={source} autoPlay muted loop playsInline />
            ) : (
              <Image src={source} alt="Uploaded invitation artwork" width={720} height={1280} unoptimized />
            ))
          ) : (
            <canvas ref={background} aria-hidden />
          )}
          <canvas className={styles.overlay} ref={overlay} aria-label="Editable invitation text overlay" />
        </div>
      </aside>
    </div>
  );
}

export function InvitationStudio({ studioId, bookingId }: { studioId?: string; bookingId?: string }) {
  const [mode, setMode] = useState<"website" | "video">("website");
  return (
    <>
      <div role="group" aria-label="Invitation format" className="mb-6 grid gap-3 sm:grid-cols-2">
        {(
          [
            ["website", "Website invitation", Globe, "A link with the schedule, map and RSVP"],
            ["video", "Video invitation", Clapperboard, "A short MP4 for WhatsApp status and groups"],
          ] as const
        ).map(([value, name, Icon, line]) => {
          const on = mode === value;
          return (
            <button
              key={value}
              type="button"
              aria-pressed={on}
              onClick={() => setMode(value)}
              className={cn(
                "bg-surface focus-visible:ring-ring/50 flex items-center gap-3 rounded-2xl border p-4 text-left transition-[border-color,box-shadow] outline-none focus-visible:ring-3",
                on ? "border-rani ring-rani/20 shadow-card ring-3" : "border-line hover:border-burgundy/50",
              )}
            >
              <span
                aria-hidden
                className={cn(
                  "flex size-10 shrink-0 items-center justify-center rounded-xl",
                  on ? "bg-primary text-primary-foreground shadow-cta" : TONE_TILE.brand,
                )}
              >
                <Icon className="size-5" />
              </span>
              <span className="min-w-0">
                <span className="text-ink block text-sm font-semibold">{name}</span>
                <span className="text-ink-soft block text-xs">{line}</span>
              </span>
            </button>
          );
        })}
      </div>
      <div hidden={mode !== "website"}>
        <InviteMaker studioId={studioId} bookingId={bookingId} />
      </div>
      <div hidden={mode !== "video"}>
        {studioId ? (
          <VideoMaker studioId={studioId} />
        ) : (
          <p>
            <Link href="/invitations">Open Video invitations in your Slate studio</Link> to upload artwork,
            add music and render an MP4.
          </p>
        )}
      </div>
    </>
  );
}
