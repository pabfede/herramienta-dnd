import React from 'react';

interface ConflictBadgeProps {
  count: number;
  onClick?: () => void;
  className?: string;
}

export function ConflictBadge({ count, onClick, className = '' }: ConflictBadgeProps) {
  if (count === 0) {
    return null;
  }

  return (
    <button
      onClick={onClick}
      className={`flex items-center gap-1 px-2 py-1 rounded bg-yellow-100 text-yellow-800 hover:bg-yellow-200 transition-colors ${className}`}
      title={`${count} unresolved conflict${count !== 1 ? 's' : ''}`}
    >
      <span className="text-lg">⚠️</span>
      <span className="font-medium">Conflict ({count})</span>
    </button>
  );
}
