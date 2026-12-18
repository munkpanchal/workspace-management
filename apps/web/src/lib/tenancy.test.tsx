import { screen } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { Suspense } from "react";
import { afterAll, afterEach, beforeAll, expect, test } from "vitest";

import { MembersTable } from "@/features/team/components/MembersTable";
import { teamKeys } from "@/features/team/queries";
import { logout } from "@/features/auth/mutations";
import { renderWithProviders } from "@/test/render";

import { authStore } from "./auth-store";
import { enterOrg } from "./org-session";
import { queryClient as appQueryClient } from "./query-client";
import { refreshSession } from "./session";

const members = (names: string[]) => ({
  items: names.map((n, i) => ({
    id: `m${i}-${n}`,
    user_id: `u${i}-${n}`,
    email: `${n}@example.com`,
    full_name: n,
    role: "viewer",
    status: "active",
    created_at: "2026-01-01T00:00:00Z",
  })),
  total: names.length,
  page: 1,
  limit: 25,
});

const server = setupServer(
  http.get("*/api/v1/orgs/org-a/members", () => HttpResponse.json(members(["Alice Acme"]))),
  http.get("*/api/v1/orgs/org-b/members", () => HttpResponse.json(members(["Bob Beta"]))),
);
beforeAll(() => {
  server.listen({ onUnhandledFrame: "error" });
});
afterEach(() => {
  server.resetHandlers();
  authStore.setToken(null);
  appQueryClient.clear();
});
afterAll(() => {
  server.close();
});

const table = (orgId: string) => (
  <Suspense fallback="loading">
    <MembersTable
      orgId={orgId}
      filters={{ page: 1, limit: 25 }}
      myUserId="me"
      myRole="owner"
      onPageChange={() => undefined}
    />
  </Suspense>
);

test("every team key is scoped to its organization", () => {
  const filters = { page: 2, limit: 25 };
  for (const key of [teamKeys.all("o1"), teamKeys.lists("o1"), teamKeys.list("o1", filters)]) {
    expect(key.slice(0, 3)).toEqual(["org", "o1", "team"]);
  }
  // Invalidating one org's prefix cannot match another org's keys.
  expect(teamKeys.list("o2", filters)[1]).not.toBe(teamKeys.all("o1")[1]);
});

test("organization B never renders organization A's cached data", async () => {
  const { queryClient, unmount } = renderWithProviders(table("org-a"));
  expect(await screen.findByText("Alice Acme")).toBeInTheDocument();
  expect(queryClient.getQueryData(teamKeys.list("org-a", { page: 1, limit: 25 }))).toBeDefined();
  unmount();

  // Entering a different organization clears the cache the route guard shares.
  const shared = renderWithProviders(table("org-a")).queryClient;
  await screen.findByText("Alice Acme");
  enterOrg(shared, "org-a");
  enterOrg(shared, "org-b");
  expect(shared.getQueryCache().getAll()).toHaveLength(0);
});

test("after a switch only B's data is on screen", async () => {
  const first = renderWithProviders(table("org-a"));
  await screen.findByText("Alice Acme");
  first.unmount();
  enterOrg(first.queryClient, "org-b"); // A -> B (A was entered by the previous test file state or here)
  const second = renderWithProviders(table("org-b"));
  expect(await screen.findByText("Bob Beta")).toBeInTheDocument();
  expect(screen.queryByText("Alice Acme")).not.toBeInTheDocument();
  for (const q of second.queryClient.getQueryCache().getAll()) {
    expect(q.queryKey.slice(0, 2)).toEqual(["org", "org-b"]);
  }
});

test("logout clears the cache and the in-memory token, even if the request fails", async () => {
  authStore.setToken("access");
  appQueryClient.setQueryData(teamKeys.all("org-a"), { secret: true });
  server.use(http.post("*/api/v1/auth/logout", () => new HttpResponse(null, { status: 500 })));
  await expect(logout()).rejects.toBeDefined();
  expect(authStore.getToken()).toBeNull();
  expect(appQueryClient.getQueryCache().getAll()).toHaveLength(0);
});

test("the access token is never written to browser storage", () => {
  authStore.setToken("super-secret-token");
  const dump = JSON.stringify(Object.entries(localStorage)) +
    JSON.stringify(Object.entries(sessionStorage)) +
    document.cookie;
  expect(dump).not.toContain("super-secret-token");
});

test("refreshSession is single-flight and stores the new token", async () => {
  let calls = 0;
  server.use(
    http.post("*/api/v1/auth/refresh", async ({ request }) => {
      calls += 1;
      expect(request.headers.get("x-requested-with")).toBe("fetch");
      await new Promise((r) => setTimeout(r, 10));
      return HttpResponse.json({ access_token: "fresh", token_type: "bearer", expires_in: 900 });
    }),
  );
  const [a, b] = await Promise.all([refreshSession(), refreshSession()]);
  expect([a, b]).toEqual(["fresh", "fresh"]);
  expect(calls).toBe(1);
  expect(authStore.getToken()).toBe("fresh");
});

test("a rejected refresh leaves the user anonymous", async () => {
  authStore.setToken("stale");
  server.use(http.post("*/api/v1/auth/refresh", () => new HttpResponse(null, { status: 401 })));
  expect(await refreshSession()).toBeNull();
  expect(authStore.getStatus()).toBe("anonymous");
});
