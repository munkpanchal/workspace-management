import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { afterAll, afterEach, beforeAll, expect, test, vi } from "vitest";

import { ApiError, createApiClient } from "./index";

const BASE = "http://api.test";
const server = setupServer();
beforeAll(() => {
  server.listen({ onUnhandledFrame: "error" });
});
afterEach(() => {
  server.resetHandlers();
});
afterAll(() => {
  server.close();
});

function setup(refresh: () => Promise<string | null>) {
  let token: string | null = "old";
  const onAuthFailure = vi.fn();
  const client = createApiClient({
    baseUrl: BASE,
    getToken: () => token,
    refresh: async () => {
      token = await refresh();
      return token;
    },
    onAuthFailure,
  });
  return { client, onAuthFailure };
}

// An endpoint that accepts only the refreshed token.
function guarded(seen: string[]) {
  server.use(
    http.get(`${BASE}/api/v1/me`, ({ request }) => {
      const auth = request.headers.get("authorization") ?? "";
      seen.push(auth);
      return auth === "Bearer new"
        ? HttpResponse.json({ user: { id: "u" }, memberships: [] })
        : HttpResponse.json({ error: { code: "unauthorized", message: "no" } }, { status: 401 });
    }),
  );
}

test("concurrent 401s share one refresh and each request retries once", async () => {
  const seen: string[] = [];
  guarded(seen);
  const refresh = vi.fn(async () => {
    await new Promise((r) => setTimeout(r, 20));
    return "new";
  });
  const { client } = setup(refresh);

  const results = await Promise.all([
    client.GET("/api/v1/me"),
    client.GET("/api/v1/me"),
    client.GET("/api/v1/me"),
  ]);

  expect(refresh).toHaveBeenCalledTimes(1);
  expect(results.every((r) => r.response.status === 200)).toBe(true);
  // 3 first tries with the old token, 3 retries with the new one, nothing more.
  expect(seen.filter((a) => a === "Bearer old")).toHaveLength(3);
  expect(seen.filter((a) => a === "Bearer new")).toHaveLength(3);
});

test("a failed refresh drops the session and surfaces a typed ApiError", async () => {
  guarded([]);
  const { client, onAuthFailure } = setup(() => Promise.resolve(null));
  const err = await client.GET("/api/v1/me").catch((e: unknown) => e);
  expect(err).toBeInstanceOf(ApiError);
  expect(err).toMatchObject({ status: 401, code: "unauthorized", message: "no" });
  expect(onAuthFailure).toHaveBeenCalledTimes(1);
});

test("a request is retried at most once", async () => {
  let calls = 0;
  server.use(
    http.get(`${BASE}/api/v1/me`, () => {
      calls += 1;
      return HttpResponse.json({ error: { code: "unauthorized", message: "no" } }, { status: 401 });
    }),
  );
  const refresh = vi.fn(() => Promise.resolve("new"));
  const { client } = setup(refresh);
  await expect(client.GET("/api/v1/me")).rejects.toBeInstanceOf(ApiError);
  expect(calls).toBe(2);
  expect(refresh).toHaveBeenCalledTimes(1);
});

test("401 from an auth endpoint never triggers a refresh", async () => {
  server.use(
    http.post(`${BASE}/api/v1/auth/login`, () =>
      HttpResponse.json(
        { error: { code: "invalid_credentials", message: "Invalid email or password" } },
        { status: 401 },
      ),
    ),
  );
  const refresh = vi.fn(() => Promise.resolve("new"));
  const { client } = setup(refresh);
  await expect(
    client.POST("/api/v1/auth/login", { body: { email: "a@b.co", password: "x" } }),
  ).rejects.toMatchObject({ code: "invalid_credentials" });
  expect(refresh).not.toHaveBeenCalled();
});

test("errors carry details and the request id", async () => {
  server.use(
    http.get(`${BASE}/api/v1/me`, () =>
      HttpResponse.json(
        { error: { code: "validation_error", message: "bad", details: [{ loc: ["body", "email"] }], request_id: "rid-1" } },
        { status: 422 },
      ),
    ),
  );
  const { client } = setup(() => Promise.resolve(null));
  await expect(client.GET("/api/v1/me")).rejects.toMatchObject({
    status: 422,
    requestId: "rid-1",
    details: [{ loc: ["body", "email"] }],
  });
});
