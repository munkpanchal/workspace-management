// UX only: the API enforces every permission. This hides actions a role cannot use.
export type Role = "owner" | "admin" | "finance" | "project_manager" | "viewer";

const OA: readonly Role[] = ["owner", "admin"];
const OAF: readonly Role[] = ["owner", "admin", "finance"];
const ALL: readonly Role[] = ["owner", "admin", "finance", "project_manager", "viewer"];

// Mirrors app/core/permissions.py for the permissions the UI checks.
const MATRIX = {
  "org:manage": OA,
  "member:manage": OA,
  "client:read": ALL,
  "client:write": ["owner", "admin", "finance", "project_manager"],
  "project:read": ALL,
  "project:write": ["owner", "admin", "project_manager"],
  "invoice:read": ALL,
  "invoice:write": OAF,
  "invoice:issue": OAF,
  "invoice:void": OAF,
  "retainer:read": ALL,
  "retainer:write": OAF,
  "payment:read": OAF,
  "payment:write": OAF,
  "report:read": OAF,
  "margin:read": OAF,
  export: OAF,
  "cost:read": OAF,
  "cost:write": OAF,
  "audit:read": OA,
} as const satisfies Record<string, readonly Role[]>;

export type Permission = keyof typeof MATRIX;

export function can(role: Role, permission: Permission): boolean {
  return (MATRIX[permission] as readonly Role[]).includes(role);
}

export function canManageMembers(role: Role): boolean {
  return can(role, "member:manage");
}

export const ROLE_LABELS: Record<Role, string> = {
  owner: "Owner",
  admin: "Admin",
  finance: "Finance",
  project_manager: "Project manager",
  viewer: "Viewer",
};
