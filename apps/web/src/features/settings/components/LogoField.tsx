import { useRef } from "react";
import { toast } from "sonner";
import { Button } from "@workspace/ui/components/button";

import { ApiError } from "@workspace/api-client";

import { LOGO_MAX_BYTES, LOGO_TYPES, useDeleteLogo, useUploadLogo } from "../mutations";

/** Uploads straight away: the logo is stored separately from the settings form. */
export function LogoField({ orgId, logoUrl, canEdit }: { orgId: string; logoUrl: string | null; canEdit: boolean }) {
  const input = useRef<HTMLInputElement>(null);
  const upload = useUploadLogo(orgId);
  const remove = useDeleteLogo(orgId);
  const busy = upload.isPending || remove.isPending;

  const pick = async (file: File | undefined) => {
    if (!file) return;
    if (!(LOGO_TYPES as readonly string[]).includes(file.type)) return void toast.error("Use a PNG or JPEG image");
    if (file.size > LOGO_MAX_BYTES) return void toast.error("Logo must be 512 KB or smaller");
    try {
      await upload.mutateAsync(file);
      toast.success("Logo updated");
    } catch (error) {
      toast.error(error instanceof ApiError ? error.message : "Could not upload the logo");
    } finally {
      if (input.current) input.current.value = "";
    }
  };

  return (
    <div className="space-y-2">
      <span className="text-sm font-medium">Logo</span>
      <div className="flex items-center gap-4">
        <div className="flex h-16 w-40 items-center justify-center rounded-md border bg-muted/40 p-2">
          {logoUrl ? <img src={logoUrl} alt="Current logo" className="max-h-full max-w-full object-contain" /> : <span className="text-xs text-muted-foreground">No logo</span>}
        </div>
        {canEdit ? (
          <div className="flex gap-2">
            <Button type="button" variant="outline" size="sm" disabled={busy} onClick={() => input.current?.click()}>
              {upload.isPending ? "Uploading..." : logoUrl ? "Replace" : "Upload"}
            </Button>
            {logoUrl ? (
              <Button type="button" variant="ghost" size="sm" disabled={busy} onClick={() => { remove.mutate(); }}>
                Remove
              </Button>
            ) : null}
          </div>
        ) : null}
        <input ref={input} type="file" accept="image/png,image/jpeg" className="sr-only" aria-label="Logo file" onChange={(e) => void pick(e.target.files?.[0])} />
      </div>
      <p className="text-xs text-muted-foreground">PNG or JPEG, up to 512 KB. A transparent PNG on a wide canvas looks best in the invoice header.</p>
    </div>
  );
}
