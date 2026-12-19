import { QueryClientProvider } from "@tanstack/react-query";
import { createMemoryHistory, createRouter, RouterProvider } from "@tanstack/react-router";
import { act, render } from "@testing-library/react";

import { authStore } from "@/lib/auth-store";
import { queryClient } from "@/lib/query-client";
import { routeTree } from "@/routeTree.gen";

/** Mounts the real route tree at a path, signed in, against whatever msw handlers are set. */
export async function openRoute(path: string) {
  authStore.setToken("t"); // the bootstrap refresh runs only once per page load
  const router = createRouter({
    routeTree,
    history: createMemoryHistory({ initialEntries: [path] }),
    context: { queryClient, auth: authStore },
  });
  render(
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
  await act(async () => {
    await router.load();
  });
  return router;
}
