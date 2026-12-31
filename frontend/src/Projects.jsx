import { useEffect, useState } from 'react';
import { Folder, Plus, User, Users, RefreshCw, UserPlus } from 'lucide-react';
import { Modal, Notice } from './Interface';

async function invitationRequest(apiUrl, token, code, action, signal) {
  const response = await fetch(`${apiUrl}/api/projects/invitations/${action}`, {
    method: 'POST', signal,
    headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' },
    body: JSON.stringify({ token: code }),
  });
  const data = await response.json();
  if (!response.ok) {
    throw new Error(typeof data.detail === 'string' ? data.detail : 'Liên kết mời không hợp lệ.');
  }
  return data;
}

export function Invitation({ apiUrl, token, code, email, onJoin, onClose, onSwitch }) {
  const [project, setProject] = useState(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    invitationRequest(apiUrl, token, code, 'preview', controller.signal)
      .then(setProject)
      .catch(err => {
        if (!controller.signal.aborted) setError(err instanceof TypeError ? 'Không tải được lời mời. Hãy mở lại liên kết.' : err.message);
      });
    return () => controller.abort();
  }, [apiUrl, token, code]);

  async function accept() {
    setBusy(true);
    try {
      onJoin(await invitationRequest(apiUrl, token, code, 'accept'));
    } catch (err) {
      setError(err instanceof TypeError ? 'Không thể kết nối máy chủ. Hãy thử lại.' : err.message);
      setBusy(false);
    }
  }
  return (
    <Modal title="Lời mời tham gia dự án" busy={busy} onClose={onClose}>
      <div className="invitation">
        <Notice>{error}</Notice>
        {project && <p>Bạn có muốn tham gia dự án <strong>{project.name}</strong> không?</p>}
        {!error && !project && <p role="status">Đang kiểm tra lời mời…</p>}
        <p>Bạn đang đăng nhập bằng <strong>{email}</strong>.{' '}
          <button className="link" disabled={busy} onClick={onSwitch}>Đổi tài khoản</button>
        </p>
        <footer className="modal-footer">
          <button className="btn-secondary" disabled={busy} onClick={onClose}>Đóng</button>
          {project && <button className="btn-primary" disabled={busy} onClick={accept}>
            {busy ? 'Đang tham gia…' : 'Xác nhận tham gia'}
          </button>}
        </footer>
      </div>
    </Modal>
  );
}

export function Projects({ projects, active, team, onSelect, onSave, onRefresh, busy }) {
  const [dialog, setDialog] = useState('');
  const [input, setInput] = useState('');
  const [error, setError] = useState('');
  const [saving, setSaving] = useState(false);
  const [notice, setNotice] = useState('');
  const creating = dialog === 'create';
  const manager = active?.role === 'manager';

  function open(next) {
    setNotice('');
    setInput('');
    setError('');
    setDialog(next);
  }

  async function save(action, value) {
    if (!value || saving) return;
    setSaving(true);
    setError('');
    setNotice('');
    try {
      await onSave(action, value);
      open(creating ? '' : 'members');
      if (action === 'invite') setNotice(`Đã gửi lời mời tới ${value}. Liên kết có hiệu lực 7 ngày.`);
      if (action === 'cancel') setNotice(`Đã thu hồi lời mời tới ${value}.`);
    } catch (err) {
      setError(err instanceof TypeError ? 'Không thể kết nối máy chủ. Hãy thử lại.' : err.message);
    } finally {
      setSaving(false);
    }
  }

  return (
    <>
      <nav className="workspaces" aria-label="Không gian làm việc">
        <select className="workspace-select" aria-label="Chọn không gian" disabled={busy} value={active?.id || ''}
          onChange={e => onSelect(projects.find(project => project.id === e.target.value) || null)}>
          <option value="">Cá nhân</option>
          {projects.map(project => (
            <option key={project.id} value={project.id}>{project.name} · {project.role === 'manager' ? 'Quản lý' : 'Thành viên'}</option>
          ))}
        </select>
        <div className="workspace-list">
          <button aria-pressed={!active} disabled={busy} onClick={() => onSelect(null)}>
            <User size={16} /> Cá nhân
          </button>
          {projects.map(project => (
            <button key={project.id} aria-pressed={active?.id === project.id} disabled={busy}
              onClick={() => onSelect(project)} title={project.name}>
              <Folder size={16} />
              <span>{project.name}</span>
              <small>{project.role === 'manager' ? 'Quản lý' : 'Thành viên'}</small>
            </button>
          ))}
        </div>
        <div className="workspace-tools">
          <button className="icon" title="Tải lại dự án và công việc" disabled={busy} onClick={onRefresh}>
            <RefreshCw size={16} />
          </button>
          <button className="project-new btn-secondary" onClick={() => open('create')} disabled={busy}>
            <Plus size={16} /> Dự án mới
          </button>
        </div>
      </nav>
      {active && (
        <div className="project-header">
          <span>{manager ? 'Quản lý' : 'Thành viên'}</span>
          <button className="roster-btn" onClick={() => open('members')} disabled={busy}>
            <Users size={16} /> {active.members.length} thành viên
            {manager && <UserPlus size={16} />}
          </button>
          {manager && (
            <div className="scope-switch">
              <button disabled={busy} aria-pressed={!team} onClick={() => onSelect(active, false)}>Việc của tôi</button>
              <button disabled={busy} aria-pressed={team} onClick={() => onSelect(active, true)}>Cả nhóm</button>
            </div>
          )}
        </div>
      )}
      {dialog && (creating || active) && (
        <Modal title={creating ? 'Tạo dự án' : active.name} busy={saving} onClose={() => open('')}>
          {!creating && (
            <ul className="roster">
              {active.members.map(member => (
                <li key={member.id}>
                  <span>{member.email}</span>
                  <small>{member.id === active.manager_id ? 'Quản lý' : 'Thành viên'}</small>
                </li>
              ))}
              {manager && active.pending_emails?.map(email => (
                <li key={email}>
                  <span>{email}<small className="pending-invite">Chờ xác nhận</small></span>
                  <button className="link" disabled={saving} onClick={() => save('cancel', email)}
                    aria-label={`Thu hồi lời mời tới ${email}`}>Thu hồi</button>
                </li>
              ))}
            </ul>
          )}
          {(creating || manager) && (
            <form onSubmit={e => { e.preventDefault(); save(creating ? 'create' : 'invite', input.trim()); }}>
              <div className="form-group">
                <label htmlFor="project-input">{creating ? 'Tên dự án' : 'Email người nhận lời mời'}</label>
                <input id="project-input" className="input-field" type={creating ? 'text' : 'email'}
                  maxLength={creating ? 100 : 254} required autoFocus value={input}
                  placeholder={creating ? 'Ví dụ: Website bán hàng' : 'thanhvien@example.com'}
                  onChange={e => setInput(e.target.value)} />
                {!creating && <p>Người nhận chỉ trở thành thành viên sau khi xác nhận qua email.</p>}
              </div>
              {notice && <div className="invite-notice" role="status">{notice}</div>}
              {error && <div className="error-alert" role="alert">{error}</div>}
              <div className="modal-footer">
                <button className="btn-primary" disabled={saving || !input.trim()}>
                  {saving ? 'Đang xử lý…' : creating ? 'Tạo dự án' : 'Gửi lời mời'}
                </button>
              </div>
            </form>
          )}
        </Modal>
      )}
    </>
  );
}

export function Assignee({ project, value, onChange }) {
  if (!project) return null;
  return (
    <div className="form-group">
      <label htmlFor="assignee">Người thực hiện · {project.name}</label>
      <select id="assignee" className="input-field" value={value} disabled={project.role !== 'manager'}
        onChange={e => onChange(e.target.value)} required>
        {project.members.map(m => <option key={m.id} value={m.id}>{m.email}</option>)}
      </select>
    </div>
  );
}
