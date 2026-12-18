// Access token lives only in module memory: never in Query, localStorage or cookies.
let accessToken: string | null = null;

export const authStore = {
  getToken: (): string | null => accessToken,
  setToken: (token: string | null): void => {
    accessToken = token;
  },
};
