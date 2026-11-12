import { ImageResponse } from "next/og";

// Home-screen icon (iOS/Android "Add to home screen"): the Studio Slate mark on oxblood.
// Hex values are the --color-oxblood and --color-champagne tokens; image generation can't read CSS.
export const size = { width: 180, height: 180 };
export const contentType = "image/png";

export default function AppleIcon() {
  return new ImageResponse(
    <div
      style={{
        width: "100%",
        height: "100%",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        background: "#351019",
      }}
    >
      <svg
        width="128"
        height="128"
        viewBox="0 0 32 32"
        fill="none"
        stroke="#b69a70"
        strokeWidth={1.6}
        strokeLinecap="round"
        strokeLinejoin="round"
      >
        <path d="M4.2 10.3 24.8 4.8l.8 2.9L5 13.2Z" />
        <path d="M11.2 11.5l1.7-3.5M17.8 9.8l1.7-3.6" />
        <path d="M5 13.2v2.3" />
        <path d="M5 15.5h22V25a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2Z" />
        <path d="M5 19h22M11 19l2-3.5M18 19l2-3.5" />
      </svg>
    </div>,
    size,
  );
}
