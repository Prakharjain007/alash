// Copies the MediaPipe WASM runtime into public/ so the liveness check is self-hosted (no third-party CDN).
import { cpSync, mkdirSync } from "node:fs";
mkdirSync("public/mediapipe", { recursive: true });
cpSync("node_modules/@mediapipe/tasks-vision/wasm", "public/mediapipe/wasm", { recursive: true });
