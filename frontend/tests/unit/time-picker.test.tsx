import { act, fireEvent, render, screen } from "@testing-library/react";
import { useState } from "react";
import { describe, expect, it } from "vitest";

import { formatTime, parseTypedTime, TimePicker } from "@/components/shared/time-picker";

describe("parseTypedTime", () => {
  it.each([
    ["17:30", "17:30"],
    ["1730", "17:30"],
    ["5:30 pm", "17:30"],
    ["5.30PM", "17:30"],
    ["5pm", "17:00"],
    ["12 am", "00:00"],
    ["12pm", "12:00"],
    ["10", "10:00"],
    ["5", "17:00"], // a bare 1 to 6 is afternoon or evening
    ["05:00", "05:00"], // unless written with a leading zero
  ])("reads %s as %s", (typed, expected) => {
    expect(parseTypedTime(typed)).toBe(expected);
  });

  it.each(["", "25:00", "13pm", "5:75", "noon"])("rejects %j", (typed) => {
    expect(parseTypedTime(typed)).toBeUndefined();
  });

  it("shows 12-hour times", () => {
    expect(formatTime("00:15")).toBe("12:15 am");
    expect(formatTime("17:30:00")).toBe("5:30 pm");
    expect(formatTime("")).toBe("");
  });
});

function Harness() {
  const [value, setValue] = useState("");
  return (
    <>
      <TimePicker id="t" aria-label="Start time" value={value} onChange={setValue} />
      <output data-testid="value">{value}</output>
    </>
  );
}

describe("TimePicker", () => {
  it("keeps the typed time as HH:MM and shows it formatted", () => {
    render(<Harness />);
    const input = screen.getByLabelText("Start time");
    act(() => input.focus());
    fireEvent.change(input, { target: { value: "6:30 pm" } });
    expect(screen.getByTestId("value")).toHaveTextContent("18:30");
    act(() => input.blur());
    expect(input).toHaveValue("6:30 pm");
  });

  it("explains unreadable text once the person moves on", () => {
    render(<Harness />);
    const input = screen.getByLabelText("Start time");
    act(() => input.focus());
    fireEvent.change(input, { target: { value: "5:" } });
    expect(screen.queryByText(/Type a time like/)).toBeNull();
    act(() => input.blur());
    expect(screen.getByText("Type a time like 5:30 pm or 17:30.")).toBeInTheDocument();
  });
});
