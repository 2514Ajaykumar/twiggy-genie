import asyncio
import base64
import hashlib
import json
import re
import time
from datetime import datetime, timedelta, timezone
from typing import Literal
from uuid import UUID

from cryptography.fernet import Fernet, InvalidToken
from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy import select, update, func
from starlette.concurrency import run_in_threadpool

from app.agent.constraints import Ask
from app.agent.orchestrator import Agent, YES
from app.agent.provider import Failure, create_provider
from app.api.dependencies import get_current_user, claim_turn_user
from app.core.config import get_settings
from app.core.security import signing_secret
from app.db.session import SessionLocal, get_db
from app.mcp.client import TwiggyMcpAdapter
from app.models.chat import Conversation, Turn
from app.models.user import User
from app.services.suggestions import suggestions

router = APIRouter(prefix="/api/chat/conversations")
settings = get_settings()
Event = Literal[
    "message_start",
    "text_delta",
    "tool_start",
    "tool_result",
    "constraints_updated",
    "cart_updated",
    "cart_change",
    "recommendations",
    "clarification_required",
    "confirmation_required",
    "approval_required",
    "order_placed",
    "order_status",
    "error",
    "message_done",
]


class Submission(BaseModel, extra="forbid"):
    turn_id: UUID
    version: int = Field(ge=0)
    message: str = Field(default="", max_length=1600)
    nonce: UUID | None = None


def owned(db, uid, cid):
    row = db.query(Conversation).filter_by(id=cid, user_id=uid).first()
    if not row:
        raise HTTPException(404, "Conversation not found")
    return row


def summary(c):
    return dict(id=str(c.id), title=c.title, version=c.version, updated=c.updated)


@router.post("")
def create(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = Conversation(user_id=user.id)
    db.add(row)
    db.commit()
    return summary(row)


@router.get("")
def conversations(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return [
        summary(c)
        for c in db.query(Conversation)
        .filter_by(user_id=user.id)
        .order_by(Conversation.updated.desc())
        .limit(100)
    ]


@router.get("/{cid}")
def history(cid: UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    c = owned(db, user.id, cid)
    rows = db.query(Turn).filter_by(conversation_id=cid).order_by(Turn.created.desc()).limit(60).all()
    return dict(
        **summary(c),
        constraints=c.constraints,
        turns=[
            dict(id=str(t.id), message=t.message, events=t.events, finished=t.finished)
            for t in reversed(rows)
        ],
    )


@router.delete("/{cid}")
def delete(cid: UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.query(User).filter_by(id=user.id).with_for_update().one()
    row = owned(db, user.id, cid)
    if db.query(Turn).filter_by(conversation_id=cid, finished=False).first():
        raise HTTPException(409, "Turn in progress")
    db.delete(row)
    db.commit()
    return {"deleted": True}


def cipher(uid, cid):
    key = hashlib.sha256(f"genie:{uid}:{cid}:{signing_secret()}".encode()).digest()
    return Fernet(base64.urlsafe_b64encode(key))


def redact(text):
    return re.sub(r"(?i)bearer\s+\S+|[A-Za-z0-9_.-]{38,}", "[redacted]", text)


@router.post("/{cid}/messages")
@router.post("/{cid}/confirm")
def send(
    cid: UUID,
    body: Submission,
    request: Request,
    authorization: str = Header(),
    user: User = Depends(claim_turn_user),
    db: Session = Depends(get_db),
):
    button = request.url.path.endswith("/confirm")
    if button != bool(body.nonce) or button == bool(body.message.strip()):
        raise HTTPException(422, "Supply only a message or a confirmation nonce")
    uid = user.id
    # Authentication locked the user. Check for concurrent work in a fresh statement.
    load_start = time.perf_counter()
    turns = select(Turn.id).join(Conversation).where(Conversation.user_id == uid)
    now = datetime.now(timezone.utc)
    count = (
        turns.with_only_columns(func.count(), maintain_column_froms=True)
        .where(Turn.created > now - timedelta(minutes=1))
        .correlate(None)
        .scalar_subquery()
    )
    running = turns.where(Turn.finished.is_(False)).correlate(None).exists()
    duplicate = select(Turn.id).where(Turn.id == body.turn_id).exists()
    row = db.execute(
        select(Conversation, count, running, duplicate).where(
            Conversation.id == cid, Conversation.user_id == uid
        )
    ).first()
    if not row:
        raise HTTPException(404, "Conversation not found")
    c, frequency, busy, replay = row
    if c.version != body.version or replay:
        raise HTTPException(409, "Conversation changed. Reload history.")
    if frequency >= 15:
        raise HTTPException(429, "Too many turns. Please wait a minute.")
    if busy:
        for old in db.query(Turn).filter(Turn.id.in_(turns), Turn.finished.is_(False)).all():
            if old.created > now - timedelta(minutes=5):
                raise HTTPException(409, "Another turn is running. Reload history shortly.")
            old.finished = True
    profile = {
        k: getattr(user.profile, k)
        for k in ("city", "diet", "allergens", "default_budget", "profile_version")
    }
    recent = (
        []
        if button or not c.version or YES.fullmatch(body.message.strip())
        else (
            db.query(Turn)
            .filter_by(conversation_id=cid)
            .order_by(Turn.created.desc())
            .limit(settings.agent_max_history_messages // 2)
            .all()
        )
    )
    context = [
        dict(
            user=t.message,
            assistant="".join(e["delta"] for e in t.events if e["type"] == "text_delta")[:1200],
            results=[e.get("items", []) for e in t.events if e["type"] == "recommendations"][-1:],
        )
        for t in reversed(recent)
    ]
    load_ms = round(1000 * (time.perf_counter() - load_start), 2)
    if not button and (
        any(
            secret and secret in body.message
            for secret in (
                settings.gemini_api_key.get_secret_value(),
                settings.groq_api_key.get_secret_value(),
            )
        )
        or authorization[7:].strip() in body.message
    ):
        raise HTTPException(422, "Remove credentials from the message.")
    message = redact(body.message.strip()) if not button else "Confirm order"
    if not c.version:
        c.title = message[:90]
    c.version += 1
    version = c.version
    crypto = cipher(uid, cid)
    try:
        pending = json.loads(crypto.decrypt(c.pending)) if c.pending else None
    except InvalidToken:
        pending = None
        c.pending = None
    if body.nonce and (not pending or pending["nonce"] != str(body.nonce)):
        raise HTTPException(409, "This preview is no longer current.")
    # Consume the public review at admission so a crash cannot replay this consent.
    if pending and pending["stage"] != "UNCERTAIN":
        c.pending = None
    db.add(Turn(id=body.turn_id, conversation_id=cid, message=message))
    db.commit()
    db.close()
    queue = asyncio.Queue()
    events = []

    def emit(kind: Event, **payload):
        event = dict(
            type=kind, conversation_id=str(cid), turn_id=str(body.turn_id), version=version, **payload
        )
        queue.put_nowait(event)
        if kind == "text_delta" and events and events[-1]["type"] == kind:
            events[-1] = {**events[-1], "delta": events[-1]["delta"] + payload["delta"]}
        else:
            events.append(event)

    def persist(final):
        with SessionLocal.begin() as session:
            # Only write the claimed, unfinished turn. A failed second update rolls back both.
            sealed = (
                crypto.encrypt(json.dumps(agent.pending).encode()).decode() if agent.pending else None
            )
            saved = session.execute(
                update(Conversation)
                .where(
                    Conversation.id == cid, Conversation.user_id == uid, Conversation.version == version
                )
                .values(constraints=agent.state.model_dump(exclude_none=True), pending=sealed)
            )
            if saved.rowcount != 1:
                raise Failure("Conversation changed during this turn.")
            logged = session.execute(
                update(Turn)
                .where(Turn.id == body.turn_id, Turn.conversation_id == cid, Turn.finished.is_(False))
                .values(events=list(events), finished=final)
            )
            if logged.rowcount != 1:
                raise Failure("Turn is no longer active.")

    async def checkpoint():
        await run_in_threadpool(persist, False)

    async def usual(rules):
        def read():
            with SessionLocal() as session:
                owner = session.query(User).filter_by(id=uid, is_active=True).one()
                return suggestions(session, owner, None, rules)["items"]
        return await run_in_threadpool(read)

    agent = Agent(settings, create_provider(settings), profile, c.constraints, pending, emit, checkpoint, usual)

    agent.metrics["conversation_load_ms"] = load_ms

    async def produce():
        start = time.monotonic()
        emit("message_start")
        try:
            async with asyncio.timeout(210):
                async with TwiggyMcpAdapter(settings.mcp_base_url, authorization[7:].strip()) as client:
                    await agent.run(client, message, str(body.nonce) if button else None, context)
        except Ask as exc:
            emit("clarification_required", question=str(exc))
        except Failure as exc:
            emit("error", message=str(exc))
        except TimeoutError:
            emit("error", message="Request timed out. Review your cart and orders.")
        except Exception as exc:
            emit("error", message="Genie could not complete this turn. Check your cart and orders.")
            import logging

            logging.getLogger(__name__).warning("Chat failure %s", type(exc).__name__)
        finally:
            agent.metrics["latency_ms"] = round(1000 * (time.monotonic() - start))
            done = dict(
                type="message_done",
                conversation_id=str(cid),
                turn_id=str(body.turn_id),
                version=version,
                metrics=agent.metrics,
            )
            events.append(done)
            try:
                await run_in_threadpool(persist, True)
                queue.put_nowait(done)
            finally:
                queue.put_nowait(None)

    async def stream():
        task = asyncio.create_task(produce())
        try:
            while True:
                try:
                    event = await asyncio.wait_for(queue.get(), 10)
                except TimeoutError:
                    yield ": heartbeat\n\n"
                    continue
                if event is None:
                    break
                yield "data: " + json.dumps(event) + "\n\n"
        finally:
            if (
                not task.done()
                and not button
                and not agent.pending
                and (not events or events[-1]["type"] != "message_done")
            ):
                task.cancel()
            await asyncio.shield(task)

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )
