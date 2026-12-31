import { test, expect } from '@playwright/test';

const me = { id: 'me', email: 'minh.test@gmail.com', groq_model: 'openai/gpt-oss-120b' };
const colleague = { id: 'lan', email: 'lan.test@gmail.com' };
const members = [me, colleague];
const projects = [
  { id: 'web', name: 'Website bán hàng', role: 'manager', manager_id: me.id, members },
  { id: 'tet', name: 'Chiến dịch Tết', role: 'member', manager_id: colleague.id, members },
];

test.beforeEach(async ({ page }) => {
  const tasks = [
    { title: 'Chuẩn bị nội dung buổi họp', description: 'Tổng hợp những đề xuất của nhóm thiết kế.', status: 'in_progress', deadline: '2027-01-02T09:00:00Z' },
    { title: 'Đọc sách 30 phút', status: 'pending' },
    { title: 'Lên kế hoạch cho tuần mới', status: 'completed' },
    { title: 'Kiểm tra báo cáo', status: 'overdue' },
  ].map((item, index) => ({ ...item, id: String(index), user_id: me.id, created_by: colleague.id }));

  await page.route('https://accounts.google.com/**', route => route.abort());
  await page.route('**/api/**', route => {
    const req = route.request();
    const { pathname, searchParams } = new URL(req.url());
    const reply = json => route.fulfill({ json });
    if (req.method() === 'DELETE' && pathname === '/api/todos/new' && searchParams.get('project_id') === 'personal') {
      tasks.splice(tasks.findIndex(item => item.id === 'new'), 1);
      return reply({});
    }
    switch (pathname) {
      case '/api/auth/google-config': return reply({ client_id: null });
      case '/api/auth/login': return reply({ access_token: 'fixture' });
      case '/api/auth/me': return reply(me);
      case '/api/projects': return reply(projects);
      case '/api/chat/history': return reply({ items: [] });
      case '/api/chat': return reply({ response: 'Danh sách dự án mẫu' });
      case '/api/todos': {
        if (req.method() === 'POST') {
          const created = { ...req.postDataJSON(), id: 'new', user_id: me.id, status: 'pending' };
          tasks.unshift(created);
          return reply(created);
        }
        const status = searchParams.get('status');
        return reply({ items: tasks.filter(task => !status || task.status === status) });
      }
      default: return route.abort();
    }
  });
  await page.goto('/');
});

async function login(page) {
  await page.getByLabel('Địa chỉ email').fill(me.email);
  await page.locator('#password').fill('test-only');
  await page.getByRole('button', { name: 'Đăng nhập', exact: true }).click();
  await expect(page.getByRole('article')).toHaveCount(4);
}

async function capture(page, info, name) {
  await page.evaluate(() => document.fonts.ready);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await page.screenshot({ path: info.outputPath(name + '.png'), fullPage: true });
}

test('workspace', async ({ page }, info) => {
  await capture(page, info, 'login');
  await page.getByRole('button', { name: 'Hiện mật khẩu' }).click();
  await expect(page.locator('#password')).toHaveAttribute('type', 'text');
  await page.getByText('Đăng ký ngay').click();
  await expect(page.locator('#password')).toHaveAttribute('type', 'password');
  await page.getByRole('button', { name: 'Đăng nhập', exact: true }).click();
  await login(page);
  await capture(page, info, 'tasks');
  await page.getByRole('button', { name: 'Thêm việc' }).click();
  await page.getByLabel('Tiêu đề').fill('Chuẩn bị tài liệu');
  await page.getByText('Tạo công việc', { exact: true }).click();
  await expect(page.getByText('Chuẩn bị tài liệu')).toBeVisible();
  const deleteTask = page.getByRole('article').filter({ hasText: 'Chuẩn bị tài liệu' }).getByRole('button', { name: 'Xóa công việc' });
  await deleteTask.click();
  await page.getByRole('button', { name: 'Hủy bỏ' }).click();
  await deleteTask.click();
  await page.getByRole('button', { name: 'Xác nhận xóa' }).click();
  await expect(page.getByRole('article')).toHaveCount(4);
  await page.getByRole('button', { name: 'Trễ hạn', exact: true }).click();
  await expect(page.getByRole('article')).toHaveCount(1);
  const selectWorkspace = async project => {
    if (info.project.name === 'mobile') {
      await page.getByLabel('Chọn không gian').selectOption(project.id);
    } else {
      await page.getByRole('button', { name: new RegExp(project.name) }).click();
    }
  };
  await selectWorkspace(projects[0]);
  await page.getByRole('button', { name: 'Cả nhóm' }).click();
  await page.getByRole('button', { name: '2 thành viên' }).click();
  await expect(page.getByLabel('Email người nhận lời mời')).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(page.getByRole('dialog')).toHaveCount(0);
  await selectWorkspace(projects[1]);
  await expect(page.getByRole('article')).toHaveCount(4);
  await expect(page.getByRole('button', { name: 'Xóa công việc' })).toHaveCount(0);
  await page.getByText('Đọc sách 30 phút').click();
  await expect(page.getByLabel('Tiêu đề')).toBeDisabled();
  await expect(page.getByRole('dialog').getByRole('combobox', { name: 'Trạng thái' })).toBeEnabled();
  await capture(page, info, 'dialog');
  await page.keyboard.press('Escape');
  if (info.project.name === 'mobile') await page.getByRole('link', { name: 'Trợ lý AI' }).click();
  await page.getByRole('button', { name: 'Dự án của tôi' }).click();
  await expect(page.getByText('Danh sách dự án mẫu')).toBeVisible();
});

test('responsive layout and long content', async ({ page }, info) => {
  const widths = info.project.name === 'mobile' ? [320, 720, 768] : [931, 1024, 1280];
  for (const width of widths) {
    await page.setViewportSize({ width, height: 900 });
    await capture(page, info, 'login-' + width);
  }
  await login(page);
  await page.getByRole('button', { name: 'Thêm việc' }).click();
  await page.getByLabel('Tiêu đề').fill('X'.repeat(200));
  await page.getByText('Tạo công việc', { exact: true }).click();
  await expect(page.getByRole('article')).toHaveCount(5);
  for (const width of widths) {
    await page.setViewportSize({ width, height: 900 });
    await capture(page, info, 'tasks-' + width);
    expect(await page.locator('.filters').evaluate(el => el.scrollWidth <= el.clientWidth)).toBe(true);
  }
});

test('invite and revoke without adding a project member', async ({ page }, info) => {
  const email = 'staff@congty.vn';
  await page.route('**/api/projects/web/members', route => {
    expect(route.request().postDataJSON()).toEqual({ email });
    return route.fulfill({ json: { ...projects[0], pending_emails: [email] } });
  });
  await page.route('**/api/projects/web/invitations/cancel', route => route.fulfill({ json: projects[0] }));
  await login(page);
  if (info.project.name === 'mobile') {
    await page.getByLabel('Chọn không gian').selectOption('web');
  } else {
    await page.getByRole('button', { name: /Website bán hàng/ }).click();
  }
  await page.getByRole('button', { name: '2 thành viên' }).click();
  await page.getByLabel('Email người nhận lời mời').fill(email);
  await page.getByRole('button', { name: 'Gửi lời mời' }).click();
  await expect(page.getByRole('status')).toContainText('Đã gửi lời mời');
  await expect(page.getByText('Chờ xác nhận')).toBeVisible();
  await capture(page, info, 'pending');
  await page.getByRole('button', { name: /Thu hồi lời mời/ }).click();
  await expect(page.getByText('Chờ xác nhận')).toHaveCount(0);
  await page.keyboard.press('Escape');
  await expect(page.getByRole('button', { name: '2 thành viên' })).toBeVisible();
});

test('invitation survives login and requires an explicit confirmation', async ({ page }, info) => {
  const code = 'x'.repeat(43);
  let accepted = 0;
  await page.route('**/api/projects/invitations/*', route => {
    expect(route.request().postDataJSON()).toEqual({ token: code });
    expect(route.request().headers().authorization).toBe('Bearer fixture');
    if (route.request().url().endsWith('/preview')) return route.fulfill({ json: { name: 'Atlas' } });
    accepted++;
    return route.fulfill({ json: { ...projects[1], name: 'Atlas', id: 'atlas' } });
  });
  await page.goto('/#invite=' + code);
  await expect(page.getByText(/Bạn có lời mời/)).toBeVisible();
  await login(page);
  const modal = page.getByRole('dialog');
  await expect(modal).toContainText('Atlas');
  expect(accepted).toBe(0);
  await capture(page, info, 'accept');
  await modal.getByRole('button', { name: 'Xác nhận tham gia' }).click();
  await expect(modal).toHaveCount(0);
  expect(accepted).toBe(1);
  expect(page.url()).not.toContain('invite');
  if (info.project.name === 'mobile') await expect(page.getByLabel('Chọn không gian')).toHaveValue('atlas');
  else await expect(page.getByRole('button', { name: /Atlas/ })).toHaveAttribute('aria-pressed', 'true');
});

test('create a password account using a work email', async ({ page }) => {
  const email = 'person@congty.vn';
  await page.route('**/api/auth/register', route => {
    expect(route.request().postDataJSON().email).toBe(email);
    return route.fulfill({ json: { id: 'new-member', email } });
  });
  await page.route('**/api/auth/me', route => route.fulfill({ json: { id: 'new-member', email } }));
  await page.getByText('Đăng ký ngay').click();
  await page.getByLabel('Địa chỉ email').fill(email);
  await page.locator('#password').fill('test-only');
  await page.getByRole('button', { name: 'Đăng ký', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Đăng xuất' })).toBeVisible();
  await expect(page.locator('.email')).toHaveText(email);
});

test('Groq and guided member invitation', async ({ page }, info) => {
  const sent = [];
  await page.route('**/api/chat', route => {
    const body = route.request().postDataJSON();
    sent.push(body.message);
    expect(body.project_id).toBe('web');
    return route.fulfill({ json: {
      project_id: 'web',
      ask_email: sent.length === 1,
      response: sent.length === 1 ? 'Bạn muốn mời ai vào dự án?' : 'Đã gửi lời mời.',
    } });
  });
  await login(page);
  if (info.project.name === 'mobile') {
    await page.getByLabel('Chọn không gian').selectOption('web');
    await page.getByRole('link', { name: 'Trợ lý AI' }).click();
  } else {
    await page.getByRole('button', { name: /Website bán hàng/ }).click();
  }
  await expect(page.getByText('Groq · gpt-oss-120b')).toBeVisible();
  await page.getByRole('button', { name: 'Thông tin trợ lý' }).click();
  await expect(page.getByRole('dialog')).toContainText('openai/gpt-oss-120b');
  await page.keyboard.press('Escape');
  await page.getByRole('textbox', { name: 'Tin nhắn' }).fill('Thêm thành viên vào dự án');
  await page.getByRole('button', { name: 'Gửi tin nhắn' }).click();
  await page.getByLabel('Email mời tham gia').fill('staff@example.com');
  await capture(page, info, 'groq');
  expect(sent).toEqual(['Thêm thành viên vào dự án']);
  await page.getByRole('button', { name: 'Gửi lời mời' }).click();
  await expect(page.getByText('Đã gửi lời mời.')).toBeVisible();
  expect(sent[1]).toBe('Mời staff@example.com');
});
