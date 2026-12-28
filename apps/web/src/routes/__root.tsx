import type { QueryClient } from "@tanstack/react-query";
import { createRootRouteWithContext, HeadContent, Outlet } from "@tanstack/react-router";
import { Toaster } from "@workspace/ui/components/sonner";

import type { authStore } from "@/lib/auth-store";
import { useTheme } from "@/lib/theme";

export interface RouterContext {
  queryClient: QueryClient;
  auth: typeof authStore;
}

export const Route = createRootRouteWithContext<RouterContext>()({
  head: () => ({ meta: [{ title: "Apna Lekha Jokha" }] }),
  component: Root,
});

function Root() {
  const { theme } = useTheme();
  return (
    <>
      <HeadContent />
      <Outlet />
      <Toaster richColors theme={theme} />
    </>
  );
}
