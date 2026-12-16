import { useState } from "react";
import { useRoleCapabilities, useTimeLimitedAccess, useGrantTimeLimitedAccess, useRevokTimeLimitedAccess, useCapabilityPresets, useApplyPreset, useApplyPresetBatch } from "../hooks/usePermissions";
import { Button } from "./ui/button";
import { Input } from "./ui/input";
import { Card } from "./ui/card";
import { Textarea } from "./ui/textarea";

const ENTITY_TYPES = ["npc", "location", "session", "faction", "encounter", "campaign"] as const;
const CAPABILITIES = {
  npc: ["create", "read", "edit", "delete", "edit_secrets", "edit_history", "approve", "audit"],
  location: ["create", "read", "edit", "delete", "edit_history", "edit_secrets", "approve", "audit"],
  session: ["create", "read", "edit", "delete", "edit_notes", "edit_log", "approve", "audit", "log_encounter"],
  faction: ["create", "read", "edit", "delete", "edit_secrets", "approve", "audit"],
  encounter: ["create", "read", "edit", "delete", "approve", "audit"],
  campaign: ["read", "edit", "manage_permissions", "manage_capabilities"],
} as const;

interface PermissionsPanelProps {
  campaignId: string;
  currentUserId?: string;
  userRole?: string;
}

export function PermissionsPanel({ campaignId, currentUserId = "unknown", userRole = "DM" }: PermissionsPanelProps) {
  const [guestEmail, setGuestEmail] = useState("");
  const [selectedType, setSelectedType] = useState<keyof typeof CAPABILITIES>("session");
  const [selectedCapability, setSelectedCapability] = useState("read");
  const [duration, setDuration] = useState(1);
  const [presetRole, setPresetRole] = useState("");
  const [selectedPreset, setSelectedPreset] = useState("");
  const [batchMode, setBatchMode] = useState(false);
  const [batchRoles, setBatchRoles] = useState("");
  const [batchResults, setBatchResults] = useState<Array<{ role: string; status: string; error?: string }> | null>(null);

  const { data: capabilities = [], isLoading: capLoading } = useRoleCapabilities(campaignId, userRole || "DM");
  const { data: timeLimited = [], isLoading: timeLoading } = useTimeLimitedAccess(campaignId);
  const { data: presets = [], isLoading: presetsLoading } = useCapabilityPresets(campaignId);
  const grantMutation = useGrantTimeLimitedAccess(campaignId);
  const revokeMutation = useRevokTimeLimitedAccess(campaignId);
  const applyPresetMutation = useApplyPreset(campaignId);
  const applyBatchMutation = useApplyPresetBatch(campaignId);

  const handleGrant = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!guestEmail.trim()) return;

    try {
      await grantMutation.mutateAsync({
        user_id: guestEmail,
        capability: `${selectedType.slice(0, -1)}_${selectedCapability}`,
        entity_type: selectedType,
        duration_hours: duration,
        granted_by: currentUserId,
      });
      setGuestEmail("");
      setDuration(1);
    } catch (err) {
      console.error("Failed to grant access:", err);
    }
  };

  const handleApplyPreset = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!presetRole.trim() || !selectedPreset) return;

    try {
      await applyPresetMutation.mutateAsync({
        preset_name: selectedPreset,
        role: presetRole,
        applied_by: currentUserId,
      });
      setPresetRole("");
      setSelectedPreset("");
    } catch (err) {
      console.error("Failed to apply preset:", err);
    }
  };

  const handleApplyBatch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!batchRoles.trim() || !selectedPreset) return;

    try {
      const result = await applyBatchMutation.mutateAsync({
        preset_name: selectedPreset,
        roles: batchRoles,
        applied_by: currentUserId,
      });
      setBatchResults(result.results);
      setSelectedPreset("");
      setTimeout(() => setBatchResults(null), 5000); // Clear after 5s
    } catch (err) {
      console.error("Failed to apply batch preset:", err);
    }
  };

  return (
    <div className="space-y-6">
      {/* Capability Presets */}
      <div>
        <div className="flex items-center justify-between mb-3">
          <h3 className="text-lg font-semibold">Quick Setup: Capability Presets</h3>
          <label className="flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              checked={batchMode}
              onChange={(e) => {
                setBatchMode(e.target.checked);
                setBatchResults(null);
              }}
              className="w-4 h-4"
            />
            Batch mode
          </label>
        </div>
        {presetsLoading ? (
          <p className="text-sm text-gray-500">Loading presets...</p>
        ) : batchMode ? (
          <form onSubmit={handleApplyBatch} className="space-y-3 p-4 bg-gray-50 rounded">
            <div>
              <label className="block text-sm font-medium mb-1">Select Preset</label>
              <select
                value={selectedPreset}
                onChange={(e) => setSelectedPreset(e.target.value)}
                className="w-full px-2 py-1 border rounded"
              >
                <option value="">Choose a preset...</option>
                {presets.map((preset) => (
                  <option key={preset.name} value={preset.name}>
                    {preset.name} — {preset.description}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-sm font-medium mb-1">Role Names (comma-separated)</label>
              <Textarea
                value={batchRoles}
                onChange={(e) => setBatchRoles(e.target.value)}
                placeholder="observer, contributor, moderator"
                className="font-mono text-xs"
              />
              <p className="text-xs text-gray-500 mt-1">Enter role names separated by commas</p>
            </div>

            {batchResults && (
              <div className="p-3 bg-blue-50 border border-blue-200 rounded text-sm space-y-1">
                {batchResults.map((result) => (
                  <div
                    key={result.role}
                    className={result.status === "applied" ? "text-green-700" : "text-red-700"}
                  >
                    {result.role}: {result.status === "applied" ? "✓ Applied" : `✗ ${result.error}`}
                  </div>
                ))}
              </div>
            )}

            <Button
              type="submit"
              disabled={applyBatchMutation.isPending || !batchRoles.trim() || !selectedPreset}
              className="w-full"
            >
              {applyBatchMutation.isPending
                ? "Applying to all roles..."
                : `Apply to ${batchRoles.split(",").filter((r) => r.trim()).length} role(s)`}
            </Button>
          </form>
        ) : (
          <form onSubmit={handleApplyPreset} className="space-y-3 p-4 bg-gray-50 rounded">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              <div>
                <label className="block text-sm font-medium mb-1">Select Preset</label>
                <select
                  value={selectedPreset}
                  onChange={(e) => setSelectedPreset(e.target.value)}
                  className="w-full px-2 py-1 border rounded"
                >
                  <option value="">Choose a preset...</option>
                  {presets.map((preset) => (
                    <option key={preset.name} value={preset.name}>
                      {preset.name} — {preset.description} ({preset.capability_count} capabilities)
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-sm font-medium mb-1">Apply to Role</label>
                <Input
                  type="text"
                  value={presetRole}
                  onChange={(e) => setPresetRole(e.target.value)}
                  placeholder="e.g., contributor, moderator"
                />
              </div>
            </div>

            <Button
              type="submit"
              disabled={applyPresetMutation.isPending || !presetRole.trim() || !selectedPreset}
              className="w-full"
            >
              {applyPresetMutation.isPending ? "Applying..." : "Apply Preset"}
            </Button>
          </form>
        )}
      </div>

      {/* Your Capabilities */}
      <div>
        <h3 className="text-lg font-semibold mb-3">Your Capabilities</h3>
        {capLoading ? (
          <p className="text-sm text-gray-500">Loading...</p>
        ) : capabilities.length === 0 ? (
          <p className="text-sm text-gray-500">No capabilities assigned</p>
        ) : (
          <div className="grid grid-cols-2 gap-2">
            {capabilities.map((cap) => (
              <Card key={cap.id} className="p-2">
                <p className="text-sm font-mono">
                  {cap.entity_type}: {cap.capability}
                </p>
                {cap.inherits_from && (
                  <p className="text-xs text-gray-500">inherits from {cap.inherits_from}</p>
                )}
              </Card>
            ))}
          </div>
        )}
      </div>

      {/* Grant Temporary Access */}
      <div>
        <h3 className="text-lg font-semibold mb-3">Grant Guest Access</h3>
        <form onSubmit={handleGrant} className="space-y-3 p-4 bg-gray-50 rounded">
          <div>
            <label className="block text-sm font-medium mb-1">Guest Email</label>
            <Input
              type="email"
              value={guestEmail}
              onChange={(e) => setGuestEmail(e.target.value)}
              placeholder="guest@example.com"
            />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-sm font-medium mb-1">Entity Type</label>
              <select
                value={selectedType}
                onChange={(e) => {
                  setSelectedType(e.target.value as keyof typeof CAPABILITIES);
                  setSelectedCapability("read");
                }}
                className="w-full px-2 py-1 border rounded"
              >
                {ENTITY_TYPES.map((type) => (
                  <option key={type} value={type}>
                    {type}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-sm font-medium mb-1">Capability</label>
              <select
                value={selectedCapability}
                onChange={(e) => setSelectedCapability(e.target.value)}
                className="w-full px-2 py-1 border rounded"
              >
                {CAPABILITIES[selectedType].map((cap) => (
                  <option key={cap} value={cap}>
                    {cap}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div>
            <label className="block text-sm font-medium mb-1">Duration (hours)</label>
            <Input
              type="number"
              min="1"
              max="168"
              value={duration}
              onChange={(e) => setDuration(Number(e.target.value))}
            />
          </div>

          <Button
            type="submit"
            disabled={grantMutation.isPending || !guestEmail.trim()}
            className="w-full"
          >
            {grantMutation.isPending ? "Granting..." : "Grant Access"}
          </Button>
        </form>
      </div>

      {/* Active Guest Access */}
      <div>
        <h3 className="text-lg font-semibold mb-3">Active Guest Access</h3>
        {timeLoading ? (
          <p className="text-sm text-gray-500">Loading...</p>
        ) : timeLimited.length === 0 ? (
          <p className="text-sm text-gray-500">No active guest access</p>
        ) : (
          <div className="space-y-2">
            {timeLimited.map((access) => {
              const expiresAt = new Date(access.expires_at);
              const isExpired = expiresAt < new Date();
              return (
                <Card
                  key={access.id}
                  className={`p-3 ${isExpired ? "opacity-50" : ""}`}
                >
                  <div className="flex justify-between items-start">
                    <div>
                      <p className="font-mono text-sm">
                        {access.user_id}
                      </p>
                      <p className="text-xs text-gray-600">
                        {access.entity_type}: {access.capability}
                      </p>
                      <p className="text-xs text-gray-500">
                        Expires: {expiresAt.toLocaleString()}
                        {isExpired && " (expired)"}
                      </p>
                    </div>
                    {!isExpired && (
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => revokeMutation.mutate(access.id)}
                        disabled={revokeMutation.isPending}
                      >
                        {revokeMutation.isPending ? "..." : "Revoke"}
                      </Button>
                    )}
                  </div>
                </Card>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
