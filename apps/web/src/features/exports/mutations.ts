import { useMutation } from "@tanstack/react-query";

import { api } from "@/lib/api";

export type ExportKind = "invoices" | "payments" | "clients";

async function fetchCsv(orgId: string, kind: ExportKind) {
  const params = { params: { path: { org_id: orgId } }, parseAs: "blob" as const };
  // Separate calls keep the path literal, which is what gives each one its typed route.
  if (kind === "invoices") return api.GET("/api/v1/orgs/{org_id}/exports/invoices.csv", params);
  if (kind === "payments") return api.GET("/api/v1/orgs/{org_id}/exports/payments.csv", params);
  return api.GET("/api/v1/orgs/{org_id}/exports/clients.csv", params);
}

function filenameOf(header: string | null, fallback: string) {
  const match = header ? /filename="([^"]+)"/.exec(header) : null;
  return match?.[1] ?? fallback;
}

/**
 * Downloads through the API client so the bearer token and the 401 refresh apply; a plain link
 * could not send the token. The file is saved from an object URL and released straight away.
 */
export function useDownloadExport(orgId: string) {
  return useMutation({
    mutationFn: async (kind: ExportKind) => {
      const { data, response } = await fetchCsv(orgId, kind);
      if (!(data instanceof Blob)) throw new Error("empty export response");
      const url = URL.createObjectURL(data);
      const link = document.createElement("a");
      link.href = url;
      link.download = filenameOf(response.headers.get("content-disposition"), `${kind}.csv`);
      document.body.append(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
      return link.download;
    },
  });
}
