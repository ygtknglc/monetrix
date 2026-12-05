import { screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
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

  it.each([
    [{ loc: ["body", "iban"], type: "value_error", msg: "Value error, IBAN checksum is invalid" }, "IBAN: kontrol basamakları hatalı"],
    [{ loc: ["body", "password"], type: "string_too_short", msg: "String should have at least 12 characters", ctx: { min_length: 12 } }, "Parola: en az 12 karakter olmalı"],
    [{ loc: ["body", "email"], type: "value_error", msg: "value is not a valid email address: x" }, "E-posta: geçerli bir adres girin"],
    [{ loc: ["body", "opening_balance"], type: "decimal_parsing", msg: "Input should be a valid decimal" }, "Açılış bakiyesi: geçersiz değer"],
  ])("turns validation errors into Turkish", async (error, text) => {
    fakeApi({ "POST /x": { status: 422, body: { detail: [error] } } });
    await expect(api("/x", { method: "POST" })).rejects.toThrow(text);
  });

  it("explains an oversized upload rejected by the proxy", async () => {
    fakeApi({ "POST /x": { status: 413, body: null } });
    await expect(api("/x", { method: "POST" })).rejects.toThrow("Dosya en fazla 5 MB olabilir");
  });

  it("says in Turkish that the server cannot be reached", async () => {
    vi.stubGlobal("fetch", async () => { throw new TypeError("Failed to fetch"); });
    await expect(api("/x")).rejects.toThrow("Sunucuya ulaşılamadı");
  });

  it("translates the server's English messages", async () => {
    fakeApi({ "POST /x": { status: 401, body: { detail: "Invalid email or password" } } });
    await expect(api("/x", { method: "POST" })).rejects.toThrow("E-posta ya da parola hatalı");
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
