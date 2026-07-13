"""Định dạng dòng tin Telegram bot — label:value, không căn cột bằng space (emoji lệch)."""

from __future__ import annotations


def bot_field(icon: str, label: str, value: str) -> str:
    icon = icon.strip()
    label = label.strip()
    value = value.strip()
    if icon:
        return f"{icon} <b>{label}:</b> {value}"
    return f"<b>{label}:</b> {value}"
