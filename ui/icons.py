"""Simple line icons (original, drawn for this project) as badge images for HTML sections."""
from __future__ import annotations

import base64

# Each icon is drawn in a 48 x 48 box with rounded strokes.
_PATHS = {
    "document": '<path d="M14 8h14l8 8v24H14z"/><path d="M28 8v8h8"/><path d="M19 24h12M19 30h12M19 36h7"/>',
    "checklist": '<path d="M10 14l3 3 5-6"/><path d="M10 26l3 3 5-6"/><path d="M10 38l3 3 5-6" transform="translate(0 -4)"/><path d="M24 14h14M24 26h14M24 34h14"/>',
    "search": '<circle cx="21" cy="21" r="10"/><path d="M29 29l11 11"/>',
    "ranking": '<path d="M8 40V28h8v12M20 40V16h8v24M32 40V22h8v18"/><path d="M24 8l1.8 3.6 4 .6-2.9 2.8.7 4L24 17l-3.6 2 .7-4-2.9-2.8 4-.6z" transform="translate(0 -3)"/>',
    "calendar": '<rect x="8" y="12" width="32" height="28" rx="4"/><path d="M8 21h32M16 8v8M32 8v8"/><path d="M16 28h4M24 28h4M16 34h4"/>',
    "chart": '<path d="M8 40h32"/><path d="M12 40V26M22 40V14M32 40V22M42 40V30" transform="translate(-2 0)"/>',
    "clock": '<circle cx="24" cy="24" r="16"/><path d="M24 14v10l7 4"/>',
    "balance": '<path d="M24 8v30M14 40h20M10 14h28"/><path d="M10 14l-5 12h10zM38 14l-5 12h10z"/><path d="M5 26a5 3 0 0 0 10 0M33 26a5 3 0 0 0 10 0"/>',
    "calendar_x": '<rect x="8" y="12" width="32" height="28" rx="4"/><path d="M8 21h32M16 8v8M32 8v8"/><path d="M19 27l10 9M29 27l-10 9"/>',
    "factcheck": '<path d="M12 8h18l8 8v24H12z"/><path d="M18 27l4 4 8-9"/>',
    "shield": '<path d="M24 6l15 6v11c0 9-6 16-15 19C15 39 9 32 9 23V12z"/><path d="M17 24l5 5 9-10"/>',
    "person": '<circle cx="24" cy="16" r="7"/><path d="M10 40c1-8 7-12 14-12s13 4 14 12"/>',
    "group": '<circle cx="24" cy="17" r="6"/><circle cx="11" cy="21" r="4.5"/><circle cx="37" cy="21" r="4.5"/><path d="M14 40c1-7 5-11 10-11s9 4 10 11M3 38c0-5 3-8 8-8M45 38c0-5-3-8-8-8"/>',
    "work": '<rect x="7" y="15" width="34" height="23" rx="4"/><path d="M18 15v-4a2 2 0 0 1 2-2h8a2 2 0 0 1 2 2v4M7 26h34"/>',
    "upload": '<path d="M24 32V10M15 19l9-9 9 9"/><path d="M9 32v6h30v-6"/>',
    "hub": '<circle cx="24" cy="24" r="5"/><circle cx="9" cy="12" r="4"/><circle cx="39" cy="12" r="4"/><circle cx="9" cy="37" r="4"/><circle cx="39" cy="37" r="4"/><path d="M12 14l8 7M36 14l-8 7M12 35l8-7M36 35l-8-7"/>',
    "lock": '<rect x="10" y="21" width="28" height="19" rx="4"/><path d="M16 21v-5a8 8 0 0 1 16 0v5M24 29v5"/>',
    "bolt": '<path d="M26 6L12 27h11l-2 15 15-22H25z"/>',
    "eye": '<path d="M4 24c5-9 12-14 20-14s15 5 20 14c-5 9-12 14-20 14S9 33 4 24z"/><circle cx="24" cy="24" r="6"/>',
    "check": '<circle cx="24" cy="24" r="16"/><path d="M16 24l6 6 11-12"/>',
}


def icon_uri(name: str, size: int = 72, bg: str = "#DCE8E1", fg: str = "#315B52", accent: str = "#D49A48") -> str:
    inner = _PATHS[name]
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 72 72" width="{size}" height="{size}">'
           f'<circle cx="36" cy="36" r="36" fill="{bg}"/><circle cx="55" cy="17" r="6" fill="{accent}"/>'
           f'<g transform="translate(12 12)" fill="none" stroke="{fg}" stroke-width="3" stroke-linecap="round" stroke-linejoin="round">{inner}</g></svg>')
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()


def icon_img(name: str, size: int = 72, **kw) -> str:
    return f'<img src="{icon_uri(name, size, **kw)}" width="{size}" height="{size}" alt="" style="display:block"/>'
