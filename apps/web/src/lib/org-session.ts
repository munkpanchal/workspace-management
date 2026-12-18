import type { QueryClient } from "@tanstack/react-query";

let currentOrgId: string | null = null;

/**
 * Called when a route enters an organization. Switching to a different one drops the whole
 * cache so one tenant's financial data can never render under another.
 */
export function enterOrg(queryClient: QueryClient, orgId: string): void {
  if (currentOrgId !== null && currentOrgId !== orgId) queryClient.clear();
  currentOrgId = orgId;
}

export function leaveOrgs(queryClient: QueryClient): void {
  queryClient.clear();
  currentOrgId = null;
}
