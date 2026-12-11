from fastapi import APIRouter, Depends, HTTPException
from google import genai
from sqlalchemy.orm import Session

import vector_store
from auth.auth import get_current_user
from config import GEMINI_API_KEY, GEMINI_MODEL
from database.database import (
    ChatMessageDB, ConversationDB, DocumentDB, ParentChunkDB, UserDB, get_db
)

router = APIRouter(prefix="/chats", tags=["chats"])

client = genai.Client(api_key=GEMINI_API_KEY)

INPUT_PRICE_PER_M = 0.0
OUTPUT_PRICE_PER_M = 0.0


def get_parent_chunks(hits: list[dict], user_id: int, db: Session) -> list[ParentChunkDB]:
    parent_ids = list(dict.fromkeys(h["parent_id"] for h in hits if h["parent_id"] is not None))
    if not parent_ids:
        return []
    # fakt e j user na documents na parent chunks
    rows = (
        db.query(ParentChunkDB)
        .join(DocumentDB, DocumentDB.id == ParentChunkDB.document_id)
        .filter(ParentChunkDB.id.in_(parent_ids), DocumentDB.user_id == user_id)
        .all()
    )
    by_id = {p.id: p for p in rows}
    return [by_id[i] for i in parent_ids if i in by_id]


@router.post("/ask")
def ask_query(
    query: str,
    chat_id: int | None = None,
    document_id: int | None = None,
    user: UserDB = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not query.strip():
        raise HTTPException(status_code=400, detail="Question khali che")

    convo = None
    if chat_id:
        convo = (
            db.query(ConversationDB)
            .filter(ConversationDB.id == chat_id, ConversationDB.user_id == user.id)
            .first()
        )
        if convo is None:
            raise HTTPException(status_code=404, detail="No Conversation found...!")

    
    try:
        hits = vector_store.search(user.id, query, top_k=10, document_id=document_id)
    except Exception as e:
        print("search failed:", e)
        raise HTTPException(status_code=503, detail="Search is temporarily unavailable")

   
    parents = get_parent_chunks(hits, user.id, db)
    if not parents:
        raise HTTPException(
            status_code=404,
            detail="No relevant documents found for your question. Please upload documents first.",
        )

   
    context = "\n\n--\n\n".join(p.content for p in parents)
    prompt = (
        "Answer the question using ONLY the context below.\n"
        "If the answer is not in the context, say \"I couldn't find that in your documents.\"\n\n"
        f"Context : {context}\n"
        f"Question : {query}\n"
        "Answer : "
    )

    try:
        response = client.models.generate_content(model=GEMINI_MODEL, contents=prompt)
    except Exception as e:
        print("gemini failed:", e)
        raise HTTPException(status_code=502, detail="AI service error...")

    answer = response.text or "I couldn't generate an answer."

    usage = response.usage_metadata
    prompt_token = (usage.prompt_token_count or 0) if usage else 0
    total_token = (usage.total_token_count or 0) if usage else 0
    output_token = max(total_token - prompt_token, 0)
    cost = round(
        (prompt_token / 1_000_000) * INPUT_PRICE_PER_M
        + (output_token / 1_000_000) * OUTPUT_PRICE_PER_M,
        6,
    )

    
    if convo is None:
        convo = ConversationDB(user_id=user.id, title=query[:60])
        db.add(convo)
        db.flush()

    db.add(ChatMessageDB(
        conversation_id=convo.id,
        model=GEMINI_MODEL,
        prompt_tokens=prompt_token,
        total_tokens=total_token,
        question=query,
        answer=answer,
        cost=cost,
    ))
    db.commit()

    return {
        "conversation_id": convo.id,
        "model": GEMINI_MODEL,
        "question": query,
        "answer": answer,
        "prompt_token": prompt_token,
        "total_token": total_token,
        "cost": cost,
    }


@router.get("/history")
def get_chats(user: UserDB = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = (
        db.query(ConversationDB)
        .filter(ConversationDB.user_id == user.id)
        .order_by(ConversationDB.created_at.desc())
        .all()
    )
    return [{"id": c.id, "title": c.title, "created_at": c.created_at} for c in rows]


@router.get("/history/{conversation_id}")
def get_single_conversation(
    conversation_id: int,
    user: UserDB = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    convo = (
        db.query(ConversationDB)
        .filter(ConversationDB.id == conversation_id, ConversationDB.user_id == user.id)
        .first()
    )
    if convo is None:
        raise HTTPException(status_code=404, detail="No Conversation found to retrieve")

    messages = (
        db.query(ChatMessageDB)
        .filter(ChatMessageDB.conversation_id == convo.id)
        .order_by(ChatMessageDB.id.asc())
        .all()
    )
    return {
        "id": convo.id,
        "title": convo.title,
        "messages": [
            {
                "question": m.question,
                "answer": m.answer,
                "cost": float(m.cost or 0),
                "created_at": m.created_at,
            }
            for m in messages
        ],
    }


@router.delete("/history/{conversation_id}")
def delete_conversation(
    conversation_id: int,
    user: UserDB = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    convo = (
        db.query(ConversationDB)
        .filter(ConversationDB.id == conversation_id, ConversationDB.user_id == user.id)
        .first()
    )
    if convo is None:
        raise HTTPException(status_code=404, detail="No Conversation found to delete")

    db.delete(convo)
    db.commit()
    return {"message": "conversation deleted"}