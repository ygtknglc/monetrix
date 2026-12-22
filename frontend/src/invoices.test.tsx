import { fireEvent, screen, waitFor } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import Invoices from "./pages/Invoices";
import { fakeApi, renderSignedIn } from "./test-utils";

const payment = { id: "t1", booked_on: "2026-12-10", description: "HAVALE 991", counterparty: null };
const invoice = { id: "i1", vendor: "Deneme Toptan", amount: "8400.00", issued_on: "2026-12-01", due_on: "2026-12-15", status: "possible", confirmed: false, payments: [payment] };

describe("Invoices", () => {
  it("shows the status and lets the owner confirm a possible payment", async () => {
    const calls = fakeApi({ "GET /invoices": [invoice], "POST /invoices/i1/confirm": { status: 204 } });
    renderSignedIn(<Invoices />);
    expect(await screen.findByText("Deneme Toptan")).toBeTruthy();
    expect(screen.getByText("Onay bekliyor")).toBeTruthy();
    expect(screen.getByText(/HAVALE 991/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Onayla" }));
    await waitFor(() => expect(calls.some((c) => c.key === "POST /invoices/i1/confirm")).toBe(true));
    expect(JSON.parse(calls.find((c) => c.key === "POST /invoices/i1/confirm")!.init.body as string)).toEqual({ transaction_id: "t1" });
  });

  it("adds an invoice, reading a Turkish amount", async () => {
    const calls = fakeApi({ "GET /invoices": [], "POST /invoices": { status: 201, body: { id: "i2" } } });
    renderSignedIn(<Invoices />);
    expect(await screen.findByText(/Henüz fatura yok/)).toBeTruthy();
    fireEvent.change(screen.getByLabelText("Firma"), { target: { value: "Deneme Toptan" } });
    fireEvent.change(screen.getByLabelText("Tutar (₺)"), { target: { value: "8.400,50" } });
    fireEvent.change(screen.getByLabelText("Fatura tarihi"), { target: { value: "2026-12-01" } });
    fireEvent.click(screen.getByRole("button", { name: "Faturayı ekle" }));
    await waitFor(() => expect(calls.some((c) => c.key === "POST /invoices")).toBe(true));
    expect(JSON.parse(calls.find((c) => c.key === "POST /invoices")!.init.body as string)).toEqual(
      { vendor: "Deneme Toptan", amount: "8400.50", issued_on: "2026-12-01", due_on: null });
  });

  it("gives a viewer no buttons", async () => {
    fakeApi({ "GET /invoices": [invoice] });
    renderSignedIn(<Invoices />, "viewer");
    await screen.findByText("Deneme Toptan");
    expect(screen.queryByRole("button")).toBeNull();
    expect(screen.queryByLabelText("Firma")).toBeNull();
  });
});
