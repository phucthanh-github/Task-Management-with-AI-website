# ToDoList AI

Quản lý công việc cá nhân và dự án nhóm, theo dõi hạn chót và tạo việc qua chat.

## 1. Dùng thử trực tuyến

**[Mở bản demo tại task-management-lake-three.vercel.app](https://task-management-lake-three.vercel.app/)**

1. Chọn **Đăng nhập bằng Google** hoặc **Đăng ký ngay** để tạo tài khoản bằng email.
2. Vào **Cá nhân** → **Thêm việc**, nhập tên công việc và đặt hạn chót.
3. Mở khung chat và thử nhập `Tạo việc Báo cáo` hoặc `Việc của tôi`.

Sau một thời gian không có người truy cập, lần đăng nhập đầu tiên có thể mất khoảng một phút. Bản demo hiện chưa gửi thư mời và email nhắc hạn.

## 2. Cài đặt và chạy thử trên máy

Cài Git, Python 3.10 trở lên, Node.js 24 kèm npm và [MongoDB Community](https://www.mongodb.com/try/download/community). Khởi động MongoDB tại `127.0.0.1:27017`.

**Tải mã nguồn** nếu bạn chưa có dự án trên máy.

```bash
git clone https://github.com/phucthanh-github/Task-Management-with-AI-website.git ToDoList
cd ToDoList
```

**Windows** — Chạy trong PowerShell tại thư mục gốc của dự án.

```powershell
python -m venv backend\venv
.\backend\venv\Scripts\python.exe -m pip install -r backend\requirements.txt
npm ci --prefix frontend
.\start-demo.ps1
```

**macOS hoặc Linux** — Mở hai cửa sổ terminal tại thư mục gốc. Cài thư viện và chạy API trong cửa sổ thứ nhất.

```bash
python3 -m venv backend/venv
backend/venv/bin/python -m pip install -r backend/requirements.txt
backend/venv/bin/python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

Chạy giao diện trong cửa sổ thứ hai.

```bash
npm ci --prefix frontend
npm run dev --prefix frontend -- --host 127.0.0.1 --port 5173 --strictPort
```

Mở **[http://127.0.0.1:5173](http://127.0.0.1:5173/)** và đăng ký bằng email. Dữ liệu trên máy tách biệt với bản trực tuyến. Bạn có thể tạo việc và dùng các lệnh chat nhanh mà không cần khóa API.

Xem [hướng dẫn chi tiết](docs/HUONG_DAN.md) nếu muốn cấu hình Google, Groq hoặc email.
