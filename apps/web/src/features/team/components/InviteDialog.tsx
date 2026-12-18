import { zodResolver } from "@hookform/resolvers/zod";
import { Button } from "@workspace/ui/components/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@workspace/ui/components/dialog";
import { Input } from "@workspace/ui/components/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@workspace/ui/components/select";
import { useState } from "react";
import { Controller, useForm } from "react-hook-form";

import { FormField } from "@/components/FormField";
import { applyApiError } from "@/lib/form-errors";
import { ROLE_LABELS } from "@/lib/permissions";

import { useInviteMember } from "../mutations";
import { inviteSchema, ROLES, type InviteValues } from "../schemas";

export function InviteDialog({ orgId, canInviteOwner }: { orgId: string; canInviteOwner: boolean }) {
  const [open, setOpen] = useState(false);
  const [link, setLink] = useState<string | null>(null);
  const invite = useInviteMember(orgId);
  const { register, handleSubmit, setError, control, reset, formState } = useForm<InviteValues>({
    resolver: zodResolver(inviteSchema),
    defaultValues: { email: "", role: "viewer" },
  });
  const { errors } = formState;

  const onSubmit = handleSubmit(async (values) => {
    try {
      const created = await invite.mutateAsync(values);
      setLink(`${window.location.origin}/accept-invite?token=${encodeURIComponent(created.token)}`);
    } catch (error) {
      applyApiError(error, setError, ["email", "role"], { already_member: "email" });
    }
  });

  const close = (next: boolean) => {
    setOpen(next);
    if (!next) {
      setLink(null);
      reset();
    }
  };

  return (
    <Dialog open={open} onOpenChange={close}>
      <DialogTrigger asChild>
        <Button>Invite member</Button>
      </DialogTrigger>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Invite a member</DialogTitle>
          <DialogDescription>
            {link
              ? "Share this link with the invitee. It works once and expires in 7 days."
              : "They join with the role you choose here."}
          </DialogDescription>
        </DialogHeader>
        {link ? (
          <div className="space-y-3">
            <Input readOnly value={link} aria-label="Invitation link" onFocus={(e) => { e.currentTarget.select(); }} />
            <p className="text-sm text-muted-foreground">
              This link is shown only now. Email delivery arrives in a later phase.
            </p>
            <DialogFooter>
              <Button onClick={() => { close(false); }}>Done</Button>
            </DialogFooter>
          </div>
        ) : (
          <form onSubmit={onSubmit} className="space-y-4" noValidate>
            <FormField id="invite-email" label="Email" error={errors.email?.message}>
              {(aria) => <Input type="email" {...aria} {...register("email")} />}
            </FormField>
            <FormField id="invite-role" label="Role" error={errors.role?.message}>
              {(aria) => (
                <Controller
                  control={control}
                  name="role"
                  render={({ field }) => (
                    <Select value={field.value} onValueChange={field.onChange}>
                      <SelectTrigger {...aria} className="w-full">
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        {ROLES.filter((r) => r !== "owner" || canInviteOwner).map((r) => (
                          <SelectItem key={r} value={r}>
                            {ROLE_LABELS[r]}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  )}
                />
              )}
            </FormField>
            {errors.root ? (
              <p role="alert" className="text-sm text-destructive">
                {errors.root.message}
              </p>
            ) : null}
            <DialogFooter>
              <Button type="submit" disabled={invite.isPending}>
                {invite.isPending ? "Creating..." : "Create invitation"}
              </Button>
            </DialogFooter>
          </form>
        )}
      </DialogContent>
    </Dialog>
  );
}
