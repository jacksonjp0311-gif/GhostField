from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta

from ghostfield.models import EntityStatus, QueryResponse, TransitionType
from ghostfield.storage import Store


class QueryEngine:
    """Evidence-first natural-language query layer.

    The initial implementation is deterministic and local. It maps common questions
    to structured database queries and returns evidence-linked answers. A language
    model may later paraphrase these results, but should not invent world state.
    """

    def __init__(self, store: Store):
        self.store = store

    def ask(self, question: str) -> QueryResponse:
        normalized = " ".join(question.lower().strip().split())
        if not normalized:
            return QueryResponse(answer="Ask a question about the observed scene.", confidence=1.0)

        if any(token in normalized for token in ("what happened", "recent", "timeline", "changed")):
            since = self._infer_since(normalized)
            events = self.store.list_transitions(limit=20, since=since)
            if not events:
                return QueryResponse(
                    answer="No matching state transitions are recorded in that time window.",
                    evidence=[],
                    confidence=0.95,
                )
            ordered = list(reversed(events))
            lines = [f"{event.timestamp.astimezone().strftime('%H:%M:%S')} — {event.summary}" for event in ordered]
            return QueryResponse(
                answer="Observed transitions:\n" + "\n".join(lines),
                evidence=events,
                confidence=min(event.confidence for event in events),
            )

        if any(token in normalized for token in ("missing", "disappeared", "gone")):
            entities = self.store.list_entities(status=EntityStatus.MISSING, limit=20)
            events = self.store.list_transitions(limit=20, event_type=TransitionType.DISAPPEARED)
            if not entities and not events:
                return QueryResponse(
                    answer="No entities are currently marked missing.", evidence=[], confidence=0.95
                )
            names = [f"{item.label} ({item.id}), last seen in {item.zone or 'an unassigned zone'}" for item in entities]
            if not names:
                names = [event.summary for event in events]
            return QueryResponse(
                answer="Currently missing or recently disappeared:\n" + "\n".join(names),
                evidence=events,
                confidence=min([event.confidence for event in events] or [0.7]),
            )

        where_match = re.search(r"where (?:is|was|did i leave) (?:the |my )?(.+?)[?]?$", normalized)
        if where_match:
            term = where_match.group(1).strip()
            entities = self.store.search_entities(term, limit=8)
            if not entities:
                return QueryResponse(
                    answer=f"I have no entity matching ‘{term}’. The base motion detector does not assign semantic names; use the synthetic demo or a detector plugin for named objects.",
                    confidence=0.85,
                )
            entity = entities[0]
            history = self.store.entity_history(entity.id, limit=10)
            state = "currently visible" if entity.status == EntityStatus.ACTIVE else "not currently visible"
            answer = (
                f"{entity.label} ({entity.id}) is {state}. Its last recorded zone is "
                f"{entity.zone or 'unassigned'}, last observed at "
                f"{entity.last_seen.astimezone().strftime('%Y-%m-%d %H:%M:%S %Z')}."
            )
            return QueryResponse(answer=answer, evidence=history, confidence=entity.confidence)

        if "how many" in normalized or "count" in normalized:
            counts = self.store.counts()
            return QueryResponse(
                answer=(
                    f"Ghostfield knows {counts['entities']} entities, currently sees "
                    f"{counts['active_entities']}, and has recorded {counts['events']} transitions."
                ),
                confidence=1.0,
            )

        entities = self.store.search_entities(normalized, limit=5)
        if entities:
            entity = entities[0]
            history = self.store.entity_history(entity.id, limit=10)
            return QueryResponse(
                answer=(
                    f"Best match: {entity.label} ({entity.id}), status {entity.status.value}, "
                    f"zone {entity.zone or 'unassigned'}, confidence {entity.confidence:.2f}."
                ),
                evidence=history,
                confidence=entity.confidence,
            )

        events = self.store.list_transitions(limit=8)
        return QueryResponse(
            answer=(
                "I could not map that question to a known entity or query. Try “what happened?”, "
                "“what is missing?”, “where is the blue-drive?”, or “how many entities?”."
            ),
            evidence=events[:3],
            confidence=0.4,
        )

    @staticmethod
    def _infer_since(question: str) -> datetime | None:
        now = datetime.now(UTC)
        if "overnight" in question:
            return now - timedelta(hours=12)
        if "today" in question:
            return now.replace(hour=0, minute=0, second=0, microsecond=0)
        if "hour" in question:
            return now - timedelta(hours=1)
        return None
