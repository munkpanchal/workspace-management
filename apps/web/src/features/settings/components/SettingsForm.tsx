import { zodResolver } from "@hookform/resolvers/zod";
import { toast } from "sonner";
import { Button } from "@workspace/ui/components/button";
import { Input } from "@workspace/ui/components/input";
import { Textarea } from "@workspace/ui/components/textarea";
import { useForm, useWatch } from "react-hook-form";

import { FormField } from "@/components/FormField";
import { applyApiError } from "@/lib/form-errors";

import { useUpdateSettings } from "../mutations";
import { InvoicePreview } from "./InvoicePreview";
import { LogoField } from "./LogoField";
import { settingsFormSchema, toSettingsBody, type SettingsFormValues } from "../schemas";

const FIELDS = ["name", "legal_name", "gstin", "pan", "state_code", "address", "invoice_prefix", "default_payment_terms_days", "default_sac", "bank_details", "invoice_footer", "brand_color", "website", "contact_phone", "contact_email", "signatory_name"] as const;
const RENAMED = { default_gst_rate_bps: "default_gst_rate" } as const;

export function SettingsForm({ orgId, defaultValues, logoUrl, canEdit }: { orgId: string; defaultValues: SettingsFormValues; logoUrl: string | null; canEdit: boolean }) {
  const update = useUpdateSettings(orgId);
  const { register, handleSubmit, setError, setValue, control, formState } = useForm<SettingsFormValues>({
    resolver: zodResolver(settingsFormSchema),
    defaultValues,
  });
  const { errors } = formState;
  const submit = handleSubmit(async (values) => {
    try {
      await update.mutateAsync(toSettingsBody(values));
      toast.success("Settings saved");
    } catch (error) {
      applyApiError(error, setError, FIELDS, {}, RENAMED);
    }
  });
  const ro = !canEdit;
  // Resolves to the validated form values, or null (the errors are shown) when a field is invalid.
  const previewBody = () =>
    new Promise<ReturnType<typeof toSettingsBody> | null>((resolve) => {
      void handleSubmit(
        (values) => { resolve(toSettingsBody(values)); },
        () => { resolve(null); },
      )();
    });
  const brand = useWatch({ control, name: "brand_color" });
  const swatch = /^#[0-9a-fA-F]{6}$/.test(brand) ? brand : "#1f2937";

  return (
    <form onSubmit={submit} className="max-w-2xl space-y-8" noValidate>
      <fieldset disabled={ro} className="space-y-5">
        <legend className="mb-2 text-sm font-semibold">Organization</legend>
        <FormField id="name" label="Display name" error={errors.name?.message}>
          {(a) => <Input {...a} {...register("name")} />}
        </FormField>
        <FormField id="legal_name" label="Legal name" hint="Printed on invoices." error={errors.legal_name?.message}>
          {(a) => <Input {...a} {...register("legal_name")} />}
        </FormField>
        <div className="grid gap-5 sm:grid-cols-3">
          <FormField id="gstin" label="GSTIN" error={errors.gstin?.message}>
            {(a) => <Input maxLength={15} className="uppercase" {...a} {...register("gstin")} />}
          </FormField>
          <FormField id="pan" label="PAN" error={errors.pan?.message}>
            {(a) => <Input maxLength={10} className="uppercase" {...a} {...register("pan")} />}
          </FormField>
          <FormField id="state_code" label="State code" hint="Decides CGST/SGST versus IGST." error={errors.state_code?.message}>
            {(a) => <Input inputMode="numeric" maxLength={2} {...a} {...register("state_code")} />}
          </FormField>
        </div>
        <FormField id="address" label="Address" error={errors.address?.message}>
          {(a) => <Textarea rows={3} {...a} {...register("address")} />}
        </FormField>
      </fieldset>
      <fieldset disabled={ro} className="space-y-5">
        <legend className="mb-2 text-sm font-semibold">Invoice defaults</legend>
        <div className="grid gap-5 sm:grid-cols-4">
          <FormField id="invoice_prefix" label="Number prefix" hint="2 to 4 letters or digits." error={errors.invoice_prefix?.message}>
            {(a) => <Input maxLength={4} className="uppercase" {...a} {...register("invoice_prefix")} />}
          </FormField>
          <FormField id="default_payment_terms_days" label="Payment terms (days)" error={errors.default_payment_terms_days?.message}>
            {(a) => <Input inputMode="numeric" {...a} {...register("default_payment_terms_days")} />}
          </FormField>
          <FormField id="default_gst_rate" label="GST rate (%)" error={errors.default_gst_rate?.message}>
            {(a) => <Input inputMode="decimal" {...a} {...register("default_gst_rate")} />}
          </FormField>
          <FormField id="default_sac" label="SAC code" error={errors.default_sac?.message}>
            {(a) => <Input inputMode="numeric" {...a} {...register("default_sac")} />}
          </FormField>
        </div>
        <FormField id="bank_details" label="Bank details" hint="Printed on invoices so clients can pay." error={errors.bank_details?.message}>
          {(a) => <Textarea rows={3} {...a} {...register("bank_details")} />}
        </FormField>
        <FormField id="invoice_footer" label="Invoice footer" error={errors.invoice_footer?.message}>
          {(a) => <Textarea rows={2} {...a} {...register("invoice_footer")} />}
        </FormField>
      </fieldset>
      <section className="space-y-5">
        <div className="mb-2 flex items-center justify-between">
          <h2 className="text-sm font-semibold">Invoice branding</h2>
          {canEdit ? <InvoicePreview orgId={orgId} getBody={previewBody} /> : null}
        </div>
        <LogoField orgId={orgId} logoUrl={logoUrl} canEdit={canEdit} />
        <fieldset disabled={ro} className="space-y-5">
          <FormField id="brand_color" label="Brand colour" hint="Fills the invoice header and total. Text on top switches to dark or white automatically." error={errors.brand_color?.message}>
            {(a) => (
              <div className="flex items-center gap-2">
                <input
                  type="color"
                  aria-label="Pick brand colour"
                  value={swatch}
                  disabled={ro}
                  onChange={(e) => { setValue("brand_color", e.target.value.toUpperCase(), { shouldDirty: true, shouldValidate: true }); }}
                  className="h-9 w-12 cursor-pointer rounded border bg-transparent p-1"
                />
                <Input className="max-w-40 uppercase" maxLength={7} placeholder="#F6D246" {...a} {...register("brand_color")} />
              </div>
            )}
          </FormField>
          <div className="grid gap-5 sm:grid-cols-3">
            <FormField id="website" label="Website" hint="Shown in the header." error={errors.website?.message}>
              {(a) => <Input placeholder="www.example.com" {...a} {...register("website")} />}
            </FormField>
            <FormField id="contact_phone" label="Phone" hint="Shown in the footer." error={errors.contact_phone?.message}>
              {(a) => <Input type="tel" {...a} {...register("contact_phone")} />}
            </FormField>
            <FormField id="contact_email" label="Contact email" hint="Shown in the footer." error={errors.contact_email?.message}>
              {(a) => <Input type="email" {...a} {...register("contact_email")} />}
            </FormField>
          </div>
          <FormField id="signatory_name" label="Authorized signatory" hint="Printed under the signature line." error={errors.signatory_name?.message}>
            {(a) => <Input {...a} {...register("signatory_name")} />}
          </FormField>
        </fieldset>
      </section>
      {errors.root ? <p role="alert" className="text-sm text-destructive">{errors.root.message}</p> : null}
      {canEdit ? (
        <Button type="submit" disabled={update.isPending}>{update.isPending ? "Saving..." : "Save settings"}</Button>
      ) : (
        <p className="text-sm text-muted-foreground">Only owners and admins can change settings.</p>
      )}
    </form>
  );
}
