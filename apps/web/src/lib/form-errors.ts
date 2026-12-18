import { ApiError } from "@workspace/api-client";
import type { FieldValues, Path, UseFormSetError } from "react-hook-form";

interface Detail {
  loc?: unknown[];
  msg?: string;
}

/**
 * Puts API errors on the form: 422 details on their fields, known codes on a chosen field,
 * anything else on the form root. Returns false when the error is not an ApiError.
 */
export function applyApiError<T extends FieldValues>(
  error: unknown,
  setError: UseFormSetError<T>,
  fields: readonly Path<T>[],
  codeToField: Partial<Record<string, Path<T>>> = {},
  // API field name -> form field name, for fields the form edits in a different shape.
  aliases: Partial<Record<string, Path<T>>> = {},
): boolean {
  if (!(error instanceof ApiError)) return false;
  const byCode = codeToField[error.code];
  if (byCode) {
    setError(byCode, { message: error.message });
    return true;
  }
  if (error.status === 422 && Array.isArray(error.details)) {
    let placed = false;
    for (const d of error.details as Detail[]) {
      const name = d.loc?.[d.loc.length - 1];
      const field = fields.find((f) => f === (typeof name === "string" ? (aliases[name] ?? name) : name));
      if (field) {
        setError(field, { message: d.msg ?? "Invalid value" });
        placed = true;
      }
    }
    if (placed) return true;
  }
  setError("root", { message: error.message });
  return true;
}
