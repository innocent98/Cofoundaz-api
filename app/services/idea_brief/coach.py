"""The Idea Coach (Idea Clarity slice B): the `<brief>` block, how the coach writes the brief, the
canned opener, coach suggestions and the free-token allowance (D-IDEA-4, D-IDEA-7).

Safety rules in this module:
  * The coach's brief update is parsed from a fenced `<brief>{...}</brief>` block at the end of its
    reply, exactly like `<actions>`: JSON, allow-listed keys (the six areas, three levels), size
    caps, and it never raises, because it runs after the paid model call. The block is always
    stripped from the text the founder sees, even when it is malformed or never closed.
  * The coach writes the brief live (each write is a version, so a restore undoes it), EXCEPT an
    area a person wrote: there its wording becomes a suggestion (Accept / Dismiss) and the person's
    text is never overwritten. The same happens when the area changed while the model was running
    (it graded or rewrote text it never saw).
  * The coach never removes or edits an assumption; it can only add new candidates (cap 5).
  * Applying the update and granting the allowance happen in savepoints that swallow errors: the
    reply and its debit must land even if the brief write cannot.
"""

import datetime as dt
import json
import re
import uuid
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.orm import Session

from app.core.errors import NotFound
from app.core.logger import log
from app.db.models.ai_chat import AiConversation, AiMessage
from app.db.models.enums import ChatMessageRole, ChatMessageStatus, MembershipRole, RiskLevel
from app.db.models.idea_brief import IdeaBrief, IdeaBriefVersion
from app.db.models.startup import Startup
from app.db.models.user import User
from app.platform.llm_budget import exempt_from_credits
from app.services.idea_brief.areas import AREA_KEYS, AREAS, AREAS_BY_KEY, LEVELS
from app.services.idea_brief.dedup import has_near_duplicate
from app.services.idea_brief.service import (
    MAX_ASSUMPTIONS,
    MAX_STATEMENT_CHARS,
    _actor_kind,
    _blank,
    _commit_write,
    lock_brief_for_write,
)

COACH_KEY = "idea_coach"
COACH_TOPIC = "idea"
COACH_TITLE = "Idea Coach"
COACH_FREE_TOKENS = 60_000  # D-IDEA-7: once per workspace, free of plan credits
COACH_HISTORY_TURNS = 8  # the brief carries the state, so the coach needs less history (L3)

MAX_COACH_AREA_CHARS = 600
MAX_HINT_CHARS = 160
_MAX_SCANNED = 10  # raw assumptions looked at, so a junk prefix can't hide valid ones
# A person's own text: the coach may suggest, never overwrite. (`onboarding` seed text and the
# coach's own wording are fair game.)
HUMAN_SOURCES = frozenset({"founder", "team_member", "restore"})

_BLOCK = re.compile(r"<brief>(.*?)</brief>", re.DOTALL | re.IGNORECASE)
_OPEN_TAG = re.compile(r"<brief>.*$", re.DOTALL | re.IGNORECASE)
_STRAY_CLOSE = re.compile(r"</brief>", re.IGNORECASE)


def _bar_lines() -> str:
    return "\n".join(f"- {a.key} ({a.label}): {a.question} Clear = {a.clear_when}." for a in AREAS)


BRIEF_PROMPT = (
    "The areas, in agenda order, and the bar for clear:\n{bars}\n"
    "After your reply, end with ONE block in exactly this form (a JSON object) and nothing after "
    "it:\n"
    '<brief>{{"areas":{{"customer":{{"text":"...","level":"missing|rough|clear",'
    '"missing":"..."}}}},"assumptions":[{{"statement":"...","risk":"low|medium|high"}}]}}</brief>\n'
    "Include only the areas this turn told you something about. `text` is the whole area as it "
    "now stands, written in the founder's own words and terms, under 600 characters; leave `text` "
    "out to only grade the area as already written. `level` is clear only when the area meets its "
    "bar. `missing` is one short line on what is still missing (empty when clear). `assumptions` "
    "are up to 5 beliefs the idea depends on; leave the list out when there is nothing new. The "
    "block is read by code and hidden from the founder; never mention it."
)


# ---------------------------------------------------------------- the <brief> block


@dataclass(frozen=True)
class AreaUpdate:
    text: str | None  # None: grade only
    level: str | None
    hint: str | None


@dataclass(frozen=True)
class BriefUpdate:
    areas: dict[str, AreaUpdate] = field(default_factory=dict)
    assumptions: list[dict[str, str]] = field(default_factory=list)

    def __bool__(self) -> bool:
        return bool(self.areas or self.assumptions)


def _line(value: Any, cap: int) -> str:
    return " ".join(str(value or "").split())[:cap]


def _area(raw: Any) -> AreaUpdate | None:
    if not isinstance(raw, dict):
        return None
    text = raw.get("text")
    clean = str(text).strip()[:MAX_COACH_AREA_CHARS].strip() if isinstance(text, str) else ""
    level = raw.get("level") if raw.get("level") in LEVELS else None
    hint = _line(raw.get("missing", raw.get("hint")), MAX_HINT_CHARS) or None
    if not clean and level is None:
        return None
    # The coach can never empty an area: blank text means "grade only".
    return AreaUpdate(text=clean or None, level=level, hint=hint if level != "clear" else None)


def _assumption(raw: Any) -> dict[str, str] | None:
    if not isinstance(raw, dict):
        return None
    statement = _line(raw.get("statement"), MAX_STATEMENT_CHARS)
    if not statement:
        return None
    risk = raw.get("risk")
    # isinstance first: a list or dict would make the set lookup raise (unhashable) and drop the
    # whole update (review L2)
    if not (isinstance(risk, str) and risk in {r.value for r in RiskLevel}):
        risk = "medium"
    return {"statement": statement, "risk": risk}


def strip_brief(text: str) -> str:
    return _STRAY_CLOSE.sub("", _OPEN_TAG.sub("", _BLOCK.sub("", text))).strip()


def extract_brief(text: str) -> tuple[str, BriefUpdate]:
    """(reply text with every brief block removed, the valid update). Never raises."""
    try:
        matches = _BLOCK.findall(text)
        clean = strip_brief(text)
        if not matches:
            return clean, BriefUpdate()
        raw = json.loads(matches[-1])
        if not isinstance(raw, dict):
            return clean, BriefUpdate()
        raw_areas: dict[str, Any] = raw["areas"] if isinstance(raw.get("areas"), dict) else {}
        areas = {
            key: upd
            for key in AREA_KEYS  # allow-list, in agenda order; unknown keys are dropped
            if (upd := _area(raw_areas.get(key))) is not None
        }
        raw_list: list[Any] = raw["assumptions"] if isinstance(raw.get("assumptions"), list) else []
        assumptions: list[dict[str, str]] = []
        for item in raw_list[:_MAX_SCANNED]:
            a = _assumption(item)
            if a is not None and len(assumptions) < MAX_ASSUMPTIONS:
                assumptions.append(a)
        return clean, BriefUpdate(areas=areas, assumptions=assumptions)
    except Exception as exc:  # noqa: BLE001 - runs after the paid call: it must not raise
        log.warning(f"[idea-coach] could not parse the brief block: {exc}")
        try:
            return strip_brief(text), BriefUpdate()
        except Exception:  # noqa: BLE001
            return "", BriefUpdate()


# ---------------------------------------------------------------- applying it


def _now() -> str:
    return dt.datetime.now(dt.UTC).isoformat()


def _norm(statement: str) -> str:
    return " ".join(statement.lower().split())


def seen_texts(brief: IdeaBrief | None) -> dict[str, str]:
    """Each area's text as the coach saw it in its context (captured before the model call)."""
    areas = (brief.areas if brief is not None else None) or {}
    return {k: (areas.get(k) or {}).get("text") or "" for k in AREA_KEYS}


def merge_update(
    areas_in: dict[str, Any],
    assumptions_in: list[dict[str, str]],
    update: BriefUpdate,
    seen: dict[str, str],
    recent: set[str] | None = None,
) -> tuple[dict[str, Any], list[dict[str, str]], list[str], list[str]]:
    """Pure: (new areas, new assumptions, areas written, areas given a suggestion). `recent` holds
    the normalised statements of the brief's recent versions: one in there but not in the brief
    now was deleted by a person, so the coach must not add it back (review L3)."""
    now = _now()
    areas = {k: dict(areas_in.get(k) or _blank()) for k in AREA_KEYS}
    written: list[str] = []
    suggested: list[str] = []
    for key, upd in update.areas.items():
        area = areas[key]
        current = area.get("text") or ""
        unchanged = current == seen.get(key, "")
        if upd.text is not None and upd.text != current:
            if current and (area.get("source") in HUMAN_SOURCES or not unchanged):
                area.update(
                    suggested_text=upd.text,
                    suggested_at=now,
                    suggested_level=upd.level,
                    suggested_hint=upd.hint,
                )
                suggested.append(key)
                continue
            area.update(
                text=upd.text,
                source="coach",
                updated_by_id=None,
                updated_at=now,
                coach_written_at=now,
                assessed_level=upd.level,
                hint=upd.hint,
                checked_at=now if upd.level else None,
                suggested_text=None,
                suggested_at=None,
                suggested_level=None,
                suggested_hint=None,
            )
            written.append(key)
        elif upd.level is not None and current and unchanged:
            # a grade of the text exactly as the coach saw it
            if (area.get("assessed_level"), area.get("hint")) != (upd.level, upd.hint):
                area.update(assessed_level=upd.level, hint=upd.hint, checked_at=now)
                written.append(key)
    assumptions = list(assumptions_in)
    have = {_norm(a.get("statement", "")) for a in assumptions} | (recent or set())
    for a in update.assumptions:
        if len(assumptions) >= MAX_ASSUMPTIONS:
            break
        # Near-duplicates count too (L8): a reworded statement the brief already holds, or one a
        # person recently deleted, is not new.
        if not has_near_duplicate(a["statement"], have):
            assumptions.append(a)
            have.add(_norm(a["statement"]))
    return areas, assumptions, written, suggested


RECENT_VERSIONS = 10  # how far back a deleted assumption stays deleted for the coach


def recent_statements(db: Session, brief: IdeaBrief) -> set[str]:
    """Normalised assumption statements in the brief's last RECENT_VERSIONS versions."""
    rows = (
        db.query(IdeaBriefVersion.assumptions)
        .filter(IdeaBriefVersion.brief_id == brief.id)
        .order_by(IdeaBriefVersion.version.desc())
        .limit(RECENT_VERSIONS)
        .all()
    )
    return {
        _norm(str(a.get("statement", "")))
        for (items,) in rows
        for a in (items or [])
        if isinstance(a, dict)
    }


def apply_coach_update(
    db: Session, startup: Startup, update: BriefUpdate, seen: dict[str, str]
) -> list[str]:
    """Write the coach's update as one new brief version. Never raises: on any error the brief is
    left as it was and the reply still lands. Returns the keys written or suggested."""
    if not update:
        return []
    try:
        with db.begin_nested():
            brief = lock_brief_for_write(db, startup)
            areas, assumptions, written, suggested = merge_update(
                brief.areas or {},
                list(brief.assumptions or []),
                update,
                seen,
                recent_statements(db, brief),
            )
            added = assumptions != list(brief.assumptions or [])
            if not written and not suggested and not added:
                return []
            _commit_write(
                db,
                brief,
                areas=areas,
                assumptions=assumptions,
                actor_kind="coach",
                user_id=None,
                changed=[k for k in AREA_KEYS if k in written],
                assumptions_changed=added,
            )
            return [k for k in AREA_KEYS if k in written or k in suggested]
    except Exception as exc:  # noqa: BLE001 - after the paid call: the reply must still land
        log.warning(f"[idea-coach] could not apply the brief update for {startup.id}: {exc}")
        return []


# ---------------------------------------------------------------- free allowance (D-IDEA-7)


def grant_allowance(db: Session, startup_id: uuid.UUID, spent: int) -> int:
    """Make up to `spent` tokens of today's usage free of plan credits, while the workspace's
    one-off coach allowance lasts. The daily budget is untouched (it already counted them).
    Never raises; returns the tokens made free."""
    if spent <= 0:
        return 0
    try:
        with db.begin_nested():
            brief = (
                db.query(IdeaBrief)
                .filter(IdeaBrief.startup_id == startup_id)
                .with_for_update()
                .populate_existing()
                .first()
            )
            if brief is None:
                return 0
            left = max(0, COACH_FREE_TOKENS - (brief.coach_free_tokens_used or 0))
            freed = exempt_from_credits(db, startup_id, min(spent, left))
            if freed:
                brief.coach_free_tokens_used = (brief.coach_free_tokens_used or 0) + freed
                db.flush()
            return freed
    except Exception as exc:  # noqa: BLE001 - after the paid call: never fail the reply
        log.warning(f"[idea-coach] could not grant the free allowance for {startup_id}: {exc}")
        return 0


def allowance(brief: IdeaBrief) -> dict[str, int]:
    used = min(COACH_FREE_TOKENS, brief.coach_free_tokens_used or 0)
    return {"free_tokens": COACH_FREE_TOKENS, "used": used, "left": COACH_FREE_TOKENS - used}


# ---------------------------------------------------------------- the coach conversation


def opener(brief: IdeaBrief) -> str:
    """The canned first message: no model call (L2)."""
    problem = " ".join(((brief.areas or {}).get("problem") or {}).get("text", "").split())
    if len(problem) > 280:
        problem = problem[:277].rstrip() + "..."
    intro = (
        "Let's get your idea clear. I'll ask one thing at a time and keep your idea brief up to "
        "date as we go. First, the problem."
    )
    if problem:
        return (
            f'{intro} You wrote: "{problem}". Who hits this problem, and what happens today when '
            "they do?"
        )
    return f"{intro} What painful problem are you solving, who hits it, and what happens today?"


def coach_conversation(
    db: Session, startup_id: uuid.UUID, user_id: uuid.UUID
) -> AiConversation | None:
    """The caller's active (not archived) coach conversation, if any."""
    return (
        db.query(AiConversation)
        .filter(
            AiConversation.startup_id == startup_id,
            AiConversation.created_by == user_id,
            AiConversation.pinned_agent_key == COACH_KEY,
            AiConversation.archived_at.is_(None),
        )
        .order_by(AiConversation.created_at.desc())
        .first()
    )


def start_coach(db: Session, startup: Startup, user: User) -> tuple[AiConversation, bool]:
    """Resume the caller's coach conversation, or create it with the canned opener. The brief row
    lock serialises two concurrent starts, so there is at most one active one per member."""
    brief = lock_brief_for_write(db, startup)
    conv = coach_conversation(db, startup.id, user.id)
    if conv is not None:
        return conv, False
    conv = AiConversation(
        startup_id=startup.id,
        created_by=user.id,
        title=COACH_TITLE,
        topic=COACH_TOPIC,
        pinned_agent_key=COACH_KEY,
    )
    db.add(conv)
    db.flush()
    db.add(
        AiMessage(
            conversation_id=conv.id,
            role=ChatMessageRole.assistant,
            status=ChatMessageStatus.ready,
            content=opener(brief),
            agent_key=COACH_KEY,
        )
    )
    db.flush()
    return conv, True


# ---------------------------------------------------------------- suggestions


def resolve_suggestion(
    db: Session, startup: Startup, key: str, *, accept: bool, user: User, role: MembershipRole
) -> IdeaBrief:
    """Accept (the coach's wording replaces the area) or dismiss a pending coach suggestion. 404
    for an unknown area or when nothing is pending."""
    if key not in AREAS_BY_KEY:
        raise NotFound()
    brief = lock_brief_for_write(db, startup)
    areas = {k: dict(v) for k, v in (brief.areas or {}).items()}
    area = areas.get(key)
    if not area or not area.get("suggested_text"):
        raise NotFound()
    now = _now()
    if accept:
        level = area.get("suggested_level")
        area.update(
            text=area["suggested_text"],
            # accepted coach wording: the coach may keep refining it live from here
            source="coach",
            updated_by_id=str(user.id),
            updated_at=now,
            coach_written_at=now,
            assessed_level=level,
            hint=area.get("suggested_hint"),
            checked_at=now if level else None,
        )
    area.update(suggested_text=None, suggested_at=None, suggested_level=None, suggested_hint=None)
    return _commit_write(
        db,
        brief,
        areas=areas,
        assumptions=list(brief.assumptions or []),
        actor_kind=_actor_kind(role),
        user_id=user.id,
        changed=[key] if accept else [],
        assumptions_changed=False,
    )
