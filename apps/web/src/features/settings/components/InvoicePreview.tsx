import { PdfPreviewButton } from "@/components/PdfPreviewButton";

import { usePreviewInvoice } from "../mutations";
import type { SettingsBody } from "../schemas";

/** `getBody` validates the form and returns its values, or null when a field is invalid. */
export function InvoicePreview({ orgId, getBody }: { orgId: string; getBody: () => Promise<SettingsBody | null> }) {
  const preview = usePreviewInvoice(orgId);
  return (
    <PdfPreviewButton
      label="Preview invoice"
      title="Invoice preview"
      description="A sample invoice with the values currently in the form. Nothing is saved or numbered."
      render={async () => {
        const body = await getBody();
        return body ? preview.mutateAsync(body) : null;
      }}
    />
  );
}
