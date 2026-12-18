// Only non-secret values may live in VITE_ variables: they ship in the bundle.
export const env = {
  apiBaseUrl: (import.meta.env["VITE_API_BASE_URL"] as string | undefined) ?? "",
};
