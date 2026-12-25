from collections import defaultdict, deque
import threading


class ConversationMemory:
    """Bounded in-memory session history used only for follow-up query rewriting."""

    def __init__(self, max_turns: int = 6):
        self.max_turns = max_turns
        self._sessions: dict[str, deque[dict[str, str]]] = defaultdict(
            lambda: deque(maxlen=self.max_turns)
        )
        self._lock = threading.Lock()

    def add_turn(self, conversation_id: str, question: str, answer: str) -> None:
        with self._lock:
            self._sessions[conversation_id].append(
                {"question": question.strip(), "answer": answer.strip()}
            )

    def get_history(self, conversation_id: str) -> list[dict[str, str]]:
        with self._lock:
            return list(self._sessions.get(conversation_id, ()))

    def clear(self, conversation_id: str) -> None:
        with self._lock:
            self._sessions.pop(conversation_id, None)
