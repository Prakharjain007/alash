import { expect, it } from "vitest";
import { matchOriginals } from "@/features/gallery/local-originals";

it("matches JPEG picks to local RAW files regardless of case", () => {
  expect(matchOriginals(["A.JPG"], ["card/a.CR3", "card/a.jpg"])).toEqual([
    { filename: "A.JPG", candidates: ["card/a.CR3"] },
  ]);
});

it("keeps ambiguous and missing matches visible", () => {
  expect(matchOriginals(["1.jpg", "2.jpg"], ["A/1.NEF", "B/1.NEF", "2.txt"])).toEqual([
    { filename: "1.jpg", candidates: ["A/1.NEF", "B/1.NEF"] },
    { filename: "2.jpg", candidates: [] },
  ]);
});
