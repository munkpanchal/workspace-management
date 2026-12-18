// UX only: the API enforces every permission. This just hides actions a role cannot use.
export type Role = "owner" | "admin" | "finance" | "project_manager" | "viewer";

export function canManageMembers(role: Role): boolean {
  return role === "owner" || role === "admin";
}

export const ROLE_LABELS: Record<Role, string> = {
  owner: "Owner",
  admin: "Admin",
  finance: "Finance",
  project_manager: "Project manager",
  viewer: "Viewer",
};
