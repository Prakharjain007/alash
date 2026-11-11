import { ImageResponse } from "next/og";

// Home-screen icon (iOS/Android "Add to home screen"): the Kalash mark on oxblood.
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
        <path d="M16 9.6C14.5 7.3 14.7 4.9 16 3c1.3 1.9 1.5 4.3 0 6.6Z" />
        <path d="M15.1 9.4c-2.6-.7-4.3-2.4-4.9-4.8 2.3.3 4.1 2 4.9 4.8Z" />
        <path d="M16.9 9.4c2.6-.7 4.3-2.4 4.9-4.8-2.3.3-4.1 2-4.9 4.8Z" />
        <path d="M12.4 9.9h7.2" />
        <path d="M13.5 9.9c0 1.2-.5 1.9-1.2 2.5M18.5 9.9c0 1.2.5 1.9 1.2 2.5" />
        <path d="M16 12.2c-5.4 0-8.5 3.4-8.5 7.4 0 4.4 4 7.4 8.5 7.4s8.5-3 8.5-7.4c0-4-3.1-7.4-8.5-7.4Z" />
        <path d="M8.3 17.6c4.6 1.7 10.8 1.7 15.4 0" />
      </svg>
    </div>,
    size,
  );
}
