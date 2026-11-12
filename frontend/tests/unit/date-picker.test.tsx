import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { DatePicker, dateProblem, maskDate, parseTypedDate } from "@/components/shared/date-picker";

describe("DatePicker", () => {
  it("shows the format in the placeholder, with any custom text", () => {
    render(<DatePicker id="d" value="" onChange={() => {}} placeholder="To be decided" />);
    expect(screen.getByRole("textbox")).toHaveAttribute("placeholder", "To be decided, DD/MM/YYYY");
  });

  it("adds the slashes while typing and reads the date day first", () => {
    const onChange = vi.fn();
    render(<DatePicker id="d" value="" onChange={onChange} />);
    const box = screen.getByRole("textbox");
    fireEvent.change(box, { target: { value: "14" } });
    expect(box).toHaveValue("14/");
    fireEvent.change(box, { target: { value: "14/01/2027" } });
    expect(onChange).toHaveBeenLastCalledWith("2027-01-14");
  });

  it("understands digits only and says how to type unreadable dates", () => {
    expect(parseTypedDate("14012027")?.getMonth()).toBe(0);
    render(<DatePicker id="d" value="" onChange={() => {}} />);
    fireEvent.change(screen.getByRole("textbox"), { target: { value: "99/99/9999" } });
    expect(screen.getByText("The day must be 01 to 31.")).toBeInTheDocument();
    fireEvent.change(screen.getByRole("textbox"), { target: { value: "14 Dexember 2027" } });
    expect(screen.getByText(/Type it as DD\/MM\/YYYY/)).toBeInTheDocument();
  });

  it("keeps only digits in DD/MM/YYYY shape, and flags impossible parts", () => {
    expect(maskDate("67657567", "")).toBe("67/65/7567");
    expect(maskDate("1401", "140")).toBe("14/01/");
    expect(maskDate("14/0", "14/01")).toBe("14/0");
    expect(maskDate("2026-12-12", "")).toBe("2026-12-12");
    expect(dateProblem("67/65/7567")).toBe("The day must be 01 to 31.");
    expect(dateProblem("14/13")).toBe("The month must be 01 to 12.");
    expect(dateProblem("31/02/2027")).toBe("That date doesn't exist.");
    expect(dateProblem("14/01/2027")).toBeNull();
  });
});
