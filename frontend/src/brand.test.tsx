import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import App from "./App";
import { AuthProvider } from "./auth";
import Anomalies from "./pages/Anomalies";
import Ask from "./pages/Ask";
import Forecast from "./pages/Forecast";
import Transactions from "./pages/Transactions";
import { fakeApi, renderSignedIn } from "./test-utils";

const app = () => render(<MemoryRouter><AuthProvider><App /></AuthProvider></MemoryRouter>);
const signIn = () => {
  const org = { id: "o", name: "Acme", role: "owner" };
  sessionStorage.setItem("session", JSON.stringify({ token: "t", org, orgs: [org] }));
  fakeApi({});
};
const TAGLINE = "Monetary intelligence, reimagined.";

describe("brand", () => {
  it("names the product and carries its tagline on the sign-in page", () => {
    app();
    expect(screen.getByText("MONETRIX")).toBeTruthy();
    expect(screen.getByRole("heading", { name: TAGLINE }).getAttribute("lang")).toBe("en");
  });

  it("carries them in the sidebar", () => {
    signIn();
    app();
    expect(screen.getByText("MONETRIX")).toBeTruthy();
    expect(screen.getByText(TAGLINE)).toBeTruthy();
  });
});

describe("what uses AI is marked", () => {
  it("flags the menu entries without renaming them", () => {
    signIn();
    app();
    for (const name of ["Sor", "İşlemler", "Anomaliler"])
      expect(screen.getByRole("link", { name }).querySelector(".ai-mark")).toBeTruthy();
    for (const name of ["Pano", "Tahmin"])
      expect(screen.getByRole("link", { name }).querySelector(".ai-mark")).toBeNull();
  });

  it("says the question page is AI powered", () => {
    fakeApi({});
    renderSignedIn(<Ask />);
    expect(screen.getByText("Yapay zekâ destekli")).toBeTruthy();
  });

  it("marks a category the model chose", async () => {
    const row = { id: "t1", account_id: "a", booked_on: "2026-01-05", amount: "-1.00", description: "Depo", counterparty: null, category_id: "c1", category_source: "llm" };
    fakeApi({ "GET /transactions": { items: [row], total: 1 }, "GET /categories": [] });
    renderSignedIn(<Transactions />, "viewer");
    expect((await screen.findByText("yapay zekâ")).className).toContain("ai");
  });

  it("labels a model explanation and says detection itself is statistics", async () => {
    const finding = {
      id: "f", kind: "outlier", baseline: "1.00", score: "3", dismissed: false, explanation: "Metin.", related_booked_on: null,
      transaction: { booked_on: "2026-01-01", amount: "-3.00", description: "x", counterparty: null, category: null },
    };
    fakeApi({ "GET /anomalies": [finding] });
    renderSignedIn(<Anomalies />);
    expect(await screen.findByText("Yapay zekâ açıklaması")).toBeTruthy();
    expect(screen.getByText("Tespit istatistikle yapılır")).toBeTruthy();
  });

  it("says the forecast uses no AI", () => {
    fakeApi({});
    renderSignedIn(<Forecast />);
    expect(screen.getByText("İstatistik hesabı, yapay zekâ yok")).toBeTruthy();
  });
});
