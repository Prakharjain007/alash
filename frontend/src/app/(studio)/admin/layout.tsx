import { redirect } from "next/navigation";
import type { ReactNode } from "react";

import { getMe } from "@/lib/api/server";

/** Platform admin only. The API enforces this too (require_admin); this just avoids an empty page. */
export default async function AdminLayout({ children }: { children: ReactNode }) {
  const me = await getMe();
  if (!me?.user.is_superadmin) redirect("/dashboard");
  return children;
}
