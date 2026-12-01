import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, it, vi } from "vitest";

import { StudioAssistant } from "@/features/assistant/studio-assistant";
import { api } from "@/lib/api/client";

vi.mock("@/lib/api/client", () => ({ api: { POST: vi.fn() } }));

beforeEach(() => vi.mocked(api.POST).mockReset());

it("shows the edit diff and applies only after an explicit confirmation", async () => {
  const post = vi.mocked(api.POST);
  post
    .mockResolvedValueOnce({
      response: new Response(null),
      data: {
        answer: "Review the proposal.",
        proposal: {
          token: "signed-proposal",
          summary: "Update Alina’s city",
          changes: [{ field: "city", before: "Pune", after: "Mumbai" }],
        },
      },
    })
    .mockResolvedValueOnce({ response: new Response(null), data: { answer: "Client city updated." } });

  const user = userEvent.setup();
  render(
    <QueryClientProvider client={new QueryClient()}>
      <StudioAssistant />
    </QueryClientProvider>,
  );
  await user.click(screen.getByRole("button", { name: "Studio assistant" }));
  await user.selectOptions(screen.getByRole("combobox", { name: "Reply in" }), "hinglish");
  await user.type(screen.getByRole("textbox", { name: "Ask the studio assistant" }), "Move Alina to Mumbai");
  await user.click(screen.getByRole("button", { name: "Send question" }));

  expect(await screen.findByText("Pune")).toBeVisible();
  expect(screen.getByText("Mumbai")).toBeVisible();
  expect(post).toHaveBeenCalledExactlyOnceWith("/api/v1/assistant/chat", {
    body: { message: "Move Alina to Mumbai", language: "hinglish" },
    signal: expect.any(AbortSignal),
  });

  await user.click(screen.getByRole("button", { name: "Apply changes" }));
  expect(await screen.findByText("Client city updated.")).toBeVisible();
  expect(post).toHaveBeenLastCalledWith("/api/v1/assistant/apply", {
    body: { token: "signed-proposal" },
    signal: expect.any(AbortSignal),
  });
});

it("aborts pending work when the studio changes and discards a late response", async () => {
  const post = vi.mocked(api.POST);
  let finish!: (result: { response: Response; data: { answer: string } }) => void;
  post.mockImplementationOnce(
    () =>
      new Promise((resolve) => {
        finish = resolve;
      }),
  );
  const user = userEvent.setup();
  const client = new QueryClient();
  const renderAssistant = (studio: string) => (
    <QueryClientProvider client={client}>
      <StudioAssistant key={studio} />
    </QueryClientProvider>
  );
  const { rerender } = render(renderAssistant("studio-a"));

  await user.click(screen.getByRole("button", { name: "Studio assistant" }));
  await user.type(screen.getByRole("textbox", { name: "Ask the studio assistant" }), "List tasks");
  await user.click(screen.getByRole("button", { name: "Send question" }));
  expect(screen.getByRole("combobox", { name: "Reply in" })).toBeDisabled();
  const options = post.mock.calls[0]?.[1] as RequestInit | undefined;
  const signal = options?.signal;
  expect(signal?.aborted).toBe(false);

  rerender(renderAssistant("studio-b"));
  expect(signal?.aborted).toBe(true);
  await act(async () => finish({ response: new Response(null), data: { answer: "Private tasks" } }));
  await user.click(screen.getByRole("button", { name: "Studio assistant" }));
  expect(screen.queryByText("Private tasks")).not.toBeInTheDocument();
  expect(screen.getByRole("combobox", { name: "Reply in" })).toHaveValue("auto");
});
