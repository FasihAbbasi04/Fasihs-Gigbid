"""GigBid Workspace MCP server: free calendar slots, tentative interview holds, email drafts.

This is a documented local mock (the assignment allows one): slots come from a working-hours
template and holds/drafts are kept in SQLite. Swapping in Google Calendar / Gmail means
replacing the three functions below; agents only ever see these MCP tools.

    python -m mcp_servers.workspace.server [--http]
"""

from __future__ import annotations

import datetime as dt
import json
import sqlite3
import sys
import time
import uuid
from typing import Any

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import BaseModel, Field

from agent.settings import db_path

WORKING_HOURS = {"Mon": ["09:00", "11:00", "13:30"], "Tue": ["10:00", "14:00"],
                 "Wed": ["12:00", "15:00"], "Thu": ["09:30", "16:00"], "Fri": ["10:00"]}

mcp = FastMCP("gigbid-workspace", instructions=(
    "Calendar and email drafts for the freelancer. Holds are tentative and drafts are never "
    "sent automatically."), port=8103)


def _db() -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path()))
    conn.execute("CREATE TABLE IF NOT EXISTS ws_holds (id TEXT PRIMARY KEY, day TEXT, slot TEXT,"
                 " title TEXT, created_at REAL)")
    conn.execute("CREATE TABLE IF NOT EXISTS ws_drafts (id TEXT PRIMARY KEY, data TEXT, created_at REAL)")
    return conn


class Slot(BaseModel):
    day: str
    slots: list[str]


class Hold(BaseModel):
    id: str
    day: str
    slot: str
    title: str
    status: str = "tentative_hold"


class EmailDraft(BaseModel):
    id: str
    to: str
    subject: str
    body: str
    status: str = "draft_ready"


def list_availability(days: int = 3) -> list[dict[str, Any]]:
    """Free slots for the next working days, minus any existing holds."""
    with _db() as conn:
        held = {(r[0], r[1]) for r in conn.execute("SELECT day, slot FROM ws_holds")}
    out = []
    names = list(WORKING_HOURS)
    start = dt.date.today().weekday()
    for i in range(7):
        name = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"][(start + i + 1) % 7]
        if name in names:
            free = [s for s in WORKING_HOURS[name] if (name, s) not in held]
            if free:
                out.append({"day": name, "slots": free})
        if len(out) >= days:
            break
    return out


def hold_interview_slot(day: str, slot: str, title: str = "Client interview") -> dict[str, Any]:
    if slot not in WORKING_HOURS.get(day, []):
        raise ValueError(f"{day} {slot} is not a working-hours slot")
    hold = Hold(id=uuid.uuid4().hex[:10], day=day, slot=slot, title=title)
    with _db() as conn:
        conn.execute("INSERT INTO ws_holds VALUES (?,?,?,?,?)", (hold.id, day, slot, title, time.time()))
    return hold.model_dump()


def draft_message(subject: str, body: str, to: str = "client") -> dict[str, Any]:
    draft = EmailDraft(id=uuid.uuid4().hex[:10], to=to, subject=subject, body=body)
    with _db() as conn:
        conn.execute("INSERT INTO ws_drafts VALUES (?,?,?)", (draft.id, draft.model_dump_json(), time.time()))
    return draft.model_dump()


@mcp.tool(name="free_slots", title="Free calendar slots",
          annotations=ToolAnnotations(readOnlyHint=True, idempotentHint=True, openWorldHint=False))
def free_slots(days: int = Field(default=3, ge=1, le=7)) -> list[Slot]:
    """Free interview slots for the next 1-7 working days."""
    return [Slot(**s) for s in list_availability(days)]


@mcp.tool(name="create_interview_hold", title="Create tentative interview hold",
          annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=False,
                                      openWorldHint=False))
def create_interview_hold(day: str = Field(pattern=r"^(Mon|Tue|Wed|Thu|Fri)$"),
                          slot: str = Field(pattern=r"^\d{2}:\d{2}$"),
                          title: str = Field(default="Client interview", max_length=120)) -> Hold:
    """Place a tentative hold on one free slot (from free_slots)."""
    return Hold(**hold_interview_slot(day, slot, title))


@mcp.tool(name="create_email_draft", title="Create email draft",
          annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=False,
                                      openWorldHint=False))
def create_email_draft(subject: str = Field(max_length=200), body: str = Field(max_length=5000),
                       to: str = Field(default="client", max_length=200)) -> EmailDraft:
    """Save an email draft for the freelancer to review. Never sends."""
    return EmailDraft(**draft_message(subject, body, to))


@mcp.resource("workspace://drafts", name="drafts", mime_type="application/json")
def drafts_resource() -> str:
    with _db() as conn:
        rows = conn.execute("SELECT data FROM ws_drafts ORDER BY created_at DESC LIMIT 50").fetchall()
    return json.dumps([json.loads(r[0]) for r in rows])


def main() -> None:
    mcp.run("streamable-http" if "--http" in sys.argv else "stdio")


if __name__ == "__main__":
    main()
