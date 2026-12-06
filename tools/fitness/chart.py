"""Hypothesis tallies from hypotheses.md as a PNG for Telegram."""
from __future__ import annotations

import io
import re

SUPPORTED, CONTRADICTED = "#257de0", "#f47230"  # categorical slots 1-2 of the validated reference palette
TEXT, TEXT_2, SURFACE = "#191919", "#666666", "#ffffff"


def parse_tallies(md: str) -> list[tuple[str, str, int, int]]:
    out = []
    # The agent writes this file, so read only the two stable markers: the heading and the Tally line.
    for block in re.split(r"^## ", md, flags=re.M)[1:]:
        head = re.match(r"(H\d+)\s+—\s+(.+)", block)
        sup = re.search(r"Tally:.*?supported (\d+)", block)
        con = re.search(r"Tally:.*?contradicted (\d+)", block)
        if head and sup and con:
            out.append((head[1], head[2].strip(), int(sup[1]), int(con[1])))
    return out


def next_step(s: int, c: int) -> str:
    # Mirrors AGENT.md "Learning": promote at 4+ supported with <=25% contradicted;
    # strike at >=50% contradicted once there are 4+ cases.
    n = s + c
    if n >= 4 and c / n >= 0.5:
        return "would be struck"
    need = s
    while need < 4 or c / (need + c) > 0.25:
        need += 1
    return "ready to promote" if need == s else f"{need - s} more supported to promote"


def tally_chart(tallies: list[tuple[str, str, int, int]]) -> bytes | None:
    if not tallies:
        return None
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    rows = list(reversed(tallies))  # first hypothesis on top
    fig, ax = plt.subplots(figsize=(6.4, 0.9 + 0.75 * len(rows)), dpi=200)
    fig.patch.set_facecolor(SURFACE)
    most = max(max(s + c for _, _, s, c in rows), 4)
    for y, (hid, title, s, c) in enumerate(rows):
        if s:
            ax.barh(y, s, height=0.42, color=SUPPORTED, edgecolor=SURFACE, linewidth=2)
            ax.text(s / 2, y, str(s), ha="center", va="center", color=SURFACE, fontsize=9, weight="bold")
        if c:
            ax.barh(y, c, left=s, height=0.42, color=CONTRADICTED, edgecolor=SURFACE, linewidth=2)
            ax.text(s + c / 2, y, str(c), ha="center", va="center", color=TEXT, fontsize=9, weight="bold")
        short = title if len(title) <= 58 else title[:55] + "…"
        ax.text(0, y + 0.36, f"{hid}  {short}", ha="left", va="bottom", color=TEXT, fontsize=8)
        ax.text(s + c + most * 0.03, y, next_step(s, c), ha="left", va="center", color=TEXT_2, fontsize=8)
    ax.set_xlim(0, most / 0.62)  # right 38% holds the status text
    ax.set_ylim(-0.6, len(rows) - 0.1)
    ax.set_yticks([])
    ax.tick_params(axis="x", colors=TEXT_2, labelsize=7, length=0)
    ax.set_xticks(range(0, most + 1))
    ax.grid(axis="x", color="#e6e6e6", linewidth=0.6)
    ax.set_axisbelow(True)
    for side in ax.spines.values():
        side.set_visible(False)
    ax.set_title("Hypotheses: cases supported vs contradicted", loc="left", color=TEXT, fontsize=10, pad=18)
    ax.legend(handles=[matplotlib.patches.Patch(color=SUPPORTED, label="supported"),
                       matplotlib.patches.Patch(color=CONTRADICTED, label="contradicted")],
              loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2, frameon=False, fontsize=8,
              labelcolor=TEXT, handlelength=1, borderaxespad=0.2)
    fig.text(0.01, 0.01, "Promote: 4+ supported and at most 25% contradicted. Strike: 50%+ contradicted after 4+ cases.",
             color=TEXT_2, fontsize=6.5)
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    buf = io.BytesIO()
    fig.savefig(buf, format="png", facecolor=SURFACE)
    plt.close(fig)
    return buf.getvalue()
