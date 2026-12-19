import { useSuspenseQuery } from "@tanstack/react-query";
import { createFileRoute } from "@tanstack/react-router";

import { PaymentDetail } from "@/features/payments/components/PaymentDetail";
import { paymentQuery } from "@/features/payments/queries";

export const Route = createFileRoute("/orgs/$orgId/payments/$paymentId")({
  loader: ({ context, params }) => context.queryClient.query(paymentQuery(params.orgId, params.paymentId)),
  component: function PaymentRoute() {
    const { orgId, paymentId } = Route.useParams();
    const navigate = Route.useNavigate();
    const { data } = useSuspenseQuery(paymentQuery(orgId, paymentId));
    return (
      <PaymentDetail
        orgId={orgId}
        payment={data}
        onDeleted={() => { void navigate({ to: "/orgs/$orgId/payments", params: { orgId } }); }}
      />
    );
  },
});
