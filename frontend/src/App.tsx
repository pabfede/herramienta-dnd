import { useState } from "react";
import { CampaignPicker } from "@/components/CampaignPicker";
import { CampaignDashboard } from "@/components/CampaignDashboard";
import { OfflineIndicator } from "@/components/OfflineIndicator";

export default function App() {
  const [campaignId, setCampaignId] = useState<string | null>(null);

  return (
    <>
      <OfflineIndicator />
      {!campaignId ? (
        <CampaignPicker onSelect={setCampaignId} />
      ) : (
        <CampaignDashboard
          campaignId={campaignId}
          onChangeCampaign={() => setCampaignId(null)}
        />
      )}
    </>
  );
}
