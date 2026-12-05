import { fireEvent, render, screen } from "@testing-library/react";
import type { ReactNode } from "react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { api } from "./api";
import App from "./App";
import { AuthProvider } from "./auth";
import { formatDate, formatTRY } from "./format";
import { getLang, setLang } from "./i18n";
import Accounts from "./pages/Accounts";
import Anomalies from "./pages/Anomalies";
import Ask from "./pages/Ask";
import Audit from "./pages/Audit";
import Dashboard from "./pages/Dashboard";
import Forecast from "./pages/Forecast";
import Members from "./pages/Members";
import Transactions from "./pages/Transactions";
import Upload from "./pages/Upload";
import { categoryName, serverText } from "./server-text";
import { fakeApi, renderSignedIn } from "./test-utils";

const app = () => render(<MemoryRouter><AuthProvider><App /></AuthProvider></MemoryRouter>);
// Letters and common words that only the Turkish interface would contain.
const TURKISH = /[çğışöüÇĞİŞÖÜ]|\b(Pano|Sor|Hesap|Gelir|Gider|Tahmin|Tarih|Tutar|Yok|Evet|Kira|Siz|Ay)\b/;
const turkishIn = (html: string) => html.match(new RegExp(`.{0,30}(?:${TURKISH.source}).{0,30}`))?.[0] ?? null;

const account = { id: "a1", name: "Main", iban_masked: null, opening_balance: "10.00" };
const row = {
  id: "t1", account_id: "a1", booked_on: "2026-01-05", amount: "-1234.50", description: "Shop rent",
  counterparty: "Sample Realty", category_id: "c1", category_source: "llm",
};
const point = { days: 30, date: "2026-12-28", expected: "1.00", low: "-1.00", high: "2.00" };
const finding = {
  id: "f", kind: "duplicate", baseline: "1.00", score: "3.2", dismissed: true, explanation: "Check it.", related_booked_on: "2026-01-04",
  transaction: { booked_on: "2026-01-05", amount: "-3.00", description: "Goods", counterparty: null, category: "Tedarikçi" },
};
const routes = {
  "GET /accounts": [account],
  "GET /categories": [{ id: "c1", name: "Kira", kind: "expense" }],
  "GET /transactions": { items: [row], total: 60 },
  "GET /dashboard/balance": [{ date: "2026-01-05", balance: "5.00" }],
  "GET /dashboard/monthly": [{ month: "2025-12", income: "1.00", expense: "2.00" }, { month: "2026-01", income: "2.00", expense: "3.00" }],
  "GET /dashboard/categories": [{ category: "Kira", total: "3.00" }, { category: "Kategorisiz", total: "1.00" }],
  "GET /forecast": { status: 200, body: {
    status: "ok", as_of: "2026-11-28", stale: true, balance: "1.00", horizons: [point], series: [point],
    recurring: [{ label: "Sample Realty", amount: "-1.00", cadence: "monthly", next_date: "2026-12-01" }],
    negative: { expected: "2026-12-05", low: null } } },
  "GET /anomalies": [finding],
  "GET /members": [{ user_id: "u1", email: "a@x.com", role: "owner", you: true }, { user_id: "u2", email: "b@x.com", role: "viewer", you: false }],
  "GET /audit/verify": { ok: true, entries: 1, broken_at: null },
  "GET /audit": { total: 1, items: [{ seq: 1, created_at: "2026-01-05T10:00:00Z", user_email: null, question: "Where?", sql: "select 1", status: "rejected", reason: "Yalnız SELECT sorgularına izin verilir.", row_count: 0 }] },
};

describe("language choice", () => {
  it("follows the browser until the user chooses", () => {
    localStorage.clear();
    expect(getLang()).toBe("en");
    vi.stubGlobal("navigator", { language: "tr-TR" });
    expect(getLang()).toBe("tr");
    setLang("en");
    expect(getLang()).toBe("en");
  });

  it("switches the sign-in page and remembers it", () => {
    app();
    fireEvent.click(screen.getByRole("button", { name: "EN" }));
    expect(screen.getByRole("heading", { name: "Welcome back" })).toBeTruthy();
    expect(localStorage.getItem("lang")).toBe("en");
    expect(document.documentElement.lang).toBe("en");
    fireEvent.click(screen.getByRole("button", { name: "TR" }));
    expect(screen.getByRole("heading", { name: "Tekrar hoş geldiniz" })).toBeTruthy();
  });

  it("tells the server which language to answer in", async () => {
    localStorage.setItem("lang", "en");
    const calls = fakeApi({ "GET /x": {} });
    await api("/x");
    expect((calls[0].init.headers as Headers).get("Accept-Language")).toBe("en");
  });

  it("formats money and dates for the language", () => {
    expect([formatTRY("-1234.50"), formatDate("2026-01-05")]).toEqual(["-₺1.234,50", "05.01.2026"]);
    localStorage.setItem("lang", "en");
    expect([formatTRY("-1234.50"), formatDate("2026-01-05")]).toEqual(["-₺1,234.50", "05/01/2026"]);
  });

  it("names the built-in categories in English and leaves others alone", () => {
    localStorage.setItem("lang", "en");
    expect([categoryName("Vergi ve SGK"), categoryName("Kategorisiz"), categoryName("Mine")])
      .toEqual(["Tax and social security", "Uncategorized", "Mine"]);
  });
});

describe("English interface", () => {
  it.each<[string, ReactNode, string]>([
    ["dashboard", <Dashboard />, "Where the money goes"],
    ["transactions", <Transactions />, "Categorize with AI"],
    ["questions", <Ask />, "Your question"],
    ["forecast", <Forecast />, "Expected balance"],
    ["anomalies", <Anomalies />, "Possible double payment"],
    ["upload", <Upload />, "Read columns"],
    ["accounts", <Accounts />, "New account"],
    ["members", <Members />, "Add member"],
    ["audit", <Audit />, "Only SELECT queries are allowed."],
  ])("has no Turkish left on the %s page", async (_, page, expected) => {
    localStorage.setItem("lang", "en");
    fakeApi(routes);
    const { container } = renderSignedIn(page);
    expect((await screen.findAllByText(new RegExp(expected))).length).toBeGreaterThan(0);
    await new Promise((done) => setTimeout(done, 20));
    expect(turkishIn(container.innerHTML)).toBeNull();
  });

  it("has no Turkish left on the sign-in page or in the menu", () => {
    localStorage.setItem("lang", "en");
    const signedOut = app();
    expect(turkishIn(signedOut.container.innerHTML)).toBeNull();
    signedOut.unmount();
    fakeApi({});
    const org = { id: "o", name: "Acme", role: "owner" };
    sessionStorage.setItem("session", JSON.stringify({ token: "t", org, orgs: [org] }));
    const signedIn = app();
    expect(screen.getByRole("link", { name: "Dashboard" })).toBeTruthy();
    expect(turkishIn(signedIn.container.querySelector("aside")!.innerHTML)).toBeNull();
  });
});

describe("server messages", () => {
  const sources = import.meta.glob("../../backend/app/**/*.py", { query: "?raw", import: "default", eager: true }) as Record<string, string>;
  // Every message the server writes in Turkish, with a sample value in place of each placeholder.
  const messages = Object.values(sources).flatMap((source) =>
    [...source.matchAll(/(?:Rejected|UnreadableFile|ValueError|HTTPException\(\d+,|reason\s*=)\s*\(?\s*f?"([^"\n]+)"/g)]
      .map((m) => m[1].replace(/\{[^}]*\}/g, "10"))
      .filter((text) => /[çğışöüÇĞİŞÖÜ]/.test(text)));

  it("can all be shown in English", () => {
    localStorage.setItem("lang", "en");
    expect(messages.length).toBeGreaterThan(30);
    expect(messages.filter((text) => /[çğışöüÇĞİŞÖÜ]/.test(serverText(text)))).toEqual([]);
  });

  it("keeps variable parts", () => {
    localStorage.setItem("lang", "en");
    expect(serverText("Sütun bulunamadı: Amount")).toBe("Column not found: Amount");
    expect(serverText("İzin verilmeyen SQL öğesi: pg_sleep")).toBe("SQL element not allowed: pg_sleep");
  });
});
