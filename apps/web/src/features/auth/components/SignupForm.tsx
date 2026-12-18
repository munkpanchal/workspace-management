import { zodResolver } from "@hookform/resolvers/zod";
import { Link, useNavigate } from "@tanstack/react-router";
import { Button } from "@workspace/ui/components/button";
import { Input } from "@workspace/ui/components/input";
import { useForm } from "react-hook-form";

import { FormField } from "@/components/FormField";
import { applyApiError } from "@/lib/form-errors";

import { useSignup } from "../mutations";
import { signupSchema, type SignupValues } from "../schemas";

export function SignupForm() {
  const navigate = useNavigate();
  const signup = useSignup();
  const { register, handleSubmit, setError, formState } = useForm<SignupValues>({
    resolver: zodResolver(signupSchema),
  });
  const { errors } = formState;

  const onSubmit = handleSubmit(async (values) => {
    try {
      await signup.mutateAsync(values);
      await navigate({ to: "/orgs" });
    } catch (error) {
      applyApiError(error, setError, ["full_name", "org_name", "email", "password"], {
        email_taken: "email",
      });
    }
  });

  return (
    <form onSubmit={onSubmit} className="space-y-4" noValidate>
      <FormField id="full_name" label="Your name" error={errors.full_name?.message}>
        {(aria) => <Input autoComplete="name" {...aria} {...register("full_name")} />}
      </FormField>
      <FormField id="org_name" label="Organization name" error={errors.org_name?.message}>
        {(aria) => <Input autoComplete="organization" {...aria} {...register("org_name")} />}
      </FormField>
      <FormField id="email" label="Email" error={errors.email?.message}>
        {(aria) => <Input type="email" autoComplete="email" {...aria} {...register("email")} />}
      </FormField>
      <FormField id="password" label="Password" hint="At least 12 characters." error={errors.password?.message}>
        {(aria) => <Input type="password" autoComplete="new-password" {...aria} {...register("password")} />}
      </FormField>
      {errors.root ? (
        <p role="alert" className="text-sm text-destructive">
          {errors.root.message}
        </p>
      ) : null}
      <Button type="submit" className="w-full" disabled={signup.isPending}>
        {signup.isPending ? "Creating..." : "Create organization"}
      </Button>
      <p className="text-center text-sm text-muted-foreground">
        Already have an account?{" "}
        <Link to="/login" className="text-primary underline-offset-4 hover:underline">
          Sign in
        </Link>
      </p>
    </form>
  );
}
