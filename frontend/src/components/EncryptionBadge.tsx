interface EncryptionBadgeProps {
  encrypted: boolean;
  compact?: boolean;
}

export function EncryptionBadge({ encrypted, compact = false }: EncryptionBadgeProps) {
  if (!encrypted) return null;

  return (
    <span
      className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-amber-100 border border-amber-300 text-amber-800 ${
        compact ? "text-xs" : "text-sm"
      } font-medium`}
      title="This field is encrypted"
    >
      <span>🔒</span>
      {!compact && <span>Encrypted</span>}
    </span>
  );
}
