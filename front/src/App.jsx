import { useState, useEffect } from 'react';
import './App.css';

const API = "http://localhost:8000";

async function deriveFernetKey(username, passwordHash) {
  const encoder = new TextEncoder();
  const data = encoder.encode(username + passwordHash);
  const hashBuffer = await crypto.subtle.digest("SHA-256", data);
  const bytes = new Uint8Array(hashBuffer);
  let binary = "";
  bytes.forEach(b => binary += String.fromCharCode(b));
  let base64 = btoa(binary)
    .replace(/\+/g, '-')
    .replace(/\//g, '_');
  return base64;
}

const truncate = (str, n) => (str?.length > n) ? str.substr(0, n - 1) + "..." : str;

function App() {
  const [user, setUser] = useState(() => {
    const saved = localStorage.getItem('user');
    return saved ? JSON.parse(saved) : null;
  });

  const [isLogin, setIsLogin] = useState(true);
  const [isLoading, setIsLoading] = useState(false);
  const [todos, setTodos] = useState([]);
  const [filter, setFilter] = useState('All');
  const [encryptionKey, setEncryptionKey] = useState(() => {
    return localStorage.getItem('encryptionKey') || null;
  });
  const [selectedTask, setSelectedTask] = useState(null);

  const [title, setTitle] = useState('');
  const [desc, setDesc] = useState('');
  const [file, setFile] = useState(null);

  const refreshAccessToken = async () => {
    if (!user?.refresh_token) return null;
    const formData = new FormData();
    formData.append("refresh_token", user.refresh_token);
    const res = await fetch(`${API}/auth/refresh`, {
      method: "POST",
      body: formData
    });
    if (!res.ok) {
      handleLogout();
      return null;
    }
    const data = await res.json();
    const updatedUser = { ...user, access_token: data.access_token };
    setUser(updatedUser);
    localStorage.setItem("user", JSON.stringify(updatedUser));
    return data.access_token;
  };

  const authFetch = async (url, options = {}) => {
    let token = user?.access_token;
    let res = await fetch(url, {
      ...options,
      headers: { ...(options.headers || {}), Authorization: `Bearer ${token}` }
    });
    if (res.status === 401) {
      token = await refreshAccessToken();
      if (!token) return res;
      res = await fetch(url, {
        ...options,
        headers: { ...(options.headers || {}), Authorization: `Bearer ${token}` }
      });
    }
    return res;
  };
  const loadTasks = async () => {
    const res = await authFetch(`${API}/tasks?fernet_key=${encryptionKey}`);
    if (!res.ok) return;
    const data = await res.json();

    const tasksWithMedia = await Promise.all(data.map(async t => {
      let mediaUrl = null;
      if (t.has_media) {
        const mediaRes = await authFetch(`${API}/tasks/${t.uuid}/media`);
        if (mediaRes.ok) {
          const blob = await mediaRes.blob();
          mediaUrl = URL.createObjectURL(blob);
        }
      }
      return {
        id: t.uuid,
        title: t.task_title,
        desc: t.task_description || '',
        completed: t.completed === 1,
        mediaUrl,
        mediaType: t.media_type || null,
        mediaName: t.media_name || null,
      };
    }));

    setTodos(tasksWithMedia);
  };

  useEffect(() => {
    if (user && encryptionKey) loadTasks();
  }, [user, encryptionKey]);

  const handleAuth = async (e) => {
    e.preventDefault();
    setIsLoading(true);

    const username = e.target.username.value;
    const password = e.target.password.value;
    const confirm = e.target.confirm?.value;

    if (!isLogin && password !== confirm) {
      alert("Passwords do not match");
      setIsLoading(false);
      return;
    }

    const formData = new FormData();
    formData.append("username", username);
    formData.append("password", password);

    try {
      if (!isLogin) {
        const signupRes = await fetch(`${API}/auth/signup`, {
          method: "POST",
          body: formData
        });
        if (!signupRes.ok) throw new Error("Signup failed");
      }

      const loginForm = new FormData();
      loginForm.append("username", username);
      loginForm.append("password", password);

      const loginRes = await fetch(`${API}/auth/login`, {
        method: "POST",
        body: loginForm
      });

      if (!loginRes.ok) throw new Error("Authentication failed");
      const data = await loginRes.json();

      if (data.username && data.password_hash) {
        const key = await deriveFernetKey(data.username, data.password_hash);
        setEncryptionKey(key);
        localStorage.setItem("encryptionKey", key);
      }

      const loggedUser = {
        access_token: data.access_token,
        refresh_token: data.refresh_token,
        username: data.username
      };
      setUser(loggedUser);
      localStorage.setItem("user", JSON.stringify(loggedUser));

    } catch (err) {
      alert(err.message);
    }
    setIsLoading(false);
  };

  const handleLogout = () => {
    setUser(null);
    setEncryptionKey(null);
    localStorage.removeItem("user");
    localStorage.removeItem("encryptionKey");
  };

  const addTask = async (e) => {
    e.preventDefault();
    if (!title.trim()) return;

    const formData = new FormData();
    formData.append("title", title);
    formData.append("description", desc);
    formData.append("fernet_key", encryptionKey);
    if (file) formData.append("media", file);

    const res = await authFetch(`${API}/tasks`, {
      method: "POST",
      body: formData
    });

    if (!res.ok) {
      alert("Failed to create task");
      return;
    }

    const data = await res.json();
    const mediaUrl = file ? URL.createObjectURL(file) : null;

    setTodos([
      {
        id: data.task_uuid,
        title,
        desc,
        completed: false,
        mediaUrl,
        mediaType: file ? file.type : null,
        mediaName: file ? file.name : null,
      },
      ...todos
    ]);

    setTitle('');
    setDesc('');
    setFile(null);
  };

  const toggleComplete = async (id, current) => {
    const formData = new FormData();
    formData.append("completed", current ? 0 : 1);
    const res = await authFetch(`${API}/tasks/${id}`, {
      method: "PATCH",
      body: formData
    });
    if (!res.ok) return;
    setTodos(todos.map(t => t.id === id ? { ...t, completed: !current } : t));
  };

  const deleteTask = async (id) => {
    const res = await authFetch(`${API}/tasks/${id}`, { method: "DELETE" });
    if (!res.ok) return;
    const task = todos.find(t => t.id === id);
    if (task?.mediaUrl) URL.revokeObjectURL(task.mediaUrl);
    if (selectedTask?.id === id) setSelectedTask(null);
    setTodos(todos.filter(t => t.id !== id));
  };

  const filteredTodos = todos.filter(t => {
    if (filter === 'Active') return !t.completed;
    if (filter === 'Completed') return t.completed;
    return true;
  });

  // --- Auth View ---
  if (!user) {
    return (
      <div className="centered-view">
        <form className="auth-card" onSubmit={handleAuth}>
          <span className="brand">K ToDo</span>
          <h2>{isLogin ? "Welcome Back" : "Create Account"}</h2>
          <input name="username" placeholder="Username" required />
          <input name="password" type="password" minLength={8} placeholder="Password" required />
          {!isLogin && (
            <input name="confirm" type="password" minLength={8} placeholder="Confirm Password" required />
          )}
          <button type="submit" disabled={isLoading} className="main-btn">
            {isLoading ? "Processing..." : (isLogin ? "Sign In" : "Sign Up")}
          </button>
          <p className="auth-toggle" onClick={() => setIsLogin(!isLogin)}>
            {isLogin ? "Need an account? Sign up" : "Have an account? Log in"}
          </p>
        </form>
      </div>
    );
  }

  // --- Main View ---
  return (
    <div className="centered-view">
      <div className="app-content">

        <header className="main-header">
          <span className="brand">K ToDo</span>
          <button onClick={handleLogout} className="logout-btn">Logout</button>
        </header>

        <section className="input-section">
          <form className="task-form" onSubmit={addTask}>
            <input
              placeholder="Task Title"
              value={title}
              onChange={e => setTitle(e.target.value)}
            />
            <textarea
              placeholder="Description (Optional)"
              className="no-resize"
              value={desc}
              onChange={e => setDesc(e.target.value)}
            />
            <div className="form-footer">
              <label className="file-input-label">
                <input type="file" onChange={(e) => setFile(e.target.files[0])} hidden />
                {file ? '📎 Attached' : 'Attach Media'}
              </label>
              <button type="submit" disabled={isLoading} className="create-btn">
                {isLoading ? 'Creating...' : 'Create Task'}
              </button>
            </div>
          </form>
        </section>

        <nav className="filter-nav">
          {['All', 'Active', 'Completed'].map(f => (
            <button
              key={f}
              className={filter === f ? 'active' : ''}
              onClick={() => setFilter(f)}
            >{f}</button>
          ))}
        </nav>

        <div className="todo-list">
          {filteredTodos.map(todo => (
            <div key={todo.id} className={`todo-card ${todo.completed ? 'done' : ''} ${todo.mediaUrl ? 'has-media' : ''}`}>
              <div className="todo-body" onClick={() => toggleComplete(todo.id, todo.completed)}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                  <h3>{todo.title}</h3>
                  {todo.mediaUrl && <span className="media-tag">MEDIA</span>}
                </div>
                <p>{truncate(todo.desc, 60)}</p>
              </div>

              <div className="todo-actions">
                {(todo.mediaUrl || (todo.desc && todo.desc.length > 60)) && (
                  <button className="expand-btn" onClick={() => setSelectedTask(todo)}>↗</button>
                )}
                <button className="delete-btn" onClick={() => deleteTask(todo.id)}>&times;</button>
              </div>
            </div>
          ))}
        </div>

        <footer className="info-footer">
          <p>{todos.filter(t => !t.completed).length} tasks remaining | Created by K.Smidins</p>
        </footer>
      </div>

      {/* Modal */}
      {selectedTask && (
        <div className="modal-overlay" onClick={() => setSelectedTask(null)}>
          <div className="modal-content" onClick={e => e.stopPropagation()}>
            <header className="modal-header">
              <h2>{selectedTask.title}</h2>
              <button onClick={() => setSelectedTask(null)} className="close-btn">&times;</button>
            </header>

            <div className="modal-scroll-area">
              <p className="modal-desc">{selectedTask.desc || "No description provided."}</p>

              {selectedTask.mediaUrl && (
                <div className="media-viewer">
                  <span className="media-label">Attachment: {selectedTask.mediaName}</span>
                  {selectedTask.mediaType?.startsWith('image/') ? (
                    <img src={selectedTask.mediaUrl} alt="attachment" />
                  ) : selectedTask.mediaType?.startsWith('video/') ? (
                    <video src={selectedTask.mediaUrl} controls />
                  ) : (
                    <div className="file-fallback">Document Attached</div>
                  )}
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default App;