import { FormSkeleton, HeaderSkeleton, LoadingPage } from "@/components/shared/page-skeletons";

/** Loading skeleton in the shape of this page (see components/shared/page-skeletons.tsx). */
export default function SharesNewLoading() {
  return (
    <LoadingPage width="detail">
      <HeaderSkeleton
        back={{ href: "/shares", label: "Shares" }}
        title="New share"
        description="Tick photos in a folder on this computer and add any other files. Only those upload, and you get a link to send."
      />
      <FormSkeleton sections={[2, 1]} />
    </LoadingPage>
  );
}
