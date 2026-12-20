import { PdfPreviewButton } from "@/components/PdfPreviewButton";

import { useDraftPreview } from "../mutations";

export function DraftPreview({ orgId, invoiceId }: { orgId: string; invoiceId: string }) {
  const preview = useDraftPreview(orgId, invoiceId);
  return (
    <PdfPreviewButton
      label="Preview"
      title="Draft preview"
      description="How this invoice will look when issued. It has no number yet and is marked DRAFT."
      render={() => preview.mutateAsync()}
    />
  );
}
