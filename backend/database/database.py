from dotenv import load_dotenv
load_dotenv(override=True)
from sqlalchemy import Column,String,Integer,ForeignKey,create_engine,Boolean,DateTime,func,Text,Numeric
from sqlalchemy.orm import sessionmaker,declarative_base,Session,relationship
from datetime import timedelta,datetime
from sqlalchemy import Enum as DOCEnum
import enum
import os

engine = create_engine(
    os.getenv("DATABASE_URL")
)

SessionLocal =  sessionmaker(bind=engine,autoflush=False,autocommit=False)



Base = declarative_base()

class DocumentEnum(enum.Enum):
    processing = "processing"
    ready = "ready"
    failed = "failed"



class UserDB(Base):
    __tablename__ = "users_table"
    id = Column(Integer,autoincrement=True,nullable=False,primary_key=True)
    first_name = Column(String(255),nullable=False)
    last_name = Column(String(255),nullable=False)
    username = Column(String(100),nullable=False,unique=True)
    password = Column(String(255),nullable=False)
    email = Column(String(255),nullable=False)
    is_admin = Column(Boolean,default=False)
    
    created_at = Column(DateTime,default=datetime.utcnow)
    updated_at = Column(DateTime,default=datetime.utcnow)
    refresh_token = relationship("RefreshTokenDB",back_populates = "users",cascade="all,delete-orphan")
    


class RefreshTokenDB(Base):
    __tablename__ = "refresh_token_table"
    id = Column(Integer,primary_key=True,autoincrement=True,nullable=False)
    refresh_token = Column(String(255),nullable=False)
    user_id = Column(Integer,ForeignKey("users_table.id",ondelete="CASCADE"),nullable=False)
    expires_at = Column(DateTime,default=datetime.utcnow)

    users = relationship("UserDB",back_populates="refresh_token")
    created_at = Column(DateTime,default=datetime.utcnow)
    

class DocumentDB(Base):
    __tablename__ = "documents_table"
    id = Column(Integer,autoincrement=True,nullable=False,primary_key=True)
    user_id = Column(Integer,ForeignKey("users_table.id",ondelete="CASCADE"),nullable=False)
    filename = Column(String(255),nullable=False)
    status = Column(DOCEnum(DocumentEnum),nullable=False,default=DocumentEnum.processing)
    num_chunks = Column(Integer,default=0)
    stored_path = Column(String(255),nullable=False)

    created_at = Column(DateTime,server_default=func.now())

class ParentChunkDB(Base):
    __tablename__ = "parent_chunk_table"
    id = Column(Integer,primary_key=True,nullable=False,autoincrement=True)
    document_id = Column(Integer,ForeignKey("documents_table.id",ondelete="CASCADE"),nullable=False)
    chunk_index = Column(Integer,nullable=True)
    content = Column(Text,nullable=False)

class ConversationDB(Base):
    __tablename__ = "conversation_table"
    id = Column(Integer,primary_key=True,nullable=False,autoincrement=True)
    user_id = Column(Integer,ForeignKey("users_table.id",ondelete="CASCADE"),nullable=False)
    title = Column(String(255))
    created_at = Column(DateTime,default=datetime.utcnow)

    chat_messages = relationship("ChatMessageDB",back_populates="conversations", cascade="all, delete-orphan")

class ChatMessageDB(Base):
    __tablename__ = "chat_message_table"
    id = Column(Integer,primary_key=True,nullable=False,autoincrement=True)
    conversation_id = Column(Integer,ForeignKey("conversation_table.id",ondelete="CASCADE"),nullable=False)
    question = Column(Text)
    answer = Column(Text)
    
    model = Column(String(255),nullable=False)
    prompt_tokens = Column(Integer,nullable=False,default=0)
    total_tokens = Column(Integer,nullable=False,default=0)
    cost = Column(Numeric(10,6),default=0)
    
    
    conversations = relationship("ConversationDB",back_populates="chat_messages")


    created_at = Column(DateTime,default=datetime.utcnow)




Base.metadata.create_all(bind=engine)



def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()