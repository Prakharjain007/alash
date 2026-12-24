import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { beforeEach, expect, it, vi } from "vitest";

const allowed = vi.hoisted(() => ({ all: true }));
vi.mock("@/features/auth/me-context", () => ({
  useCan: () => () => allowed.all,
}));
vi.mock("next/navigation", () => ({ usePathname: () => "/help" }));
vi.mock("@/features/help/api", () => ({
  HELP_QUESTIONS_KEY: ["support", "questions"],
  helpQuestionsOptions: () => ({ queryKey: ["support", "questions"], queryFn: async () => [] }),
}));

import { FAQ } from "@/features/help/faq";
import { HelpCenter } from "@/features/help/help-center";

function show() {
  render(
    <QueryClientProvider client={new QueryClient()}>
      <HelpCenter />
    </QueryClientProvider>,
  );
}

beforeEach(() => {
  allowed.all = true;
});

it("asks every question once", () => {
  const questions = FAQ.flatMap((g) => g.items.map((i) => i.q));
  expect(new Set(questions).size).toBe(questions.length);
});

it("opens a topic's answers and files a question to our team under it", async () => {
  show();
  await userEvent.click(screen.getByRole("tab", { name: "Spotlight" }));
  await userEvent.click(screen.getByRole("button", { name: "When is a Spotlight credit used?" }));
  expect(screen.getByText(/Pausing it and switching it back on is free/)).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "See credits left" })).toHaveAttribute("href", "/settings/plan");
  expect(document.querySelector<HTMLSelectElement>('select[id="ask-topic"], select')?.value).toBe("guest_ai");
});

it("fits its topics in short pills", () => {
  for (const { title } of FAQ) expect(title.length).toBeLessThanOrEqual(16);
});

it("hides links to pages the person can't open", async () => {
  allowed.all = false;
  show();
  await userEvent.click(screen.getByRole("tab", { name: "Spotlight" }));
  await userEvent.click(screen.getByRole("button", { name: "When is a Spotlight credit used?" }));
  expect(screen.queryByRole("link", { name: "See credits left" })).not.toBeInTheDocument();
});

it("points a search with no answer to the team", async () => {
  show();
  await userEvent.type(screen.getByRole("searchbox", { name: "Search help" }), "drone licence");
  expect(await screen.findByText("No answer for that yet")).toBeInTheDocument();
  expect(screen.getByRole("textbox", { name: /Your question/ })).toBeInTheDocument();
});
