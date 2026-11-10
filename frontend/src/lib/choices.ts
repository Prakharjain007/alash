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

/** Common package names; studios usually price their own. */
export const PACKAGE_NAMES = [
  "Custom",
  "Basic",
  "Silver",
  "Gold",
  "Platinum",
  "Premium",
  "Destination",
] as const;
