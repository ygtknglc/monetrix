import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import Dashboard from "./pages/Dashboard";
import Transactions from "./pages/Transactions";
import Upload from "./pages/Upload";
import { fakeApi, renderSignedIn } from "./test-utils";

const accounts = [{ id: "a1", name: "Ana hesap", iban_masked: null, opening_balance: "0.00" }];
const categories = [{ id: "c1", name: "Kira", kind: "expense" }, { id: "c2", name: "Satış geliri", kind: "income" }];
const html = "<img src=x onerror=alert(1)>";
const transaction = {
  id: "t1", account_id: "a1", booked_on: "2026-01-05", amount: "-100.00", description: html,
  counterparty: "Depo A.Ş.", category_id: null, category_source: null,
};
const list = { items: [transaction], total: 1 };

describe("Upload", () => {
  it("maps columns after the preview and lists row errors", async () => {
    const calls = fakeApi({
      "GET /accounts": accounts,
      "POST /uploads/preview": { columns: ["Tarih", "Açıklama", "Tutar"], rows: [["01.01.2026", "x", "1,00"]] },
      "POST /accounts/a1/uploads": { status: 201, body: { imported: 1, skipped: 2, failed: 1, errors: [{ line: 7, reason: "Tarih okunamadı" }] } },
    });
    const user = userEvent.setup();
    renderSignedIn(<Upload />);
    await screen.findByRole("option", { name: "Ana hesap" });
    await user.upload(screen.getByLabelText("Döküm dosyası"), new File(["x"], "s.csv"));
    await user.click(screen.getByRole("button", { name: "Sütunları oku" }));
    await user.click(await screen.findByRole("button", { name: "İçe aktar" }));
    expect(await screen.findByText(/Satır 7: Tarih okunamadı/)).toBeTruthy();
    const body = calls.find((c) => c.key === "POST /accounts/a1/uploads")!.init.body as FormData;
    expect(JSON.parse(body.get("mapping") as string)).toEqual({
      header_row: 1, date: "Tarih", date_format: "dmy", description: "Açıklama", decimal: ",",
      amount: "Tutar", debit: null, credit: null, counterparty: null,
    });
  });

  it("tells a viewer that upload needs an owner", () => {
    fakeApi({});
    renderSignedIn(<Upload />, "viewer");
    expect(screen.getByText(/yalnız işletme sahibi/i)).toBeTruthy();
  });
});

describe("Transactions", () => {
  const routes = { "GET /transactions": list, "GET /categories": categories };

  it("shows statement text as plain text", async () => {
    fakeApi(routes);
    const { container } = renderSignedIn(<Transactions />);
    expect(await screen.findByText(html)).toBeTruthy();
    expect(container.querySelector("img")).toBeNull();
  });

  it("can apply a correction to similar transactions", async () => {
    const calls = fakeApi({ ...routes, "PATCH /transactions/t1": transaction });
    const user = userEvent.setup();
    renderSignedIn(<Transactions />);
    await user.selectOptions(await screen.findByLabelText(`Kategori: ${html}`), "c1");
    await user.click(screen.getByRole("button", { name: "Benzerlerine de uygula" }));
    await waitFor(() => expect(calls.some((c) => c.key.startsWith("PATCH"))).toBe(true));
    const patch = calls.find((c) => c.key.startsWith("PATCH"))!;
    expect(JSON.parse(patch.init.body as string)).toEqual({ category_id: "c1", rule_pattern: "Depo A.Ş." });
  });

  it("explains where AI data goes and what a missing key means", async () => {
    fakeApi({ ...routes, "POST /categorize": { status: 503, body: { detail: "Yapay zekâ anahtarı yapılandırılmamış" } } });
    const user = userEvent.setup();
    renderSignedIn(<Transactions />);
    expect(screen.getByText(/maskelenerek dış bir yapay zekâ servisine gönderilir/)).toBeTruthy();
    await user.click(screen.getByRole("button", { name: "Yapay zekâ ile kategorile" }));
    expect(await screen.findByText(/ANTHROPIC_API_KEY/)).toBeTruthy();
  });

  it("is read only for a viewer", async () => {
    fakeApi(routes);
    renderSignedIn(<Transactions />, "viewer");
    await screen.findByText(html);
    expect(screen.queryByRole("combobox", { name: /Kategori:/ })).toBeNull();
    expect(screen.queryByRole("button", { name: "Yapay zekâ ile kategorile" })).toBeNull();
  });
});

describe("Dashboard", () => {
  it("points to upload when there is no data", async () => {
    fakeApi({ "GET /accounts": accounts, "GET /dashboard": [] });
    renderSignedIn(<Dashboard />);
    expect(await screen.findByRole("link", { name: "Döküm yükleyin" })).toBeTruthy();
  });

  it("summarizes the latest month against the one before", async () => {
    fakeApi({
      "GET /accounts": accounts,
      "GET /transactions": list,
      "GET /dashboard/balance": [{ date: "2026-02-05", balance: "900.00" }],
      "GET /dashboard/monthly": [
        { month: "2026-01", income: "1000.00", expense: "500.00" },
        { month: "2026-02", income: "1500.00", expense: "1100.00" },
      ],
      "GET /dashboard/categories": [{ category: "Kira", total: "750.00" }, { category: "Maaş", total: "250.00" }, { category: "Diğer", total: "1.00" }],
    });
    renderSignedIn(<Dashboard />);
    const net = await screen.findByRole("group", { name: "Net akış" });
    expect(net.textContent).toContain("₺400,00");
    const income = screen.getByRole("group", { name: "Gelir" });
    expect(income.textContent).toContain("%50 artış");
    expect(screen.getByText("%75")).toBeTruthy();
    expect(screen.getByText("<%1")).toBeTruthy(); // a small share is not shown as zero
    expect(await screen.findByText("Depo A.Ş.")).toBeTruthy();
  });

  it("shows the latest balance and a table of the months", async () => {
    fakeApi({
      "GET /accounts": accounts,
      "GET /dashboard/balance": [{ date: "2026-01-05", balance: "1500.00" }],
      "GET /dashboard/monthly": [{ month: "2026-01", income: "2000.00", expense: "500.00" }],
      "GET /dashboard/categories": [{ category: "Kira", total: "500.00" }],
    });
    renderSignedIn(<Dashboard />);
    expect((await screen.findAllByText("₺1.500,00")).length).toBeGreaterThan(0);
    expect((await screen.findAllByText("₺2.000,00")).length).toBeGreaterThan(0);
  });
});
