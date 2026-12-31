import { useEffect, useEffectEvent, useRef, useState } from 'react';

// Google Identity Services has one configuration per page, including after logout.
let clientPromise;
let receiveCredential;

async function initializeClient(apiUrl) {
  const response = await fetch(`${apiUrl}/api/auth/google-config`);
  if (!response.ok) throw new Error();
  const { client_id } = await response.json();
  if (!client_id) return null;

  if (!window.google?.accounts?.id) {
    await new Promise((resolve, reject) => {
      const script = document.createElement('script');
      script.src = 'https://accounts.google.com/gsi/client?hl=vi';
      script.async = true;
      script.onload = resolve;
      script.onerror = () => { script.remove(); reject(new Error()); };
      document.head.appendChild(script);
    });
  }
  const client = window.google.accounts.id;
  client.initialize({
    client_id,
    callback: response => receiveCredential?.(response.credential),
  });
  return client;
}

export default function GoogleButton({ apiUrl, login, busy, onCredential }) {
  const container = useRef(null);
  const [status, setStatus] = useState('loading');
  const [attempt, setAttempt] = useState(0);
  const handleCredential = useEffectEvent(credential => {
    if (!busy) onCredential(credential);
  });

  useEffect(() => {
    const parent = container.current;
    let active = true;
    let observer;
    clientPromise ??= initializeClient(apiUrl);
    clientPromise.then(client => {
      if (!active) return;
      if (!client) {
        setStatus('disabled');
        return;
      }
      receiveCredential = credential => handleCredential(credential);
      let width;
      function render() {
        const nextWidth = Math.min(400, parent.clientWidth);
        if (!active || !nextWidth || width === nextWidth) return;
        width = nextWidth;
        parent.replaceChildren();
        client.renderButton(parent, {
          theme: 'outline', size: 'large', locale: 'vi', width: String(width),
          text: login ? 'signin_with' : 'signup_with',
        });
      }
      render();
      observer = new ResizeObserver(render);
      observer.observe(parent);
      setStatus('ready');
    }).catch(() => {
      if (!active) return;
      clientPromise = undefined;
      setStatus('failed');
    });
    return () => {
      active = false;
      receiveCredential = undefined;
      observer?.disconnect();
      parent?.replaceChildren();
    };
  }, [apiUrl, login, attempt]);

  if (status === 'disabled') {
    return import.meta.env.DEV && <div className="google-note">Google Sign-In chưa được cấu hình trên máy chủ.</div>;
  }
  return (
    <>
      <div className="auth-divider">hoặc</div>
      <div className="google-button" ref={container} inert={busy} />
      {status === 'loading' && <div className="google-note" role="status">Đang tải Google…</div>}
      {status === 'failed' && (
        <div className="google-note" role="alert">
          Không tải được nút Google.{' '}
          <button type="button" className="link" disabled={busy} onClick={() => {
            setStatus('loading');
            setAttempt(n => n + 1);
          }}>Thử lại</button>
        </div>
      )}
    </>
  );
}
