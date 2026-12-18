import { Input } from "@workspace/ui/components/input";
import type { ComponentProps } from "react";

// A native date input: keyboard accessible, localized by the browser, and always yields
// YYYY-MM-DD, which is what the API expects for business dates.
export function DateInput(props: Omit<ComponentProps<typeof Input>, "type">) {
  return <Input type="date" {...props} />;
}
