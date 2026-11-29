import { useEffect, useRef, useState, useCallback } from 'react';

export interface Collaborator {
  client_id: string;
  dm_name: string;
  connected_at: string;
}

export interface UseMultiplayerOptions {
  campaignId: string;
  dmName?: string;
  onEvent?: (event: any) => void;
  onCollaboratorsChange?: (collaborators: Collaborator[]) => void;
}

/**
 * React hook for real-time multiplayer campaign synchronization.
 * Connects via WebSocket and broadcasts/receives campaign updates.
 */
export function useMultiplayer({
  campaignId,
  dmName = 'Anonymous',
  onEvent,
  onCollaboratorsChange,
}: UseMultiplayerOptions) {
  const ws = useRef<WebSocket | null>(null);
  const [connected, setConnected] = useState(false);
  const [collaborators, setCollaborators] = useState<Collaborator[]>([]);
  const [clientId, setClientId] = useState<string | null>(null);

  useEffect(() => {
    // Build WebSocket URL from current location
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const host = window.location.host;
    const wsUrl = `${protocol}//${host}/api/multiplayer/ws/campaigns/${campaignId}?dm_name=${encodeURIComponent(dmName)}`;

    const socket = new WebSocket(wsUrl);

    socket.onopen = () => {
      setConnected(true);
    };

    socket.onmessage = (event) => {
      const message = JSON.parse(event.data);

      if (message.type === 'joined') {
        // Received join confirmation with client ID and current collaborators
        setClientId(message.client_id);
        setCollaborators(message.collaborators);
        onCollaboratorsChange?.(message.collaborators);
      } else if (message.type === 'collaborator_joined') {
        // Another collaborator joined
        onEvent?.(message);
      } else if (message.type === 'collaborator_left') {
        // A collaborator left
        onEvent?.(message);
      } else {
        // Broadcast event (NPC/location/faction update)
        onEvent?.(message);
      }
    };

    socket.onerror = (error) => {
      console.error('WebSocket error:', error);
      setConnected(false);
    };

    socket.onclose = () => {
      setConnected(false);
      setClientId(null);
      setCollaborators([]);
    };

    ws.current = socket;

    return () => {
      if (ws.current?.readyState === WebSocket.OPEN) {
        ws.current.close();
      }
    };
  }, [campaignId, dmName, onEvent, onCollaboratorsChange]);

  const broadcastEvent = useCallback(
    (eventType: string, data: any) => {
      if (ws.current?.readyState === WebSocket.OPEN) {
        ws.current.send(
          JSON.stringify({
            type: 'event',
            event_type: eventType,
            data,
          })
        );
      }
    },
    []
  );

  const sendPing = useCallback(() => {
    if (ws.current?.readyState === WebSocket.OPEN) {
      ws.current.send(JSON.stringify({ type: 'ping' }));
    }
  }, []);

  return {
    connected,
    clientId,
    collaborators,
    broadcastEvent,
    sendPing,
  };
}
