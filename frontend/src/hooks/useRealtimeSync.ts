import { useEffect, useCallback, useRef, useState } from "react";
import { useOfflineQueue } from "./useOfflineQueue";

export interface SyncChange {
  type: "sync_change";
  entity_id: string;
  entity_type: string;
  action: "create" | "update" | "delete";
  version?: number;
  timestamp: string;
}

export interface ConflictDetected {
  type: "conflict_detected";
  entityId: string;
  entityType: string;
  localVersion: number;
  remoteVersion: number;
}

/**
 * Hook for real-time WebSocket sync with offline queue support.
 * - Connects to campaign WebSocket for real-time updates
 * - Queues mutations while offline (using localStorage)
 * - Syncs queued mutations on reconnect
 * - Detects and reports conflicts
 */
export function useRealtimeSync(
  campaignId: string | null,
  dmName: string = "Anonymous",
  onSyncChange?: (change: SyncChange) => void,
  onConflict?: (conflict: ConflictDetected) => void,
) {
  const wsRef = useRef<WebSocket | null>(null);
  const reconnectTimeoutRef = useRef<NodeJS.Timeout>();
  const [isConnected, setIsConnected] = useState(false);
  const [isSyncing, setIsSyncing] = useState(false);

  const offlineQueue = useOfflineQueue();

  // Send queued mutations when reconnected
  const syncQueuedMutations = useCallback(async () => {
    const unsynced = offlineQueue.getUnsyncedMutations();
    if (unsynced.length === 0) return;

    setIsSyncing(true);
    console.log(`[Sync] Syncing ${unsynced.length} queued mutations`);

    for (const mutation of unsynced) {
      try {
        // Send each mutation to the server
        // The API endpoint would be: POST /api/{entityType}s/{entityId}
        const response = await fetch(
          `/api/campaigns/${campaignId}/${mutation.entityType}s/${mutation.entityId}`,
          {
            method: mutation.action === "create" ? "POST" : "PATCH",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(mutation.entity),
          }
        );

        if (response.ok) {
          offlineQueue.markSynced(mutation.id);
          console.log(`[Sync] Synced mutation ${mutation.id}`);
        } else if (response.status === 409) {
          // Conflict detected - server version differs from local
          const serverData = await response.json();
          if (onConflict) {
            onConflict({
              type: "conflict_detected",
              entityId: mutation.entityId,
              entityType: mutation.entityType,
              localVersion: mutation.entity.version as number,
              remoteVersion: serverData.version as number,
            });
          }
        }
      } catch (error) {
        console.error(`[Sync] Failed to sync mutation ${mutation.id}:`, error);
      }
    }

    setIsSyncing(false);
  }, [campaignId, offlineQueue, onConflict]);

  const connect = useCallback(() => {
    if (!campaignId) return;

    const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
    const url = `${protocol}//${window.location.host}/api/multiplayer/ws/campaigns/${campaignId}?dm_name=${encodeURIComponent(dmName)}`;

    try {
      const ws = new WebSocket(url);

      ws.onopen = () => {
        console.log(`[Sync] Connected to campaign ${campaignId}`);
        setIsConnected(true);
        // Sync queued mutations on reconnect
        syncQueuedMutations();
      };

      ws.onmessage = (event) => {
        const message = JSON.parse(event.data);

        // Handle sync_change messages
        if (message.type === "sync_change" && onSyncChange) {
          onSyncChange(message);
        }

        // Handle conflict detection
        if (message.type === "conflict") {
          if (onConflict) {
            onConflict(message as ConflictDetected);
          }
        }

        // Handle other message types (joined, pong, etc.)
        if (message.type === "joined") {
          console.log(`[Sync] Joined campaign with collaborators:`, message.collaborators);
        }
      };

      ws.onerror = (event) => {
        console.error("[Sync] WebSocket error:", event);
        setIsConnected(false);
      };

      ws.onclose = () => {
        console.log("[Sync] WebSocket closed, reconnecting in 3s");
        setIsConnected(false);
        // Attempt to reconnect after 3 seconds
        reconnectTimeoutRef.current = setTimeout(() => {
          connect();
        }, 3000);
      };

      wsRef.current = ws;
    } catch (error) {
      console.error("[Sync] Failed to connect:", error);
      setIsConnected(false);
    }
  }, [campaignId, dmName, onSyncChange, onConflict, syncQueuedMutations]);

  useEffect(() => {
    connect();

    return () => {
      if (reconnectTimeoutRef.current) {
        clearTimeout(reconnectTimeoutRef.current);
      }
      if (wsRef.current) {
        wsRef.current.close();
      }
    };
  }, [connect]);

  return { isConnected, isSyncing, pendingCount: offlineQueue.pendingCount };
}
