import {
  ArrowUpDown,
  BellRing,
  Camera,
  CircleX,
  CloudUpload,
  Contact,
  CreditCard,
  EyeOff,
  Fence,
  FolderInput,
  HardDrive,
  Hourglass,
  Images,
  LockKeyhole,
  MonitorSmartphone,
  ReceiptIndianRupee,
  ScanFace,
  ShieldCheck,
  Timer,
  UsersRound,
} from "lucide-react";

import type { FaqGroup, FaqItem } from "./faq-list";

/**
 * Answers state only what the product does today (docs/FEATURE_MAP.md). No prices here: they
 * come from the API. `trialDays` comes from the API too; null when it couldn't be read.
 */

export function billingFaq(trialDays: number | null): FaqItem[] {
  const trial = trialDays ? `${trialDays}-day free trial` : "free trial";
  return [
    {
      q: "How does the free trial work?",
      icon: Hourglass,
      a: `Every studio starts with a ${trial} with everything included. You choose the plan to continue with during setup, and nothing is charged before the trial ends. You can change the plan at any time in Settings.`,
    },
    {
      q: "How do I pay?",
      icon: CreditCard,
      a: "Plans renew automatically through Razorpay. You can pay by card or set up UPI AutoPay. If a renewal fails, your studio keeps working for a short grace period while the payment is retried.",
    },
    {
      q: "Do I get a GST invoice for the subscription?",
      icon: ReceiptIndianRupee,
      a: "Yes. Every payment comes with a GST invoice that you can download from Settings, under Plan.",
    },
    {
      q: "What happens if I upgrade or downgrade?",
      icon: ArrowUpDown,
      a: "An upgrade applies straight away and you pay only the difference for the rest of the current period. A downgrade, or a move to a free plan, starts when the current period ends.",
    },
    {
      q: "Can I cancel?",
      icon: CircleX,
      a: "Yes, at any time from Settings. Cancelling stops the next renewal; your studio keeps every feature until the end of the period you have paid for.",
    },
    {
      q: "What are AI face-search events?",
      icon: ScanFace,
      a: "Spotlight, the guest face search, is switched on per wedding. Each wedding that uses it counts as one event. Plans include some events, and you can buy a pack when you need more.",
    },
  ];
}

export function faqGroups(): FaqGroup[] {
  return [
    {
      id: "photos",
      icon: HardDrive,
      title: "Your photos and Google Drive",
      items: [
        {
          q: "Where are the original photos kept?",
          icon: HardDrive,
          a: "In your studio's own Google Drive, in folders named after the wedding and each function. Studio Slate keeps only the light web copies that the gallery needs, so your originals stay yours.",
        },
        {
          q: "Can Studio Slate see the rest of my Drive?",
          icon: EyeOff,
          a: "No. Studio Slate can only open the folders and files it creates for you. Everything else in your Drive stays private.",
        },
        {
          q: "What happens after the family picks their album?",
          icon: FolderInput,
          a: "The selected originals are copied into a Selected folder in your Drive, split by function and by Selected, Important and With comments, with the comments in a text file. Download that folder from Drive for editing.",
        },
        {
          q: "What if Google Drive's daily upload limit is reached?",
          icon: CloudUpload,
          a: "Studio Slate pauses the upload, carries on the next day without losing your place, and lets you know.",
        },
      ],
    },
    {
      id: "selection",
      icon: Images,
      title: "Galleries and album selection",
      items: [
        {
          q: "Do you remind the family to finish?",
          icon: BellRing,
          a: "Yes. Studio Slate sends WhatsApp reminders, at most five, spaced out over three weeks, so the selection keeps moving without you chasing anyone.",
        },
        {
          q: "How is a gallery protected?",
          icon: LockKeyhole,
          a: "With a PIN, or with the album ID and the shoot date. Photos are watermarked with your studio name as they are shown, and every image link expires after a short time.",
        },
      ],
    },
    {
      id: "faces",
      icon: ScanFace,
      title: "Spotlight and privacy",
      items: [
        {
          q: "Do you keep the guest's selfie?",
          icon: Camera,
          a: "No. The selfie is deleted right after the search and is never stored.",
        },
        {
          q: "How long are faceprints and guest details kept?",
          icon: Timer,
          a: "Only while the event is live. They are deleted automatically when the event expires or when you delete it, and a guest can remove their own details at any time.",
        },
        {
          q: "Can a guest see photos from other weddings?",
          icon: Fence,
          a: "No. Every search stays inside one event, and you can also set a gallery so guests see only the photos they are in.",
        },
        {
          q: "Is Studio Slate ready for India's DPDP Act?",
          icon: ShieldCheck,
          a: "Every guest flow starts with a consent screen, selfies are never stored, biometric data is deleted with the event, and your studio can export or delete its data from Settings.",
        },
      ],
    },
    {
      id: "studio",
      icon: UsersRound,
      title: "Your studio and team",
      items: [
        {
          q: "What devices does it work on?",
          icon: MonitorSmartphone,
          a: "Studio Slate runs in the browser on a laptop, tablet or phone, with nothing to install. Galleries and guest pages are built to load quickly on an ordinary Android phone on 4G.",
        },
        {
          q: "Who in my team can see what?",
          icon: UsersRound,
          a: "There are four roles: owner, manager, photographer and editor. Owners and managers see bookings and money; photographers and editors see only the functions they are on. Billing sits behind a separate passcode that locks again after 15 minutes idle.",
        },
        {
          q: "Do my freelance crew need a login?",
          icon: Contact,
          a: "No. Keep your crew in a list with their role, phone and day rate, assign them to functions and send them the details on WhatsApp. Studio Slate warns you when someone is booked twice on the same day.",
        },
      ],
    },
  ];
}
