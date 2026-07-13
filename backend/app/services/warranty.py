from __future__ import annotations

WARRANTY_PRESETS: dict[str, dict[str, str]] = {
    "1d": {"vi": "1 ngày", "en": "1 day"},
    "3d": {"vi": "3 ngày", "en": "3 days"},
    "1w": {"vi": "1 tuần", "en": "1 week"},
    "2w": {"vi": "2 tuần", "en": "2 weeks"},
    "1m": {"vi": "1 tháng", "en": "1 month"},
    "refund": {"vi": "Bảo hành hoàn tiền", "en": "Money-back warranty"},
    "unused_days": {
        "vi": "Bảo hành theo số ngày chưa sử dụng",
        "en": "Warranty by unused days",
    },
    "custom": {"vi": "Tùy chỉnh", "en": "Custom"},
    "none": {"vi": "Không bảo hành", "en": "No warranty"},
}


def format_warranty_label(warranty_type: str, warranty_custom: str | None = None, lang: str = "vi") -> str:
    if warranty_type == "none":
        preset = WARRANTY_PRESETS["none"]
        return preset.get(lang) or preset["vi"]
    if warranty_type == "custom" and warranty_custom:
        return warranty_custom.strip()
    preset = WARRANTY_PRESETS.get(warranty_type or "1d", WARRANTY_PRESETS["1d"])
    return preset.get(lang) or preset["vi"]


def format_warranty_short(
    warranty_type: str,
    warranty_custom: str | None = None,
    lang: str = "vi",
    *,
    max_len: int = 14,
) -> str:
    label = format_warranty_label(warranty_type, warranty_custom, lang)
    shortcuts: dict[str, dict[str, str]] = {
        "vi": {
            "Không bảo hành": "Không BH",
            "Bảo hành hoàn tiền": "Hoàn tiền",
            "Bảo hành theo số ngày chưa sử dụng": "Theo ngày",
        },
        "en": {
            "No warranty": "No warranty",
            "Money-back warranty": "Refund",
            "Warranty by unused days": "By days",
        },
    }
    label = shortcuts.get(lang, {}).get(label, label)
    if len(label) <= max_len:
        return label
    return label[: max_len - 1].rstrip() + "…"
