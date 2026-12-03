"""
Feedback persistence store (/data/feedback.json) and transparent validity boost lookup.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from backend.config import DATA_DIR, get_ranking_config
from backend.models import FeedbackRequest


class FeedbackStore:
    """Stores TSR feedback events to data/feedback.json and computes per-item boosts."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path or (DATA_DIR / "feedback.json")
        self._ensure_file()

    def _ensure_file(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self.path.write_text(json.dumps({"events": []}, indent=2), encoding="utf-8")

    def _read(self) -> dict[str, Any]:
        self._ensure_file()
        with self.path.open("r", encoding="utf-8") as fh:
            return json.load(fh)

    def _write(self, data: dict[str, Any]) -> None:
        with self.path.open("w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2)

    def record(self, req: FeedbackRequest) -> dict[str, Any]:
        """Append a TSR feedback event to feedback.json and return the saved event."""
        data = self._read()
        event = {
            "id": f"FB-{len(data.get('events', [])) + 1:04d}",
            "ticket_id": req.ticket_id,
            "item_id": req.item_id,
            "action": req.action,
            "query_text": req.query_text,
            "component": req.component,
            "notes": req.notes,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        data.setdefault("events", []).append(event)
        self._write(data)
        return event

    def list_events(self) -> list[dict[str, Any]]:
        return list(self._read().get("events", []))

    def get_validity_boost(self, item_id: str, component: str = "") -> float:
        """
        Compute a transparent, capped validity boost for an item based on historical
        TSR 'confirmed_fix' and 'helpful' actions (optionally scoped by component).
        """
        cfg = get_ranking_config()["guardrails"]
        per_vote = float(cfg.get("feedback_confirmed_boost_per_vote", 0.05))
        max_boost = float(cfg.get("feedback_max_boost", 0.15))

        events = self.list_events()
        score = 0.0
        for ev in events:
            if ev.get("item_id") != item_id:
                continue
            # If component is recorded on feedback, boost strongest on matching component
            ev_comp = (ev.get("component") or "").lower()
            comp_mult = 1.0 if (not ev_comp or not component or ev_comp == component.lower()) else 0.5
            if ev.get("action") == "confirmed_fix":
                score += per_vote * comp_mult
            elif ev.get("action") == "helpful":
                score += (per_vote * 0.5) * comp_mult
        return round(min(max_boost, score), 4)
