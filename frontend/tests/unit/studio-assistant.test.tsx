import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, it, vi } from "vitest";

import { StudioAssistant } from "@/features/assistant/studio-assistant";
import { api } from "@/lib/api/client";

vi.mock("@/lib/api/client", () => ({ api: { GET: vi.fn(), POST: vi.fn() } }));

beforeEach(() => {
  vi.mocked(api.POST).mockReset();
  vi.mocked(api.GET)
    .mockReset()
    .mockResolvedValue({ response: new Response(null), data: [] });
});

it("minimizes and reopens the chat bubble with the unsent draft", async () => {
  const user = userEvent.setup();
  render(
    <QueryClientProvider client={new QueryClient()}>
      <StudioAssistant />
    </QueryClientProvider>,
  );
  const launcher = screen.getByRole("button", { name: "Studio assistant" });
  await user.click(launcher);
  expect(screen.getByRole("dialog", { name: "Studio assistant" })).toBeVisible();
  await user.type(screen.getByRole("textbox", { name: "Ask the studio assistant" }), "My draft");
  await user.click(screen.getByRole("button", { name: "Minimize chat" }));
  expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  expect(launcher).toHaveFocus();
  await user.click(launcher);
  expect(screen.getByRole("textbox", { name: "Ask the studio assistant" })).toHaveValue("My draft");
  await user.keyboard("{Escape}");
  expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
});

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

it("fills an editable suggestion without sending or overwriting a draft", async () => {
  const user = userEvent.setup();
  render(
    <QueryClientProvider client={new QueryClient()}>
      <StudioAssistant />
    </QueryClientProvider>,
  );

  await user.click(screen.getByRole("button", { name: "Studio assistant" }));
  const input = screen.getByRole("textbox", { name: "Ask the studio assistant" });
  const addClient = screen.getByRole("button", { name: "Add a client" });
  await user.click(addClient);
  expect(input).toHaveValue("Add a client named ");
  expect(input).toHaveFocus();
  expect(api.POST).not.toHaveBeenCalled();

  await user.type(input, "Priya Sharma");
  expect(screen.getByRole("button", { name: "Upcoming bookings" })).toBeDisabled();
  expect(input).toHaveValue("Add a client named Priya Sharma");
  await user.clear(input);
  await user.click(screen.getByRole("button", { name: "Upcoming bookings" }));
  expect(input).toHaveValue("What bookings are coming up?");
});

it("renders structured assistant replies in the conversation", async () => {
  vi.mocked(api.POST).mockResolvedValueOnce({
    response: new Response(null),
    data: {
      answer:
        "**Upcoming**\n\n- *Confirmed*\n- Pending\n\n| Client | Status |\n| --- | --- |\n| Priya | Booked |\n\n![External image](https://example.com/pixel.png)",
    },
  });
  const user = userEvent.setup();
  render(
    <QueryClientProvider client={new QueryClient()}>
      <StudioAssistant />
    </QueryClientProvider>,
  );
  await user.click(screen.getByRole("button", { name: "Studio assistant" }));
  await user.click(screen.getByRole("button", { name: "Upcoming bookings" }));
  await user.click(screen.getByRole("button", { name: "Send question" }));

  expect(await screen.findByText("Upcoming", { selector: "strong" })).toBeVisible();
  expect(screen.getByText("Confirmed", { selector: "em" })).toBeVisible();
  expect(screen.getAllByRole("listitem")).toHaveLength(2);
  expect(screen.getByRole("columnheader", { name: "Client" })).toBeVisible();
  expect(screen.getByRole("cell", { name: "Priya" })).toBeVisible();
  expect(screen.queryByRole("img")).not.toBeInTheDocument();
});

it("keeps waiting past five seconds and displays the completed reply", async () => {
  const post = vi.mocked(api.POST);
  post.mockImplementationOnce(
    () =>
      new Promise((resolve) =>
        setTimeout(
          () =>
            resolve({
              response: new Response(null),
              data: { answer: "Here is your studio summary." },
            }),
          6000,
        ),
      ),
  );
  const user = userEvent.setup();
  render(
    <QueryClientProvider client={new QueryClient()}>
      <StudioAssistant />
    </QueryClientProvider>,
  );
  await user.click(screen.getByRole("button", { name: "Studio assistant" }));
  await user.type(screen.getByRole("textbox", { name: "Ask the studio assistant" }), "Summarize my studio");

  vi.useFakeTimers();
  try {
    fireEvent.click(screen.getByRole("button", { name: "Send question" }));
    await act(async () => vi.advanceTimersByTimeAsync(5000));
    expect(screen.getByRole("status")).toHaveTextContent("Getting an answer");
    expect((post.mock.calls[0]?.[1] as RequestInit).signal?.aborted).toBe(false);
    await act(async () => vi.advanceTimersByTimeAsync(1000));
    expect(screen.getByText("Here is your studio summary.")).toBeVisible();
  } finally {
    vi.useRealTimers();
  }
});

it("shows a booking review when a client choice is selected", async () => {
  vi.mocked(api.POST).mockResolvedValueOnce({
    response: new Response(null),
    data: {
      answer: "Several clients match. Choose one.",
      choices: [
        {
          label: "Asha · Pune",
          proposal: {
            token: "choice-pune",
            summary: "Create booking",
            changes: [{ field: "client", before: null, after: "Asha · Pune" }],
          },
        },
      ],
    },
  });
  const user = userEvent.setup();
  render(
    <QueryClientProvider client={new QueryClient()}>
      <StudioAssistant />
    </QueryClientProvider>,
  );
  await user.click(screen.getByRole("button", { name: "Studio assistant" }));
  await user.type(screen.getByRole("textbox", { name: "Ask the studio assistant" }), "Book a shoot for Asha");
  await user.click(screen.getByRole("button", { name: "Send question" }));
  await user.click(await screen.findByRole("button", { name: "Asha · Pune" }));
  expect(screen.getByRole("button", { name: "Apply changes" })).toBeVisible();
  expect(vi.mocked(api.POST)).toHaveBeenCalledTimes(1);
});
