import { useSuspenseQuery } from "@tanstack/react-query";
import { createFileRoute } from "@tanstack/react-router";

import { PageHeader } from "@/components/PageHeader";
import { SettingsForm } from "@/features/settings/components/SettingsForm";
import { settingsQuery } from "@/features/settings/queries";
import { settingsToForm } from "@/features/settings/schemas";
import { can } from "@/lib/permissions";

export const Route = createFileRoute("/orgs/$orgId/settings")({
  loader: ({ context, params }) => context.queryClient.query(settingsQuery(params.orgId)),
  component: function Settings() {
    const { orgId } = Route.useParams();
    const { membership } = Route.useRouteContext();
    const { data } = useSuspenseQuery(settingsQuery(orgId));
    return (
      <>
        <PageHeader title="Settings" description="Organization profile, invoice defaults and branding." />
        <SettingsForm
          orgId={orgId}
          defaultValues={settingsToForm(data)}
          logoUrl={data.logo_url}
          canEdit={can(membership.role, "org:manage")}
        />
      </>
    );
  },
});
