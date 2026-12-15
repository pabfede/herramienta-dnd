/**
 * Modal for resolving conflicts between local and remote entity versions.
 * Shows both versions and lets user choose or manually merge.
 */

import { useState } from "react";
import { Card } from "./ui/card";
import { Button } from "./ui/button";

export interface Conflict {
  entityId: string;
  entityType: string;
  localVersion: {
    name: string;
    description?: string;
  };
  remoteVersion: {
    name: string;
    description?: string;
  };
}

interface ConflictModalProps {
  conflict: Conflict | null;
  onResolve: (resolution: "local" | "remote" | "manual", merged?: Record<string, unknown>) => void;
  onClose: () => void;
}

export function ConflictModal({ conflict, onResolve, onClose }: ConflictModalProps) {
  const [mergeMode, setMergeMode] = useState(false);
  const [merged, setMerged] = useState<Record<string, unknown>>({});

  if (!conflict) return null;

  const handleResolve = (resolution: "local" | "remote") => {
    onResolve(resolution);
    onClose();
  };

  const handleMerge = () => {
    onResolve("manual", merged);
    onClose();
  };

  return (
    <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
      <Card className="w-full max-w-2xl p-6 max-h-[80vh] overflow-y-auto">
        <h2 className="text-xl font-bold mb-4 flex items-center gap-2">
          <span>⚠️</span> Conflict Detected
        </h2>

        <p className="text-sm text-gray-600 mb-4">
          Both local and remote versions of this {conflict.entityType} have been modified.
          Choose how to resolve the conflict:
        </p>

        {!mergeMode ? (
          <div className="space-y-4">
            {/* Local Version */}
            <div className="border-2 border-blue-200 rounded p-4 bg-blue-50">
              <h3 className="font-semibold text-blue-900 mb-2">Your Version (Local)</h3>
              <div>
                <p className="font-medium">{conflict.localVersion.name}</p>
                {conflict.localVersion.description && (
                  <p className="text-sm text-gray-700 mt-1">{conflict.localVersion.description}</p>
                )}
              </div>
            </div>

            {/* Remote Version */}
            <div className="border-2 border-red-200 rounded p-4 bg-red-50">
              <h3 className="font-semibold text-red-900 mb-2">Server Version (Remote)</h3>
              <div>
                <p className="font-medium">{conflict.remoteVersion.name}</p>
                {conflict.remoteVersion.description && (
                  <p className="text-sm text-gray-700 mt-1">{conflict.remoteVersion.description}</p>
                )}
              </div>
            </div>

            {/* Resolution Options */}
            <div className="flex gap-2 justify-end">
              <Button
                variant="outline"
                onClick={() => handleResolve("local")}
              >
                Keep Local
              </Button>
              <Button
                variant="outline"
                onClick={() => handleResolve("remote")}
              >
                Use Server Version
              </Button>
              <Button
                onClick={() => setMergeMode(true)}
              >
                Manual Merge
              </Button>
            </div>
          </div>
        ) : (
          /* Manual Merge Mode */
          <div className="space-y-4">
            <div>
              <label className="block text-sm font-medium mb-1">Name</label>
              <input
                type="text"
                className="w-full border rounded px-2 py-1"
                defaultValue={conflict.localVersion.name}
                onChange={(e) => setMerged({ ...merged, name: e.target.value })}
                placeholder={conflict.localVersion.name}
              />
            </div>

            <div>
              <label className="block text-sm font-medium mb-1">Description</label>
              <textarea
                className="w-full border rounded px-2 py-1 h-24"
                defaultValue={conflict.localVersion.description}
                onChange={(e) => setMerged({ ...merged, description: e.target.value })}
                placeholder={conflict.localVersion.description}
              />
            </div>

            <div className="flex gap-2 justify-end">
              <Button
                variant="outline"
                onClick={() => setMergeMode(false)}
              >
                Back
              </Button>
              <Button onClick={handleMerge}>
                Save Merged Version
              </Button>
            </div>
          </div>
        )}
      </Card>
    </div>
  );
}
