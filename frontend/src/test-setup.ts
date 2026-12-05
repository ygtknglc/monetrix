import { cleanup } from "@testing-library/react";
import { afterEach, beforeEach, vi } from "vitest";

globalThis.ResizeObserver = class {
  observe() {}
  unobserve() {}
  disconnect() {}
};

// jsdom reports an English browser; most tests describe the Turkish interface.
beforeEach(() => localStorage.setItem("lang", "tr"));

afterEach(() => {
  cleanup();
  sessionStorage.clear();
  localStorage.clear();
  vi.unstubAllGlobals();
});
