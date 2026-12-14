#!/usr/bin/env python3
"""Single typed source of truth for Design Brain workspace record schemas and invariants.

Imported by workbench.py, board.py, and lint.py. Run directly with `--json` to inspect
all canonical field names, status enums, design files, and validation constraints.
"""
from __future__ import annotations

import argparse
import json
import re
from typing import Literal, TypedDict

# --- Canonical enum types ---

Column = Literal["Not started", "In progress", "Waiting", "Delivered", "Closed"]
ItemKind = Literal["reply", "wait"]
ItemTypeLabel = Literal["To do", "To reply", "Waiting"]
RItemStatus = Literal["To confirm", "Open", "Done", "Not needed"]
WItemStatus = Literal["To confirm", "Open", "Replied", "Stopped waiting"]
DecisionStatus = Literal["In design", "Not in design yet", "Unconfirmed", "Overturned"]
FeedbackSource = Literal["Figma comment", "Meeting", "Chat", "AI review", "Prototype pin"]
FeedbackOutcome = Literal["Changed", "Won't change", "To discuss"]
LinkKind = Literal["Figma", "PRD", "Jira", "Doc", "Link"]
ConnectorName = Literal["technical-library", "zoom", "figma", "data"]
ConnectorStatus = Literal["ok", "unavailable"]
DismissalReason = Literal["Not relevant to me", "Already handled", "Just casual chat"]


class DesignFileSpec(TypedDict):
    path: str
    label: str


# --- Board columns, in display order ---
NOT_STARTED: Column = "Not started"
IN_PROGRESS: Column = "In progress"
WAITING: Column = "Waiting"
DELIVERED: Column = "Delivered"
CLOSED: Column = "Closed"
COLUMNS: list[Column] = [NOT_STARTED, IN_PROGRESS, WAITING, DELIVERED, CLOSED]

# --- Record field sets (keys MUST stay in English) ---
STATUS_FIELDS: set[str] = {"ID", "Column", "Delivery month", "Owner", "Roadmap", "Discussion"}
ITEM_FIELDS: set[str] = {
    "Type", "Status", "Requirement", "Source", "First seen",
    "Note", "Last checked", "Update", "Supplement",
}
DECISION_FIELDS: set[str] = {
    "ID", "Requirement", "Decided by", "Source", "Points", "Impact",
    "Status", "Last checked", "Update", "Supplement",
}
FEEDBACK_FIELDS: set[str] = {
    "Feedback key", "Source type", "Source", "First seen", "Outcome", "Detail", "Update",
}
PROFILE_FIELDS: set[str] = {"Name", "Aliases", "Role", "Timezone", "Location"}
SNAPSHOT_FIELDS: set[str] = {"Source", "Quarter", "Read at"}

# --- Item statuses & actions ---
OPEN = "Open"
PROPOSED = "To confirm"
R_STATUSES: tuple[RItemStatus, ...] = ("To confirm", "Open", "Done", "Not needed")
W_STATUSES: tuple[WItemStatus, ...] = ("To confirm", "Open", "Replied", "Stopped waiting")
ITEM_ACTIONS: dict[str, str] = {
    "done": "Done", "drop": "Not needed", "replied": "Replied", "stop": "Stopped waiting",
    "reopen": OPEN, "confirm": OPEN, "discard": "Not needed",
}

# --- Dismissals ---
DISMISSAL_REASONS: tuple[DismissalReason, ...] = (
    "Not relevant to me", "Already handled", "Just casual chat",
)
NO_DISMISSAL_REASON = "No reason given"
DISMISSAL_THRESHOLD = 3
DISMISSAL_ID = r"[RW]-\d+/[1-9]\d*"
DISMISSAL_ROW = re.compile(
    rf"^- (?P<date>\d{{4}}-\d{{2}}-\d{{2}}) · (?P<id>{DISMISSAL_ID}) · (?P<reason>[^\n]+?) · "
    r"(?P<source>[^\n]+?) · (?P<state>Pending|Processed) · (?P<summary>[^\n]+)$",
    re.M,
)
PREFERENCE_DISMISSALS = re.compile(
    rf"^- \*\*\d{{4}}-\d{{2}}-\d{{2}}\*\*: .+ <!-- dismissals: ({DISMISSAL_ID}(?: {DISMISSAL_ID})*) -->$",
    re.M,
)
DISCARD_UPDATE = "discarded the AI finding"
PREFERENCE_SECTIONS: dict[str, str] = {
    "brief": "Morning brief",
    "voice": "Writing voice",
    "schedule": "Schedule",
    "general": "General",
}

# --- Decision statuses & actions ---
IN_DESIGN: DecisionStatus = "In design"
NOT_IN_DESIGN: DecisionStatus = "Not in design yet"
UNCONFIRMED: DecisionStatus = "Unconfirmed"
OVERTURNED: DecisionStatus = "Overturned"
DECISION_STATUSES: tuple[DecisionStatus, ...] = (IN_DESIGN, NOT_IN_DESIGN, UNCONFIRMED, OVERTURNED)
DECISION_ACTIONS: dict[str, DecisionStatus] = {
    "done": IN_DESIGN, "overturned": OVERTURNED, "reopen": NOT_IN_DESIGN,
}

# --- Pending dashboard note markers ---
PENDING = " (pending AI)"
PROCESSED = " (processed)"

# --- Connectors ---
CONNECTOR_FILE = ".design-brain/connectors.json"
CONNECTORS: tuple[ConnectorName, ...] = ("technical-library", "zoom", "figma", "data")
# "data" is the online-data tools (line C); it is optional, so doctor does not flag it as unchecked.
OPTIONAL_CONNECTORS: tuple[ConnectorName, ...] = ("data",)
DATA_TOOLS: tuple[str, ...] = ("mms-semantic-cli", "mms-dashboard-cli", "mms-telemetry-cli")
CONNECTOR_STATUSES: tuple[ConnectorStatus, ...] = ("ok", "unavailable")

# --- Workspace files, archive, design artifacts ---
ARCHIVE_DAYS = 3
SKIP_DIRS: set[str] = {
    "node_modules", ".git", "sources", "_trace", "_state", "_eval", "_output", "evidence",
}
ADMIN_PREFIX: tuple[str, ...] = ("Column:", "Created", "Delivery month:", "Owner:")
DESIGN_FILES: list[tuple[str, str]] = [
    ("discovery.md", "Discovery"),
    ("requirement-map.html", "Requirement map"),
    ("wireframes.html", "Wireframes"),
    ("ux-flow.md", "UX flow"),
    ("prototype-lofi/index.html", "Lo-fi prototype"),
    ("review-lofi.md", "Lo-fi reviews"),
    ("prototype-hifi/index.html", "Hi-fi prototype"),
    ("prototype-hifi-share.html", "Shareable HTML"),
    ("walkthrough.html", "Walkthrough"),
    ("handoff-spec.md", "Handoff spec"),
]
RECORD_FILES: set[str] = {"status.md", "decisions.md"}
FEEDBACK_FILE = "review-feedback.md"
FEEDBACK_SOURCES: tuple[FeedbackSource, ...] = (
    "Figma comment", "Meeting", "Chat", "AI review", "Prototype pin",
)
FEEDBACK_OUTCOMES: tuple[FeedbackOutcome, ...] = ("Changed", "Won't change", "To discuss")
FEEDBACK_NEW = "New"  # imported, no outcome recorded yet
FEEDBACK_UNRESOLVED: tuple[str, ...] = (FEEDBACK_NEW, "To discuss")
LINK_KINDS: tuple[LinkKind, ...] = ("Figma", "PRD", "Jira", "Doc", "Link")
# Design-flow stage a link belongs to (" · Stage: <stage>" after the link). A line without one is an Input.
LINK_STAGES: tuple[str, ...] = ("input", "research", "direction", "flow", "lofi", "review", "hifi")

# --- Design taste aggregation ---
TASTE_THRESHOLD = 3
TASTE_EVIDENCE_ID = r"[A-Za-z0-9_-]+/FB-\d+"
TASTE_RECEIPTS = re.compile(
    rf"^- \*\*\d{{4}}-\d{{2}}-\d{{2}}\*\*: .+ <!-- feedback: ({TASTE_EVIDENCE_ID}(?: {TASTE_EVIDENCE_ID})*) -->$",
    re.M,
)
TASTE_THEMES: tuple[tuple[str, str], ...] = (
    ("Empty & edge states", r"\b(?:empty|blank|loading|error|fail(?:ed|ure)?|permission|unauthoriz|fallback|no data|edge state|zero state)\b|空态|空状态|加载|报错|错误|权限|无数据|边界"),
    ("Confirmation & destructive safety", r"\b(?:confirm(?:ation)?|delete|remove|undo|destruct|warning|irreversible)\b|确认|二次确认|删除|撤销|警示"),
    ("Filtering & search", r"\b(?:filter|search|sort|date range|time range|preset|queue)\b|筛选|搜索|排序|时间范围|队列"),
    ("Copy & terminology", r"\b(?:copy|label|wording|sentence case|terminology|naming|phrasing|title|button text)\b|文案|术语|命名|措辞|标签"),
    ("Hierarchy & layout", r"\b(?:clutter|dense|hierarchy|layout|spacing|fold|collapse|visible|prominent|scroll|overflow|sticky|freeze)\b|层级|布局|间距|折叠|显眼|滚动|溢出|信息密度"),
)

# --- Compiled record regexes ---
ITEM_HEAD = re.compile(r"^## ([RW]-\d+) · (.*)$", re.M)
DECISION_HEAD = re.compile(r"^## (\d{4}-\d{2}-\d{2}) · (.*)$", re.M)
FEEDBACK_HEAD = re.compile(r"^## Feedback · (FB-\d+) · (.+)$", re.M)
REQ_HEAD = re.compile(r"^## (.+)$", re.M)
FIELD = re.compile(r"^- ([A-Z][A-Za-z ]{0,30}): ?(.*)$", re.M)
FIELD_LABEL = re.compile(r"^-[ \t]+([^\W\d_][\w \t-]{0,59})[:：]", re.M)
MARKDOWN_FENCE = re.compile(
    r"^ {0,3}(?P<fence>(?P<marker>[`~])(?P=marker){2,})(?:[^`\n]*|(?<=~)[^\n]*)\n"
    r".*?(?:^ {0,3}(?P=fence)(?P=marker)*[ \t]*$|\Z)",
    re.M | re.S,
)
SECTION_START = re.compile(r"^## ", re.M)
TABLE_START = re.compile(r"^\|", re.M)
REQUIREMENT_ID = re.compile(r"req-\d{4}-\d{2,}")
DECISION_ID = re.compile(r"D-\d+")
REQUIREMENT_FIELD = re.compile(r"^- Requirement:[^\S\n]*(.*?)[^\S\n]*$", re.M)
ROADMAP_ROW = re.compile(r"· Row: (.+?)\s*$")
ASSET_LINK = re.compile(r"^- (?:(\w+): )?\[([^\]\n]+)\]\((https?://[^\s)]+)\)(?: · Stage: (\w+))?\s*$")
ASSETS_HEAD = re.compile(r"^## Assets[ \t]*\n", re.M)

# --- Naming & safety regexes (used by lint.py) ---
# Capabilities (v2.2 port): workspace defaults in profile.md "## Capabilities", a requirement override as
# "- Capability: <name> · On|Off" under "## Scope" in its status.md. A missing line means the default here.
CAPABILITIES: dict[str, str] = {"Zoom assets": "On", "Online data": "On", "Continuous tracking": "Off",
                                "Requirement board": "On"}
CAPABILITY_VALUES: tuple[str, ...] = ("On", "Off")
SCOPE_HEAD = re.compile(r"^## Scope[ \t]*\n", re.M)
SCOPE_KINDS: tuple[str, ...] = ("Person", "Channel", "Meeting", "Doc", "Keyword")
SCOPE_STATES: tuple[str, ...] = ("proposed", "confirmed")
SCOPE_LINE = re.compile(r"^- (Capability|Person|Channel|Meeting|Doc|Keyword): (.+?)\s*$")
SCOPE_NO_HITS_LIMIT = 2
RESEARCH_FILE = "research.md"
RESEARCH_LINES: tuple[str, ...] = ("A · Technical Library", "B · Zoom assets", "C · Online data", "Tracking")
RESEARCH_STATUSES: tuple[str, ...] = ("OK", "No results", "Failed", "Incomplete", "Not used", "Off", "Not triggered",
                                      "Not connected", "Not installed", "Needs sign-in", "No permission")
RESEARCH_STATUS_HEADER = "| Date | Line | Source | Status | Results | In scope | Tokens | Note |"
ACTIVE_FILE = ".design-brain/active-requirements.json"   # conversation -> requirement it works on (Claude only)
ACTIVE_HOURS = 12
# New input (v2.2 port): Updates lines in status.md that flag something that may change the design.
#   "- date · source · New input: NI-003 · board|zoom · what changed"  then  "- date · source · Handled: NI-003 → v4|ignored"
INPUT_SOURCES: tuple[str, ...] = ("board", "zoom")
NEW_INPUT = re.compile(r"\bNew input: (NI-(\d{3,})) · (board|zoom) · (.*)$")
HANDLED = re.compile(r"\bHandled: (NI-\d{3,}) → (v[1-9]\d*|ignored)\b")
# Requirement boards (v2.2 port): optional "## Item sources" table in personal/sources.md (several boards). Without it,
# the single "## Roadmap" section works as before. The snapshot is grouped by quarter once snapshot-write writes it.
ITEM_SOURCE_COLUMNS: tuple[str, ...] = ("Product line", "Slug", "Board", "fileId", "Folder", "Filter")
SNAPSHOT_QUARTERS = 4
UNSCHEDULED = "Unscheduled"

OUTPUT_FILENAME_RE = re.compile(r"^\d{4}-\d{2}-\d{2}-[a-z0-9]+(?:-[a-z0-9]+)*\.md$")
SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("private key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("AWS access key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("live secret key", re.compile(r"\bsk_(?:live|test)_[A-Za-z0-9]{10,}\b")),
    ("explicit secret literal", re.compile(r"\b(?:api_key|secret_key|access_token|password)\s*[:=]\s*['\"]?[A-Za-z0-9_\-]{8,}", re.I)),
)
PII_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("email address", re.compile(r"\b[A-Za-z0-9._%+-]+@(?!example\.com\b)[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")),
    ("phone number", re.compile(r"(?<!\d)(?:\+\d{1,3}[\s.-]?)?\(?\d{3}\)?[\s.-]\d{3}[\s.-]\d{4}(?!\d)")),
)
LOCAL_PATH_RE = re.compile(r"(?:/Users/|/home/|~/Desktop|[A-Za-z]:\\Users\\)[^\s`\"')>]*")


def as_dict() -> dict:
    return {
        "columns": list(COLUMNS),
        "fields": {
            "status": sorted(STATUS_FIELDS),
            "item": sorted(ITEM_FIELDS),
            "decision": sorted(DECISION_FIELDS),
            "feedback": sorted(FEEDBACK_FIELDS),
            "profile": sorted(PROFILE_FIELDS),
            "snapshot": sorted(SNAPSHOT_FIELDS),
        },
        "statuses": {
            "item_R": list(R_STATUSES),
            "item_W": list(W_STATUSES),
            "decision": list(DECISION_STATUSES),
        },
        "feedback_sources": list(FEEDBACK_SOURCES),
        "feedback_outcomes": list(FEEDBACK_OUTCOMES),
        "link_kinds": list(LINK_KINDS),
        "link_stages": list(LINK_STAGES),
        "dismissal_reasons": list(DISMISSAL_REASONS),
        "preference_sections": dict(PREFERENCE_SECTIONS),
        "connectors": list(CONNECTORS),
        "data_tools": list(DATA_TOOLS),
        "connector_statuses": list(CONNECTOR_STATUSES),
        "design_files": [{"path": p, "label": l} for p, l in DESIGN_FILES],
        "admin_prefixes": list(ADMIN_PREFIX),
        "archive_days": ARCHIVE_DAYS,
        "capabilities": dict(CAPABILITIES),
        "scope_kinds": list(SCOPE_KINDS),
        "scope_states": list(SCOPE_STATES),
        "research_lines": list(RESEARCH_LINES),
        "input_sources": list(INPUT_SOURCES),
        "item_source_columns": list(ITEM_SOURCE_COLUMNS),
        "research_statuses": list(RESEARCH_STATUSES),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="print schema as JSON")
    args = parser.parse_args()
    if args.json:
        print(json.dumps(as_dict(), ensure_ascii=False, indent=2))
    else:
        for k, v in as_dict().items():
            print(f"{k}: {v}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
