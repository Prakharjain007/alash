import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { UploadView } from "@/features/media/uploads/manager";

const queue = vi.hoisted(() => ({
  rows: [] as unknown[],
  shareRows: [] as unknown[],
  retryFailed: vi.fn(),
  dismissFinished: vi.fn(),
}));
vi.mock("@/features/media/uploads", () => ({
  uploads: { isOnline: true, speed: 0, ...queue },
  useUploadQueue: (q: { share?: boolean }) => (q.share ? queue.shareRows : queue.rows),
}));
vi.mock("@/features/shares/share-uploads", () => ({ shareQueue: { share: true, isOnline: true, speed: 0 } }));
vi.mock("@/features/auth/me-context", () => ({ useMe: () => ({ user: { id: "u" }, active_studio: null }) }));

import { UploadsBanner } from "@/features/media/uploads/uploads-banner";

const row = (id: number, state: UploadView["state"], over: Partial<UploadView> = {}): UploadView => ({
  id: String(id),
  folderId: "f",
  orderId: "o",
  name: `${id}.jpg`,
  size: 100,
  loaded: state === "done" ? 100 : 0,
  state,
  canReopen: false,
  comingBack: false,
  current: true,
  ...over,
});

describe("uploads banner", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    queue.rows = [];
    queue.shareRows = [];
  });

  it("counts finished photos, and says which come back by themselves", () => {
    queue.rows = [
      row(1, "done"),
      row(2, "done"),
      row(3, "uploading"),
      row(4, "queued", { comingBack: true }),
    ];
    render(<UploadsBanner />);
    expect(screen.getByText("2 of 4 photos uploaded and checked: 50%")).toBeVisible();
    expect(screen.getByText(/1 photo will be tried again automatically/)).toBeVisible();
  });

  it("says when everything has arrived, until dismissed", async () => {
    queue.rows = [row(1, "done"), row(2, "done"), row(3, "done", { current: false })];
    render(<UploadsBanner />);
    expect(screen.getByRole("status")).toHaveTextContent("All 2 photos are in Google Drive.");
    await userEvent.click(screen.getByRole("button", { name: "Dismiss" }));
    expect(queue.dismissFinished).toHaveBeenCalled();
  });

  it("never claims success while a photo failed", async () => {
    queue.rows = [row(1, "done"), row(2, "failed", { error: "Your Google Drive is full." })];
    render(<UploadsBanner />);
    expect(screen.getByRole("alert")).toHaveTextContent("1 photo didn't upload. Your Google Drive is full.");
    expect(screen.queryByText(/in Google Drive\./)).toBeNull();
    await userEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(queue.retryFailed).toHaveBeenCalled();
  });

  it("offers to continue a share's files after a reload, and links to the share", () => {
    queue.shareRows = [row(1, "needs_file"), row(2, "needs_file")];
    const { unmount } = render(<UploadsBanner />);
    expect(screen.getByText(/2 shared files left to upload/)).toBeVisible();
    unmount();
    queue.shareRows = [row(1, "uploading", { orderId: "s1" })];
    render(<UploadsBanner />);
    expect(screen.getByRole("link", { name: "View share" })).toHaveAttribute("href", "/shares/s1");
  });
});
