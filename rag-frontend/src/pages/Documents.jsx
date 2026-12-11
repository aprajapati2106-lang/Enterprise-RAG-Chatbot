import { useEffect, useRef, useState } from "react";
import { api } from "../api";

export default function Documents() {
  const [docs, setDocs] = useState([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(""); 
  const fileRef = useRef(null);

  async function load() {
    try {
      setDocs(await api.documents());
    } catch (e) {
      setError(e.message);
    }
  }

  useEffect(() => {
    api.documents().then(setDocs).catch((e) => setError(e.message));
  }, []);

  
  async function run(label, action) {
    setError("");
    setBusy(label);
    try {
      await action();
    } catch (e) {
      setError(e.message);
    } finally {
      await load();
      setBusy("");
    }
  }

  function handleUpload(e) {
    e.preventDefault();
    const file = fileRef.current.files[0];
    if (!file) return setError("Pehla file select karo");
    run("uploading...", async () => {
      const result = await api.uploadDocument(file);
      fileRef.current.value = "";
      if (result.status === "failed") {
        throw new Error("File upload failed: " + result.error);
      }
    });
  }

  function handleDelete(doc) {
    if (!window.confirm(`"${doc.filename}" will be deleted.`)) return;
    run("Deleting...", () => api.deleteDocument(doc.id));
  }

  return (
    <>
      <h2>Documents</h2>

      <form className="upload" onSubmit={handleUpload}>
        <input type="file" accept=".pdf,.docx,.txt" ref={fileRef} />
        <button disabled={!!busy}>Upload</button>
      </form>

      {busy && <p>{busy}</p>}
      {error && <p className="error">{error}</p>}

      {docs.length === 0 ? (
        <p>No documents found.</p>
      ) : (
        <ul className="doc-list">
          {docs.map((doc) => (
            <li key={doc.id}>
              <div>
                <strong>{doc.filename}</strong>
                <div>
                  <span className={`status ${doc.status}`}>{doc.status}</span>{" "}
                  {doc.num_chunks} chunks
                </div>
              </div>
              <div className="actions">
                <button disabled={!!busy} onClick={() => run("reprocessing...", () => api.reprocessDocument(doc.id))}>
                  Reprocess
                </button>
                <button className="danger" disabled={!!busy} onClick={() => handleDelete(doc)}>
                  Delete
                </button>
              </div>
            </li>
          ))}
        </ul>
      )}
    </>
  );
}