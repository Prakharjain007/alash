import { SharedInvitation } from "@/features/makers/invite-maker";

export const metadata = { title: "Celebration invitation", robots: { index: false, follow: false } };

export default function CelebrationPage() {
  return <SharedInvitation />;
}
