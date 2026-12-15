import React, { useMemo } from 'react';
import { formatDistanceToNow } from 'date-fns';

interface ActivityEntry {
  id: string;
  entity_id: string;
  entity_type: string;
  action: string;
  user_name: string;
  timestamp: string;
}

interface ActivityLogProps {
  activities: ActivityEntry[];
  onFilter?: (entityType: string) => void;
  filter?: string;
}

export function ActivityLog({ activities, onFilter, filter }: ActivityLogProps) {
  const filtered = useMemo(() => {
    if (!filter) return activities;
    return activities.filter((a) => a.entity_type === filter);
  }, [activities, filter]);

  const entityTypes = useMemo(() => {
    return Array.from(new Set(activities.map((a) => a.entity_type)));
  }, [activities]);

  const getActionLabel = (action: string) => {
    switch (action) {
      case 'create':
        return 'Created';
      case 'update':
        return 'Updated';
      case 'delete':
        return 'Deleted';
      default:
        return action;
    }
  };

  const getActionColor = (action: string) => {
    switch (action) {
      case 'create':
        return 'bg-green-50 border-l-green-500';
      case 'update':
        return 'bg-blue-50 border-l-blue-500';
      case 'delete':
        return 'bg-red-50 border-l-red-500';
      default:
        return 'bg-gray-50 border-l-gray-500';
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex items-center gap-2 flex-wrap">
        <span className="text-sm font-medium text-gray-700">Filter:</span>
        <button
          onClick={() => onFilter?.('')}
          className={`px-2 py-1 rounded text-sm font-medium transition-colors ${
            !filter
              ? 'bg-blue-500 text-white'
              : 'bg-gray-200 text-gray-800 hover:bg-gray-300'
          }`}
        >
          All ({activities.length})
        </button>
        {entityTypes.map((type) => {
          const count = activities.filter((a) => a.entity_type === type).length;
          return (
            <button
              key={type}
              onClick={() => onFilter?.(type)}
              className={`px-2 py-1 rounded text-sm font-medium transition-colors capitalize ${
                filter === type
                  ? 'bg-blue-500 text-white'
                  : 'bg-gray-200 text-gray-800 hover:bg-gray-300'
              }`}
            >
              {type} ({count})
            </button>
          );
        })}
      </div>

      <div className="space-y-2 max-h-96 overflow-y-auto">
        {filtered.length === 0 ? (
          <div className="text-center py-8 text-gray-500">
            No activities to show
          </div>
        ) : (
          filtered
            .sort((a, b) => new Date(b.timestamp).getTime() - new Date(a.timestamp).getTime())
            .map((activity) => (
              <div
                key={activity.id}
                className={`p-3 rounded border-l-4 ${getActionColor(activity.action)}`}
              >
                <div className="flex items-start justify-between">
                  <div className="flex-1">
                    <div className="text-sm font-medium text-gray-900">
                      {getActionLabel(activity.action)} {activity.entity_type}
                    </div>
                    <div className="text-xs text-gray-600 mt-1">
                      by <span className="font-medium">{activity.user_name}</span>
                    </div>
                  </div>
                  <div className="text-xs text-gray-500 ml-2 whitespace-nowrap">
                    {formatDistanceToNow(new Date(activity.timestamp), {
                      addSuffix: true,
                    })}
                  </div>
                </div>
              </div>
            ))
        )}
      </div>
    </div>
  );
}
