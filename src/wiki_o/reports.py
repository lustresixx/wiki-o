from __future__ import annotations

from collections import Counter

from wiki_o.models import PageProfile, RouteEntry


def render_quality_report(profiles: list[PageProfile], routes: list[RouteEntry]) -> str:
    needs_review = [profile for profile in profiles if profile.needs_review]
    weak_pages = [profile for profile in profiles if profile.confidence == "low" or not profile.keywords]
    type_counts = Counter(profile.suggested_type for profile in profiles)

    lines = ["# Wiki Quality Report", "", "## Summary", ""]
    lines.append(f"- Source pages: {len(profiles)}")
    lines.append(f"- Routes generated: {len(routes)}")
    lines.append(f"- Needs review: {len(needs_review)}")
    lines.append(f"- Weak pages: {len(weak_pages)}")
    lines.extend(["", "## Page Types", ""])
    if type_counts:
        for page_type, count in sorted(type_counts.items()):
            lines.append(f"- {page_type}: {count}")
    else:
        lines.append("No pages parsed.")

    lines.extend(["", "## Needs Review", ""])
    if needs_review:
        for profile in sorted(needs_review, key=lambda item: item.source_path):
            lines.append(f"- `{profile.source_path}`: {profile.title} ({profile.suggested_type}, {profile.confidence})")
    else:
        lines.append("No pages require review.")

    lines.extend(["", "## Weak Pages", ""])
    if weak_pages:
        for profile in sorted(weak_pages, key=lambda item: item.source_path):
            lines.append(f"- `{profile.source_path}`: {profile.title} (keywords={len(profile.keywords)}, confidence={profile.confidence})")
    else:
        lines.append("No weak pages detected by MVP rules.")
    return "\n".join(lines).rstrip() + "\n"
