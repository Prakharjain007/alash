import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, it, vi } from "vitest";

import { StudioAssistant } from "@/features/assistant/studio-assistant";
import { api } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";

vi.mock("@/lib/api/client", () => ({ api: { GET: vi.fn(), POST: vi.fn() } }));

type Reply = components["schemas"]["ChatResponse"];

/** A readable body that sends each chunk in turn, the way the streaming chat route does. */
/** The hidden native select behind the styled "Reply in" dropdown. */
function replyIn() {
  const el = screen.getByRole("combobox", { name: "Reply in" })
    .previousElementSibling as HTMLSelectElement | null;
  if (!el) throw new Error("Reply in select not found");
  return el;
}

function body(...chunks: string[]) {
  const encoder = new TextEncoder();
  return new ReadableStream<Uint8Array>({
    start(controller) {
      for (const chunk of chunks) controller.enqueue(encoder.encode(chunk));
      controller.close();
    },
  });
}

/** What the streaming chat route sends for a reply: just the final `done` event. */
function streamed(reply: Reply) {
  return { response: new Response(null), data: body(`event: done\ndata: ${JSON.stringify(reply)}\n\n`) };
}

const STREAM = "/api/v1/assistant/chat/stream";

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
    .mockResolvedValueOnce(
      streamed({
        answer: "Review the proposal.",
        proposal: {
          token: "signed-proposal",
          summary: "Update Alina’s city",
          changes: [{ field: "city", before: "Pune", after: "Mumbai" }],
        },
      }),
    )
    .mockResolvedValueOnce({ response: new Response(null), data: { answer: "Client city updated." } });

  const user = userEvent.setup();
  render(
    <QueryClientProvider client={new QueryClient()}>
      <StudioAssistant />
    </QueryClientProvider>,
  );
  await user.click(screen.getByRole("button", { name: "Studio assistant" }));
  await user.selectOptions(replyIn(), "hinglish");
  await user.type(screen.getByRole("textbox", { name: "Ask the studio assistant" }), "Move Alina to Mumbai");
  await user.click(screen.getByRole("button", { name: "Send question" }));

  expect(await screen.findByText("Pune")).toBeVisible();
  expect(screen.getByText("Mumbai")).toBeVisible();
  expect(post).toHaveBeenCalledExactlyOnceWith(STREAM, {
    body: { message: "Move Alina to Mumbai", language: "hinglish", request_id: expect.any(String) },
    signal: expect.any(AbortSignal),
    parseAs: "stream",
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
  let finish!: (result: ReturnType<typeof streamed>) => void;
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
  expect(replyIn()).toBeDisabled();
  const options = post.mock.calls[0]?.[1] as RequestInit | undefined;
  const signal = options?.signal;
  expect(signal?.aborted).toBe(false);

  rerender(renderAssistant("studio-b"));
  expect(signal?.aborted).toBe(true);
  await act(async () => finish(streamed({ answer: "Private tasks" })));
  await user.click(screen.getByRole("button", { name: "Studio assistant" }));
  expect(screen.queryByText("Private tasks")).not.toBeInTheDocument();
  expect(replyIn()).toHaveValue("auto");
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
});

it("asks a complete suggestion in one tap", async () => {
  vi.mocked(api.POST).mockResolvedValueOnce(streamed({ answer: "No upcoming bookings." }));
  const user = userEvent.setup();
  render(
    <QueryClientProvider client={new QueryClient()}>
      <StudioAssistant />
    </QueryClientProvider>,
  );
  await user.click(screen.getByRole("button", { name: "Studio assistant" }));
  await user.click(screen.getByRole("button", { name: "Upcoming bookings" }));
  expect(await screen.findByText("No upcoming bookings.")).toBeVisible();
  expect(screen.getByText("What bookings are coming up?")).toBeVisible();
  expect(api.POST).toHaveBeenCalledExactlyOnceWith(STREAM, {
    body: { message: "What bookings are coming up?", language: "auto", request_id: expect.any(String) },
    signal: expect.any(AbortSignal),
    parseAs: "stream",
  });
});

it("sends on Enter, keeps Shift+Enter for a new line, and shows the question at once", async () => {
  let finish!: (result: ReturnType<typeof streamed>) => void;
  vi.mocked(api.POST).mockImplementationOnce(
    () =>
      new Promise((resolve) => {
        finish = resolve;
      }),
  );
  const user = userEvent.setup();
  render(
    <QueryClientProvider client={new QueryClient()}>
      <StudioAssistant />
    </QueryClientProvider>,
  );
  await user.click(screen.getByRole("button", { name: "Studio assistant" }));
  const input = screen.getByRole("textbox", { name: "Ask the studio assistant" });
  await user.type(input, "Line one{Shift>}{Enter}{/Shift}line two");
  expect(input).toHaveValue("Line one\nline two");
  await user.keyboard("{Enter}");

  expect(input).toHaveValue("");
  expect(screen.getByRole("log")).toHaveTextContent("Line one");
  expect(screen.getByRole("status")).toHaveTextContent("Thinking");
  await act(async () => finish(streamed({ answer: "Done." })));
  expect(screen.getByText("Done.")).toBeVisible();
  expect(input).toHaveFocus();
});

it("stops a pending answer and puts the question back in the box", async () => {
  vi.mocked(api.POST).mockImplementationOnce(() => new Promise(() => {}));
  const user = userEvent.setup();
  render(
    <QueryClientProvider client={new QueryClient()}>
      <StudioAssistant />
    </QueryClientProvider>,
  );
  await user.click(screen.getByRole("button", { name: "Studio assistant" }));
  const input = screen.getByRole("textbox", { name: "Ask the studio assistant" });
  await user.type(input, "Who owes me money?{Enter}");
  const signal = (vi.mocked(api.POST).mock.calls[0]?.[1] as RequestInit).signal;
  await user.click(screen.getByRole("button", { name: "Stop answer" }));

  expect(signal?.aborted).toBe(true);
  expect(input).toHaveValue("Who owes me money?");
  expect(screen.queryByRole("status")).not.toBeInTheDocument();
  expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Send question" })).toBeEnabled();
});

it("offers a retry when the assistant is briefly unavailable", async () => {
  vi.mocked(api.POST)
    .mockResolvedValueOnce({
      response: new Response(null, { status: 503 }),
      error: {
        error: {
          code: "assistant_unavailable",
          message: "The assistant couldn’t answer just now. Try again.",
        },
      },
    })
    .mockResolvedValueOnce(streamed({ answer: "Two tasks are open." }));
  const user = userEvent.setup();
  render(
    <QueryClientProvider client={new QueryClient()}>
      <StudioAssistant />
    </QueryClientProvider>,
  );
  await user.click(screen.getByRole("button", { name: "Studio assistant" }));
  const input = screen.getByRole("textbox", { name: "Ask the studio assistant" });
  await user.type(input, "How many tasks are open?{Enter}");

  expect(await screen.findByRole("alert")).toHaveTextContent("couldn’t answer just now");
  expect(input).toHaveValue("How many tasks are open?");
  await user.click(screen.getByRole("button", { name: "Try again" }));
  expect(await screen.findByText("Two tasks are open.")).toBeVisible();
  expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  expect(input).toHaveValue("");
  expect(screen.getAllByText("How many tasks are open?")).toHaveLength(1);
});

it("renders structured assistant replies in the conversation", async () => {
  vi.mocked(api.POST).mockResolvedValueOnce(
    streamed({
      answer:
        "**Upcoming**\n\n- *Confirmed*\n- Pending\n\n| Client | Status |\n| --- | --- |\n| Priya | Booked |\n\n![External image](https://example.com/pixel.png)",
    }),
  );
  const user = userEvent.setup();
  render(
    <QueryClientProvider client={new QueryClient()}>
      <StudioAssistant />
    </QueryClientProvider>,
  );
  await user.click(screen.getByRole("button", { name: "Studio assistant" }));
  await user.click(screen.getByRole("button", { name: "Upcoming bookings" }));

  expect(await screen.findByText("Upcoming", { selector: "strong" })).toBeVisible();
  expect(screen.getByText("Confirmed", { selector: "em" })).toBeVisible();
  expect(screen.getAllByRole("listitem")).toHaveLength(2);
  expect(screen.getByRole("columnheader", { name: "Client" })).toBeVisible();
  expect(screen.getByRole("cell", { name: "Priya" })).toBeVisible();
  expect(screen.queryByRole("img")).not.toBeInTheDocument();
});

it("groups analysis sources and lets the user copy the answer", async () => {
  vi.mocked(api.POST)
    .mockResolvedValueOnce(
      streamed({
        answer: "Thursday has one booking with open tasks.",
        route: "analysis",
        links: [
          { url: "/bookings/one", label: "Thursday booking" },
          { url: "/tasks", label: "Open tasks" },
          { url: "//example.com", label: "Untrusted link" },
        ],
      }),
    )
    .mockResolvedValueOnce({ response: new Response(null, { status: 204 }) });
  const user = userEvent.setup();
  render(
    <QueryClientProvider client={new QueryClient()}>
      <StudioAssistant />
    </QueryClientProvider>,
  );
  await user.click(screen.getByRole("button", { name: "Studio assistant" }));
  await user.type(
    screen.getByRole("textbox", { name: "Ask the studio assistant" }),
    "Bookings with open tasks{Enter}",
  );

  expect(await screen.findByText("Sources", { exact: true })).toBeVisible();
  expect(screen.getByRole("link", { name: "Thursday booking" })).toHaveAttribute("href", "/bookings/one");
  expect(screen.getByRole("link", { name: "Open tasks" })).toBeVisible();
  expect(screen.queryByRole("link", { name: "Untrusted link" })).not.toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: "Copy reply" }));
  expect(await navigator.clipboard.readText()).toBe("Thursday has one booking with open tasks.");
  expect(await screen.findByRole("status")).toHaveTextContent("Reply copied");
  await user.click(screen.getByRole("button", { name: "Ask about a source" }));
  await user.click(await screen.findByRole("menuitem", { name: "Thursday booking" }));
  expect(screen.getByRole("textbox", { name: "Ask the studio assistant" })).toHaveValue(
    "Tell me more about “Thursday booking” and any related bookings or tasks.",
  );
  expect(api.POST).toHaveBeenCalledTimes(2);
  expect(api.POST).toHaveBeenLastCalledWith("/api/v1/assistant/timing", expect.any(Object));
});

it("finds previously loaded messages and focuses the selected match", async () => {
  vi.mocked(api.GET).mockResolvedValueOnce({
    response: new Response(null),
    data: [
      { id: "history-turn", question: "Which bookings are due?", answer: "Priya’s booking is due Thursday." },
    ],
  });
  const user = userEvent.setup();
  render(
    <QueryClientProvider client={new QueryClient()}>
      <StudioAssistant />
    </QueryClientProvider>,
  );
  await user.click(screen.getByRole("button", { name: "Studio assistant" }));
  await user.click(screen.getByRole("button", { name: "History" }));
  await user.click(await screen.findByRole("menuitem", { name: "Find in chat" }));
  await user.type(screen.getByRole("searchbox", { name: "Search chat messages" }), "thursday");
  await user.click(screen.getByRole("button", { name: /assistant.*booking is due thursday/i }));
  expect(
    screen.getByText("Priya’s booking is due Thursday.", { selector: "p" }).closest("[data-message-index]"),
  ).toHaveFocus();
});

it("keeps waiting past five seconds and displays the completed reply", async () => {
  const post = vi.mocked(api.POST);
  post.mockImplementationOnce(
    () =>
      new Promise((resolve) =>
        setTimeout(() => resolve(streamed({ answer: "Here is your studio summary." })), 6000),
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
    expect(screen.getByRole("status")).toHaveTextContent("Thinking");
    expect(screen.getByRole("status").querySelectorAll(".typing-dot")).toHaveLength(3);
    await act(async () => vi.advanceTimersByTimeAsync(5000));
    expect(screen.getByRole("status")).toHaveTextContent("Still working on it");
    expect((post.mock.calls[0]?.[1] as RequestInit).signal?.aborted).toBe(false);
    await act(async () => vi.advanceTimersByTimeAsync(1000));
    expect(screen.getByText("Here is your studio summary.")).toBeVisible();
  } finally {
    vi.useRealTimers();
  }
});

it("shows a booking review when a client choice is selected", async () => {
  vi.mocked(api.POST).mockResolvedValueOnce(
    streamed({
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
    }),
  );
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

it("shows the answer while it is written, then the full reply", async () => {
  const encoder = new TextEncoder();
  let push!: (chunk: string) => void;
  let end!: () => void;
  const data = new ReadableStream<Uint8Array>({
    start(controller) {
      push = (chunk) => controller.enqueue(encoder.encode(chunk));
      end = () => controller.close();
    },
  });
  vi.mocked(api.POST).mockResolvedValueOnce({ response: new Response(null), data });
  const user = userEvent.setup();
  render(
    <QueryClientProvider client={new QueryClient()}>
      <StudioAssistant />
    </QueryClientProvider>,
  );
  await user.click(screen.getByRole("button", { name: "Studio assistant" }));
  await user.type(
    screen.getByRole("textbox", { name: "Ask the studio assistant" }),
    "When is her Haldi?{Enter}",
  );

  await act(async () => push('event: delta\ndata: {"text":"Her Haldi is"}\n\nevent: del'));
  expect(await screen.findByText("Her Haldi is")).toBeVisible();
  expect(screen.queryByRole("status")).not.toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Stop answer" })).toBeVisible();
  await act(async () => push('ta\ndata: {"text":" on 12 Dec."}\n\n'));
  expect(await screen.findByText("Her Haldi is on 12 Dec.")).toBeVisible();
  await act(async () => {
    push('event: done\ndata: {"answer":"Her **Haldi** is on 12 Dec."}\n\n');
    end();
  });
  expect(await screen.findByText("Haldi", { selector: "strong" })).toBeVisible();
  expect(screen.getByRole("button", { name: "Send question" })).toBeInTheDocument();
});

it("offers a retry when the answer stops part way", async () => {
  vi.mocked(api.POST).mockResolvedValueOnce({
    response: new Response(null),
    data: body(
      'event: delta\ndata: {"text":"Your week"}\n\n',
      'event: error\ndata: {"status":503,"code":"assistant_unavailable","message":"The assistant couldn’t answer just now. Try again."}\n\n',
    ),
  });
  const user = userEvent.setup();
  render(
    <QueryClientProvider client={new QueryClient()}>
      <StudioAssistant />
    </QueryClientProvider>,
  );
  await user.click(screen.getByRole("button", { name: "Studio assistant" }));
  const input = screen.getByRole("textbox", { name: "Ask the studio assistant" });
  await user.type(input, "Summarize my week{Enter}");
  expect(await screen.findByRole("alert")).toHaveTextContent("couldn’t answer just now");
  expect(screen.getByRole("button", { name: "Try again" })).toBeVisible();
  expect(screen.queryByText("Your week")).not.toBeInTheDocument();
  expect(input).toHaveValue("Summarize my week");
});
