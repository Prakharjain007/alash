import { FormSkeleton, HeaderSkeleton, LoadingBody } from "@/components/shared/page-skeletons";

/** Loading skeleton in the shape of this page (see components/shared/page-skeletons.tsx). */
export default function SettingsPageLoading() {
  return (
    <LoadingBody>
      <HeaderSkeleton
        title="Studio page"
        description="A one-page site with your work, services, reviews and an enquiry form. Enquiries land in Leads."
      />
      <FormSkeleton sections={[3, 2, 3, 2]} />
    </LoadingBody>
  );
}
