import { createCn } from "cn/config";

/**
 * Class merging that knows the design system's own type sizes (globals.css `--text-*`). Without this,
 * `cn("text-caption text-paper")` reads text-caption as a colour and drops it, so the size silently
 * falls back to 16px.
 */
export const cn = createCn({
  extend: {
    classGroups: {
      "font-size": [{ text: ["hero", "display", "figure", "title", "section", "subsection", "caption"] }],
    },
  },
});
