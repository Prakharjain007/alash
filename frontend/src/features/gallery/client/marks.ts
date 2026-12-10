import { Heart, Star, Trash2 } from "lucide-react";

import type { S } from "@/features/studio-data";

export type Mark = S["Mark"];

export const MARK_LABEL: Record<Mark, string> = {
  selected: "Selected",
  important: "Important",
  removed: "Remove",
};

export const MARK_ICON: Record<Mark, typeof Heart> = { selected: Heart, important: Star, removed: Trash2 };
