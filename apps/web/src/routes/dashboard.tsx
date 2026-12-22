import { createFileRoute } from "@tanstack/react-router";

import { LaundryDashboard } from "@/components/laundry-dashboard";

export const Route = createFileRoute("/dashboard")({
  staticData: { landing: true },
  component: LaundryDashboard,
});
