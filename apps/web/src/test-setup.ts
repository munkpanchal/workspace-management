import "@testing-library/jest-dom/vitest";

// jsdom lacks ResizeObserver, which Radix overlays (sheets, selects) use to measure content.
class ResizeObserverStub implements ResizeObserver {
  observe = (): void => undefined;
  unobserve = (): void => undefined;
  disconnect = (): void => undefined;
}
globalThis.ResizeObserver = ResizeObserverStub;

// jsdom does not implement it; the router calls it on navigation.
window.scrollTo = (): void => undefined;
