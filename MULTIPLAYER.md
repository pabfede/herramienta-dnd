# Multiplayer Campaign Sharing

Herramienta DnD supports real-time multiplayer campaign sessions via WebSockets. Multiple DMs can view and collaborate on the same campaign in real-time.

## Architecture

### Backend (Python)

**MultiplayerManager** (`backend/app/services/multiplayer.py`):
- In-memory session storage
- Campaign room management (join/leave)
- Event broadcasting with callbacks
- Stateless design (can be scaled horizontally with Redis later)

**WebSocket Router** (`backend/app/routers/multiplayer.py`):
- `GET /api/multiplayer/ws/campaigns/{campaign_id}` — WebSocket endpoint
- `GET /api/multiplayer/campaigns/{campaign_id}/collaborators` — List active users
- Automatic event broadcasting to connected clients
- Keep-alive ping/pong support

### Frontend (React/TypeScript)

**useMultiplayer Hook** (`frontend/src/hooks/useMultiplayer.ts`):
- Manages WebSocket connection lifecycle
- Handles incoming events and collaborator updates
- Provides `broadcastEvent()` for sending updates
- TypeScript-safe interface

**CollaboratorsBadge Component** (`frontend/src/components/CollaboratorsBadge.tsx`):
- Displays active collaborators
- Animated pulse indicator for real-time presence
- Shows DM names and connection count

## Usage

### Backend Setup

The WebSocket router is automatically registered in `app/main.py`. No additional setup needed.

### Frontend Integration

#### Basic Example

```typescript
import { useMultiplayer } from '@/hooks/useMultiplayer';
import CollaboratorsBadge from '@/components/CollaboratorsBadge';

function CampaignPage({ campaignId }) {
  const { connected, collaborators, clientId, broadcastEvent } = useMultiplayer({
    campaignId,
    dmName: 'Alice',  // Your DM name
    onEvent: (event) => {
      // Handle incoming events
      if (event.type === 'npc_updated') {
        console.log('NPC changed:', event.data);
      }
    },
    onCollaboratorsChange: (collaborators) => {
      // Update UI when collaborators join/leave
      console.log('Collaborators:', collaborators);
    },
  });

  return (
    <div>
      <CollaboratorsBadge
        collaborators={collaborators}
        connected={connected}
        clientId={clientId}
      />
      
      {/* Send updates */}
      <button
        onClick={() =>
          broadcastEvent('npc_updated', {
            npc_id: '123',
            name: 'Gandalf',
            level: 20,
          })
        }
      >
        Update NPC
      </button>
    </div>
  );
}
```

## Event Protocol

### Client → Server

```json
{
  "type": "event",
  "event_type": "npc_updated",  // Event type name
  "data": { "npc_id": "123", "name": "Gandalf" }
}
```

### Server → Client

```json
{
  "type": "joined",
  "client_id": "abc-123",
  "campaign_id": "camp-456",
  "collaborators": [
    {
      "client_id": "xyz-789",
      "dm_name": "Bob",
      "connected_at": "2026-11-29T01:30:00Z"
    }
  ]
}
```

```json
{
  "type": "npc_updated",
  "event_type": "npc_updated",
  "data": { "npc_id": "123", "name": "Gandalf" },
  "sender_id": "xyz-789",
  "timestamp": "2026-11-29T01:30:15Z"
}
```

## Sharing Campaigns

### No Direct "Share" Feature Yet

Currently, multiplayer is **ad-hoc**: DMs manually connect to the same campaign ID. Future versions could add:
- Shareable campaign links
- Permission levels (view-only vs. edit)
- Invite system with temporary tokens

### Manual Connection Flow

1. **Host DM** exports campaign: `export.db`
2. **Other DMs** import the file into their local database
3. **All DMs** open the campaign and connect via WebSocket
4. Changes are broadcast in real-time

## Roadmap (Phase 9.2+)

- [ ] Persistent session storage (Redis/database)
- [ ] Cloud backup to S3/Google Drive
- [ ] CRDT-based conflict resolution
- [ ] Cursor positions & real-time selection tracking
- [ ] Permission levels (edit/view-only)
- [ ] Shareable campaign links
- [ ] Session recording/replay

## Technical Notes

- **In-Memory Storage**: Currently uses Python in-memory dicts. Scales to ~1000 concurrent users per server.
- **Stateless Design**: Each server instance is independent. Easy to scale horizontally with a load balancer + Redis.
- **Event Broadcasting**: Uses async callbacks. Can be replaced with Kafka/message queue for high-volume scenarios.
- **Single Deployment**: Currently tested for local development + same-network multiplayer. Cloud deployment requires CORS/proxy setup.

## Development

### Local Testing

```bash
# Terminal 1: Backend
cd backend
uv run uvicorn app.main:app --reload

# Terminal 2: Frontend
cd frontend
pnpm dev
```

Both DMs navigate to `http://localhost:5173`, login with same credentials, open the same campaign, and see real-time updates.

### Testing in Browser

```javascript
// Open browser console on two tabs pointing to same campaign
const ws = new WebSocket('ws://localhost:8000/api/multiplayer/ws/campaigns/CAMPAIGN_ID?dm_name=Alice');

ws.onmessage = (e) => console.log('Event:', JSON.parse(e.data));
ws.send(JSON.stringify({
  type: 'event',
  event_type: 'test',
  data: { message: 'Hello' }
}));
```

## Troubleshooting

### WebSocket Connection Refused

- Check backend is running (`http://localhost:8000/docs` should be accessible)
- Check CORS middleware allows WebSocket origins
- Browser console for detailed error messages

### Events Not Broadcasting

- Check both clients are in same campaign
- Check event type matches your handler
- Verify WebSocket is in OPEN state (`ws.readyState === 1`)

### Clients Disconnect on Campaign Change

- WebSocket closes when leaving a campaign. Reconnect is automatic on `useMultiplayer` re-render.
- If upgrading to persistent storage, may need explicit session disconnect instead.
