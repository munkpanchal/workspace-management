import type { QueryClient } from "@tanstack/react-query";
import { createRootRouteWithContext, Outlet } from "@tanstack/react-router";
import { Toaster } from "@workspace/ui/components/sonner";

import type { authStore } from "@/lib/auth-store";

export interface RouterContext {
  queryClient: QueryClient;
  auth: typeof authStore;
}

export const Route = createRootRouteWithContext<RouterContext>()({
  component: () => (
    <>
      <Outlet />
      <Toaster richColors />
    </>
  ),
});
