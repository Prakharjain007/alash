import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { StudioLinkIcons } from "@/components/shared/studio-links";

describe("StudioLinkIcons", () => {
  it("shows each account as a labelled logo that opens in a new tab", () => {
    render(
      <StudioLinkIcons
        studioName="Kesar Studio"
        links={[
          { kind: "whatsapp", label: "WhatsApp", url: "https://wa.me/919876543210" },
          { kind: "instagram", label: "Instagram", url: "https://instagram.com/kesar" },
          { kind: "other", label: "Pinterest", url: "https://pinterest.com/kesar" },
        ]}
      />,
    );
    const whatsapp = screen.getByRole("link", { name: "Kesar Studio on WhatsApp" });
    expect(whatsapp).toHaveAttribute("href", "https://wa.me/919876543210");
    expect(whatsapp).toHaveAttribute("target", "_blank");
    expect(whatsapp.querySelector("svg path")).not.toBeNull();
    expect(
      screen.getByRole("link", { name: "Kesar Studio on Pinterest" }).querySelector("svg"),
    ).not.toBeNull();
  });

  it("renders nothing without links", () => {
    const { container } = render(<StudioLinkIcons studioName="Kesar Studio" links={[]} />);
    expect(container).toBeEmptyDOMElement();
  });
});
