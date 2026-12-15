import { CardSkeleton, HeaderSkeleton, LoadingBody } from "@/components/shared/page-skeletons";

/** Loading skeleton in the shape of this page (see components/shared/page-skeletons.tsx). */
export default function SettingsMessagesLoading() {
  return (
    <LoadingBody>
      <HeaderSkeleton
        title="Messages"
        description="Your wording for the WhatsApp messages Studio Slate drafts. You can still edit each message before sending."
      />
      <CardSkeleton lines={4} />
      <CardSkeleton lines={4} />
      <CardSkeleton lines={4} />
    </LoadingBody>
  );
}
