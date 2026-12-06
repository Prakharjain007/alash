import { useEffect, useRef, useState } from "react";

import { api } from "@/lib/api/client";
import { ApiError, call } from "@/lib/api/errors";
import type { components } from "@/lib/api/schema";

const SAMPLE_RATE = 16000;
const MAX_SECONDS = 30;
export type VoiceLanguage = NonNullable<components["schemas"]["Body_assistant_transcribe"]["language"]>;

async function recordingWave(chunks: Blob[]): Promise<Blob> {
  const decoder = new OfflineAudioContext(1, 1, SAMPLE_RATE);
  const audio = await decoder.decodeAudioData(await new Blob(chunks).arrayBuffer());
  const channels = Array.from({ length: audio.numberOfChannels }, (_, i) => audio.getChannelData(i));
  const samples = Math.min(audio.length, MAX_SECONDS * SAMPLE_RATE);
  const wav = new DataView(new ArrayBuffer(44 + samples * 2));
  wav.setUint32(0, 0x52494646); // RIFF
  wav.setUint32(4, wav.byteLength - 8, true);
  wav.setUint32(8, 0x57415645); // WAVE
  wav.setUint32(12, 0x666d7420); // fmt
  wav.setUint32(16, 16, true);
  wav.setUint16(20, 1, true);
  wav.setUint16(22, 1, true);
  wav.setUint32(24, SAMPLE_RATE, true);
  wav.setUint32(28, SAMPLE_RATE * 2, true);
  wav.setUint16(32, 2, true);
  wav.setUint16(34, 16, true);
  wav.setUint32(36, 0x64617461); // data
  wav.setUint32(40, samples * 2, true);
  for (let i = 0; i < samples; i++) {
    const sample = channels.reduce((sum, channel) => sum + channel[i], 0) / channels.length;
    wav.setInt16(44 + i * 2, Math.max(-32768, Math.min(32767, sample * 32768)), true);
  }
  return new Blob([wav.buffer], { type: "audio/wav" });
}

type Recording = {
  controller: AbortController;
  stream?: MediaStream;
  recorder?: MediaRecorder;
  timer?: ReturnType<typeof setTimeout>;
};

function release(recording: Recording) {
  clearTimeout(recording.timer);
  recording.stream?.getTracks().forEach((track) => track.stop());
}

export function useVoiceInput(onText: (text: string) => void, onError: (message: string) => void) {
  const current = useRef<Recording | null>(null);
  const [stream, setStream] = useState<MediaStream>();
  const [state, setState] = useState<"starting" | "recording" | "transcribing" | null>(null);

  function cancel() {
    const recording = current.current;
    if (!recording) return;
    current.current = null;
    recording.controller.abort();
    if (recording.recorder?.state === "recording") recording.recorder.stop();
    release(recording);
  }

  useEffect(() => cancel, []);

  function stop() {
    if (current.current?.recorder?.state === "recording") {
      setState("transcribing");
      setStream(undefined);
      current.current.recorder.stop();
      release(current.current);
    }
  }

  async function start(language: VoiceLanguage) {
    if (current.current) return;
    if (
      !navigator.mediaDevices?.getUserMedia ||
      typeof MediaRecorder === "undefined" ||
      typeof OfflineAudioContext === "undefined"
    ) {
      onError("Voice input requires a supported browser on HTTPS or localhost.");
      return;
    }
    const recording: Recording = { controller: new AbortController() };
    current.current = recording;
    const { signal } = recording.controller;
    setState("starting");
    onError("");
    try {
      recording.stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      if (signal.aborted) {
        release(recording);
        return;
      }
      const recorder = new MediaRecorder(recording.stream);
      recording.recorder = recorder;
      const chunks: Blob[] = [];
      recorder.ondataavailable = (event) => {
        if (event.data.size) chunks.push(event.data);
      };
      recorder.onerror = () => {
        if (signal.aborted) return;
        cancel();
        setState(null);
        setStream(undefined);
        onError("The recording stopped unexpectedly. Try again.");
      };
      recorder.onstop = async () => {
        release(recording);
        if (signal.aborted) return;
        setState("transcribing");
        setStream(undefined);
        try {
          const audio = await recordingWave(chunks);
          if (signal.aborted) return;
          const result = await call(
            api.POST("/api/v1/assistant/transcribe", {
              body: { audio: audio as unknown as string, language },
              bodySerializer: () => {
                const form = new FormData();
                form.set("audio", audio, "recording.wav");
                form.set("language", language);
                return form;
              },
              signal,
            }),
          );
          if (!signal.aborted) onText(result.text);
        } catch (failure) {
          if (!signal.aborted)
            onError(
              failure instanceof ApiError ? failure.message : "Couldn’t read the recording. Try again.",
            );
        } finally {
          if (!signal.aborted) {
            current.current = null;
            setState(null);
          }
        }
      };
      recorder.start();
      recording.timer = setTimeout(stop, MAX_SECONDS * 1000);
      setStream(recording.stream);
      setState("recording");
    } catch (failure) {
      if (signal.aborted) return;
      cancel();
      setState(null);
      onError(
        failure instanceof DOMException && failure.name === "NotAllowedError"
          ? "Allow microphone access in your browser to record a question."
          : "Couldn’t start the microphone. Check your audio input and try again.",
      );
    }
  }

  return {
    state,
    stream: state === "recording" ? stream : undefined,
    start,
    stop,
    cancel: () => {
      cancel();
      setState(null);
      setStream(undefined);
    },
  };
}
