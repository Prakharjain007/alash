import { Phone } from "lucide-react";

import { whatsappLink } from "@/lib/format";
import { cn } from "@/lib/utils";
import { WhatsAppIcon } from "@/components/shared/whatsapp-icon";

/**
 * A phone number with one-tap Call and WhatsApp buttons. `name` makes the buttons' labels unique
 * on pages that list several people.
 */
export function PhoneActions({
  phone,
  display,
  name,
  message = "",
  className,
}: {
  phone: string;
  display?: string;
  name?: string;
  message?: string;
  className?: string;
}) {
  const who = name ? ` ${name}` : "";
  const button =
    "text-ink-soft hover:text-ink hover:bg-surface-sunken focus-visible:ring-ring/50 inline-flex size-8 items-center justify-center rounded-md transition-colors outline-none focus-visible:ring-3";
  return (
    <span className={cn("inline-flex items-center gap-1 align-middle", className)}>
      {display ? <span className="tabular-nums">{display}</span> : null}
      <a href={`tel:${phone}`} className={button} aria-label={`Call${who}`} title="Call">
        <Phone className="size-4" aria-hidden />
      </a>
      <a
        href={whatsappLink(phone, message)}
        target="_blank"
        rel="noopener noreferrer"
        className={cn(button, "hover:text-success")}
        aria-label={`WhatsApp${who}`}
        title="WhatsApp"
      >
        <WhatsAppIcon className="size-4" aria-hidden />
      </a>
    </span>
  );
}
