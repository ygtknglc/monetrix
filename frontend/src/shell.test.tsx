import { screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { api, ApiError, loadSession } from "./api";
import { formatTRY } from "./format";
import Accounts from "./pages/Accounts";
import { fakeApi, renderSignedIn } from "./test-utils";

const session = () => sessionStorage.setItem("session", JSON.stringify({ token: "t", org: { id: "o" }, orgs: [] }));
const account = { id: "a", name: "Ana hesap", iban_masked: null, currency: "TRY", opening_balance: "10.00" };

describe("formatTRY", () => {
  it("formats Turkish lira", () => expect(formatTRY("-1234.50")).toBe("-₺1.234,50"));
});

describe("api", () => {
  it("sends the token and organization", async () => {
    session();
    const calls = fakeApi({ "GET /accounts": [] });
    await api("/accounts");
    const headers = calls[0].init.headers as Headers;
    expect(headers.get("Authorization")).toBe("Bearer t");
    expect(headers.get("X-Org-Id")).toBe("o");
  });

  it("drops the session on 401", async () => {
    session();
    fakeApi({ "GET /accounts": { status: 401, body: { detail: "Not authenticated" } } });
    await expect(api("/accounts")).rejects.toBeInstanceOf(ApiError);
    expect(loadSession()).toBeNull();
  });

  it("turns validation errors into readable text", async () => {
    fakeApi({ "POST /x": { status: 422, body: { detail: [{ loc: ["body", "iban"], msg: "bad" }] } } });
    await expect(api("/x", { method: "POST" })).rejects.toThrow("iban: bad");
  });
});

describe("Accounts", () => {
  it("lets an owner add an account", async () => {
    fakeApi({ "GET /accounts": [account] });
    renderSignedIn(<Accounts />);
    expect(await screen.findByText("Ana hesap")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Hesap ekle" })).toBeTruthy();
  });

  it("hides the form from a viewer", async () => {
    fakeApi({ "GET /accounts": [account] });
    renderSignedIn(<Accounts />, "viewer");
    await screen.findByText("Ana hesap");
    expect(screen.queryByRole("button", { name: "Hesap ekle" })).toBeNull();
  });
});
