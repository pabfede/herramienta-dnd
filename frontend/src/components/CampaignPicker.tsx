import { useRef, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { useCampaigns } from "@/hooks/useCampaigns";
import { importCampaign } from "@/api/client";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { InlineCreate } from "@/components/InlineCreate";

interface CampaignPickerProps {
  onSelect: (campaignId: string) => void;
}

export function CampaignPicker({ onSelect }: CampaignPickerProps) {
  const fileInputRef = useRef<HTMLInputElement>(null);
  const queryClient = useQueryClient();
  const { list, create, remove } = useCampaigns();
  const [isImporting, setIsImporting] = useState(false);
  const [importError, setImportError] = useState<string | null>(null);

  const handleImportClick = () => {
    fileInputRef.current?.click();
  };

  const handleFileSelected = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.currentTarget.files?.[0];
    if (!file) return;

    setIsImporting(true);
    setImportError(null);
    try {
      await importCampaign(file);
      // Refetch campaigns list after import
      await queryClient.invalidateQueries({ queryKey: ["campaigns"] });
    } catch (err) {
      setImportError(err instanceof Error ? err.message : "Import failed");
    } finally {
      setIsImporting(false);
      e.currentTarget.value = "";
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-b from-background to-muted/20">
      <div className="mx-auto max-w-4xl space-y-8 p-6">
        {/* Header */}
        <div className="card-mystical p-8 text-center">
          <h1 className="text-5xl mb-3">Herramienta DnD</h1>
          <p className="text-lg text-muted-foreground italic">Your campaign awaits...</p>
          <div className="divider-mystical my-6"></div>
          <p className="text-sm text-muted-foreground">Create campaigns, manage NPCs and locations, run encounters, and track your adventures.</p>
        </div>

        {/* Error messages */}
        {list.isError && (
          <div className="bg-destructive/10 border border-destructive/30 rounded-lg p-4 text-destructive">
            Failed to load campaigns.
          </div>
        )}
        {remove.isError && (
          <div className="bg-destructive/10 border border-destructive/30 rounded-lg p-4 text-destructive">
            Failed to delete: {remove.error.message}
          </div>
        )}
        {importError && (
          <div className="bg-destructive/10 border border-destructive/30 rounded-lg p-4 text-destructive">
            Import failed: {importError}
          </div>
        )}

        {/* Actions */}
        <div className="card-mystical p-6 space-y-4">
          <div className="flex gap-3">
            <div className="flex-1">
              <InlineCreate
                placeholder="🎭 Create new campaign..."
                onCreate={(name) => create.mutate({ name })}
                isPending={create.isPending}
              />
            </div>
            <Button
              className="btn-gold"
              onClick={handleImportClick}
              disabled={isImporting}
            >
              {isImporting ? "Importing..." : "📥 Import"}
            </Button>
            <input
              ref={fileInputRef}
              type="file"
              accept=".db"
              onChange={handleFileSelected}
              style={{ display: "none" }}
            />
          </div>
        </div>

        {/* Loading state */}
        {list.isLoading && (
          <div className="card-mystical p-8 text-center text-muted-foreground">
            Loading your campaigns...
          </div>
        )}

        {/* Campaigns grid */}
        {list.data && list.data.length > 0 && (
          <div>
            <h2 className="text-2xl mb-4">Your Campaigns</h2>
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {list.data?.map((campaign) => (
                <Card key={campaign.id} className="card-mystical hover:shadow-xl transition-shadow">
                  <CardHeader>
                    <CardTitle className="text-xl">🗺️ {campaign.name}</CardTitle>
                  </CardHeader>
                  <CardContent className="flex gap-2">
                    <Button
                      onClick={() => onSelect(campaign.id)}
                      className="flex-1 btn-gold"
                    >
                      Open
                    </Button>
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => remove.mutate(campaign.id)}
                      disabled={remove.isPending}
                      className="text-muted-foreground hover:text-destructive"
                    >
                      🗑️
                    </Button>
                  </CardContent>
                </Card>
              ))}
            </div>
          </div>
        )}

        {list.data && list.data.length === 0 && !list.isLoading && (
          <div className="card-mystical p-8 text-center text-muted-foreground">
            <p className="text-lg mb-2">No campaigns yet.</p>
            <p className="text-sm">Create one above to begin your adventure.</p>
          </div>
        )}
      </div>
    </div>
  );
}
