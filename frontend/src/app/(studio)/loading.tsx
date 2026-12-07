import { RowsSkeleton, StatsSkeleton } from "@/components/shared/states";
import { Skeleton } from "@/components/ui/skeleton";

/** Route-level skeleton: the shape of a page header, its figures and a list, never a spinner. */
export default function StudioLoading() {
  return (
    <div className="max-w-page space-y-section">
      <p className="sr-only" role="status">
        Loading page
      </p>
      <div aria-hidden className="space-y-section">
        <div className="space-y-3 pb-5">
          <Skeleton className="h-3.5 w-24" />
          <Skeleton className="h-9 w-56" />
          <Skeleton className="h-4 w-72 max-w-full opacity-70" />
        </div>
        <StatsSkeleton />
        <RowsSkeleton rows={4} />
      </div>
    </div>
  );
}
