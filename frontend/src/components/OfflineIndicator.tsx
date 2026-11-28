import { useOnline } from "@/hooks/useOnline";

export function OfflineIndicator() {
  const isOnline = useOnline();

  if (isOnline) {
    return null;
  }

  return (
    <div className="fixed top-0 left-0 right-0 bg-yellow-600 text-white px-4 py-2 text-center text-sm font-medium z-50">
      🔌 Offline Mode — Viewing cached data (read-only)
    </div>
  );
}
