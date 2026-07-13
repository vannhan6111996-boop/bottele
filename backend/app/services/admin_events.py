"""Backward-compatible aliases — use app.services.realtime instead."""

from app.services.realtime import CHANNEL, publish_sale_event

__all__ = ["CHANNEL", "publish_sale_event"]
