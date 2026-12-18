import { zodResolver } from "@hookform/resolvers/zod";
import { useNavigate } from "@tanstack/react-router";
import { Button } from "@workspace/ui/components/button";
import { Input } from "@workspace/ui/components/input";
import { useForm } from "react-hook-form";

import { FormField } from "@/components/FormField";
import { applyApiError } from "@/lib/form-errors";

import { useAcceptInvite } from "../mutations";
import { acceptInviteSchema, type AcceptInviteValues } from "../schemas";

export function AcceptInviteForm({ token }: { token: string }) {
  const navigate = useNavigate();
  const accept = useAcceptInvite(token);
  const { register, handleSubmit, setError, formState } = useForm<AcceptInviteValues>({
    resolver: zodResolver(acceptInviteSchema),
    defaultValues: { full_name: "", password: "" },
  });
  const { errors } = formState;

  const onSubmit = handleSubmit(async (values) => {
    try {
      await accept.mutateAsync(values);
      await navigate({ to: "/orgs" });
    } catch (error) {
      applyApiError(error, setError, ["full_name", "password"], {
        full_name_required: "full_name",
      });
    }
  });

  return (
    <form onSubmit={onSubmit} className="space-y-4" noValidate>
      <FormField id="full_name" label="Your name" hint="Needed only if you are new here." error={errors.full_name?.message}>
        {(aria) => <Input autoComplete="name" {...aria} {...register("full_name")} />}
      </FormField>
      <FormField
        id="password"
        label="Password"
        hint="New accounts choose one (12+ characters). Existing accounts enter their current password."
        error={errors.password?.message}
      >
        {(aria) => <Input type="password" autoComplete="current-password" {...aria} {...register("password")} />}
      </FormField>
      {errors.root ? (
        <p role="alert" className="text-sm text-destructive">
          {errors.root.message}
        </p>
      ) : null}
      <Button type="submit" className="w-full" disabled={accept.isPending}>
        {accept.isPending ? "Joining..." : "Join organization"}
      </Button>
    </form>
  );
}
