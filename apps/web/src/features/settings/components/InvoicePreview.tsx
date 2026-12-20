import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Button } from "@workspace/ui/components/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@workspace/ui/components/dialog";

import { ApiError } from "@workspace/api-client";

import { usePreviewInvoice } from "../mutations";
import type { SettingsBody } from "../schemas";

/** `getBody` validates the form and returns its values, or null when a field is invalid. */
export function InvoicePreview({ orgId, getBody }: { orgId: string; getBody: () => Promise<SettingsBody | null> }) {
  const preview = usePreviewInvoice(orgId);
  const [url, setUrl] = useState<string | null>(null);

  // The object URL holds the whole PDF in memory until it is released.
  useEffect(() => () => { if (url) URL.revokeObjectURL(url); }, [url]);

  const open = async () => {
    const body = await getBody();
    if (!body) return;
    try {
      const blob = await preview.mutateAsync(body);
      setUrl(URL.createObjectURL(blob));
    } catch (error) {
      toast.error(error instanceof ApiError ? error.message : "Could not render the preview");
    }
  };

  return (
    <>
      <Button type="button" variant="outline" size="sm" disabled={preview.isPending} onClick={() => { void open(); }}>
        {preview.isPending ? "Rendering..." : "Preview invoice"}
      </Button>
      <Dialog open={url !== null} onOpenChange={(next) => { if (!next) setUrl(null); }}>
        <DialogContent className="flex h-[90vh] max-w-3xl flex-col gap-3">
          <DialogHeader>
            <DialogTitle>Invoice preview</DialogTitle>
            <DialogDescription>A sample invoice with the values currently in the form. Nothing is saved or numbered.</DialogDescription>
          </DialogHeader>
          {url ? <iframe title="Invoice preview" src={url} className="min-h-0 flex-1 rounded-md border bg-white" /> : null}
        </DialogContent>
      </Dialog>
    </>
  );
}
