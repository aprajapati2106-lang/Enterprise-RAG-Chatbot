
import os
import uuid

from io import BytesIO
from docx import Document
from pypdf import PdfReader

from fastapi import APIRouter, Depends, File, UploadFile, HTTPException
from sqlalchemy.orm import Session
from langchain_text_splitters import RecursiveCharacterTextSplitter

import vector_store

from config import MAX_UPLOAD_SIZE_MB
from auth.auth import get_current_user
from database.database import (
    DocumentDB,
    DocumentEnum,
    ParentChunkDB,
    UserDB,
    get_db
)


# Create upload folder
UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

document_router = APIRouter(
    prefix="/documents",
    tags=["documents"]
)


# Chunking
parent_splitter = RecursiveCharacterTextSplitter(
    chunk_size=1000,
    chunk_overlap=200
)

child_splitter = RecursiveCharacterTextSplitter(
    chunk_size=200,
    chunk_overlap=30
)


# Extract text from file
def extract_text(filename, content):

    if filename.endswith(".pdf"):
        reader = PdfReader(BytesIO(content))
        return "\n".join(page.extract_text() or "" for page in reader.pages)

    elif filename.endswith(".txt"):
        return content.decode("utf-8", errors="ignore")

    elif filename.endswith(".docx"):
        doc = Document(BytesIO(content))
        return "\n".join(p.text for p in doc.paragraphs)

    else:
        raise HTTPException(
            status_code=400,
            detail="Only PDF, DOCX and TXT files allowed"
        )


# Process document chunks
def process_chunks(doc, text, db):

    try:
        parents = parent_splitter.split_text(text)
        children = []

        for i, parent_text in enumerate(parents):

            parent = ParentChunkDB(
                document_id=doc.id,
                chunk_index=i,
                content=parent_text
            )

            db.add(parent)
            db.flush()

            child_chunks = child_splitter.split_text(parent_text)

            for child in child_chunks:
                children.append({
                    "text": child,
                    "parent_id": parent.id
                })

        # Store chunks in Pinecone
        if children:
            vector_store.upsert_chunks(
                doc.user_id,
                doc.id,
                doc.filename,
                children
            )

        doc.num_chunks = len(children)

        if children:
            doc.status = DocumentEnum.ready
        else:
            doc.status = DocumentEnum.failed

        db.commit()

        return len(children)

    except Exception as e:
        db.rollback()
        print("Chunk processing error:", e)

        doc.status = DocumentEnum.failed
        doc.num_chunks = 0
        db.commit()

        return 0


# Document response
def document_response(doc):

    return {
        "id": doc.id,
        "filename": doc.filename,
        "status": doc.status.value,
        "num_chunks": doc.num_chunks,
        "created_at": doc.created_at
    }


# Get user's document
def get_document(db, document_id, user):

    doc = db.query(DocumentDB).filter(
        DocumentDB.id == document_id,
        DocumentDB.user_id == user.id
    ).first()

    if not doc:
        raise HTTPException(
            status_code=404,
            detail="Document not found"
        )

    return doc


# 1. Upload Document
@document_router.post("/upload")
def upload_document(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: UserDB = Depends(get_current_user)
):

    if not file.filename:
        raise HTTPException(400, "File name missing")

    max_size = MAX_UPLOAD_SIZE_MB * 1024 * 1024
    content = file.file.read(max_size + 1)

    if not content:
        raise HTTPException(400, "File is empty")

    if len(content) > max_size:
        raise HTTPException(413, "File is too large")

    text = extract_text(file.filename.lower(), content)

    if not text.strip():
        raise HTTPException(400, "No text found")

    ext = os.path.splitext(file.filename)[1].lower()
    path = os.path.join(UPLOAD_DIR, uuid.uuid4().hex + ext)

    with open(path, "wb") as f:
        f.write(content)

    doc = DocumentDB(
        user_id=user.id,
        filename=os.path.basename(file.filename)[:255],
        status=DocumentEnum.processing,
        stored_path=path
    )

    db.add(doc)
    db.commit()
    db.refresh(doc)

    chunks = process_chunks(doc, text, db)

    db.refresh(doc)

    return {
        "document_id": doc.id,
        "filename": doc.filename,
        "chunks": chunks,
        "status": doc.status.value
    }


# 2. Get All Documents
@document_router.get("")
def get_documents(
    user: UserDB = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    docs = db.query(DocumentDB).filter(
        DocumentDB.user_id == user.id
    ).order_by(DocumentDB.created_at.desc()).all()

    return [document_response(doc) for doc in docs]


# 3. Delete Document
@document_router.delete("/{id}")
def delete_document(
    id: int,
    user: UserDB = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    doc = get_document(db, id, user)

    vector_store.delete_document(user.id, doc.id)

    if os.path.exists(doc.stored_path):
        os.remove(doc.stored_path)

    db.query(ParentChunkDB).filter(
        ParentChunkDB.document_id == doc.id
    ).delete()

    db.delete(doc)
    db.commit()

    return {
        "message": "Document deleted successfully"
    }


# 4. Reprocess Document
@document_router.post("/{id}/reprocess")
def reprocess_document(
    id: int,
    user: UserDB = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    doc = get_document(db, id, user)

    if not os.path.exists(doc.stored_path):
        raise HTTPException(404, "Original file not found")

    with open(doc.stored_path, "rb") as f:
        content = f.read()

    text = extract_text(doc.filename.lower(), content)

    if not text.strip():
        raise HTTPException(400, "No text found")

    doc.status = DocumentEnum.processing
    db.commit()

    chunks = process_chunks(doc, text, db)

    db.refresh(doc)

    return {
        "document_id": doc.id,
        "status": doc.status.value,
        "chunks": chunks
    }
