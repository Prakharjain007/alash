import { Suspense } from "react";

import { RowsSkeleton } from "@/components/shared/states";
import { AdminConsole } from "@/features/admin/admin-console";

export const metadata = { title: "Platform admin" };

export default function AdminPage() {
  return (
    <Suspense fallback={<RowsSkeleton rows={4} />}>
      <AdminConsole />
    </Suspense>
  );
}
