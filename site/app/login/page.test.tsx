import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

const { signIn, push } = vi.hoisted(() => ({ signIn: vi.fn(), push: vi.fn() }));
vi.mock("../../lib/auth-client", () => ({ authClient: { signIn: { email: signIn } } }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ push, refresh: vi.fn() }) }));

import LoginPage from "./page";

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

function submit(email: string, password: string) {
  render(<LoginPage />);
  fireEvent.change(screen.getByLabelText("Email"), { target: { value: email } });
  fireEvent.change(screen.getByLabelText("Password"), { target: { value: password } });
  fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
}

describe("login page", () => {
  it("sends email and password, then opens the site", async () => {
    signIn.mockResolvedValue({ data: {}, error: null });
    submit("her@test.local", "her-pass-1");
    await vi.waitFor(() => expect(push).toHaveBeenCalledWith("/"));
    expect(signIn).toHaveBeenCalledWith({ email: "her@test.local", password: "her-pass-1" });
  });

  it("shows the error on a refused login", async () => {
    signIn.mockResolvedValue({ data: null, error: { message: "Invalid email or password" } });
    submit("her@test.local", "wrong");
    expect((await screen.findByRole("alert")).textContent).toBe("Invalid email or password");
    expect(push).not.toHaveBeenCalled();
  });
});
