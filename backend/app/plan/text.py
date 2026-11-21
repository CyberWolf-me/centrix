"""The plan as plain Markdown: what the agent reads, and what a text export contains."""

from __future__ import annotations


def _table(columns: list[str], rows: list[list[str]]) -> str:
    def line(cells: list[str]) -> str:
        return "| " + " | ".join(str(c).replace("|", "/") for c in cells) + " |"

    return "\n".join([line(columns), line(["---"] * len(columns)), *(line(r) for r in rows)])


def blocks_markdown(blocks: list[dict]) -> str:
    """The calculator tables and notices of one section."""
    parts = []
    for block in blocks:
        kind = block["type"]
        title = f"**{block['title']}**\n" if block.get("title") else ""
        if kind == "text":
            parts.append(block["text"])
        elif kind == "notice":
            parts.append(f"> {block['text']}")
        elif kind == "quote":
            parts.append(f"{title}> {block['text']}")
        elif kind == "list":
            parts.append(title + "\n".join(f"- {item}" for item in block["items"]))
        elif kind == "kv":
            parts.append(
                title + "\n".join(f"- {label}: {value}" for label, value in block["items"])
            )
        elif kind == "table":
            parts.append(title + _table(block["columns"], block["rows"]))
    return "\n\n".join(parts)


def plan_markdown(plan: dict) -> str:
    """The whole plan (services.plans.plan_view) as one Markdown document."""
    head = f"# {plan['title']}: {plan['business_type']}"
    parts = [head]
    for section in plan["sections"]:
        parts.append(f"## {section['number']}. {section['title']}")
        if section.get("narrative"):
            parts.append(section["narrative"]["markdown"])
        parts.append(blocks_markdown(section["blocks"]))
    return "\n\n".join(parts) + "\n"
