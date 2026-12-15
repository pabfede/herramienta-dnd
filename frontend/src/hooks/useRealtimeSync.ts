import { useEffect, useCallback, useRef } from "react";

export interface SyncChange {
  type: "sync_change";
  entity_id: string;
  entity_type: string;
  action: "create" | "update" | "delete";
  version?: number;
  timestamp: string;
}

/**
 * Hook for real-time WebSocket sync.
 * Connects to the campaign WebSocket and listens for entity changes.
 * Triggers callbacks when changes are received.
 */
export function useRealtimeSync(
  campaignId: string | null,
  dmName: string = "Anonymous",
  onSyncChange?: (change: SyncChange) => void,
) {
  const wsRef = useRef<WebSocket | null>(null);
  const reconnectTimeoutRef = useRef<NodeJS.Timeout>();

  const connect = useCallback(() => {
    if (!campaignId) return;

    const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
    const url = `${protocol}//${window.location.host}/api/multiplayer/ws/campaigns/${campaignId}?dm_name=${encodeURIComponent(dmName)}`;

    try {
      const ws = new WebSocket(url);

      ws.onopen = () => {
        console.log(`[Sync] Connected to campaign ${campaignId}`);
      };

      ws.onmessage = (event) => {
        const message = JSON.parse(event.data);

        // Handle sync_change messages
        if (message.type === "sync_change" && onSyncChange) {
          onSyncChange(message);
        }

        // Handle other message types (joined, pong, etc.)
        if (message.type === "joined") {
          console.log(`[Sync] Joined campaign with collaborators:`, message.collaborators);
        }
      };

      ws.onerror = (event) => {
        console.error("[Sync] WebSocket error:", event);
      };

      ws.onclose = () => {
        console.log("[Sync] WebSocket closed, reconnecting in 3s");
        // Attempt to reconnect after 3 seconds
        reconnectTimeoutRef.current = setTimeout(() => {
          connect();
        }, 3000);
      };

      wsRef.current = ws;
    } catch (error) {
      console.error("[Sync] Failed to connect:", error);
    }
  }, [campaignId, dmName, onSyncChange]);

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

  const isConnected = wsRef.current?.readyState === WebSocket.OPEN;

  return { isConnected };
}
