import { toast } from "sonner";

import { ApiError } from "@/lib/api/errors";

/**
 * Shows an error the way a person can act on it. The API's message is already written for people; this
 * adds a short title and picks the toast colour from what went wrong, so a "check this field" reads
 * differently from "the server broke":
 *
 * - warning (amber): something the person can fix: a form value, a clash, a limit, a slow-down
 * - info (blue): nothing is wrong with their input: no permission, already done, signed out
 * - error (red): it failed on our side or the connection did; try again
 */
type Kind = "warning" | "info" | "error";

const FIXABLE = new Set([
  "validation_error",
  "booking_clash",
  "crew_double_booked",
  "date_booked",
  "date_in_past",
  "slot_booked",
  "duplicate_slot",
  "duplicate_photo",
  "email_taken",
  "file_too_large",
  "bad_image",
  "bad_proof_image",
  "client_required",
  "contact_required",
  "details_required",
  "confirm_mismatch",
  "consent_required",
  "drive_full",
  "drive_reconnect",
  "drive_not_connected",
]);
const NOT_A_PROBLEM = new Set(["already_member", "already_on_plan", "already_verified", "billing_locked"]);

function classify(error: ApiError): { kind: Kind; title: string } {
  const { status, code } = error;
  if (code === "network_error") return { kind: "error", title: "You seem to be offline" };
  if (code === "rate_limited" || status === 429) return { kind: "warning", title: "Too many tries" };
  if (code === "billing_locked") return { kind: "info", title: "Billing is locked" };
  if (code === "plan_feature_locked") return { kind: "info", title: "Not in your plan" };
  if (code === "plan_limit_reached") return { kind: "warning", title: "Plan limit reached" };
  if (code === "ai_credits_exhausted") return { kind: "warning", title: "AI credits used up" };
  if (NOT_A_PROBLEM.has(code)) return { kind: "info", title: "Already done" };
  if (status === 401) return { kind: "info", title: "Please sign in again" };
  if (status === 403) return { kind: "info", title: "You don't have access to this" };
  if (status === 404) return { kind: "warning", title: "We couldn't find that" };
  if (code.endsWith("_busy") || code.endsWith("_warming") || code.endsWith("_unavailable"))
    return { kind: "warning", title: "Busy right now" };
  if (FIXABLE.has(code) || status === 409 || status === 422 || status === 400)
    return { kind: "warning", title: "Please check this" };
  return { kind: "error", title: "That didn't work" };
}

/** Toast for any caught error. `fallback` is the plain message used when it is not an API error. */
export function showError(error: unknown, fallback = "Something went wrong. Please try again.") {
  if (!(error instanceof ApiError)) {
    toast.error(fallback);
    return;
  }
  const { kind, title } = classify(error);
  const fields = Object.values(error.fieldErrors());
  const description = fields.length ? fields.join(" · ") : error.message || fallback;
  const ref = kind === "error" && error.requestId ? ` (ref ${error.requestId.slice(0, 8)})` : "";
  const upgrade = ["plan_feature_locked", "plan_limit_reached", "ai_credits_exhausted"].includes(error.code);
  toast[kind](title, {
    description: description + ref,
    // The message already names the plan that has it; the action takes the owner there. A toast
    // lives outside React, so there is no router here.
    // eslint-disable-next-line @next/next/no-location-assign-relative-destination
    action: upgrade ? { label: "See plans", onClick: () => window.location.assign(PLAN_PAGE) } : undefined,
  });
}

/** Where a studio compares plans and upgrades. */
export const PLAN_PAGE = "/settings/plan";
