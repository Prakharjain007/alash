/**
 * Business details printed on the policy and contact pages. Fill these in once the company is
 * registered; every page reads them from here. Bracketed values are placeholders.
 */
export const LEGAL = {
  /** Registered name of the business that runs the platform. */
  entity: "[Registered business name]",
  address: "[Registered office address], India",
  supportEmail: "[support email]",
  /** Grievance Officer under the IT Rules 2021 and contact for the DPDP Act 2023. */
  grievanceOfficer: "[Grievance Officer name]",
  grievanceEmail: "[grievance email]",
  /** City whose courts hear disputes. */
  jurisdiction: "[City]",
  /** Date the current versions of the policies took effect. */
  effective: "12 November 2026",
} as const;

/** The policy pages, in the order they're listed in footers. */
export const LEGAL_PAGES = [
  { href: "/terms", label: "Terms" },
  { href: "/privacy", label: "Privacy" },
  { href: "/refunds", label: "Refunds" },
  { href: "/contact", label: "Contact" },
] as const;
