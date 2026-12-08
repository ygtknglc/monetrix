import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import App from "./App";
import { AuthProvider } from "./auth";
import Documents from "./pages/Documents";
import { fakeApi, renderSignedIn } from "./test-utils";

const doc = { id: "d1", filename: "kira.pdf", pages: 3, chunks: 4, created_at: "2026-12-01T10:00:00+00:00" };
const hit = { document_id: "d1", filename: "kira.pdf", page: 2, content: "Kira ayda 45.000 TL, her ayın 5'ine kadar ödenir.", score: 0.81 };

function ask(text = "Kira ne kadar?", button = "Sor") {
  fireEvent.change(screen.getByLabelText("Belgelere sorun"), { target: { value: text } });
  fireEvent.click(screen.getByRole("button", { name: button }));
}

describe("Documents", () => {
  it("is in the menu", () => {
    const org = { id: "o", name: "Acme", role: "viewer" };
    sessionStorage.setItem("session", JSON.stringify({ token: "t", org, orgs: [org] }));
    fakeApi({});
    render(<MemoryRouter><AuthProvider><App /></AuthProvider></MemoryRouter>);
    expect(screen.getByRole("link", { name: "Belgeler" })).toBeTruthy();
  });

  it("lists documents and answers with its sources", async () => {
    const calls = fakeApi({
      "GET /documents": [doc],
      "POST /documents/ask": { status: 200, body: { status: "ok", answer: "Aylık kira 45.000 TL.", sources: [hit] } },
    });
    renderSignedIn(<Documents />);
    expect(await screen.findByText("kira.pdf")).toBeTruthy();
    ask();
    expect(await screen.findByText("Aylık kira 45.000 TL.")).toBeTruthy();
    expect(screen.getByText("Sayfa 2")).toBeTruthy();
    expect(screen.getByText(hit.content)).toBeTruthy();
    const sent = calls.find((c) => c.key === "POST /documents/ask")!;
    expect(JSON.parse(sent.init.body as string)).toEqual({ question: "Kira ne kadar?" });
  });

  it("searches without the AI", async () => {
    const calls = fakeApi({ "GET /documents": [doc], "POST /documents/search": { hits: [hit] } });
    renderSignedIn(<Documents />, "viewer");
    await screen.findByText("kira.pdf");
    ask("ödeme günü", "Yalnız ara");
    expect(await screen.findByText(hit.content)).toBeTruthy();
    expect(calls.some((c) => c.key === "POST /documents/ask")).toBe(false);
    expect(JSON.parse(calls.find((c) => c.key === "POST /documents/search")!.init.body as string)).toEqual({ query: "ödeme günü" });
  });

  it("lets only the owner upload and delete", async () => {
    fakeApi({ "GET /documents": [doc] });
    renderSignedIn(<Documents />, "viewer");
    await screen.findByText("kira.pdf");
    expect(screen.queryByLabelText("Belge dosyası")).toBeNull();
    expect(screen.queryByRole("button", { name: "Sil" })).toBeNull();
  });

  it("uploads a PDF", async () => {
    const calls = fakeApi({ "GET /documents": [], "POST /documents": { status: 201, body: doc } });
    renderSignedIn(<Documents />);
    expect(await screen.findByText(/Henüz belge yok/)).toBeTruthy();
    const file = new File(["%PDF-1.4"], "kira.pdf", { type: "application/pdf" });
    fireEvent.change(screen.getByLabelText("Belge dosyası"), { target: { files: [file] } });
    fireEvent.click(screen.getByRole("button", { name: "Belgeyi ekle" }));
    expect((await screen.findByRole("status")).textContent).toContain("kira.pdf eklendi: 3 sayfa.");
    const sent = calls.find((c) => c.key === "POST /documents")!;
    expect((sent.init.body as FormData).get("file")).toBeInstanceOf(File);
  });

  it("asks before deleting", async () => {
    const calls = fakeApi({ "GET /documents": [doc], "DELETE /documents/d1": { status: 204 } });
    renderSignedIn(<Documents />);
    fireEvent.click(await screen.findByRole("button", { name: "Sil" }));
    fireEvent.click(screen.getByRole("button", { name: "Evet, sil" }));
    await waitFor(() => expect(calls.some((c) => c.key === "DELETE /documents/d1")).toBe(true));
    expect((await screen.findByRole("status")).textContent).toContain("kira.pdf silindi.");
  });

  it("says when the passages do not answer", async () => {
    fakeApi({ "GET /documents": [doc], "POST /documents/ask": { status: 200, body: { status: "unanswerable", answer: null, sources: [hit] } } });
    renderSignedIn(<Documents />);
    await screen.findByText("kira.pdf");
    ask();
    expect(await screen.findByText(/bu soruyu cevaplamıyor/)).toBeTruthy();
    expect(screen.getByText(hit.content)).toBeTruthy();
  });

  it("explains a missing key and a missing model", async () => {
    fakeApi({ "GET /documents": [doc], "POST /documents/ask": { status: 503, body: { detail: "LLM is not configured" } },
      "POST /documents/search": { status: 503, body: { detail: "Embedding model is not available" } } });
    renderSignedIn(<Documents />);
    await screen.findByText("kira.pdf");
    ask();
    expect((await screen.findByRole("alert")).textContent).toContain("ANTHROPIC_API_KEY");
    ask("kira", "Yalnız ara");
    await waitFor(() => expect(screen.getByRole("alert").textContent).toContain("Arama modeli yüklenemedi"));
  });

  it("shows document text only as text", async () => {
    const evil = { ...hit, content: '<img src=x onerror="alert(1)">' };
    fakeApi({ "GET /documents": [doc], "POST /documents/search": { hits: [evil] } });
    const { container } = renderSignedIn(<Documents />);
    await screen.findByText("kira.pdf");
    ask("kira", "Yalnız ara");
    expect(await screen.findByText(evil.content)).toBeTruthy();
    expect(container.querySelector("img")).toBeNull();
  });
});
