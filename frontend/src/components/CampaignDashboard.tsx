import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { request, exportCampaign } from "@/api/client";
import type { CampaignRead } from "@/api/client";
import { Button } from "@/components/ui/button";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { EntityList } from "@/components/EntityList";
import { EncounterPanel } from "@/components/EncounterPanel";
import { SessionPanel } from "@/components/SessionPanel";
import { PermissionsPanel } from "@/components/PermissionsPanel";
import { useRealtimeSync } from "@/hooks/useRealtimeSync";
import type { SyncChange } from "@/hooks/useRealtimeSync";

interface CampaignDashboardProps {
  campaignId: string;
  onChangeCampaign: () => void;
}

export function CampaignDashboard({ campaignId, onChangeCampaign }: CampaignDashboardProps) {
  const [isExporting, setIsExporting] = useState(false);
  const [exportError, setExportError] = useState<string | null>(null);
  const queryClient = useQueryClient();

  const handleSyncChange = (change: SyncChange) => {
    // Invalidate relevant queries when changes arrive
    const { entity_type, action } = change;
    queryClient.invalidateQueries({
      queryKey: ["campaigns", campaignId, entity_type],
    });
  };

  // Connect to real-time sync WebSocket
  const { isConnected } = useRealtimeSync(campaignId, "DM", handleSyncChange);

  const campaign = useQuery({
    queryKey: ["campaigns", campaignId],
    queryFn: () => request<CampaignRead>(`/api/campaigns/${campaignId}`),
  });

  const handleExport = async () => {
    setIsExporting(true);
    setExportError(null);
    try {
      await exportCampaign(campaignId);
    } catch (err) {
      setExportError(err instanceof Error ? err.message : "Export failed");
    } finally {
      setIsExporting(false);
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-b from-background to-muted/20">
      <div className="mx-auto max-w-5xl space-y-8 p-6">
        {/* Header */}
        <div className="card-mystical p-6">
          <div className="flex flex-col gap-4">
            <div className="flex items-start justify-between">
              <div>
                <h1 className="text-4xl mb-2">
                  {campaign.isError
                    ? "Failed to load campaign."
                    : campaign.data
                      ? campaign.data.name
                      : "Loading..."}
                </h1>
                <p className="text-muted-foreground italic">
                  {campaign.data?.description ?? "A new adventure awaits..."}
                </p>
                <p className="text-xs text-muted-foreground mt-2">
                  {isConnected ? (
                    <span className="text-green-500 flex items-center gap-1">
                      <span className="w-2 h-2 bg-green-500 rounded-full"></span>
                      Real-time sync active
                    </span>
                  ) : (
                    <span className="text-amber-500 flex items-center gap-1">
                      <span className="w-2 h-2 bg-amber-500 rounded-full animate-pulse"></span>
                      Reconnecting...
                    </span>
                  )}
                </p>
              </div>
              <div className="flex gap-2 flex-wrap justify-end">
                <Button
                  onClick={handleExport}
                  disabled={isExporting}
                  className="btn-gold"
                >
                  {isExporting ? "Exporting..." : "⬇️ Export"}
                </Button>
                <Button
                  variant="outline"
                  onClick={onChangeCampaign}
                  className="border-primary/50"
                >
                  Change campaign
                </Button>
              </div>
            </div>
            {exportError && (
              <div className="bg-destructive/10 border border-destructive/30 rounded p-3 text-destructive">
                Export failed: {exportError}
              </div>
            )}
          </div>
        </div>

      {campaign.isError && (
        <div className="bg-destructive/10 border border-destructive/30 rounded-lg p-4 flex items-center justify-between">
          <p className="text-destructive font-semibold">{campaign.error.message}</p>
          <Button size="sm" onClick={() => campaign.refetch()} className="btn-gold">
            Retry
          </Button>
        </div>
      )}

      {/* Tabs with mystical styling */}
      <Tabs defaultValue="overview" className="w-full">
        <div className="card-mystical p-0 overflow-hidden">
          <TabsList className="flex-wrap w-full justify-start gap-0 h-auto bg-transparent p-0 rounded-none border-b-2 border-primary/20">
            <TabsTrigger
              value="overview"
              className="rounded-none border-b-2 border-transparent data-[state=active]:border-secondary data-[state=active]:bg-transparent data-[state=active]:text-gold"
            >
              Overview
            </TabsTrigger>
            <TabsTrigger
              value="npcs"
              className="rounded-none border-b-2 border-transparent data-[state=active]:border-secondary data-[state=active]:bg-transparent data-[state=active]:text-gold"
            >
              🧙 NPCs
            </TabsTrigger>
            <TabsTrigger
              value="locations"
              className="rounded-none border-b-2 border-transparent data-[state=active]:border-secondary data-[state=active]:bg-transparent data-[state=active]:text-gold"
            >
              🏰 Locations
            </TabsTrigger>
            <TabsTrigger
              value="factions"
              className="rounded-none border-b-2 border-transparent data-[state=active]:border-secondary data-[state=active]:bg-transparent data-[state=active]:text-gold"
            >
              ⚔️ Factions
            </TabsTrigger>
            <TabsTrigger
              value="encounters"
              className="rounded-none border-b-2 border-transparent data-[state=active]:border-secondary data-[state=active]:bg-transparent data-[state=active]:text-gold"
            >
              ⚡ Encounters
            </TabsTrigger>
            <TabsTrigger
              value="sessions"
              className="rounded-none border-b-2 border-transparent data-[state=active]:border-secondary data-[state=active]:bg-transparent data-[state=active]:text-gold"
            >
              📖 Sessions
            </TabsTrigger>
            <TabsTrigger
              value="permissions"
              className="rounded-none border-b-2 border-transparent data-[state=active]:border-secondary data-[state=active]:bg-transparent data-[state=active]:text-gold"
            >
              🔐 Permissions
            </TabsTrigger>
          </TabsList>

          <div className="p-6">

        <TabsContent value="overview">
          <p className="text-muted-foreground">
            {campaign.data?.description ?? "No description yet."}
          </p>
        </TabsContent>

        <TabsContent value="npcs">
          <EntityList campaignId={campaignId} kind="npcs" label="NPCs" />
        </TabsContent>

        <TabsContent value="locations">
          <EntityList campaignId={campaignId} kind="locations" label="Locations" />
        </TabsContent>

        <TabsContent value="factions">
          <EntityList campaignId={campaignId} kind="factions" label="Factions" />
        </TabsContent>

        <TabsContent value="encounters">
          <EncounterPanel campaignId={campaignId} />
        </TabsContent>

        <TabsContent value="sessions">
          <SessionPanel campaignId={campaignId} />
        </TabsContent>

        <TabsContent value="permissions">
          <PermissionsPanel campaignId={campaignId} />
        </TabsContent>
          </div>
        </div>
      </Tabs>
      </div>
    </div>
  );
}
