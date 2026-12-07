"use client";

import type { FaceLandmarker } from "@mediapipe/tasks-vision";

import { SELFIE_QUALITY, selfieSize } from "./liveness-steps";

/**
 * On-device liveness for the guest selfie (PRD TF1): MediaPipe Face Landmarker runs in the browser,
 * so frames never leave the phone until the two final selfies are taken.
 * WASM is self-hosted from /mediapipe/wasm; the model file URL is configurable.
 */
const MODEL_URL =
  process.env.NEXT_PUBLIC_FACE_LANDMARKER_URL ??
  "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task";

let landmarker: Promise<FaceLandmarker> | null = null;

export function loadLandmarker(): Promise<FaceLandmarker> {
  landmarker ??= (async () => {
    const { FaceLandmarker, FilesetResolver } = await import("@mediapipe/tasks-vision");
    const files = await FilesetResolver.forVisionTasks("/mediapipe/wasm");
    return FaceLandmarker.createFromOptions(files, {
      baseOptions: { modelAssetPath: MODEL_URL, delegate: "CPU" },
      runningMode: "VIDEO",
      numFaces: 1,
      outputFaceBlendshapes: true,
    });
  })().catch((e: unknown) => {
    landmarker = null;
    throw e;
  });
  return landmarker;
}

export type FrameReading = {
  faces: number;
  /** Mean of left and right eye-blink blendshape scores, 0 (open) to 1 (closed). */
  blink: number;
  /** Nose offset from the eye midpoint, as a fraction of eye distance. Positive or negative = head turned. */
  yaw: number;
  /** Face width as a fraction of the frame width. */
  size: number;
};

export function readFrame(model: FaceLandmarker, video: HTMLVideoElement, at: number): FrameReading {
  const result = model.detectForVideo(video, at);
  const points = result.faceLandmarks[0];
  if (!points) return { faces: 0, blink: 0, yaw: 0, size: 0 };
  const shapes = result.faceBlendshapes[0]?.categories ?? [];
  const score = (name: string) => shapes.find((c) => c.categoryName === name)?.score ?? 0;
  const blink = (score("eyeBlinkLeft") + score("eyeBlinkRight")) / 2;
  // Landmarks 33 / 263 are the outer eye corners, 1 is the nose tip.
  const left = points[33];
  const right = points[263];
  const nose = points[1];
  const eyeDistance = Math.max(Math.abs(right.x - left.x), 1e-3);
  const yaw = (nose.x - (left.x + right.x) / 2) / eyeDistance;
  const xs = points.map((p) => p.x);
  return { faces: result.faceLandmarks.length, blink, yaw, size: Math.max(...xs) - Math.min(...xs) };
}

/** Grabs the current video frame as a JPEG (see SELFIE_EDGE for the size). */
export function snapshot(video: HTMLVideoElement): Promise<Blob> {
  const canvas = document.createElement("canvas");
  const size = selfieSize(video.videoWidth, video.videoHeight);
  canvas.width = size.width;
  canvas.height = size.height;
  canvas.getContext("2d")?.drawImage(video, 0, 0, canvas.width, canvas.height);
  return new Promise((resolve, reject) =>
    canvas.toBlob(
      (b) => (b ? resolve(b) : reject(new Error("capture failed"))),
      "image/jpeg",
      SELFIE_QUALITY,
    ),
  );
}
