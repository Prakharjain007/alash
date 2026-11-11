import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { FilmStrip } from "@/components/film-strip";
import { ClashList, PeoplePicker } from "@/features/bookings/parts";

describe("FilmStrip", () => {
  it("renders one labelled frame per function and marks the next one", () => {
    render(
      <FilmStrip
        frames={[
          { key: "a", name: "Haldi", event_date: "2026-12-10" },
          { key: "b", name: "Wedding", event_date: "2026-12-12", highlight: true },
        ]}
      />,
    );
    const frames = screen.getAllByRole("listitem");
    expect(frames).toHaveLength(2);
    expect(frames[0]).toHaveAccessibleName("Haldi, Thu 10 Dec 2026");
    expect(frames[1]).toHaveClass("film-frame--next");
  });

  it("renders nothing without functions", () => {
    const { container } = render(<FilmStrip frames={[]} />);
    expect(container).toBeEmptyDOMElement();
  });
});

describe("PeoplePicker", () => {
  const people = [
    { id: "1", name: "Aman", detail: "Drone" },
    { id: "2", name: "Pooja" },
  ];

  it("toggles people on and off", async () => {
    const onChange = vi.fn();
    const { rerender } = render(
      <PeoplePicker label="Crew" people={people} selected={[]} onChange={onChange} emptyText="none" />,
    );
    await userEvent.click(screen.getByRole("button", { name: /Aman/ }));
    expect(onChange).toHaveBeenLastCalledWith(["1"]);
    rerender(
      <PeoplePicker label="Crew" people={people} selected={["1"]} onChange={onChange} emptyText="none" />,
    );
    expect(screen.getByRole("button", { name: /Aman/ })).toHaveAttribute("aria-pressed", "true");
    await userEvent.click(screen.getByRole("button", { name: /Aman/ }));
    expect(onChange).toHaveBeenLastCalledWith([]);
  });

  it("shows guidance when nobody exists yet", () => {
    render(
      <PeoplePicker label="Crew" people={[]} selected={[]} onChange={() => {}} emptyText="Add crew first." />,
    );
    expect(screen.getByText("Add crew first.")).toBeInTheDocument();
  });
});

describe("ClashList", () => {
  const base = {
    event_date: "2026-12-12",
    function_name: "Sangeet",
    other_order_id: "o1",
    other_order_title: "Mehta wedding",
    other_function_name: "Wedding",
    tentative: false,
  };

  it("leads with people double-booked, then same-day bookings", () => {
    render(
      <ClashList
        clashes={[
          { ...base, type: "date" },
          { ...base, type: "crew", crew_member_id: "c1", crew_member_name: "Aman" },
        ]}
      />,
    );
    expect(screen.getByText("Double-booked")).toBeInTheDocument();
    const items = screen.getAllByRole("listitem");
    expect(items[0]).toHaveTextContent("Aman is already booked for Mehta wedding (Wedding).");
    expect(items[1]).toHaveTextContent("Mehta wedding (Wedding) is on the same day.");
  });

  it("renders nothing without clashes", () => {
    const { container } = render(<ClashList clashes={[]} />);
    expect(container).toBeEmptyDOMElement();
  });
});
