import { screen, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { afterAll, afterEach, beforeAll, describe, expect, it } from "vitest";

import { queryClient } from "@/lib/query-client";

import { openRoute } from "./router";

const server = setupServer();
beforeAll(() => {
  server.listen({ onUnhandledFrame: "error" });
});
afterEach(() => {
  server.resetHandlers();
  queryClient.clear();
});
afterAll(() => {
  server.close();
});

const me = (is_superadmin: boolean) =>
  http.get("*/api/v1/me", () =>
    HttpResponse.json({
      user: { id: "u", email: "a@example.com", full_name: "A" },
      memberships: [],
      is_superadmin,
    }),
  );

describe("platform page", () => {
  it("lists organizations for the superadmin", async () => {
    server.use(
      me(true),
      http.get("*/api/v1/platform/organizations", () =>
        HttpResponse.json({
          items: [
            {
              id: "o",
              name: "Studio",
              created_at: "2026-01-01T00:00:00Z",
              member_count: 2,
              owner_emails: ["owner@example.com"],
              suspended_at: null,
            },
          ],
          total: 1,
          page: 1,
          limit: 25,
        }),
      ),
    );
    await openRoute("/platform");
    expect(await screen.findByText("owner@example.com")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Suspend" })).toBeInTheDocument();
  });

  it("is where a superadmin with no organization lands", async () => {
    server.use(
      me(true),
      http.get("*/api/v1/platform/organizations", () =>
        HttpResponse.json({ items: [], total: 0, page: 1, limit: 25 }),
      ),
    );
    const router = await openRoute("/orgs");
    await waitFor(() => {
      expect(router.state.location.pathname).toBe("/platform");
    });
  });

  it("does not exist for anyone else", async () => {
    server.use(me(false));
    await openRoute("/platform");
    await waitFor(() => {
      expect(screen.queryByText("All organizations")).not.toBeInTheDocument();
    });
  });
});
