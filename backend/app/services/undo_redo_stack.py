"""
Session-scoped undo/redo stack for user operations.
Tracks operations per user session to enable undo/redo.
Not persistent across server restarts (session-only, as per Phase 9.7).
"""

from typing import Optional


class UndoRedoStack:
    """Session-scoped stack for tracking undo/redo operations."""

    def __init__(self):
        self.undo_stack: list[dict] = []  # Operations that can be undone
        self.redo_stack: list[dict] = []  # Operations that can be redone

    def push_operation(self, operation: dict) -> None:
        """Push operation onto undo stack. Clears redo stack."""
        self.undo_stack.append(operation)
        self.redo_stack.clear()  # Clear redo when new operation occurs

    def undo(self, count: int = 1) -> list[dict]:
        """Pop N operations from undo stack and push to redo stack."""
        undone = []
        for _ in range(min(count, len(self.undo_stack))):
            op = self.undo_stack.pop()
            self.redo_stack.append(op)
            undone.append(op)
        return list(reversed(undone))  # Return in reverse order (most recent first)

    def redo(self, count: int = 1) -> list[dict]:
        """Pop N operations from redo stack and push to undo stack."""
        redone = []
        for _ in range(min(count, len(self.redo_stack))):
            op = self.redo_stack.pop()
            self.undo_stack.append(op)
            redone.append(op)
        return list(reversed(redone))

    def can_undo(self) -> bool:
        return len(self.undo_stack) > 0

    def can_redo(self) -> bool:
        return len(self.redo_stack) > 0

    def undo_count(self) -> int:
        return len(self.undo_stack)

    def redo_count(self) -> int:
        return len(self.redo_stack)


# Global session storage (in production, use session middleware or WebSocket handler)
_session_stacks: dict[str, UndoRedoStack] = {}


def get_stack_for_session(session_id: str) -> UndoRedoStack:
    """Get or create undo/redo stack for a session."""
    if session_id not in _session_stacks:
        _session_stacks[session_id] = UndoRedoStack()
    return _session_stacks[session_id]


def clear_stack_for_session(session_id: str) -> None:
    """Clear undo/redo stack for a session (e.g., on logout)."""
    _session_stacks.pop(session_id, None)
