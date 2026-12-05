import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { api } from "./api";
import App from "./App";
import { AuthProvider } from "./auth";
import Forecast from "./pages/Forecast";
import Transactions from "./pages/Transactions";
import { fakeApi, renderSignedIn } from "./test-utils";

const org = { id: "o", name: "Acme", role: "owner" };
const signIn = () => sessionStorage.setItem("session", JSON.stringify({ token: "t", org, orgs: [org] }));
const app = (path = "/") =>
  render(<MemoryRouter initialEntries={[path]}><AuthProvider><App /></AuthProvider></MemoryRouter>);
const json = (body: unknown) => new Response(JSON.stringify(body));

describe("switching what is shown", () => {
  it("does not leave the previous account's forecast on screen", async () => {
    const short = { status: "insufficient_history", as_of: "2026-11-28", stale: false, balance: "1.00", horizons: [], series: [], recurring: [], negative: {} };
    vi.stubGlobal("fetch", async (url: string) => {
      if (url.includes("account_id")) return new Promise<Response>(() => {}); // never answers
      return json(url.includes("/accounts") ? [{ id: "a1", name: "Kasa" }] : short);
    });
    renderSignedIn(<Forecast />);
    expect(await screen.findByText(/en az 3 aylık/)).toBeTruthy();
    fireEvent.change(await screen.findByLabelText("Hesap"), { target: { value: "a1" } });
    expect(screen.queryByText(/en az 3 aylık/)).toBeNull();
    expect(screen.getByText("Yükleniyor…")).toBeTruthy();
  });

  it("goes back to the last page when the list shrinks", async () => {
    const row = { id: "t1", account_id: "a", booked_on: "2026-01-05", amount: "-1.00", description: "Depo", counterparty: null, category_id: null, category_source: null };
    let total = 51;
    const asked: string[] = [];
    vi.stubGlobal("fetch", async (url: string, init: RequestInit = {}) => {
      if (url.includes("/categories")) return json([{ id: "c1", name: "Kira", kind: "expense" }]);
      if (init.method === "PATCH") { total = 50; return json(row); }
      asked.push(url);
      const beyond = Number(new URL(url, "http://x").searchParams.get("offset")) >= total;
      return json({ items: beyond ? [] : [row], total });
    });
    renderSignedIn(<Transactions />);
    fireEvent.click(await screen.findByRole("button", { name: "Sonraki" }));
    await screen.findByText("2 / 2");
    fireEvent.change(await screen.findByLabelText("Kategori: Depo"), { target: { value: "c1" } });
    fireEvent.click(screen.getByRole("button", { name: "Yalnız bu işlem" }));
    await waitFor(() => expect(asked.at(-1)).toContain("offset=0"));
    expect(await screen.findByText("Depo")).toBeTruthy();
  });
});

describe("shell", () => {
  it("brings the current menu link into view", () => {
    const seen: string[] = [];
    Element.prototype.scrollIntoView = function () { seen.push(this.textContent ?? ""); };
    signIn();
    fakeApi({});
    app("/hesaplar");
    expect(seen).toContain("Hesaplar");
  });

  it("says why you were signed out when the session expires", async () => {
    signIn();
    fakeApi({ "GET /": { status: 401, body: { detail: "Not authenticated" } } });
    app();
    expect(await screen.findByText(/Oturumunuzun süresi doldu/)).toBeTruthy();
  });

  it("does not claim expiry after a normal sign-out", async () => {
    signIn();
    fakeApi({});
    app();
    fireEvent.click(screen.getByRole("button", { name: "Çıkış yap" }));
    await act(async () => { await api("/x").catch(() => {}); });
    expect(screen.queryByText(/süresi doldu/)).toBeNull();
  });
});

describe("signing out", () => {
  it("tells the server to revoke the token", () => {
    signIn();
    const calls = fakeApi({ "POST /auth/logout": { status: 204, body: null } });
    app();
    fireEvent.click(screen.getByRole("button", { name: "Çıkış yap" }));
    const call = calls.find((c) => c.key === "POST /auth/logout")!;
    expect((call.init.headers as Headers).get("Authorization")).toBe("Bearer t");
    expect(sessionStorage.getItem("session")).toBeNull();
  });
});
