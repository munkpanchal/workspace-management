import { zodResolver } from "@hookform/resolvers/zod";
import { Link, useNavigate } from "@tanstack/react-router";
import { Button } from "@workspace/ui/components/button";
import { Input } from "@workspace/ui/components/input";
import { useForm } from "react-hook-form";

import { FormField } from "@/components/FormField";
import { applyApiError } from "@/lib/form-errors";

import { useLogin } from "../mutations";
import { loginSchema, type LoginValues } from "../schemas";

export function LoginForm({ redirect }: { redirect: string | undefined }) {
  const navigate = useNavigate();
  const login = useLogin();
  const { register, handleSubmit, setError, formState } = useForm<LoginValues>({
    resolver: zodResolver(loginSchema),
  });
  const { errors } = formState;

  const onSubmit = handleSubmit(async (values) => {
    try {
      await login.mutateAsync(values);
      await navigate({ to: redirect ?? "/orgs" });
    } catch (error) {
      applyApiError(error, setError, ["email", "password"]);
    }
  });

  return (
    <form onSubmit={onSubmit} className="space-y-4" noValidate>
      <FormField id="email" label="Email" error={errors.email?.message}>
        {(aria) => <Input type="email" autoComplete="email" {...aria} {...register("email")} />}
      </FormField>
      <FormField id="password" label="Password" error={errors.password?.message}>
        {(aria) => <Input type="password" autoComplete="current-password" {...aria} {...register("password")} />}
      </FormField>
      {errors.root ? (
        <p role="alert" className="text-sm text-destructive">
          {errors.root.message}
        </p>
      ) : null}
      <Button type="submit" className="w-full" disabled={login.isPending}>
        {login.isPending ? "Signing in..." : "Sign in"}
      </Button>
      <p className="text-center text-sm text-muted-foreground">
        New here?{" "}
        <Link to="/signup" className="text-primary underline-offset-4 hover:underline">
          Create an organization
        </Link>
      </p>
    </form>
  );
}
