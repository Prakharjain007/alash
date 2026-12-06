import { RowsSkeleton } from "@/components/shared/states";
import { Skeleton } from "@/components/ui/skeleton";

export default function StudioLoading() {
  return (
    <div className="max-w-page space-y-6">
      <p className="sr-only" role="status">
        Loading page
      </p>
      <div aria-hidden className="space-y-6">
        <Skeleton className="h-8 w-40" />
        <RowsSkeleton rows={4} />
      </div>
    </div>
  );
}
