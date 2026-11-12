import { notFound } from "next/navigation";
import type { ReactNode } from "react";

import { getMe } from "@/lib/api/server";

/** Platform admin only: anyone else gets "not found", like the API (require_admin). */
export default async function AdminLayout({ children }: { children: ReactNode }) {
  const me = await getMe();
  if (!me?.user.is_superadmin) notFound();
  return children;
}
