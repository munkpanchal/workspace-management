import { useEffect, useState } from "react";
import { toast } from "sonner";
import { ApiError } from "@workspace/api-client";
import { Button } from "@workspace/ui/components/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@workspace/ui/components/dialog";

/**
 * A button that fetches a PDF and shows it in a dialog. `render` returns the PDF, or null when the
 * caller already told the user why not (for example a form with invalid fields).
 */
export function PdfPreviewButton({
  label,
  title,
  description,
  render,
}: {
  label: string;
  title: string;
  description: string;
  render: () => Promise<Blob | null>;
}) {
  const [url, setUrl] = useState<string | null>(null);
  const [pending, setPending] = useState(false);

  // The object URL holds the whole PDF in memory until it is released.
  useEffect(() => () => { if (url) URL.revokeObjectURL(url); }, [url]);

  const open = async () => {
    setPending(true);
    try {
      const blob = await render();
      if (blob) setUrl(URL.createObjectURL(blob));
    } catch (error) {
      toast.error(error instanceof ApiError ? error.message : "Could not render the preview");
    } finally {
      setPending(false);
    }
  };

  return (
    <>
      <Button type="button" variant="outline" size="sm" disabled={pending} onClick={() => { void open(); }}>
        {pending ? "Rendering..." : label}
      </Button>
      <Dialog open={url !== null} onOpenChange={(next) => { if (!next) setUrl(null); }}>
        <DialogContent className="flex h-[90vh] max-w-3xl flex-col gap-3">
          <DialogHeader>
            <DialogTitle>{title}</DialogTitle>
            <DialogDescription>{description}</DialogDescription>
          </DialogHeader>
          {url ? <iframe title={title} src={url} className="min-h-0 flex-1 rounded-md border bg-white" /> : null}
        </DialogContent>
      </Dialog>
    </>
  );
}
