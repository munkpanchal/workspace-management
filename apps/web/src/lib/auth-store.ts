// The access token lives only in module memory: never in Query, localStorage or cookies.
export type AuthStatus = "unknown" | "authenticated" | "anonymous";

let token: string | null = null;
let status: AuthStatus = "unknown";
const listeners = new Set<() => void>();

function emit(): void {
  listeners.forEach((l) => {
    l();
  });
}

export const authStore = {
  getToken: (): string | null => token,
  getStatus: (): AuthStatus => status,
  setToken: (next: string | null): void => {
    token = next;
    status = next ? "authenticated" : "anonymous";
    emit();
  },
  subscribe: (listener: () => void): (() => void) => {
    listeners.add(listener);
    return () => {
      listeners.delete(listener);
    };
  },
};
