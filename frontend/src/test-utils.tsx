import { render } from "@testing-library/react";
import type { ReactNode } from "react";
import { MemoryRouter } from "react-router-dom";
import { vi } from "vitest";
import { AuthProvider } from "./auth";

type Reply = { status?: number; body?: unknown };

/** Fake the network by "METHOD /path" prefix; returns the recorded calls. */
export function fakeApi(routes: Record<string, Reply | unknown>) {
  const calls: { key: string; init: RequestInit }[] = [];
  vi.stubGlobal("fetch", async (url: string, init: RequestInit = {}) => {
    const key = `${init.method ?? "GET"} ${url.replace(/^\/api/, "")}`;
    calls.push({ key, init });
    const match = Object.keys(routes).filter((r) => key.startsWith(r)).sort((a, b) => b.length - a.length)[0];
    if (!match) return new Response("{}", { status: 404 });
    const route = routes[match] as Reply;
    const wrapped = route && typeof route === "object" && "status" in route;
    const status = wrapped ? route.status ?? 200 : 200;
    return new Response(status === 204 ? null : JSON.stringify(wrapped ? route.body : route), { status });
  });
  return calls;
}

export function renderSignedIn(node: ReactNode, role: "owner" | "viewer" = "owner") {
  const org = { id: "org-1", name: "Acme", role };
  sessionStorage.setItem("session", JSON.stringify({ token: "t", org, orgs: [org] }));
  return render(<MemoryRouter><AuthProvider>{node}</AuthProvider></MemoryRouter>);
}
