import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

vi.mock("./actions", () => ({ addPersonAction: vi.fn(), setPasswordAction: vi.fn(), deletePersonAction: vi.fn() }));

import { AddPerson, PersonActions } from "./people-forms";

afterEach(cleanup);

describe("people forms", () => {
  it("the profile is chosen among the profiles given", () => {
    render(<AddPerson profiles={["SG_test", "colombiana_test"]} />);
    const options = screen.getByLabelText("Profile").querySelectorAll("option:not([disabled])");
    expect([...options].map((o) => o.textContent)).toEqual(["SG_test", "colombiana_test"]);
  });

  it("a person has a password change and a delete; the admin has no delete", () => {
    const person = { id: "1", email: "her@test.local", name: "Her", profile: "colombiana_test", admin: false };
    render(<PersonActions person={person} />);
    expect(screen.getByRole("button", { name: "Change password" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Delete" })).toBeTruthy();
    cleanup();
    render(<PersonActions person={{ ...person, admin: true }} />);
    expect(screen.getByRole("button", { name: "Change password" })).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Delete" })).toBeNull();
  });
});
