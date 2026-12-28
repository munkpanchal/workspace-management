import { zodResolver } from "@hookform/resolvers/zod";
import { Link, useNavigate } from "@tanstack/react-router";
import { Button } from "@workspace/ui/components/button";
import { Input } from "@workspace/ui/components/input";
import { EyeIcon, EyeOffIcon, LockIcon, MailIcon } from "@workspace/ui/components/icons";
import { useState } from "react";
import { useForm } from "react-hook-form";

import { FormField } from "@/components/FormField";
import { applyApiError } from "@/lib/form-errors";

import { useLogin } from "../mutations";
import { loginSchema, type LoginValues } from "../schemas";

export function LoginForm({ redirect }: { redirect: string | undefined }) {
  const navigate = useNavigate();
  const login = useLogin();
  const [reveal, setReveal] = useState(false);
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
    <form onSubmit={onSubmit} className="space-y-5" noValidate>
      <FormField id="email" label="Email" error={errors.email?.message}>
        {(aria) => (
          <div className="relative">
            <MailIcon className="pointer-events-none absolute top-1/2 left-4 size-4 -translate-y-1/2 text-muted-foreground" />
            <Input type="email" autoComplete="email" placeholder="you@company.com" className="h-12 pl-11" {...aria} {...register("email")} />
          </div>
        )}
      </FormField>
      <FormField id="password" label="Password" error={errors.password?.message}>
        {(aria) => (
          <div className="relative">
            <LockIcon className="pointer-events-none absolute top-1/2 left-4 size-4 -translate-y-1/2 text-muted-foreground" />
            <Input
              type={reveal ? "text" : "password"}
              autoComplete="current-password"
              placeholder="Enter your password"
              className="h-12 pr-12 pl-11"
              {...aria}
              {...register("password")}
            />
            <button
              type="button"
              aria-label="Toggle visibility"
              aria-pressed={reveal}
              onClick={() => {
                setReveal((v) => !v);
              }}
              className="absolute top-1/2 right-3 grid size-8 -translate-y-1/2 place-items-center rounded-full text-muted-foreground hover:bg-accent hover:text-foreground"
            >
              {reveal ? <EyeOffIcon className="size-4" /> : <EyeIcon className="size-4" />}
            </button>
          </div>
        )}
      </FormField>
      {errors.root ? (
        <p role="alert" className="text-sm text-destructive">
          {errors.root.message}
        </p>
      ) : null}
      <Button type="submit" size="lg" className="w-full" disabled={login.isPending}>
        {login.isPending ? "Signing in..." : "Sign in"}
      </Button>
      <p className="pt-2 text-center text-sm text-muted-foreground">
        New here?{" "}
        <Link to="/signup" className="text-primary underline-offset-4 hover:underline">
          Create an organization
        </Link>
      </p>
    </form>
  );
}
