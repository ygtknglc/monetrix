import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { describe, expect, it } from "vitest";
import { AuthProvider } from "./auth";
import Documents from "./pages/Documents";
import Invoices from "./pages/Invoices";
import { fakeApi, renderSignedIn } from "./test-utils";

const doc = { id: "d1", filename: "fatura.pdf", pages: 1, chunks: 1, created_at: "2026-12-01T10:00:00+00:00" };
const fields = { vendor: "Deneme Toptan", amount: "8400.00", issued_on: "2026-12-01", due_on: null };

function open() {
  const org = { id: "org-1", name: "Acme", role: "owner" };
  sessionStorage.setItem("session", JSON.stringify({ token: "t", org, orgs: [org] }));
  render(
    <MemoryRouter initialEntries={["/belgeler"]}>
      <AuthProvider>
        <Routes>
          <Route path="/belgeler" element={<Documents />} />
          <Route path="/faturalar" element={<Invoices />} />
        </Routes>
      </AuthProvider>
    </MemoryRouter>,
  );
}

describe("Reading an invoice", () => {
  it("fills the form, saves only on confirmation, then clears it", async () => {
    const calls = fakeApi({
      "GET /documents": [doc], "POST /documents/d1/read-invoice": fields,
      "GET /invoices": [], "POST /invoices": { status: 201, body: { id: "i1" } },
    });
    open();
    fireEvent.click(await screen.findByRole("button", { name: "Faturayı oku" }));
    expect(((await screen.findByLabelText("Firma")) as HTMLInputElement).value).toBe("Deneme Toptan");
    expect((screen.getByLabelText("Tutar (₺)") as HTMLInputElement).value).toBe("8400,00");
    expect((screen.getByLabelText("Son ödeme tarihi") as HTMLInputElement).value).toBe("");
    expect(screen.getByText(/Yapay zekâ önerisi/)).toBeTruthy();
    expect(calls.some((c) => c.key === "POST /invoices")).toBe(false);
    fireEvent.click(screen.getByRole("button", { name: "Faturayı ekle" }));
    await waitFor(() => expect((screen.getByLabelText("Firma") as HTMLInputElement).value).toBe(""));
    expect(JSON.parse(calls.find((c) => c.key === "POST /invoices")!.init.body as string)).toEqual(fields);
    expect(screen.queryByText(/Yapay zekâ önerisi/)).toBeNull();
  });

  it("says what is missing without a key", async () => {
    fakeApi({ "GET /documents": [doc], "POST /documents/d1/read-invoice": { status: 503, body: { detail: "LLM is not configured" } } });
    open();
    fireEvent.click(await screen.findByRole("button", { name: "Faturayı oku" }));
    expect((await screen.findByRole("alert")).textContent).toContain("ANTHROPIC_API_KEY");
  });

  it("is not offered to a viewer", async () => {
    fakeApi({ "GET /documents": [doc] });
    renderSignedIn(<Documents />, "viewer");
    await screen.findByText("fatura.pdf");
    expect(screen.queryByRole("button", { name: "Faturayı oku" })).toBeNull();
  });
});
