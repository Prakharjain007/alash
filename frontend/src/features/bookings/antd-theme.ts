"use client";

import { theme, type ThemeConfig } from "antd";
import { useTheme } from "next-themes";

/*
 * antd (booking surfaces only, ADR 0015) reads colours as values, not CSS variables, so its token map
 * is kept here in step with globals.css: the light palette, and the dark one when the person has
 * switched the app to dark.
 */
const shared = { borderRadius: 8, controlHeight: 40, fontFamily: "var(--font-sans)" };

const light: ThemeConfig = {
  token: {
    ...shared,
    colorPrimary: "#65283d", // oxblood-hover
    colorBorder: "#cfc3b3", // line-strong
    colorText: "#292421", // ink
    colorBgContainer: "#ffffff", // surface
  },
};

const dark: ThemeConfig = {
  algorithm: theme.darkAlgorithm,
  token: {
    ...shared,
    colorPrimary: "#e0a3b2", // burgundy (dark)
    colorBorder: "#40363a", // line-strong (dark)
    colorText: "#f4ece8", // ink (dark)
    colorBgContainer: "#131012", // surface (dark)
    colorBgElevated: "#181416", // popover (dark)
  },
};

export function useBookingControlTheme(): ThemeConfig {
  return useTheme().resolvedTheme === "dark" ? dark : light;
}
