import { NavLink } from "react-router-dom";
import { useAuth } from "../AuthContext";

export default function Navbar() {
  const { user, logout } = useAuth();

  return (
    <nav className="navbar">
      <strong>RAG Chatbot</strong>
      {user && (
        <div className="nav-links">
          <NavLink to="/documents">Documents</NavLink>
          <NavLink to="/chat">Chat</NavLink>
          <span>{user.first_name}</span>
          <button onClick={logout}>Logout</button>
        </div>
      )}
    </nav>
  );
}
