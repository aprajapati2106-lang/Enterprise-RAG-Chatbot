import { useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import { api } from "../api";

export default function Chat() {
  const [chats, setChats] = useState([]);
  const [docs, setDocs] = useState([]);
  const [chatId, setChatId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [documentId, setDocumentId] = useState("");
  const [question, setQuestion] = useState("");
  const [pending, setPending] = useState(""); // javab ni rah jovato savaal
  const [error, setError] = useState("");
  const bottomRef = useRef(null);

  useEffect(() => {
    api.chats().then(setChats).catch((e) => setError(e.message));
    api
      .documents()
      .then((list) => setDocs(list.filter((d) => d.status === "ready")))
      .catch((e) => setError(e.message));
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }, [messages, pending]);

  function newChat() {
    setChatId(null);
    setMessages([]);
    setError("");
  }

  async function openChat(id) {
    setError("");
    try {
      const data = await api.chat(id);
      setChatId(data.id);
      setMessages(data.messages);
    } catch (e) {
      setError(e.message);
    }
  }

  async function removeChat(id) {
    if (!window.confirm("Do you want to delete this chat?")) return;
    try {
      await api.deleteChat(id);
      if (id === chatId) newChat();
      setChats(await api.chats());
    } catch (e) {
      setError(e.message);
    }
  }

  async function handleAsk(e) {
    e.preventDefault();
    const q = question.trim();
    if (!q || pending) return;
    setError("");
    setPending(q);
    setQuestion("");
    try {
      const res = await api.ask(q, chatId, documentId);
      setChatId(res.conversation_id);
      setMessages((old) => [...old, { question: q, answer: res.answer }]);
      setChats(await api.chats());
    } catch (err) {
      setError(err.message);
      setQuestion(q); 
    } finally {
      setPending("");
    }
  }

  return (
    <div className="chat-layout">
      <aside className="chat-sidebar">
        <button onClick={newChat} disabled={!!pending}>New chat</button>
        <ul>
          {chats.map((c) => (
            <li key={c.id} className={c.id === chatId ? "selected" : ""}>
              <button className="plain" onClick={() => openChat(c.id)} disabled={!!pending}>{c.title}</button>
              <button className="plain" aria-label="Delete chat" onClick={() => removeChat(c.id)} disabled={!!pending}>✕</button>
            </li>
          ))}
        </ul>
      </aside>

      <section className="chat-main">
        <select value={documentId} onChange={(e) => setDocumentId(e.target.value)}>
          <option value="">All documents</option>
          {docs.map((d) => (
            <option key={d.id} value={d.id}>{d.filename}</option>
          ))}
        </select>

        <div className="messages">
          {messages.length === 0 && !pending && <p>Ask a question about your documents.</p>}
          {messages.map((m, i) => (
            <div className="turn" key={i}>
              <div className="question">{m.question}</div>
              <div className="answer"><ReactMarkdown>{m.answer}</ReactMarkdown></div>
            </div>
          ))}
          {pending && (
            <div className="turn">
              <div className="question">{pending}</div>
              <div className="answer"><p>thinking...</p></div>
            </div>
          )}
          <div ref={bottomRef} />
        </div>

        {error && <p className="error">{error}</p>}

        <form className="ask" onSubmit={handleAsk}>
          <input placeholder="Ask a question..." value={question} onChange={(e) => setQuestion(e.target.value)} maxLength={2000} />
          <button disabled={!!pending || !question.trim()}>Send</button>
        </form>
      </section>
    </div>
  );
}
