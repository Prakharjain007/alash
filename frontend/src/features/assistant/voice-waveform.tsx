import { useEffect, useRef } from "react";

const BARS = 13;

export function VoiceWaveform({ stream }: { stream: MediaStream | undefined }) {
  const bars = useRef<HTMLSpanElement>(null);

  useEffect(() => {
    const container = bars.current;
    if (
      !container ||
      !stream ||
      !window.AudioContext ||
      window.matchMedia("(prefers-reduced-motion: reduce)").matches
    )
      return;

    let audio: AudioContext | undefined;
    let analyser: AnalyserNode;
    let source: MediaStreamAudioSourceNode;
    try {
      audio = new AudioContext();
      analyser = audio.createAnalyser();
      analyser.fftSize = 512;
      source = audio.createMediaStreamSource(stream);
      source.connect(analyser);
    } catch {
      void audio?.close().catch(() => {});
      return;
    }
    const elements = Array.from(container.children) as HTMLElement[];
    void audio.resume().catch(() => {});
    const samples = new Uint8Array(analyser.fftSize);
    const timer = window.setInterval(() => {
      analyser.getByteTimeDomainData(samples);
      let squared = 0;
      for (const sample of samples) squared += ((sample - 128) / 128) ** 2;
      const level = Math.min(1, Math.sqrt(squared / samples.length) * 6);
      elements.forEach((bar, index) => {
        const envelope = Math.sin(((index + 1) * Math.PI) / (BARS + 1));
        bar.style.scale = `1 ${0.2 + level * envelope * 0.8}`;
      });
    }, 60);
    return () => {
      window.clearInterval(timer);
      source.disconnect();
      void audio.close().catch(() => {});
    };
  }, [stream]);

  return (
    <span ref={bars} aria-hidden className="text-burgundy flex h-5 shrink-0 items-center gap-0.5">
      {Array.from({ length: BARS }, (_, index) => (
        <span
          key={index}
          className="h-full w-0.5 scale-y-20 rounded-full bg-current motion-safe:transition-[scale] motion-safe:duration-75"
        />
      ))}
    </span>
  );
}
