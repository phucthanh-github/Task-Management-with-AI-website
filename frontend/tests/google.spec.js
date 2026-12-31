import { expect, test } from '@playwright/test';

const sdk = `
  window.google = { accounts: { id: {
    initialize(options) {
      if (this.callback || options.client_id !== 'test.apps.googleusercontent.com') throw new Error();
      this.callback = options.callback;
    },
    renderButton(parent, options) {
      const button = document.createElement('button');
      button.textContent = options.text;
      button.style.width = options.width + 'px';
      button.onclick = () => this.callback({ credential: 'google-test-credential' });
      parent.append(button);
    },
  } } };
`;

test.beforeEach(async ({ page }) => {
  await page.route('https://accounts.google.com/gsi/client*', route =>
    route.fulfill({ contentType: 'application/javascript', body: sdk }));
  await page.route('**/api/**', route => {
    const req = route.request();
    const reply = json => route.fulfill({ json });
    switch (new URL(req.url()).pathname) {
      case '/api/auth/google-config': return reply({ client_id: 'test.apps.googleusercontent.com' });
      case '/api/auth/google-login':
        expect(req.postDataJSON()).toEqual({ token: 'google-test-credential' });
        return reply({ access_token: 'app-session' });
      case '/api/auth/me':
        expect(req.headers().authorization).toBe('Bearer app-session');
        return reply({ id: 'me', email: 'member@congty.vn' });
      case '/api/projects': return reply([]);
      case '/api/todos':
      case '/api/chat/history': return reply({ items: [] });
      default: return route.abort();
    }
  });
});

test('Google signup, logout and returning sign-in', async ({ page }) => {
  await page.goto('/');
  const login = page.getByText('signin_with');
  await expect(login).toBeVisible();
  await page.getByText('Đăng ký ngay').click();
  await expect(login).toHaveCount(0);
  await page.getByText('signup_with').click();
  const logout = page.getByRole('button', { name: 'Đăng xuất' });
  await expect(logout).toBeVisible();
  await expect.poll(() => page.evaluate(() => localStorage.getItem('token'))).toBe('app-session');
  await logout.click();
  await login.click();
  await expect(logout).toBeVisible();
});

test('Google linking asks for the local password and supports retry', async ({ page }) => {
  await page.route('**/api/auth/google-login', route => {
    const { token, password } = route.request().postDataJSON();
    expect(token).toBe('google-test-credential');
    if (!password) return route.fulfill({
      status: 409, json: { detail: { code: 'password_required', email: 'member@congty.vn' } },
    });
    if (password !== 'correct') return route.fulfill({ status: 401, json: { detail: 'Sai mật khẩu' } });
    return route.fulfill({ json: { access_token: 'app-session' } });
  });
  await page.goto('/');
  await page.getByText('signin_with').click();
  const modal = page.getByRole('dialog');
  await expect(modal).toContainText('member@congty.vn');
  await modal.getByLabel('Mật khẩu Todo List AI').fill('wrong');
  await modal.getByText('Liên kết và đăng nhập').click();
  await expect(modal.getByRole('alert')).toHaveText('Sai mật khẩu');
  await modal.getByLabel('Mật khẩu Todo List AI').fill('correct');
  await modal.getByText('Liên kết và đăng nhập').click();
  await expect(page.getByRole('button', { name: 'Đăng xuất' })).toBeVisible();
});

test('retry if Google script fails to load', async ({ page }) => {
  await page.route('https://accounts.google.com/gsi/client*', route => route.abort(), { times: 1 });
  await page.goto('/');
  await page.getByText('Thử lại').click();
  await expect(page.getByText('signin_with')).toBeVisible();
  await expect(page.getByLabel('Địa chỉ email')).toBeEnabled();
});
