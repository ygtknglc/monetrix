import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import App from "./App";
import { AuthProvider } from "./auth";
import Audit from "./pages/Audit";
import { fakeApi, renderSignedIn } from "./test-utils";

const entry = (seq: number, status: string, extra = {}) => ({
  seq, status, created_at: "2026-12-05T12:00:00Z", user_email: "owner@x.com", question: `Soru ${seq}`,
  sql: "SELECT 1", reason: null, row_count: 3, ...extra,
});
const serve = (items: unknown[], total = items.length, chain: unknown = { ok: true, entries: total, broken_at: null }) =>
  fakeApi({ "GET /audit/verify": chain, "GET /audit": { total, items } });

function menu(role: string) {
  const org = { id: "o", name: "Acme", role };
  sessionStorage.setItem("session", JSON.stringify({ token: "t", org, orgs: [org] }));
  fakeApi({});
  render(<MemoryRouter><AuthProvider><App /></AuthProvider></MemoryRouter>);
}

describe("Audit", () => {
  it("is in the owner's menu", () => {
    menu("owner");
    expect(screen.getByRole("link", { name: "Denetim" })).toBeTruthy();
  });

  it("is hidden from viewers", () => {
    menu("viewer");
    expect(screen.queryByRole("link", { name: "Denetim" })).toBeNull();
  });

  it("reports an intact chain and lists who asked what", async () => {
    serve([entry(2, "rejected", { reason: "Yalnız SELECT", sql: "DELETE FROM x", row_count: null }), entry(1, "ok")]);
    renderSignedIn(<Audit />);
    expect(await screen.findByText("Zincir sağlam: 2 kayıt.")).toBeTruthy();
    const [blocked, answered] = await screen.findAllByRole("article");
    for (const text of ["Soru 2", "owner@x.com", "05.12.2026", "Engellendi", "Yalnız SELECT", "DELETE FROM x"])
      expect(blocked.textContent).toContain(text);
    expect(answered.textContent).toContain("Cevaplandı");
    expect(answered.textContent).toContain("3 satır");
  });

  it("raises an alert when the chain is broken", async () => {
    serve([entry(2, "ok")], 2, { ok: false, entries: 2, broken_at: 2 });
    renderSignedIn(<Audit />);
    expect((await screen.findByRole("alert")).textContent).toBe("Zincir 2. kayıtta bozulmuş.");
  });

  it("filters by status", async () => {
    const calls = serve([entry(1, "error"), entry(2, "unanswerable")]);
    renderSignedIn(<Audit />);
    const cards = await screen.findAllByRole("article");
    expect(cards[0].textContent).toContain("Hata");
    expect(cards[1].textContent).toContain("Cevaplanamadı");
    fireEvent.change(screen.getByLabelText("Durum"), { target: { value: "rejected" } });
    await waitFor(() => expect(calls.some((c) => c.key.includes("status=rejected"))).toBe(true));
  });

  it("pages back to older entries", async () => {
    const calls = serve([entry(51, "ok")], 51);
    renderSignedIn(<Audit />);
    fireEvent.click(await screen.findByRole("button", { name: "Daha eski" }));
    await waitFor(() => expect(calls.some((c) => c.key.includes("offset=50"))).toBe(true));
  });

  it("says so when nothing was asked yet", async () => {
    serve([]);
    renderSignedIn(<Audit />);
    expect(await screen.findByText("Henüz soru sorulmadı.")).toBeTruthy();
  });

  it("shows markup in a question as text", async () => {
    serve([entry(1, "ok", { question: "<img src=x onerror=alert(1)>" })]);
    renderSignedIn(<Audit />);
    expect(await screen.findByText("<img src=x onerror=alert(1)>")).toBeTruthy();
    expect(document.querySelector("img")).toBeNull();
  });
});
