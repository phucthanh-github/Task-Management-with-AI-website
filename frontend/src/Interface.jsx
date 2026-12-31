import { useEffect, useRef, useState } from 'react';
import GoogleButton from './GoogleButton';
import { AlertCircle, ArrowRight, Eye, EyeOff, LockKeyhole, Mail, Trash2, X } from 'lucide-react';

export function Brand() {
  return (
    <div className="brand">
      <img src="/todo.svg" alt="" width="40" height="40" />
      <span>Todo List <b>AI</b></span>
    </div>
  );
}

export function Notice({ children, onClose }) {
  if (!children) return null;
  return (
    <div role="alert" className="error-alert">
      <AlertCircle size={17} />
      <span>{children}</span>
      {onClose && <button type="button" className="icon" aria-label="Đóng thông báo" onClick={onClose}><X size={16} /></button>}
    </div>
  );
}

export function Modal({ title, onClose, busy, children }) {
  const ref = useRef(null);
  useEffect(() => {
    const dialog = ref.current;
    dialog.showModal();
    return () => dialog.close();
  }, []);

  return (
    <dialog ref={ref} className="modal-card" aria-label={title}
      onCancel={e => { e.preventDefault(); if (!busy) onClose(); }}>
      <header className="modal-header">
        <h2>{title}</h2>
        <button type="button" className="icon" aria-label="Đóng" disabled={busy} onClick={onClose}><X size={20} /></button>
      </header>
      {children}
    </dialog>
  );
}

export function DeleteButton({ label, message, onConfirm, disabled, showText = false }) {
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const close = () => setOpen(false);

  async function confirmDelete() {
    setBusy(true);
    try {
      await onConfirm();
    } finally {
      setBusy(false);
      close();
    }
  }

  return (
    <>
      <button type="button" className={showText ? 'btn-secondary danger' : 'icon danger'} title={label}
        aria-label={label} disabled={disabled} onClick={() => setOpen(true)}>
        {showText ? label : <Trash2 size={16} />}
      </button>
      {open && (
        <Modal title={label + '?'} busy={busy} onClose={close}>
          <p>{message}</p>
          <footer className="modal-footer confirmation">
            <button type="button" className="btn-secondary" disabled={busy} onClick={close}>Hủy bỏ</button>
            <button type="button" className="btn-primary" disabled={busy} onClick={confirmDelete}>
              {busy ? 'Đang xóa…' : 'Xác nhận xóa'}
            </button>
          </footer>
        </Modal>
      )}
    </>
  );
}

export function Auth({ mode, changeMode, email, setEmail, password, setPassword, error, onSubmit, demo, apiUrl, onGoogle, invited }) {
  const [visible, setVisible] = useState(false);
  const [busy, setBusy] = useState(false);
  const [link, setLink] = useState(null);
  const pending = useRef(false);
  const login = mode === 'login';

  async function run(action) {
    if (pending.current) return;
    pending.current = true;
    setBusy(true);
    try {
      await action();
    } finally {
      pending.current = false;
      setBusy(false);
    }
  }

  function startGoogle(token) {
    if (link) return;
    run(async () => {
      const account = await onGoogle(token);
      if (account) setLink({ token, account });
    });
  }

  function closeLink() {
    setLink(null);
    changeMode(mode);
  }

  return (
    <main className="auth">
      <div className="landscape">
        <div className="motto">
          <svg width="86" height="14" viewBox="0 0 86 14" aria-hidden="true">
            <path d="M0 7H32M54 7H86" stroke="currentColor" />
            <path d="M43 0Q44 6 50 7Q44 8 43 14Q42 8 36 7Q42 6 43 0" fill="currentColor" />
          </svg>
          Từng việc nhỏ,<br /><em>từng bước tiến.</em>
        </div>
      </div>
      <section className="auth-panel">
        <div className="auth-content">
          <Brand />
          <h1>{login ? 'Chào mừng trở lại' : 'Tạo tài khoản'}</h1>
          <p>{invited ? 'Bạn có lời mời tham gia dự án. Hãy dùng đúng địa chỉ email nhận thư để xem và xác nhận lời mời.' :
            login ? 'Đăng nhập để tiếp tục quản lý công việc của bạn.' : 'Đăng ký bằng email hoặc tài khoản Google.'}</p>
          <form onSubmit={e => { e.preventDefault(); run(onSubmit); }}>
            <Notice>{!link && error}</Notice>
            <div className="form-group">
              <label htmlFor="email">Địa chỉ email</label>
              <div className="field-with-icon">
                <Mail size={19} />
                <input id="email" className="input-field" type="email" autoComplete="username"
                  placeholder="tenban@example.com" value={email} onChange={e => setEmail(e.target.value)} required />
              </div>
            </div>
            <div className="form-group">
              <label htmlFor="password">Mật khẩu</label>
              <div className="field-with-icon">
                <LockKeyhole size={19} />
                <input id="password" type={visible ? 'text' : 'password'} className="input-field"
                  autoComplete={login ? 'current-password' : 'new-password'} minLength={login ? 1 : 8} maxLength={128}
                  placeholder={login ? 'Nhập mật khẩu' : 'Ít nhất 8 ký tự'}
                  value={password} onChange={e => setPassword(e.target.value)} required />
                <button className="icon" type="button" aria-label={visible ? 'Ẩn mật khẩu' : 'Hiện mật khẩu'}
                  onClick={() => setVisible(!visible)}>{visible ? <EyeOff size={19} /> : <Eye size={19} />}</button>
              </div>
            </div>
            <button className="btn-primary" disabled={busy}>
              {busy ? 'Đang xử lý…' : login ? 'Đăng nhập' : 'Đăng ký'} <ArrowRight size={19} />
            </button>
          </form>
          <GoogleButton apiUrl={apiUrl} login={login} busy={busy} onCredential={startGoogle} />
          {link && (
            <Modal title="Liên kết với Google" busy={busy} onClose={closeLink}>
              <p>Bạn đã có tài khoản <strong>{link.account}</strong>. Nhập mật khẩu Todo List AI để liên kết và giữ lại các công việc của bạn.</p>
              <form onSubmit={e => {
                e.preventDefault();
                const value = e.currentTarget.elements.linkPassword.value;
                run(() => onGoogle(link.token, value));
              }}>
                <Notice>{error}</Notice>
                <label className="form-group">Mật khẩu Todo List AI
                  <input name="linkPassword" className="input-field" type="password" autoComplete="current-password"
                    required maxLength={128} disabled={busy} />
                </label>
                <footer className="modal-footer">
                  <button type="button" className="btn-secondary" onClick={closeLink} disabled={busy}>Hủy</button>
                  <button className="btn-primary" disabled={busy}>{busy ? 'Đang xác nhận…' : 'Liên kết và đăng nhập'}</button>
                </footer>
              </form>
            </Modal>
          )}
          {demo && <button className="btn-secondary demo" disabled={busy} onClick={() => run(demo)}>Đăng nhập bản thử nghiệm</button>}
          <div className="auth-footer">
            {login ? 'Chưa có tài khoản?' : 'Đã có tài khoản?'}{' '}
            <button className="link" disabled={busy} onClick={() => {
              setVisible(false);
              setPassword('');
              changeMode(login ? 'register' : 'login');
            }}>{login ? 'Đăng ký ngay' : 'Đăng nhập'}</button>
          </div>
        </div>
      </section>
    </main>
  );
}
