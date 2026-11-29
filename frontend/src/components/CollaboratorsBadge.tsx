import { Collaborator } from '../hooks/useMultiplayer';

interface CollaboratorsBadgeProps {
  collaborators: Collaborator[];
  connected: boolean;
  clientId?: string | null;
}

/**
 * Displays active collaborators in a campaign.
 * Shows who else is viewing/editing the campaign in real-time.
 */
export default function CollaboratorsBadge({
  collaborators,
  connected,
  clientId,
}: CollaboratorsBadgeProps) {
  if (!connected || collaborators.length === 0) {
    return null;
  }

  // Filter out self
  const otherCollaborators = collaborators.filter((c) => c.client_id !== clientId);

  if (otherCollaborators.length === 0) {
    return null;
  }

  return (
    <div className="inline-flex items-center gap-1 px-2 py-1 bg-blue-50 border border-blue-200 rounded-full text-sm text-blue-700">
      <span className="inline-block w-2 h-2 bg-blue-500 rounded-full animate-pulse" />
      <span className="font-medium">{otherCollaborators.length}</span>
      <span>viewing:</span>
      <span className="text-blue-600">
        {otherCollaborators.map((c) => c.dm_name).join(', ')}
      </span>
    </div>
  );
}
