/**
 * Small display helpers shared by the People pages (clients, crew, team, enquiries, tasks).
 */

/**
 * Indian mobiles are stored in E.164 (+91XXXXXXXXXX). Shows them as "+91 98123 45678";
 * anything else is returned unchanged.
 */
export function displayPhone(phone: string): string {
  const m = /^\+91(\d{5})(\d{5})$/.exec(phone);
  if (m) return `+91 ${m[1]} ${m[2]}`;
  const local = /^(\d{5})(\d{5})$/.exec(phone);
  if (local) return `${local[1]} ${local[2]}`;
  return phone;
}
