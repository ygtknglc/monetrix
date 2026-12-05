import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import App from "./App";
import { AuthProvider } from "./auth";
import Anomalies from "./pages/Anomalies";
import Forecast from "./pages/Forecast";
import { fakeApi, renderSignedIn } from "./test-utils";

const point = (days: number, expected: string) => ({ days, date: `2026-12-${String(days / 5).padStart(2, "0")}`, expected, low: "-10.00", high: "900.00" });
const forecast = {
  status: "ok", as_of: "2026-11-28", stale: false, balance: "500.00",
  horizons: [point(30, "400.00"), point(60, "300.00"), point(90, "200.00")],
  series: [{ date: "2026-11-29", expected: "490.00", low: "400.00", high: "600.00" }],
  recurring: [{ label: "Örnek Gayrimenkul", amount: "-28000.00", cadence: "monthly", next_date: "2026-12-01" }],
  negative: { expected: null, low: null } as { expected: string | null; low: string | null },
};
// fakeApi reads a `status` key as the HTTP status, so forecasts are wrapped.
const serve = (body: unknown) => fakeApi({ "GET /accounts": [], "GET /forecast": { status: 200, body } });

const finding = {
  id: "f1", kind: "outlier", baseline: "100.00", score: "3.20", dismissed: false, explanation: null, related_booked_on: null,
  transaction: { id: "t", booked_on: "2026-11-22", amount: "-320.00", description: "Elektrik faturası", counterparty: "Örnek Elektrik", category: null },
};
const double = { ...finding, id: "f2", kind: "duplicate", score: "1.00", related_booked_on: "2026-11-17" };

function menu() {
  const org = { id: "o", name: "Acme", role: "viewer" };
  sessionStorage.setItem("session", JSON.stringify({ token: "t", org, orgs: [org] }));
  fakeApi({});
  render(<MemoryRouter><AuthProvider><App /></AuthProvider></MemoryRouter>);
}

describe("Forecast", () => {
  it("is in the menu next to anomalies", () => {
    menu();
    expect(screen.getByRole("link", { name: "Tahmin" })).toBeTruthy();
    expect(screen.getByRole("link", { name: "Anomaliler" })).toBeTruthy();
  });

  it("shows each horizon with its range, the recurring payments and a table", async () => {
    serve(forecast);
    renderSignedIn(<Forecast />);
    const month = await screen.findByRole("group", { name: "30 gün sonra" });
    expect(month.textContent).toContain("₺400,00");
    expect(month.textContent).toContain("-₺10,00");
    expect(month.textContent).toContain("₺900,00");
    expect(screen.getByRole("group", { name: "90 gün sonra" })).toBeTruthy();
    expect(screen.getByText("Örnek Gayrimenkul")).toBeTruthy();
    expect(screen.getByText("Aylık")).toBeTruthy();
    expect(screen.getByRole("cell", { name: "29.11.2026" })).toBeTruthy();
    expect(screen.getByText(/90 gün içinde eksiye düşme beklenmiyor/)).toBeTruthy();
    expect(screen.getByText(/tahmin, garanti değil/)).toBeTruthy();
    expect(screen.queryByText(/Veriler eski/)).toBeNull();
  });

  it("warns when the range or the expectation goes below zero, and when data is old", async () => {
    serve({ ...forecast, stale: true, negative: { expected: null, low: "2026-12-26" } });
    renderSignedIn(<Forecast />);
    expect((await screen.findByRole("alert")).textContent).toContain("26.12.2026");
    expect(screen.getByRole("alert").textContent).toContain("alt ucu");
    expect(screen.getByText(/Veriler eski/)).toBeTruthy();
  });

  it("shows no numbers without enough history", async () => {
    serve({ ...forecast, status: "insufficient_history", horizons: [], series: [], recurring: [] });
    renderSignedIn(<Forecast />);
    expect(await screen.findByText(/en az 3 aylık/)).toBeTruthy();
    expect(screen.queryByRole("group")).toBeNull();
  });
});

describe("Anomalies", () => {
  it("says why each payment was flagged", async () => {
    fakeApi({ "GET /anomalies": [finding, double] });
    renderSignedIn(<Anomalies />);
    expect(await screen.findByText(/Olağan tutarın 3,2 katı/)).toBeTruthy();
    expect(screen.getByText(/Olası çift ödeme.*17\.11\.2026/)).toBeTruthy();
  });

  it("lets an owner dismiss and rescan", async () => {
    const calls = fakeApi({ "GET /anomalies": [finding], "PATCH /anomalies/f1": {}, "POST /anomalies/scan": { open: 1 } });
    renderSignedIn(<Anomalies />);
    fireEvent.click(await screen.findByRole("button", { name: "Sorun yok" }));
    expect(await screen.findByText("Güncellendi.")).toBeTruthy();
    expect(JSON.parse(calls.find((c) => c.key.startsWith("PATCH"))!.init.body as string)).toEqual({ dismissed: true });
    fireEvent.click(screen.getByRole("button", { name: "Yeniden tara" }));
    expect(await screen.findByText("1 açık bulgu var.")).toBeTruthy();
  });

  it("shows a model explanation only as text", async () => {
    fakeApi({ "GET /anomalies": [finding], "POST /anomalies/f1/explain": { explanation: "<b>yüksek</b>" } });
    const { container } = renderSignedIn(<Anomalies />);
    fireEvent.click(await screen.findByRole("button", { name: "Açıkla" }));
    expect(await screen.findByText("<b>yüksek</b>")).toBeTruthy();
    expect(container.querySelector("b")).toBeNull();
  });

  it("tells how to enable explanations without a key", async () => {
    fakeApi({ "GET /anomalies": [finding], "POST /anomalies/f1/explain": { status: 503, body: {} } });
    renderSignedIn(<Anomalies />);
    fireEvent.click(await screen.findByRole("button", { name: "Açıkla" }));
    expect((await screen.findByRole("alert")).textContent).toContain("ANTHROPIC_API_KEY");
  });

  it("gives a viewer no buttons and has an empty state", async () => {
    fakeApi({ "GET /anomalies": [finding] });
    const view = renderSignedIn(<Anomalies />, "viewer");
    await screen.findByText(/Olağan tutarın/);
    expect(screen.queryByRole("button")).toBeNull();
    view.unmount();
    fakeApi({ "GET /anomalies": [] });
    renderSignedIn(<Anomalies />);
    expect(await screen.findByText(/Olağandışı bir ödeme bulunmadı/)).toBeTruthy();
  });
});
