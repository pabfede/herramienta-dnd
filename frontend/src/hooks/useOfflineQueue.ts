/**
 * Offline mutation queue using localStorage.
 * Queues mutations while offline, syncs on reconnect.
 */

import { useCallback, useEffect, useState } from "react";

export interface QueuedMutation {
  id: string;
  entityType: string;
  entityId: string;
  action: "create" | "update" | "delete";
  entity: Record<string, unknown>;
  timestamp: number;
  synced: boolean;
}

const QUEUE_STORAGE_KEY = "dnd_offline_queue";

export function useOfflineQueue() {
  const [queue, setQueue] = useState<QueuedMutation[]>([]);
  const [pendingCount, setPendingCount] = useState(0);

  // Load queue from localStorage on mount
  useEffect(() => {
    const stored = localStorage.getItem(QUEUE_STORAGE_KEY);
    if (stored) {
      try {
        const parsed = JSON.parse(stored);
        setQueue(parsed);
        setPendingCount(parsed.filter((m: QueuedMutation) => !m.synced).length);
      } catch (e) {
        console.error("Failed to load offline queue:", e);
      }
    }
  }, []);

  // Persist queue to localStorage whenever it changes
  useEffect(() => {
    localStorage.setItem(QUEUE_STORAGE_KEY, JSON.stringify(queue));
    setPendingCount(queue.filter((m) => !m.synced).length);
  }, [queue]);

  const addMutation = useCallback(
    (
      entityType: string,
      entityId: string,
      action: "create" | "update" | "delete",
      entity: Record<string, unknown>
    ) => {
      const mutation: QueuedMutation = {
        id: `${Date.now()}-${Math.random()}`,
        entityType,
        entityId,
        action,
        entity,
        timestamp: Date.now(),
        synced: false,
      };
      setQueue((prev) => [...prev, mutation]);
      return mutation.id;
    },
    []
  );

  const markSynced = useCallback((mutationId: string) => {
    setQueue((prev) =>
      prev.map((m) => (m.id === mutationId ? { ...m, synced: true } : m))
    );
  }, []);

  const markAllSynced = useCallback(() => {
    setQueue((prev) => prev.map((m) => ({ ...m, synced: true })));
  }, []);

  const clearQueue = useCallback(() => {
    setQueue([]);
    localStorage.removeItem(QUEUE_STORAGE_KEY);
  }, []);

  const getUnsyncedMutations = useCallback(() => {
    return queue.filter((m) => !m.synced);
  }, [queue]);

  return {
    queue,
    pendingCount,
    addMutation,
    markSynced,
    markAllSynced,
    clearQueue,
    getUnsyncedMutations,
  };
}
