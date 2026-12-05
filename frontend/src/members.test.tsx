import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import App from "./App";
import { AuthProvider } from "./auth";
import Members from "./pages/Members";
import { fakeApi, renderSignedIn } from "./test-utils";

const members = [
  { user_id: "u1", email: "sahip@x.com", role: "owner", you: true },
  { user_id: "u2", email: "<b>izleyen</b>@x.com", role: "viewer", you: false },
];

function menu(role: string) {
  const org = { id: "o", name: "Acme", role };
  sessionStorage.setItem("session", JSON.stringify({ token: "t", org, orgs: [org] }));
  fakeApi({});
  render(<MemoryRouter><AuthProvider><App /></AuthProvider></MemoryRouter>);
}

describe("Members", () => {
  it("is in the owner's menu only", () => {
    menu("viewer");
    expect(screen.queryByRole("link", { name: "Üyeler" })).toBeNull();
  });

  it("is offered to an owner", () => {
    menu("owner");
    expect(screen.getByRole("link", { name: "Üyeler" })).toBeTruthy();
  });

  it("lists members as plain text and offers no way to remove yourself", async () => {
    fakeApi({ "GET /members": members });
    const { container } = renderSignedIn(<Members />);
    expect(await screen.findByText("<b>izleyen</b>@x.com")).toBeTruthy();
    expect(container.querySelector("b")).toBeNull();
    expect(screen.getAllByRole("button", { name: /Çıkar/ })).toHaveLength(1);
    expect(screen.getByText("Siz")).toBeTruthy();
  });

  it("adds a member by e-mail", async () => {
    const calls = fakeApi({ "GET /members": members, "POST /members": { status: 201, body: {} } });
    renderSignedIn(<Members />);
    fireEvent.change(await screen.findByLabelText("E-posta"), { target: { value: "yeni@x.com" } });
    fireEvent.change(screen.getByLabelText("Rol"), { target: { value: "owner" } });
    fireEvent.click(screen.getByRole("button", { name: "Üye ekle" }));
    expect(await screen.findByText(/Üye eklendi/)).toBeTruthy();
    expect(JSON.parse(calls.find((c) => c.key === "POST /members")!.init.body as string)).toEqual({ email: "yeni@x.com", role: "owner" });
  });

  it("explains an unknown e-mail in Turkish", async () => {
    fakeApi({ "GET /members": members, "POST /members": { status: 404, body: { detail: "No registered user with this email" } } });
    renderSignedIn(<Members />);
    fireEvent.change(await screen.findByLabelText("E-posta"), { target: { value: "yok@x.com" } });
    fireEvent.click(screen.getByRole("button", { name: "Üye ekle" }));
    expect((await screen.findByRole("alert")).textContent).toContain("Bu e-postayla kayıtlı kullanıcı yok");
  });

  it("removes only after a second click", async () => {
    const calls = fakeApi({ "GET /members": members, "DELETE /members/u2": { status: 204, body: null } });
    renderSignedIn(<Members />);
    fireEvent.click(await screen.findByRole("button", { name: "Çıkar" }));
    expect(calls.some((c) => c.key.startsWith("DELETE"))).toBe(false);
    fireEvent.click(screen.getByRole("button", { name: "Evet, çıkar" }));
    await waitFor(() => expect(calls.some((c) => c.key === "DELETE /members/u2")).toBe(true));
  });
});
