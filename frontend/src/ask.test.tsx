import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import App from "./App";
import { AuthProvider } from "./auth";
import Ask from "./pages/Ask";
import { fakeApi, renderSignedIn } from "./test-utils";

const answer = {
  status: "ok", sql: "SELECT counterparty, sum(amount) FROM transactions", reason: null, truncated: false,
  columns: ["tedarikci", "toplam", "tarih"], rows: [["Depo A.Ş.", "-1500.50", "2026-02-05"], [null, 3, "x"]],
  explanation: "En çok Depo A.Ş. ödendi.",
};

// fakeApi reads a `status` key as the HTTP status, so answers are wrapped.
const reply = (body: unknown) => ({ "POST /ask": { status: 200, body } });

function submit(text = "Kime en çok ödedik?") {
  fireEvent.change(screen.getByLabelText("Sorunuz"), { target: { value: text } });
  fireEvent.click(screen.getByRole("button", { name: "Sor" }));
}

describe("Ask", () => {
  it("is in the menu", () => {
    const org = { id: "o", name: "Acme", role: "viewer" };
    sessionStorage.setItem("session", JSON.stringify({ token: "t", org, orgs: [org] }));
    fakeApi({});
    render(<MemoryRouter><AuthProvider><App /></AuthProvider></MemoryRouter>);
    expect(screen.getByRole("link", { name: "Sor" })).toBeTruthy();
  });

  it("shows the explanation, the table and the SQL that ran", async () => {
    const calls = fakeApi(reply(answer));
    renderSignedIn(<Ask />, "viewer");
    submit();
    expect(await screen.findByText("En çok Depo A.Ş. ödendi.")).toBeTruthy();
    expect(JSON.parse(calls[0].init.body as string)).toEqual({ question: "Kime en çok ödedik?" });
    expect(screen.getByRole("columnheader", { name: "tedarikci" })).toBeTruthy();
    expect(screen.getByRole("cell", { name: "-1.500,50" })).toBeTruthy();
    expect(screen.getByRole("cell", { name: "05.02.2026" })).toBeTruthy();
    expect(screen.getByText(answer.sql)).toBeTruthy();
    expect(screen.queryByText(/ilk 200 satır/)).toBeNull();
  });

  it("fills the box from an example", () => {
    fakeApi({});
    renderSignedIn(<Ask />);
    fireEvent.click(screen.getByRole("button", { name: "Param nereye gidiyor?" }));
    expect((screen.getByLabelText("Sorunuz") as HTMLTextAreaElement).value).toBe("Param nereye gidiyor?");
  });

  it("explains a rejected query without a table", async () => {
    fakeApi(reply({ ...answer, status: "rejected", rows: [], columns: [], explanation: null, sql: "delete from x", reason: "Yalnız SELECT." }));
    renderSignedIn(<Ask />);
    submit();
    expect((await screen.findByRole("alert")).textContent).toContain("Yalnız SELECT.");
    expect(screen.getByText("delete from x")).toBeTruthy();
    expect(screen.queryByRole("table")).toBeNull();
  });

  it("tells how to enable the feature without a key", async () => {
    fakeApi({ "POST /ask": { status: 503, body: { detail: "LLM is not configured" } } });
    renderSignedIn(<Ask />);
    submit();
    expect((await screen.findByRole("alert")).textContent).toContain("ANTHROPIC_API_KEY");
  });

  it("shows model output only as text and notes truncation", async () => {
    fakeApi(reply({ ...answer, explanation: '<img src=x onerror="alert(1)">', truncated: true }));
    const { container } = renderSignedIn(<Ask />);
    submit();
    expect(await screen.findByText('<img src=x onerror="alert(1)">')).toBeTruthy();
    expect(container.querySelector("img")).toBeNull();
    expect(screen.getByText(/ilk 200 satır/)).toBeTruthy();
  });
});
