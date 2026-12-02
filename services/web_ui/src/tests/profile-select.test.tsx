import { useState } from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { ProfileSelect } from "../components/ProfileSelect";
import { skillCatalog, interestCatalog } from "../config/profile-options";

function Picker({ initial = [] }: { initial?: string[] }) {
  const [value, setValue] = useState(initial);
  return (
    <ProfileSelect
      label="Skills"
      singular="skill"
      catalog={skillCatalog}
      value={value}
      onChange={setValue}
      min={5}
      max={20}
    />
  );
}
describe("searchable profile selections", () => {
  it("provides broad grouped catalogs", () => {
    expect(skillCatalog.flatMap((group) => group.items).length).toBeGreaterThan(
      150,
    );
    expect(
      interestCatalog.flatMap((group) => group.items).length,
    ).toBeGreaterThan(100);
  });
  it("adds/removes bubbles and supports keyboard selection without changing the catalog", () => {
    render(<Picker />);
    const input = screen.getByRole("combobox", { name: "Skills" });
    fireEvent.focus(input);
    fireEvent.change(input, { target: { value: "Python" } });
    fireEvent.keyDown(input, { key: "Enter" });
    expect(
      screen.getByRole("button", { name: "Remove skill Python" }),
    ).toBeVisible();
    fireEvent.change(input, { target: { value: "Custom studio craft" } });
    fireEvent.keyDown(input, { key: "Enter" });
    expect(
      screen.getByRole("button", { name: "Remove skill Custom studio craft" }),
    ).toBeVisible();
    expect(skillCatalog.flatMap((group) => group.items)).not.toContain(
      "Custom studio craft",
    );
    fireEvent.click(
      screen.getByRole("button", { name: "Remove skill Python" }),
    );
    expect(
      screen.queryByRole("button", { name: "Remove skill Python" }),
    ).not.toBeInTheDocument();
    fireEvent.keyDown(input, { key: "Escape" });
    expect(input).toHaveAttribute("aria-expanded", "false");
  });
  it("does not offer duplicate labels ignoring case and enforces the maximum", () => {
    const { unmount } = render(<Picker initial={["Python"]} />);
    fireEvent.focus(screen.getByRole("combobox"));
    fireEvent.change(screen.getByRole("combobox"), {
      target: { value: "python" },
    });
    expect(screen.queryAllByRole("option")).toHaveLength(0);
    unmount();
    render(
      <Picker initial={Array.from({ length: 20 }, (_, i) => `Skill ${i}`)} />,
    );
    expect(screen.getByRole("combobox")).toBeDisabled();
    fireEvent.click(
      screen.getByRole("button", { name: "Remove skill Skill 0" }),
    );
    expect(screen.getByRole("combobox")).toBeEnabled();
  });
});
