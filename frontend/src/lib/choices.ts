/**
 * Ready-made choices for dropdowns. They are suggestions, not limits: every dropdown that uses them
 * also offers "Other" so a studio can type its own (the API stores plain text).
 */

/** Wedding functions, in the order they usually happen. */
export const WEDDING_FUNCTIONS = [
  "Pre-wedding shoot",
  "Roka",
  "Engagement",
  "Tilak",
  "Mata ki Chowki",
  "Haldi",
  "Mehendi",
  "Chooda",
  "Sangeet",
  "Cocktail",
  "Bhaat",
  "Baraat",
  "Wedding",
  "Pheras",
  "Nikah",
  "Vidaai",
  "Reception",
  "Walima",
  "Griha Pravesh",
] as const;

/** Freelance crew positions on a shoot. */
export const CREW_ROLES = [
  "Candid photographer",
  "Traditional photographer",
  "Cinematographer",
  "Traditional videographer",
  "Drone operator",
  "Assistant photographer",
  "Lighting assistant",
  "Live streaming operator",
  "LED wall operator",
  "Photo editor",
  "Video editor",
  "Album designer",
] as const;

/** Where a client heard of the studio (the server's SOURCE_PRESETS); the studio may type its own. */
export const CLIENT_SOURCES = ["Instagram", "Referral", "Walk-in", "Website", "Google", "Other"] as const;

/** How a day-of contact (POC) is related to the couple. */
export const CONTACT_RELATIONS = [
  "Bride",
  "Groom",
  "Bride's father",
  "Bride's mother",
  "Groom's father",
  "Groom's mother",
  "Bride's brother",
  "Bride's sister",
  "Groom's brother",
  "Groom's sister",
  "Cousin",
  "Friend",
  "Wedding planner",
] as const;

/** What a program can include (quotation maker: "1 - Candid Photographer"). */
export const QUOTE_SERVICES = [
  "Traditional Photographer",
  "Traditional Videographer",
  "Candid Photographer",
  "Cinematographer",
  "Drone",
  "Live camera (streaming)",
  "Wall LED screen",
  "LED photo frame gallery",
  "Photo booth",
  "Same-day edit",
  "Assistant",
] as const;

/** What the family receives after the wedding (deliverables and complimentary items). */
export const QUOTE_DELIVERABLES = [
  "Digital wedding pictures (RAW)",
  "Edited photos",
  "Mixed program video (approx. 3 hours)",
  "Full program highlights (approx. 7-8 min)",
  "Couple song (approx. 3-4 min)",
  "Teaser (approx. 1 min)",
  "Instagram reels",
  "3D album (40 sheets, 250 photos) with combo album box",
  "Couple album (20 sheets)",
  "Mini album",
  "Wedding invitation",
  "Framed wedding photo (16x24 inch)",
  "Framed wedding photo (24x36 inch)",
  "Pen drive with all photos and videos",
] as const;

/** Add-on names offered as quick picks; the studio sets every price. */
export const QUOTE_ADD_ONS = [
  "Extra program (photo + video)",
  "Pre-wedding (photos only)",
  "Pre-wedding (photos + video)",
  "Extra album sheets",
  "LED photo gallery (24x36 inch)",
  "Wall LED (8x12 ft)",
  "4K live camera",
  "Drone",
  "Same-day edit",
] as const;
