import {
  Ban,
  CalendarClock,
  Camera,
  Download,
  Fence,
  Heart,
  ListChecks,
  LogIn,
  MessageCircle,
  QrCode,
  ScanFace,
  ShieldCheck,
  Star,
  UserX,
} from "lucide-react";
import type { Metadata } from "next";

import { PhoneFrame } from "@/components/marketing/frames";
import { PointerTilt } from "@/components/marketing/motion";
import { MarketingSection, PageHero } from "@/components/marketing/section";
import { CoupleArt } from "@/components/marketing/wedding-art";
import { BenefitTile, StepLine } from "@/features/marketing/audiences/parts";
import { DrawnScreenView } from "@/features/marketing/features/drawn";

export const metadata: Metadata = {
  title: "For couples, families and guests",
  description:
    "How a wedding family picks their album in Studio Slate, and how guests find their own photos with a selfie: consent first, the selfie deleted right after.",
  robots: { index: true, follow: true },
};

export default function ForGuestsPage() {
  return (
    <>
      <PageHero
        label="For couples, families and guests"
        title="Your wedding photos, without asking twice."
        lede="Your photographer shares a link. The family picks the album from their phones, and every guest finds the photos they are in. Nothing to install."
        secondary={{ href: "#guests", label: "For guests" }}
      >
        <div className="mx-auto w-56 sm:w-64">
          <CoupleArt className="h-auto w-full" />
        </div>
      </PageHero>

      <MarketingSection
        id="family"
        title="For the couple and family: pick the album"
        lede="Open the gallery your studio sends, with a PIN or the album ID and the shoot date."
      >
        <div className="grid items-center gap-12 lg:grid-cols-[minmax(0,1.3fr)_minmax(0,0.7fr)]">
          <ul className="grid gap-5 sm:grid-cols-2">
            <BenefitTile
              icon={Star}
              tone="accent"
              title="Selected, Important or Remove"
              body="Mark each photo, and add a comment where the album designer should know something."
            />
            <BenefitTile
              icon={ListChecks}
              tone="info"
              title="A counter that keeps count"
              body="See how many you've picked against the limit of your package."
            />
            <BenefitTile
              icon={Heart}
              tone="success"
              title="Everyone can choose"
              body="Several family members can pick; the studio sees all the picks merged."
            />
            <BenefitTile
              icon={CalendarClock}
              tone="warning"
              title="A deadline, and a nudge"
              body="A few WhatsApp reminders, spaced out, so the album isn't held up for months."
            />
          </ul>
          <PointerTilt max={5} className="mx-auto w-full max-w-xs">
            <PhoneFrame>
              <DrawnScreenView drawn="selection" />
            </PhoneFrame>
          </PointerTilt>
        </div>
      </MarketingSection>

      <MarketingSection
        id="guests"
        tone="raised"
        title="For guests: find yourself with a selfie"
        lede="Scan the QR poster at the venue, or open the link the couple shares."
      >
        <StepLine
          steps={[
            { icon: QrCode, title: "Scan the poster", body: "Opens in your phone's browser." },
            { icon: LogIn, title: "Sign in", body: "With a WhatsApp code or Google." },
            { icon: ShieldCheck, title: "Agree to consent", body: "Read what happens before anything does." },
            { icon: ScanFace, title: "Take a selfie", body: "With a quick blink check." },
            { icon: MessageCircle, title: "Get your photos", body: "On screen and on WhatsApp." },
          ]}
        />
        <div className="mt-16 grid items-center gap-12 lg:grid-cols-2">
          <PointerTilt max={5} className="mx-auto w-full max-w-xs">
            <PhoneFrame>
              <DrawnScreenView drawn="guest-phone" />
            </PhoneFrame>
          </PointerTilt>
          <ul className="grid gap-5 sm:grid-cols-2">
            <BenefitTile
              icon={Camera}
              tone="info"
              title="Back-row guests too"
              body="Faces are matched on the full-size photos, not small copies."
            />
            <BenefitTile
              icon={Download}
              tone="success"
              title="Save them all at once"
              body="Download every photo you're in, when the studio allows downloads."
            />
          </ul>
        </div>
      </MarketingSection>

      <MarketingSection
        id="privacy"
        title="Your face, your choice"
        lede="Face search is useful only if you can trust it. These rules are built in."
      >
        <ul className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
          <BenefitTile
            icon={ShieldCheck}
            tone="accent"
            title="Consent first"
            body="Nothing happens until you agree."
          />
          <BenefitTile
            icon={Ban}
            tone="accent"
            title="Selfie deleted"
            body="Your selfie is deleted right after the search. It is never stored."
          />
          <BenefitTile
            icon={Fence}
            tone="accent"
            title="Only this wedding"
            body="The search never looks at photos from any other event."
          />
          <BenefitTile
            icon={UserX}
            tone="accent"
            title="Forget me"
            body="Remove your details at any time; face data goes when the event ends."
          />
        </ul>
      </MarketingSection>
    </>
  );
}
