import React from 'react';
import { formatDistanceToNow } from 'date-fns';

interface User {
  user_id: string;
  user_name: string;
  color: string;
  is_idle: boolean;
}

interface PresenceIndicatorProps {
  users: User[];
}

export function PresenceIndicator({ users }: PresenceIndicatorProps) {
  if (users.length === 0) {
    return (
      <div className="text-xs text-gray-500">No active users</div>
    );
  }

  return (
    <div className="flex items-center gap-2">
      <span className="text-xs text-gray-600">Active:</span>
      <div className="flex gap-1 flex-wrap">
        {users.map((user) => (
          <div
            key={user.user_id}
            className={`flex items-center gap-1 px-2 py-1 rounded-full text-xs ${
              user.is_idle ? 'opacity-60' : 'opacity-100'
            }`}
            style={{
              backgroundColor: `${user.color}20`,
              borderLeft: `2px solid ${user.color}`,
            }}
            title={user.is_idle ? 'Idle (5+ min)' : 'Active'}
          >
            <span
              className="w-2 h-2 rounded-full"
              style={{ backgroundColor: user.color }}
            />
            <span className="font-medium">{user.user_name}</span>
            {user.is_idle && <span className="text-gray-400">idle</span>}
          </div>
        ))}
      </div>
    </div>
  );
}
