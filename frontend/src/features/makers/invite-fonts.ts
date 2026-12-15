/**
 * Typefaces for the signature wedding websites. They are part of each design (studio-chosen content,
 * like gallery themes), never app UI. `preload: false` means a guest only downloads the faces their
 * design uses. Cormorant Garamond and Inter come from the root layout.
 */
import {
  Amiri,
  Bodoni_Moda,
  Bungee,
  Cinzel_Decorative,
  Cormorant_SC,
  Great_Vibes,
  Josefin_Sans,
  Lato,
  Limelight,
  Manrope,
  Nunito,
  Playfair_Display,
  Poiret_One,
  Rozha_One,
  Sacramento,
  Yeseva_One,
} from "next/font/google";

const cinzel = Cinzel_Decorative({
  subsets: ["latin"],
  display: "swap",
  preload: false,
  weight: ["400", "700"],
  variable: "--w-font-cinzel",
});
const lato = Lato({
  subsets: ["latin"],
  display: "swap",
  preload: false,
  weight: ["400", "700"],
  variable: "--w-font-lato",
});
const playfair = Playfair_Display({
  subsets: ["latin"],
  display: "swap",
  preload: false,
  style: ["normal", "italic"],
  variable: "--w-font-playfair",
});
const greatVibes = Great_Vibes({
  subsets: ["latin"],
  display: "swap",
  preload: false,
  weight: "400",
  variable: "--w-font-vibes",
});
const bodoni = Bodoni_Moda({
  subsets: ["latin"],
  display: "swap",
  preload: false,
  style: ["normal", "italic"],
  variable: "--w-font-bodoni",
});
const yeseva = Yeseva_One({
  subsets: ["latin"],
  display: "swap",
  preload: false,
  weight: "400",
  variable: "--w-font-yeseva",
});
const poiret = Poiret_One({
  subsets: ["latin"],
  display: "swap",
  preload: false,
  weight: "400",
  variable: "--w-font-poiret",
});
const limelight = Limelight({
  subsets: ["latin"],
  display: "swap",
  preload: false,
  weight: "400",
  variable: "--w-font-limelight",
});
const josefin = Josefin_Sans({
  subsets: ["latin"],
  display: "swap",
  preload: false,
  variable: "--w-font-josefin",
});
const sacramento = Sacramento({
  subsets: ["latin"],
  display: "swap",
  preload: false,
  weight: "400",
  variable: "--w-font-sacramento",
});
const nunito = Nunito({ subsets: ["latin"], display: "swap", preload: false, variable: "--w-font-nunito" });
const cormorantSc = Cormorant_SC({
  subsets: ["latin"],
  display: "swap",
  preload: false,
  weight: ["500", "700"],
  variable: "--w-font-cormorant-sc",
});
const amiri = Amiri({
  subsets: ["latin"],
  display: "swap",
  preload: false,
  weight: ["400", "700"],
  variable: "--w-font-amiri",
});
const bungee = Bungee({
  subsets: ["latin"],
  display: "swap",
  preload: false,
  weight: "400",
  variable: "--w-font-bungee",
});
const rozha = Rozha_One({
  subsets: ["latin"],
  display: "swap",
  preload: false,
  weight: "400",
  variable: "--w-font-rozha",
});
const manrope = Manrope({
  subsets: ["latin"],
  display: "swap",
  preload: false,
  variable: "--w-font-manrope",
});

export const websiteFonts = [
  cinzel,
  lato,
  playfair,
  greatVibes,
  bodoni,
  yeseva,
  poiret,
  limelight,
  josefin,
  sacramento,
  nunito,
  cormorantSc,
  amiri,
  bungee,
  rozha,
  manrope,
]
  .map((font) => font.variable)
  .join(" ");
