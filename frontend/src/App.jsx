import { Projects, Assignee, Invitation } from './Projects';
import { useState, useEffect, useRef } from 'react';
import {
  ArrowDownWideNarrow, ListChecks, LoaderCircle, LogOut, Plus, Send,
  Info, Sparkles, Sunrise
} from 'lucide-react';
import { Auth, Brand, DeleteButton, Modal, Notice } from './Interface';
import { Overview, Task } from './Tasks';
import { statuses } from './statuses';


const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

function invitationFromUrl() {
  return new URLSearchParams(window.location.hash.slice(1)).get('invite');
}

function App() {
  // Authentication State
  const [token, setToken] = useState(localStorage.getItem('token') || '');
  const [user, setUser] = useState(null);
  const [invitation, setInvitation] = useState(invitationFromUrl);
  useEffect(() => {
    function readLink() {
      setInvitation(invitationFromUrl());
    }
    window.addEventListener('hashchange', readLink);
    return () => window.removeEventListener('hashchange', readLink);
  }, []);

  function dismissInvitation() {
    window.history.replaceState(null, '', location.pathname + location.search);
    setInvitation(null);
  }

  const [projects, setProjects] = useState([]);
  const [projectId, setProjectId] = useState(null);
  const [team, setTeam] = useState(false);
  const [assignee, setAssignee] = useState('');
  const [revision, setRevision] = useState(0);
  const todoRequest = useRef(0);
  const historyRequest = useRef(0);
  const projectRequest = useRef(0);
  const active = projects.find(p => p.id === projectId);
  const workspace = projectId || 'personal';
  const manager = active?.role === 'manager';
  const statusOnly = todo => active && !manager && todo.created_by !== user?.id;
  const refreshTasks = () => setRevision(n => n + 1);

  // App States
  const [todos, setTodos] = useState([]);
  const [todoNextCursor, setTodoNextCursor] = useState(null);
  const [filter, setFilter] = useState('all');
  const [sortField, setSortField] = useState('created_at');
  const [sortOrder, setSortOrder] = useState('desc');

  const [chatMessages, setChatMessages] = useState([]);
  const [chatNextCursor, setChatNextCursor] = useState(null);
  const [chatInput, setChatInput] = useState('');

  // UI & Loading States
  const [loading, setLoading] = useState(false);
  const [loadingMoreTodos, setLoadingMoreTodos] = useState(false);
  const [chatLoading, setChatLoading] = useState(false);
  const [loadingMoreChat, setLoadingMoreChat] = useState(false);
  const [error, setError] = useState('');
  const [showAddModal, setShowAddModal] = useState(false);
  const [showEditModal, setShowEditModal] = useState(false);

  const [showAssistantInfo, setShowAssistantInfo] = useState(false);
  const [tokenError, setTokenError] = useState('');

  // Email/Password Authentication States
  const [authMode, setAuthMode] = useState('login');
  const [emailInput, setEmailInput] = useState('');
  const [passwordInput, setPasswordInput] = useState('');

  // Form States for Todo
  const [todoTitle, setTodoTitle] = useState('');
  const [todoDesc, setTodoDesc] = useState('');
  const [todoDeadline, setTodoDeadline] = useState('');
  const [currentEditTodo, setCurrentEditTodo] = useState(null);

  // Chat scroll anchors & refs
  const chatField = useRef(null);
  const [saving, setSaving] = useState(false);
  const chatEndRef = useRef(null);
  const skipAutoScrollRef = useRef(false);

  const handleLogout = () => {
    setAuthMode('login');
    setEmailInput('');
    setPasswordInput('');
    setTokenError('');
    todoRequest.current++;
    historyRequest.current++;
    projectRequest.current++;
    setProjects([]);
    setProjectId(null);
    setTeam(false);
    setShowAddModal(false);
    setShowEditModal(false);
    setShowAssistantInfo(false);
    setChatInput('');
    setError('');
    setToken('');
    localStorage.removeItem('token');
    setUser(null);
    setTodos([]);
    setTodoNextCursor(null);
    setChatMessages([]);
    setChatNextCursor(null);
  };

  // API Call: Fetch User Info
  const fetchUserData = async () => {
    try {
      const res = await fetch(`${API_URL}/api/auth/me`, {
        headers: { 'Authorization': `Bearer ${token}` }
      });
      if (res.ok) {
        const data = await res.json();
        setUser(data);
      } else {
        handleLogout();
      }
    } catch (err) {
      console.error("Error fetching user info:", err);
    }
  };

  function selectProject(project, wholeTeam = false) {
    const id = project?.id || null;
    if (id !== projectId) {
      historyRequest.current++;
      setChatMessages([]);
      setChatNextCursor(null);
      setChatInput('');
    }
    todoRequest.current++;
    setTodos([]);
    setTodoNextCursor(null);
    setProjectId(id);
    setTeam(wholeTeam);
    setFilter('all');
    setError('');
    refreshTasks();
  }

  async function fetchProjects() {
    const request = ++projectRequest.current;
    try {
      const res = await fetch(`${API_URL}/api/projects`, {
        headers: { Authorization: `Bearer ${token}` }
      });
      const data = await res.json();
      if (request !== projectRequest.current) return;
      if (res.status === 401) return handleLogout();
      if (!res.ok) throw new Error();
      setProjects(data);
    } catch {
      if (request === projectRequest.current) setError('Không thể tải danh sách dự án.');
    }
  }

  async function saveProject(action, value) {
    const creating = action === 'create';
    const operation = action === 'cancel' ? 'invitations/cancel' : 'members';
    const path = creating ? 'projects' : `projects/${projectId}/${operation}`;
    const res = await fetch(`${API_URL}/api/${path}`, {
      method: 'POST',
      headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' },
      body: JSON.stringify(creating ? { name: value } : { email: value })
    });
    const data = await res.json();
    if (!res.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'Vui lòng kiểm tra tên dự án hoặc địa chỉ email.');
    projectRequest.current++;
    setProjects(prev => creating ? [data, ...prev] : prev.map(p => p.id === data.id ? data : p));
    if (creating) selectProject(data);
  }

  function joinProject(project) {
    projectRequest.current++;
    setProjects(prev => [project, ...prev.filter(item => item.id !== project.id)]);
    selectProject(project);
    dismissInvitation();
  }

  // API Call: Fetch Todos (with pagination, status filter, and sort allowlist)
  const fetchTodos = async (reset = true) => {
    if (!token) return;
    const request = ++todoRequest.current;
    try {
      if (reset) {
        setLoading(true);
      } else {
        setLoadingMoreTodos(true);
      }

      let url = `${API_URL}/api/todos?project_id=${workspace}&team=${team}&limit=10&sort=${sortField}&order=${sortOrder}`;
      if (filter !== 'all') {
        url += `&status=${filter}`;
      }
      if (!reset && todoNextCursor) {
        url += `&cursor=${encodeURIComponent(todoNextCursor)}`;
      }

      const res = await fetch(url, {
        headers: { 'Authorization': `Bearer ${token}` }
      });

      if (res.ok) {
        const data = await res.json();
        if (request !== todoRequest.current) return;
        const newItems = data.items || (Array.isArray(data) ? data : []);
        const newCursor = data.next_cursor || null;

        if (reset) {
          setTodos(newItems);
        } else {
          setTodos(prev => {
            const existingIds = new Set(prev.map(t => t.id));
            const uniqueNew = newItems.filter(t => !existingIds.has(t.id));
            return [...prev, ...uniqueNew];
          });
        }
        setTodoNextCursor(newCursor);
      } else {
        const data = await res.json();
        if (request === todoRequest.current) setError(data.detail || 'Lỗi khi tải danh sách công việc');
      }
    } catch (err) {
      console.error("Error fetching todos:", err);
      if (request === todoRequest.current) setError('Lỗi kết nối khi tải danh sách công việc');
    } finally {
      if (request === todoRequest.current) {
        setLoading(false);
        setLoadingMoreTodos(false);
      }
    }
  };

  // API Call: Fetch Chat History (with pagination & prepending older history)
  const fetchChatHistory = async (reset = true) => {
    if (!token) return;
    const request = ++historyRequest.current;
    try {
      if (!reset) {
        setLoadingMoreChat(true);
      }

      let url = `${API_URL}/api/chat/history?project_id=${workspace}&limit=10`;
      if (!reset && chatNextCursor) {
        url += `&cursor=${encodeURIComponent(chatNextCursor)}`;
      }

      const res = await fetch(url, {
        headers: { 'Authorization': `Bearer ${token}` }
      });

      if (res.ok) {
        const data = await res.json();
        if (request !== historyRequest.current) return;
        const newItems = data.items || data.messages || [];
        const newCursor = data.next_cursor || null;

        if (reset) {
          setChatMessages(newItems);
        } else {
          setChatMessages(prev => {
            const existingKeys = new Set(prev.map(m => `${m.sender}-${m.timestamp}-${m.content}`));
            const uniqueOlder = newItems.filter(m => !existingKeys.has(`${m.sender}-${m.timestamp}-${m.content}`));
            return [...uniqueOlder, ...prev];
          });
        }
        setChatNextCursor(newCursor);
      }
    } catch (err) {
      console.error("Error fetching chat history:", err);
    } finally {
      setLoadingMoreChat(false);
    }
  };

  // Auto-scroll chat history unless user is prepending older messages
  useEffect(() => {
    if (skipAutoScrollRef.current) {
      skipAutoScrollRef.current = false;
      return;
    }
    const history = chatEndRef.current?.parentElement;
    if (history) history.scrollTop = history.scrollHeight;
  }, [chatMessages, chatLoading]);

  // Load User Details and Chat History upon authentication
  useEffect(() => {
    if (!token) {
      localStorage.removeItem('token');
      return;
    }
    localStorage.setItem('token', token);
    // eslint-disable-next-line react-hooks/set-state-in-effect
    fetchUserData();
    fetchProjects();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token]);

  useEffect(() => {
    if (!token) return;
    // eslint-disable-next-line react-hooks/set-state-in-effect
    fetchChatHistory(true);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token, workspace]);

  // Fetch / Refetch Todos when token, filter, sortField, or sortOrder changes
  useEffect(() => {
    if (!token) return;
    // eslint-disable-next-line react-hooks/set-state-in-effect
    fetchTodos(true);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token, filter, sortField, sortOrder, workspace, team, revision]);

  async function handleGoogleAuth(token, password) {
    setError('');
    try {
      const res = await fetch(`${API_URL}/api/auth/google-login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ token, password })
      });
      const data = await res.json();
      if (res.status === 409 && data.detail?.code === 'password_required') {
        return data.detail.email;
      }
      if (!res.ok || !data.access_token) {
        setError(typeof data.detail === 'string' ? data.detail : 'Không thể xác thực tài khoản Google.');
        return;
      }
      setPasswordInput('');
      setToken(data.access_token);
    } catch {
      setError('Không thể kết nối đến máy chủ. Vui lòng thử lại.');
    }
  }

  async function deleteOldToken() {
    try {
      const response = await fetch(`${API_URL}/api/users/hf-token`, {
        method: 'DELETE',
        headers: { Authorization: `Bearer ${token}` },
      });
      if (!response.ok) throw new Error();
      setUser(prev => prev && { ...prev, has_hf_token: false });
    } catch {
      setTokenError('Không thể xóa token cũ. Vui lòng thử lại.');
    }
  }

  const handleEmailAuthSubmit = async () => {
    setError('');
    const email = emailInput.trim();
    const password = passwordInput;
    if (!email || !password) return;

    try {
      if (authMode === 'login') {
        const res = await fetch(`${API_URL}/api/auth/login`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ email, password })
        });
        const data = await res.json();
        if (res.ok) {
          setToken(data.access_token);
        } else {
          throw new Error(typeof data.detail === 'string' ? data.detail : 'Kiểm tra lại địa chỉ email và mật khẩu.');
        }
      } else {
        const res = await fetch(`${API_URL}/api/auth/register`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ email, password })
        });
        const data = await res.json();
        if (res.ok) {
          const loginRes = await fetch(`${API_URL}/api/auth/login`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ email, password })
          });
          const loginData = await loginRes.json();
          if (loginRes.ok) {
            setToken(loginData.access_token);
          } else {
            throw new Error(loginData.detail || 'Đăng ký thành công nhưng đăng nhập thất bại.');
          }
        } else {
          throw new Error(typeof data.detail === 'string' ? data.detail : 'Kiểm tra lại địa chỉ email và mật khẩu.');
        }
      }
    } catch (err) {
      setError(err instanceof TypeError ? 'Không thể kết nối đến máy chủ. Vui lòng thử lại.' : err.message);
    }
  };

  const IS_DEV_DEMO_ENABLED = import.meta.env.VITE_DEV_DEMO_ENABLED === 'true';

  const handleLocalBypassLogin = async () => {
    if (!IS_DEV_DEMO_ENABLED) {
      setError('Tính năng demo login bị tắt trong môi trường này.');
      return;
    }
    setError('');
    const email = import.meta.env.VITE_DEV_DEMO_EMAIL || 'testuser@gmail.com';
    const password = import.meta.env.VITE_DEV_DEMO_PASSWORD || 'testpassword123';
    try {
      // 1. Try to login
      let res = await fetch(`${API_URL}/api/auth/login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email, password })
      });

      if (!res.ok) {
        // 2. If login fails, try to register
        const regRes = await fetch(`${API_URL}/api/auth/register`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ email, password })
        });

        if (regRes.ok) {
          // 3. Login again after successful registration
          res = await fetch(`${API_URL}/api/auth/login`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ email, password })
          });
        } else {
          const regData = await regRes.json();
          throw new Error(regData.detail || 'Không thể tạo tài khoản test cục bộ');
        }
      }

      if (res.ok) {
        const data = await res.json();
        setToken(data.access_token);
      } else {
        const data = await res.json();
        throw new Error(data.detail || 'Không thể đăng nhập tài khoản test');
      }
    } catch (err) {
      setError(err.message);
    }
  };


  // Actions: Create Todo
  const handleCreateTodo = async () => {
    setError('');
    if (!todoTitle.trim()) return;

    try {
      const res = await fetch(`${API_URL}/api/todos`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${token}`
        },
        body: JSON.stringify({
          project_id: projectId,
          assignee_id: manager ? assignee : null,
          title: todoTitle,
          description: todoDesc,
          deadline: todoDeadline ? new Date(todoDeadline).toISOString() : null
        })
      });

      if (res.ok) {
        if (manager && assignee !== user.id && !team) selectProject(active, true);
        else refreshTasks();
        setShowAddModal(false);
        setTodoTitle('');
        setTodoDesc('');
        setTodoDeadline('');
      } else {
        const data = await res.json();
        throw new Error(typeof data.detail === 'string' ? data.detail : 'Kiểm tra tiêu đề và mô tả công việc.');
      }
    } catch (err) {
      setError(err.message);
    }
  };

  // Actions: Update Todo (from modal)
  const handleUpdateTodo = async () => {
    setError('');
    if (!currentEditTodo || !todoTitle.trim()) return;

    try {
      const res = await fetch(`${API_URL}/api/todos/${currentEditTodo.id}?project_id=${workspace}`, {
        method: 'PUT',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${token}`
        },
        body: JSON.stringify(statusOnly(currentEditTodo) ? { status: currentEditTodo.status } : {
          assignee_id: manager && assignee !== currentEditTodo.user_id ? assignee : undefined,
          title: todoTitle,
          description: todoDesc,
          status: currentEditTodo.status,
          deadline: todoDeadline ? new Date(todoDeadline).toISOString() : null
        })
      });

      if (res.ok) {
        if (manager && assignee !== user.id && !team) selectProject(active, true);
        else refreshTasks();
        setShowEditModal(false);
        setCurrentEditTodo(null);
        setTodoTitle('');
        setTodoDesc('');
        setTodoDeadline('');
      } else {
        const data = await res.json();
        throw new Error(typeof data.detail === 'string' ? data.detail : 'Kiểm tra thông tin công việc.');
      }
    } catch (err) {
      setError(err.message);
    }
  };

  // Actions: Toggle Complete
  const toggleTodoStatus = async (todo) => {
    const nextStatus = todo.status === 'completed' ? 'pending' : 'completed';
    try {
      const res = await fetch(`${API_URL}/api/todos/${todo.id}?project_id=${workspace}`, {
        method: 'PUT',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${token}`
        },
        body: JSON.stringify({
          status: nextStatus
        })
      });
      if (res.ok) {
        refreshTasks();
      } else setError('Không thể thay đổi trạng thái. Hãy tải lại dự án.');
    } catch {
      setError('Không thể kết nối tới máy chủ.');
    }
  };

  // Actions: Delete Todo
  const handleDeleteTodo = async (id) => {
    try {
      const res = await fetch(`${API_URL}/api/todos/${id}?project_id=${workspace}`, {
        method: 'DELETE',
        headers: { 'Authorization': `Bearer ${token}` }
      });
      if (res.ok) {
        refreshTasks();
      } else setError('Không thể xóa công việc. Hãy tải lại dự án.');
    } catch {
      setError('Không thể kết nối tới máy chủ.');
    }
  };

  // Actions: Open Edit Modal
  const openEditModal = (todo) => {
    setError('');
    setAssignee(todo.user_id);
    setCurrentEditTodo(todo);
    setTodoTitle(todo.title);
    setTodoDesc(todo.description || '');
    if (todo.deadline) {
      // Convert UTC deadline to local datetime-local string
      const localDate = new Date(todo.deadline);
      const tzOffset = localDate.getTimezoneOffset() * 60000; // offset in milliseconds
      const localISOTime = (new Date(localDate - tzOffset)).toISOString().slice(0, 16);
      setTodoDeadline(localISOTime);
    } else {
      setTodoDeadline('');
    }
    setShowEditModal(true);
  };

  // Core API call to send a message to the chatbot
  const sendChatMessage = async (userMsg) => {
    if (!userMsg || !userMsg.trim() || chatLoading) return;
    const trimmedMsg = userMsg.trim();

    // Optimistic UI updates - append user message immediately
    setChatMessages(prev => [...prev, { sender: 'user', content: trimmedMsg, timestamp: new Date() }]);
    setChatLoading(true);

    try {
      const res = await fetch(`${API_URL}/api/chat`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${token}`
        },
        body: JSON.stringify({ message: trimmedMsg, project_id: projectId, team })
      });

      if (res.ok) {
        const data = await res.json();
        const target = projects.find(p => p.id === data.project_id);
        if (target && target.id !== projectId) {
          // A named project suffix routes both messages to that project's history.
          selectProject(target, data.show_team === true);
        } else {
          if (manager && data.show_team && !team) selectProject(active, true);
          setChatMessages(prev => [...prev, { sender: 'assistant', content: data.response, ask_email: data.ask_email, timestamp: new Date() }]);
        }

        // If the AI modified the database, reload todos automatically!
        if (data.should_refresh) {
          fetchProjects();
          refreshTasks();
        }
      } else {
        const data = await res.json();
        setChatMessages(prev => [...prev, {
          sender: 'assistant',
          content: `⚠️ Có lỗi xảy ra: ${data.detail || 'Lỗi kết nối máy chủ.'}`,
          timestamp: new Date()
        }]);
      }
    } catch (err) {
      console.error("Chat error:", err);
      setChatMessages(prev => [...prev, {
        sender: 'assistant',
        content: "⚠️ Lỗi kết nối. Không thể liên lạc với Chatbot Agent.",
        timestamp: new Date()
      }]);
    } finally {
      setChatLoading(false);
    }
  };

  // Actions: Chat Bot Submit
  const handleChatSubmit = async (e) => {
    e.preventDefault();
    if (!chatInput.trim() || chatLoading) return;
    const msg = chatInput;
    setChatInput('');
    await sendChatMessage(msg);
  };

  // Actions: Clear Chat History
  const handleClearChatHistory = async () => {
    try {
      const res = await fetch(`${API_URL}/api/chat/history?project_id=${workspace}`, {
        method: 'DELETE',
        headers: { 'Authorization': `Bearer ${token}` }
      });
      if (res.ok) {
        setChatMessages([]);
        fetchChatHistory();
      } else setError('Không thể xóa lịch sử trò chuyện.');
    } catch (err) {
      console.error("Error clearing chat history:", err);
      setError('Không thể kết nối tới máy chủ.');
    }
  };

  const editing = showEditModal && currentEditTodo;
  const locked = editing && statusOnly(currentEditTodo);
  const title = active?.name || 'Công việc cá nhân';

  function closeTask() {
    setShowAddModal(false);
    setShowEditModal(false);
    setCurrentEditTodo(null);
    setError('');
  }

  function newTask() {
    setTodoTitle('');
    setTodoDesc('');
    setTodoDeadline('');
    setError('');
    setAssignee(user.id);
    setShowAddModal(true);
  }

  if (!token) {
    return (
      <Auth mode={authMode} changeMode={mode => { setAuthMode(mode); setError(''); }}
        email={emailInput} setEmail={setEmailInput} password={passwordInput} setPassword={setPasswordInput}
        error={error} onSubmit={handleEmailAuthSubmit} demo={IS_DEV_DEMO_ENABLED && handleLocalBypassLogin}
        apiUrl={API_URL} onGoogle={handleGoogleAuth} invited={Boolean(invitation)} />
    );
  }

  return (
    <>
      <header className="top-bar">
        <div className="wrap">
          <Brand />
          <div className="account">
            <a className="mobile-only assistant-shortcut" href="#assistant"><Sparkles size={16} />Trợ lý AI</a>
            {user && <>
              <span className="avatar" title={user.email}>{user.email[0].toUpperCase()}</span>
              <span className="email">{user.email}</span>
            </>}
            <button className="icon" title="Đăng xuất" aria-label="Đăng xuất" onClick={handleLogout} disabled={chatLoading}>
              <LogOut size={18} />
            </button>
          </div>
        </div>
      </header>
      <main className="wrap workspace" id="tasks">
        {invitation && user && (
          <Invitation key={invitation} code={invitation} apiUrl={API_URL} token={token} email={user.email}
            onJoin={joinProject} onClose={dismissInvitation} onSwitch={handleLogout} />
        )}
        {!showAddModal && !editing && <Notice onClose={() => setError('')}>{error}</Notice>}
        <Projects projects={projects} active={active} team={team} busy={chatLoading || !user}
          onSelect={selectProject} onSave={saveProject}
          onRefresh={() => { setError(''); fetchProjects(); refreshTasks(); }} />
        <div className="dashboard">
          <section className="tasks" aria-label="Công việc">
            <Overview title={title} todos={todos} partial={todoNextCursor || filter !== 'all'} />
            <div className="task-tools">
              <h2>Danh sách công việc</h2>
              <label className="sort" title="Sắp xếp công việc">
                <ArrowDownWideNarrow size={17} />
                <select value={sortField + '-' + sortOrder} aria-label="Sắp xếp công việc"
                  onChange={e => {
                    const [field, order] = e.target.value.split('-');
                    setSortField(field);
                    setSortOrder(order);
                  }}>
                  <option value="created_at-desc">Mới nhất</option>
                  <option value="created_at-asc">Cũ nhất</option>
                  <option value="deadline-asc">Hạn gần nhất</option>
                  <option value="deadline-desc">Hạn xa nhất</option>
                  <option value="updated_at-desc">Mới cập nhật</option>
                </select>
              </label>
              <button className="btn-primary" onClick={newTask} disabled={!user || chatLoading}>
                <Plus size={18} />Thêm việc
              </button>
            </div>
            <div className="filters" role="group" aria-label="Lọc theo trạng thái">
              {Object.entries({ all: 'Tất cả', ...statuses }).map(([value, name]) => (
                <button key={value} aria-pressed={filter === value} onClick={() => setFilter(value)}>{name}</button>
              ))}
            </div>
            <div className="task-list" aria-busy={loading}>
              {loading && !todos.length ? (
                <div className="empty"><LoaderCircle className="spin" />Đang tải công việc…</div>
              ) : !todos.length ? (
                <div className="empty">
                  <div className="empty-icon"><ListChecks size={30} /></div>
                  <h2>{filter === 'all' ? 'Chưa có công việc' : 'Không có việc phù hợp'}</h2>
                  {filter === 'all' ?
                    <button className="link" disabled={!user || chatLoading} onClick={newTask}>Tạo công việc đầu tiên</button> :
                    <button className="link" onClick={() => setFilter('all')}>Xem tất cả công việc</button>}
                </div>
              ) : todos.map(todo => (
                <Task key={todo.id} todo={todo} project={active} locked={statusOnly(todo)}
                  onEdit={openEditModal} onToggle={toggleTodoStatus} onDelete={handleDeleteTodo} busy={chatLoading} />
              ))}
            </div>
            {todoNextCursor && (
              <button className="btn-secondary load" onClick={() => fetchTodos(false)} disabled={loadingMoreTodos || loading}>
                {loadingMoreTodos ? 'Đang tải…' : 'Tải thêm công việc'}
              </button>
            )}
          </section>
          <aside className="chat-panel" aria-label="Trợ lý AI" id="assistant">
            <header className="chat-header">
              <div className="spark"><Sparkles size={21} /></div>
              <div>
                <h2>Trợ lý AI</h2>
                <small>{user?.groq_model ? 'Groq · ' + user.groq_model.split('/').pop() : 'Lệnh nhanh'}</small>
              </div>
              <button className="icon" title="Thông tin trợ lý" aria-label="Thông tin trợ lý" disabled={!user || chatLoading}
                onClick={() => { setShowAssistantInfo(true); setTokenError(''); }}>
                <Info size={19} />
              </button>
              {!!chatMessages.length && (
                <DeleteButton label="Xóa lịch sử" disabled={chatLoading} onConfirm={handleClearChatHistory}
                  message={'Toàn bộ tin nhắn của bạn trong “' + (active?.name || 'Cá nhân') + '” sẽ bị xóa.'} />
              )}
              <a href="#tasks" className="mobile-only icon" aria-label="Về danh sách công việc"><ListChecks size={20} /></a>
            </header>
            <div className="chat-context">{active?.name || 'Cá nhân'} · {team ? 'Cả nhóm' : 'Việc của tôi'}</div>
            <div className="chat-history" role="log" aria-label="Tin nhắn">
              {chatNextCursor && (
                <button className="link load" onClick={() => {
                  skipAutoScrollRef.current = true;
                  fetchChatHistory(false);
                }} disabled={loadingMoreChat}>
                  {loadingMoreChat ? 'Đang tải…' : 'Xem tin nhắn cũ hơn'}
                </button>
              )}
              {chatMessages.length === 0 ? (
                <div className="chat-intro">
                  <div className="sunrise"><Sunrise size={36} strokeWidth={1.35} /></div>
                  <h3>Mình có thể giúp gì?</h3>
                  <p>{manager ? 'Thử “Mời ten@gmail.com” hoặc “Giao việc Báo cáo cho ten@gmail.com”.' :
                    active ? 'Thử “Việc của tôi” hoặc “Hoàn thành việc Báo cáo”.' :
                    'Thử “Tạo việc Đọc sách” hoặc chọn một lệnh nhanh bên dưới.'}</p>
                </div>
              ) : chatMessages.map((msg, index) => (
                <div key={index} className={'bubble ' + msg.sender}>
                  {msg.content}
                  {msg.ask_email && manager && msg.sender === 'assistant' && index === chatMessages.length - 1 && (
                    <form className="chat-invite" onSubmit={e => {
                      e.preventDefault();
                      sendChatMessage('Mời ' + e.currentTarget.elements.email.value.trim());
                    }}>
                      <input className="input-field" name="email" aria-label="Email mời tham gia" type="email"
                        maxLength={254} required placeholder="thanhvien@example.com" />
                      <button className="btn-primary" disabled={chatLoading}>Gửi lời mời</button>
                    </form>
                  )}
                </div>
              ))}
              {chatLoading && <div className="bubble"><LoaderCircle size={16} className="spin" /> Đang trả lời…</div>}
              <div ref={chatEndRef} />
            </div>
            <div className="suggestions">
              {['Dự án của tôi', 'Việc của tôi', active && 'Thành viên', manager && 'Mời thành viên', team && 'Việc cả nhóm', 'Việc trễ hạn']
                .filter(Boolean).map(cmd => (
                  <button key={cmd} onClick={() => sendChatMessage(cmd)} disabled={chatLoading || !user}>{cmd}</button>
                ))}
              {manager && <button disabled={chatLoading} onClick={() => {
                setChatInput('Giao việc … cho ');
                chatField.current.focus();
                chatField.current.setSelectionRange(10, 11);
              }}>Giao việc…</button>}
            </div>
            <form className="chat-form" onSubmit={handleChatSubmit}>
              <input type="text" ref={chatField} aria-label="Tin nhắn" placeholder="Nhập yêu cầu của bạn…" maxLength={2000}
                value={chatInput} onChange={e => setChatInput(e.target.value)} disabled={chatLoading} />
              <button className="btn-primary" aria-label="Gửi tin nhắn" disabled={chatLoading || !user || !chatInput.trim()}>
                <Send size={17} />
              </button>
            </form>
          </aside>
        </div>
      </main>

      {showAssistantInfo && (
        <Modal title="Thông tin trợ lý" onClose={() => setShowAssistantInfo(false)}>
          <div className="assistant-info">
            {user?.groq_model ? (
              <>
                <strong>Groq · {user.groq_model}</strong>
                <p>Trợ lý dùng khóa API của máy chủ. Bạn có thể trò chuyện mà không cần nhập khóa riêng.</p>
                <p>Với yêu cầu tự do, ứng dụng gửi câu hỏi, thông tin công việc và tối đa 10 tin nhắn trước trong cùng không gian đến Groq.</p>
              </>
            ) : <p>Máy chủ chưa cấu hình Groq.</p>}
            <p>Các lệnh nhanh như “Việc của tôi” và “Mời thành viên” được xử lý trực tiếp trong ứng dụng.</p>
            <Notice>{tokenError}</Notice>
            {user?.has_hf_token && <DeleteButton label="Xóa token Hugging Face cũ" showText onConfirm={deleteOldToken}
              message="Ứng dụng đã ngừng dùng token này. Bạn có muốn xóa nó khỏi tài khoản?" />}
          </div>
        </Modal>
      )}

      {(showAddModal || editing) && (
        <Modal title={editing ? 'Chỉnh sửa công việc' : 'Thêm công việc mới'} onClose={closeTask} busy={saving}>
          <form onSubmit={async e => {
            e.preventDefault();
            if (saving) return;
            setSaving(true);
            try {
              await (editing ? handleUpdateTodo() : handleCreateTodo());
            } finally {
              setSaving(false);
            }
          }}>
            <Notice>{error}</Notice>
            <label className="form-group">Tiêu đề
              <input className="input-field" placeholder="Ví dụ: Chuẩn bị báo cáo" maxLength={200} disabled={locked}
                value={todoTitle} onChange={e => setTodoTitle(e.target.value)} required autoFocus={!locked} />
            </label>
            <label className="form-group">Mô tả
              <textarea className="input-field" rows="3" placeholder="Thêm chi tiết…" maxLength={2000} disabled={locked}
                value={todoDesc} onChange={e => setTodoDesc(e.target.value)} />
            </label>
            <Assignee project={active} value={assignee} onChange={setAssignee} />
            {editing && (
              <label className="form-group">Trạng thái
                <select className="input-field" value={currentEditTodo.status} autoFocus={!!locked}
                  onChange={e => setCurrentEditTodo({ ...currentEditTodo, status: e.target.value })}>
                  {Object.entries(statuses).map(([value, name]) => <option key={value} value={value}>{name}</option>)}
                </select>
              </label>
            )}
            <label className="form-group">Hạn chót
              <input type="datetime-local" className="input-field" disabled={locked}
                value={todoDeadline} onChange={e => setTodoDeadline(e.target.value)} />
            </label>
            <footer className="modal-footer">
              <button type="button" className="btn-secondary" disabled={saving} onClick={closeTask}>Hủy bỏ</button>
              <button className="btn-primary" disabled={saving || !todoTitle.trim()}>
                {saving ? 'Đang lưu…' : editing ? 'Cập nhật' : 'Tạo công việc'}
              </button>
            </footer>
          </form>
        </Modal>
      )}
    </>
  );
}

export default App;
