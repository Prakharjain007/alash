/**
 * The web-size copies a share link shows, made on the studio's computer so the original never has to
 * reach our storage: a 2048 px display copy and a 400 px thumbnail, both WebP. Same edges and
 * qualities as the server makes for booking photos (`media/processing.py`). Works on the page and in
 * a Web Worker (`media/uploads/copies.worker.ts`), where there is no `document`.
 */

const DISPLAY_EDGE = 2048;
const THUMB_EDGE = 400;
const DISPLAY_QUALITY = 0.75;
const THUMB_QUALITY = 0.65;

export type WebCopies = { display: Blob; thumb: Blob; width: number; height: number };

/** A problem the studio can act on; its message is shown as is. */
export class WebCopyError extends Error {}

function fit(width: number, height: number, edge: number): [number, number] {
  const scale = Math.min(1, edge / Math.max(width, height));
  return [Math.max(1, Math.round(width * scale)), Math.max(1, Math.round(height * scale))];
}

type Canvas = HTMLCanvasElement | OffscreenCanvas;

function newCanvas(width: number, height: number): Canvas {
  if (typeof document === "undefined") return new OffscreenCanvas(width, height);
  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;
  return canvas;
}

function draw(source: CanvasImageSource, width: number, height: number): Canvas {
  const canvas = newCanvas(width, height);
  const ctx = canvas.getContext("2d") as CanvasRenderingContext2D | OffscreenCanvasRenderingContext2D | null;
  if (!ctx) throw new WebCopyError("This browser can't make web copies. Use Chrome or Edge.");
  ctx.imageSmoothingQuality = "high";
  ctx.drawImage(source, 0, 0, width, height);
  return canvas;
}

async function webp(canvas: Canvas, quality: number): Promise<Blob> {
  const blob =
    "convertToBlob" in canvas
      ? await canvas.convertToBlob({ type: "image/webp", quality })
      : await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, "image/webp", quality));
  // Browsers that can't write WebP silently hand back a PNG.
  if (!blob || blob.type !== "image/webp") {
    throw new WebCopyError("This browser can't make web copies. Use Chrome or Edge.");
  }
  return blob;
}

export async function makeWebCopies(file: Blob): Promise<WebCopies> {
  let bitmap: ImageBitmap;
  try {
    bitmap = await createImageBitmap(file, { imageOrientation: "from-image" });
  } catch {
    throw new WebCopyError("This photo couldn't be read here. Use a JPEG, PNG or WebP file.");
  }
  try {
    const [width, height] = fit(bitmap.width, bitmap.height, DISPLAY_EDGE);
    const display = draw(bitmap, width, height);
    // The thumbnail comes from the display copy: a smaller step looks sharper than one big jump.
    const thumb = draw(display, ...fit(width, height, THUMB_EDGE));
    return {
      display: await webp(display, DISPLAY_QUALITY),
      thumb: await webp(thumb, THUMB_QUALITY),
      width,
      height,
    };
  } finally {
    bitmap.close();
  }
}
