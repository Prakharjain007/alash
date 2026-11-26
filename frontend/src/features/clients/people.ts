/**
 * Small display helpers shared by the People pages (clients, crew, team, enquiries, tasks).
 */

/**
 * Mobiles are stored in E.164. Shows Indian ones as "+91 98123 45678" and US ones as
 * "+1 (415) 555-0123"; anything else is returned unchanged.
 */
export function displayPhone(phone: string): string {
  const m = /^\+91(\d{5})(\d{5})$/.exec(phone);
  if (m) return `+91 ${m[1]} ${m[2]}`;
  const us = /^\+1(\d{3})(\d{3})(\d{4})$/.exec(phone);
  if (us) return `+1 (${us[1]}) ${us[2]}-${us[3]}`;
  const local = /^(\d{5})(\d{5})$/.exec(phone);
  if (local) return `${local[1]} ${local[2]}`;
  return phone;
}
