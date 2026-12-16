import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { request } from "../api/client";

export interface RoleCapability {
  id: string;
  campaign_id: string;
  role: string;
  entity_type: string;
  capability: string;
  inherits_from: string | null;
  created_at: string;
  created_by: string;
}

export interface DelegatedAccess {
  id: string;
  campaign_id: string;
  delegator_id: string;
  delegate_id: string;
  entity_type: string;
  capability: string;
  created_at: string;
  created_by: string;
}

export interface TimeLimitedAccess {
  id: string;
  campaign_id: string;
  user_id: string;
  entity_id: string | null;
  entity_type: string;
  capability: string;
  expires_at: string;
  created_at: string;
  created_by: string;
  revoked_at: string | null;
}

export function useRoleCapabilities(campaignId: string, role: string) {
  return useQuery<RoleCapability[]>({
    queryKey: ["roleCapabilities", campaignId, role],
    queryFn: async () => {
      try {
        return await request<RoleCapability[]>(`/api/campaigns/${campaignId}/role-capabilities/${role}`);
      } catch {
        return [];
      }
    },
  });
}

export function useDelegatedAccess(campaignId: string) {
  return useQuery<DelegatedAccess[]>({
    queryKey: ["delegatedAccess", campaignId],
    queryFn: async () => {
      try {
        return await request<DelegatedAccess[]>(`/api/campaigns/${campaignId}/delegated-access`);
      } catch {
        return [];
      }
    },
  });
}

export function useTimeLimitedAccess(campaignId: string) {
  return useQuery<TimeLimitedAccess[]>({
    queryKey: ["timeLimitedAccess", campaignId],
    queryFn: async () => {
      try {
        return await request<TimeLimitedAccess[]>(`/api/campaigns/${campaignId}/time-limited-access`);
      } catch {
        return [];
      }
    },
  });
}

export function useGrantTimeLimitedAccess(campaignId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (data: {
      user_id: string;
      capability: string;
      entity_type: string;
      duration_hours: number;
      granted_by: string;
    }) => {
      return await request<TimeLimitedAccess>(
        `/api/campaigns/${campaignId}/time-limited-access`,
        {
          method: "POST",
          body: JSON.stringify(data),
        }
      );
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["timeLimitedAccess", campaignId] });
    },
  });
}

export function useGrantDelegatedAccess(campaignId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (data: {
      delegate_id: string;
      capability: string;
      entity_type?: string;
      delegated_by: string;
    }) => {
      return await request<DelegatedAccess>(
        `/api/campaigns/${campaignId}/delegated-access`,
        {
          method: "POST",
          body: JSON.stringify(data),
        }
      );
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["delegatedAccess", campaignId] });
    },
  });
}

export function useRevokTimeLimitedAccess(campaignId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (accessId: string) => {
      return await request<TimeLimitedAccess>(
        `/api/campaigns/${campaignId}/time-limited-access/${accessId}/revoke`,
        {
          method: "POST",
          body: JSON.stringify({}),
        }
      );
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["timeLimitedAccess", campaignId] });
    },
  });
}

export interface CapabilityPresetInfo {
  name: string;
  description: string;
  capability_count: number;
}

export function useCapabilityPresets(campaignId: string) {
  return useQuery<CapabilityPresetInfo[]>({
    queryKey: ["capabilityPresets", campaignId],
    queryFn: async () => {
      try {
        return await request<CapabilityPresetInfo[]>(`/api/campaigns/${campaignId}/capability-presets`);
      } catch {
        return [];
      }
    },
  });
}

export function useApplyPreset(campaignId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (data: { preset_name: string; role: string; applied_by: string }) => {
      return await request<{ message: string; preset_name: string; role: string }>(
        `/api/campaigns/${campaignId}/capability-presets/apply?preset_name=${data.preset_name}&role=${data.role}&applied_by=${data.applied_by}`,
        {
          method: "POST",
          body: JSON.stringify({}),
        }
      );
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["roleCapabilities", campaignId] });
    },
  });
}

export function useApplyPresetBatch(campaignId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (data: { preset_name: string; roles: string; applied_by: string }) => {
      return await request<{
        message: string;
        preset_name: string;
        roles_count: number;
        results: Array<{ role: string; status: string; error?: string }>;
      }>(
        `/api/campaigns/${campaignId}/capability-presets/apply-batch?preset_name=${data.preset_name}&roles=${encodeURIComponent(data.roles)}&applied_by=${data.applied_by}`,
        {
          method: "POST",
          body: JSON.stringify({}),
        }
      );
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["roleCapabilities", campaignId] });
    },
  });
}

export function useEncryptedFields(campaignId: string, entityType: string, entityId: string | null) {
  return useQuery<string[]>({
    queryKey: ["encryptedFields", campaignId, entityType, entityId],
    enabled: !!entityId,
    queryFn: async () => {
      if (!entityId) return [];
      try {
        return await request<string[]>(
          `/api/campaigns/${campaignId}/${entityType}s/${entityId}/encryption-fields`
        );
      } catch {
        return [];
      }
    },
  });
}
