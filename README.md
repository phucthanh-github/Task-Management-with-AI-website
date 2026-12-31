# ToDoList AI

ToDoList AI giúp bạn quản lý công việc cá nhân và làm việc cùng nhiều nhóm. Sau khi đăng nhập, bạn có thể chọn dự án để xem việc của mình, cập nhật tiến độ hoặc trao đổi với trợ lý. Nếu là quản lý, bạn có thể thêm thành viên, giao việc và theo dõi cả nhóm.

- [Chạy bản dùng thử trên Windows](#chạy-bản-dùng-thử-trên-windows)
- [Cài đặt từ đầu](#cài-đặt-từ-đầu)
- [Quản lý dự án và phân quyền](#quản-lý-dự-án-và-phân-quyền)
- [Sử dụng trợ lý qua chat](#sử-dụng-trợ-lý-qua-chat)
- [Cấu hình ứng dụng](#cấu-hình-ứng-dụng)
- [Gửi lời mời và nhắc hạn qua email](#gửi-lời-mời-và-nhắc-hạn-qua-email)
- [Tra cứu API](#tra-cứu-api)
- [Lưu trữ và nhắc hạn](#lưu-trữ-và-nhắc-hạn)
- [Kiểm thử và đóng gói](#kiểm-thử-và-đóng-gói)

## Chạy bản dùng thử trên Windows

Nếu ứng dụng đang chạy, mở [ToDoList AI](http://127.0.0.1:5173/) và đăng nhập bằng tài khoản thử nghiệm đã được cấp. Nếu chưa cài thư viện, hãy làm theo phần [Cài đặt từ đầu](#cài-đặt-từ-đầu) trước.

Để khởi động lại bản dùng thử, hãy kiểm tra MongoDB đang chạy tại `127.0.0.1:27017` và hai cổng `5173`, `8000` còn trống. Mở PowerShell tại thư mục gốc của dự án và chạy lệnh sau.

```powershell
.\start-demo.ps1
```

[Tập lệnh khởi động](start-demo.ps1) chạy giao diện và máy chủ API trên máy cục bộ, dùng cơ sở dữ liệu `todolist_demo` và tắt gửi email thật. Tập lệnh giữ nguyên các tệp `.env` và dữ liệu đã có. Mỗi lần khởi động lại, bạn cần đăng nhập lại.

**Dữ liệu mẫu chỉ có trên máy đã được nạp dữ liệu.** Bản dùng thử đã chuẩn bị gồm 5 tài khoản, 21 công việc trong 3 dự án và 5 công việc cá nhân. Trên máy mới, tập lệnh chỉ khởi động ứng dụng. Bạn có thể đăng ký hai tài khoản để thử giao và nhận việc.

| Dự án mẫu | Quản lý | Số người gồm cả quản lý | Số công việc |
| --- | --- | ---: | ---: |
| Website bán hàng | Minh | 4 | 8 |
| Ứng dụng giao hàng | Minh | 4 | 7 |
| Chiến dịch Tết | Lan | 4 | 6 |

Để thử phân quyền, đăng nhập bằng tài khoản Minh, mở **Website bán hàng** và chọn **Cả nhóm**. Giao một việc cho An, sau đó đăng nhập bằng tài khoản An để cập nhật trạng thái. Quay lại tài khoản Minh và bấm nút tải lại cạnh **Dự án mới** để xem kết quả.

## Cài đặt từ đầu

Ứng dụng dùng React 19 và Vite cho giao diện, FastAPI cho máy chủ, Motor để kết nối MongoDB và APScheduler để xử lý hạn chót. Trợ lý sử dụng LangGraph, LlamaIndex và Groq. Hệ thống xác thực bằng JWT.

### Chuẩn bị môi trường

- Dùng Git để lấy mã nguồn nếu bạn chưa có bản sao dự án.
- Nên dùng Python 3.10 trở lên và Node.js 24 kèm npm. Bản dùng thử đã chạy với Python 3.14 và Node.js 24.
- Cài [MongoDB Community](https://www.mongodb.com/try/download/community) trên máy hoặc tạo cơ sở dữ liệu trên [MongoDB Atlas](https://www.mongodb.com/cloud/atlas/register). Tập lệnh `start-demo.ps1` chỉ dùng MongoDB cục bộ.

### Cài thư viện và tạo tệp cấu hình

Chạy các lệnh từ thư mục gốc. Nếu đã có tệp `.env`, hãy giữ lại và đối chiếu với [mẫu cấu hình máy chủ](backend/.env.example) và [mẫu cấu hình giao diện](frontend/.env.example).

**Windows với PowerShell**

```powershell
python -m venv backend\venv
.\backend\venv\Scripts\python.exe -m pip install -r backend\requirements.txt
npm ci --prefix frontend

if (!(Test-Path backend\.env)) { Copy-Item backend\.env.example backend\.env }
if (!(Test-Path frontend\.env)) { Copy-Item frontend\.env.example frontend\.env }
```

**macOS hoặc Linux**

```bash
python3 -m venv backend/venv
backend/venv/bin/python -m pip install -r backend/requirements.txt
npm ci --prefix frontend

cp -n backend/.env.example backend/.env
cp -n frontend/.env.example frontend/.env
```

### Chạy với cấu hình của bạn

Bản chạy thông thường đọc cấu hình từ `.env` và mặc định dùng cơ sở dữ liệu `todolist_db`. Nếu dùng Atlas, hãy tạo tài khoản truy cập cơ sở dữ liệu, cho phép địa chỉ IP của máy chủ và đặt chuỗi kết nối vào `MONGODB_URL` trong `backend/.env`.

Mở hai cửa sổ dòng lệnh tại thư mục gốc. Nếu đang chạy bản dùng thử, hãy dừng bản đó trước để tránh trùng cổng.

**Cửa sổ thứ nhất chạy máy chủ API.** Trên Windows, dùng PowerShell.

```powershell
cd backend
.\venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Trên macOS hoặc Linux, dùng các lệnh sau.

```bash
cd backend
venv/bin/python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

**Cửa sổ thứ hai chạy giao diện.** Lệnh này dùng được trên cả ba hệ điều hành.

```bash
cd frontend
npm run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

Mở [giao diện](http://127.0.0.1:5173/), [máy chủ API](http://127.0.0.1:8000/) hoặc [tài liệu API tương tác](http://127.0.0.1:8000/docs). Khi chạy trực tiếp trong hai cửa sổ, nhấn `Ctrl+C` ở từng cửa sổ để dừng ứng dụng.

## Quản lý dự án và phân quyền

1. Đăng ký bằng địa chỉ email hợp lệ và mật khẩu từ 8 đến 128 ký tự, hoặc đăng nhập bằng Google nếu đã cấu hình. Tài khoản chỉ đăng ký qua Google cần tiếp tục đăng nhập bằng Google.
2. Chọn **Dự án mới** và nhập tên dự án. Người tạo trở thành quản lý và là thành viên đầu tiên.
3. Trong dự án, bấm nút hiển thị số thành viên. Nhập email và chọn **Gửi lời mời**. Người nhận có thể đăng ký sau khi mở thư và chỉ trở thành thành viên sau khi **Xác nhận tham gia**. Quản lý có thể **Thu hồi** lời mời đang chờ. Khi muốn gửi lại, thu hồi liên kết cũ rồi mời lại.
4. Chọn **Thêm việc**, nhập tiêu đề, mô tả và hạn chót nếu có. Quản lý có thể chọn **Người thực hiện** trong danh sách thành viên.
5. Mở **Việc của tôi** để xem việc mình phụ trách. Quản lý có thể chuyển sang **Cả nhóm** để xem tiến độ, sửa việc hoặc đổi người thực hiện.

Vai trò được xác định riêng cho từng dự án. Một người có thể quản lý dự án này và là thành viên của dự án khác.

| Thao tác trong dự án | Quản lý | Thành viên |
| --- | --- | --- |
| Xem danh sách thành viên và việc của mình | Có | Có |
| Tự tạo việc cho mình | Có | Có |
| Sửa hoặc xóa việc tự tạo mà mình đang phụ trách | Có | Có |
| Cập nhật trạng thái việc được giao | Có | Có |
| Xem, sửa hoặc xóa việc của người khác | Có | Không |
| Thêm thành viên, giao việc và giao lại việc | Có | Không |

**Cá nhân** là nơi lưu việc riêng. Quản lý dự án có thể xem việc bạn tự tạo trong dự án của họ. Họ không thể xem công việc trong mục **Cá nhân** của bạn. Lịch sử chat cũng được tách theo tài khoản và không gian làm việc.

## Sử dụng trợ lý qua chat

Các lệnh nhanh dưới đây dùng được khi chưa cấu hình Groq. Có thể mời địa chỉ email chưa đăng ký. Khi giao việc, người nhận phải là thành viên dự án.

| Mục đích | Tin nhắn mẫu |
| --- | --- |
| Xem các dự án đang tham gia | `Dự án của tôi` |
| Tạo dự án | `Tạo dự án Atlas` |
| Mở ô nhập email trong dự án đang quản lý | `Thêm thành viên vào dự án` hoặc `Mời thành viên` |
| Gửi thư mời | `Mời ten@gmail.com vào dự án Atlas` hoặc `Thêm thành viên ten@gmail.com vào dự án Atlas` |
| Xem danh sách thành viên | `Thành viên trong dự án Atlas` |
| Tạo việc cho mình | `Tạo việc Báo cáo` |
| Giao việc mới | `Giao việc Tổng hợp doanh thu cho ten@gmail.com trong dự án Atlas` |
| Đổi người thực hiện | `Giao lại việc Tổng hợp doanh thu cho tenkhac@gmail.com` |
| Tra cứu công việc | `Việc của tôi`, `Việc cả nhóm`, `Việc trễ hạn` |
| Cập nhật tiến độ | `Bắt đầu việc Báo cáo`, `Hoàn thành việc Báo cáo` |
| Xóa công việc | `Xóa việc Báo cáo` |

Nếu bạn không ghi tên dự án, trợ lý dùng không gian đang chọn. Khi nhiều dự án trùng tên, hãy chọn trực tiếp dự án trên thanh điều hướng. Trợ lý xét tối đa 100 việc gần nhất trong phạm vi yêu cầu. Nếu tên việc trùng nhau hoặc danh sách vượt quá giới hạn này, hãy thao tác trên đúng thẻ công việc.

Để chat tự do, đặt `GROQ_API_KEY` trong `backend/.env` và khởi động lại API. Mọi tài khoản dùng chung hạn mức của khóa máy chủ. Mô hình mặc định là [GPT-OSS 120B trên Groq](https://console.groq.com/docs/model/openai/gpt-oss-120b). Biểu tượng thông tin trong khung **Trợ lý AI** cho biết mô hình đang cấu hình và cho phép xóa token Hugging Face cũ nếu có.

Các lệnh nhanh chạy ngay trên máy chủ. Với câu lệnh tự do, ứng dụng gửi yêu cầu, thông tin công việc và tối đa 10 tin nhắn gần nhất trong cùng phạm vi đến Groq. Ví dụ, bạn có thể nhập “Hãy giúp mình tạo một công việc có tiêu đề Kiểm tra bản nháp và mô tả là Đọc lại tài liệu”.

## Cấu hình ứng dụng

Giữ các tệp `.env` trên máy của bạn và không đưa chúng vào Git. Khởi động lại dịch vụ tương ứng sau khi đổi cấu hình.

### Máy chủ (`backend/.env`)

| Biến | Ý nghĩa |
| --- | --- |
| `APP_ENV` | Chọn `development`, `test` hoặc `production`. |
| `MONGODB_URL`, `MONGODB_DB_NAME` | Địa chỉ kết nối và tên cơ sở dữ liệu. Mặc định là `mongodb://localhost:27017` và `todolist_db`. |
| `SECRET_KEY`, `ALGORITHM` | Khóa và thuật toán ký JWT. Thuật toán mặc định là `HS256`. Khi triển khai, tạo khóa ngẫu nhiên riêng dài ít nhất 32 ký tự, có thể dùng `openssl rand -hex 32`. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Thời hạn của mã truy cập, mặc định 60 phút. |
| `FRONTEND_URL`, `CORS_ALLOWED_ORIGINS` | Địa chỉ giao diện chính và danh sách địa chỉ được phép gọi API, phân cách bằng dấu phẩy. Ghi đủ giao thức, tên máy và cổng. |
| `GOOGLE_CLIENT_ID` | Mã ứng dụng OAuth dùng để xác minh thông tin đăng nhập Google. |
| `GROQ_API_KEY` | Khóa API dùng chung cho chat tự do. Chỉ lưu ở máy chủ. Nếu để trống, ứng dụng vẫn xử lý lệnh nhanh. |
| `GROQ_MODEL` | Mặc định là `openai/gpt-oss-120b`. |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_EMAIL`, `SMTP_PASSWORD` | Cấu hình gửi thư mời và nhắc hạn. Với thông tin mẫu, API báo chưa cấu hình và không đánh dấu công việc đã gửi thư. |
| `RATE_LIMIT_AUTH`, `RATE_LIMIT_CHAT` | Giới hạn theo địa chỉ IP. Mặc định mỗi phút cho phép 5 yêu cầu trên từng tuyến đăng ký hoặc đăng nhập và 20 yêu cầu gửi tin nhắn. |
| `DEV_DEMO_ENABLED` | Cờ dùng thử trong cấu hình máy chủ. Giữ giá trị `false` khi triển khai. |

Khi `APP_ENV=production`, máy chủ kiểm tra khóa JWT, địa chỉ MongoDB, địa chỉ giao diện và mã ứng dụng Google trước khi khởi động. Thay các giá trị mẫu bằng cấu hình riêng và chỉ cho phép các địa chỉ giao diện cần thiết trong CORS.

### Giao diện (`frontend/.env`)

| Biến | Ý nghĩa |
| --- | --- |
| `VITE_API_URL` | Địa chỉ gốc của máy chủ, ví dụ `http://127.0.0.1:8000`. Không thêm `/api` ở cuối. |
| `VITE_DEV_DEMO_ENABLED` | Đặt `true` để hiện nút đăng nhập thử khi phát triển cục bộ. Đặt `false` khi triển khai. |
| `VITE_DEV_DEMO_EMAIL`, `VITE_DEV_DEMO_PASSWORD` | Thông tin tùy chọn cho nút đăng nhập thử. Chỉ dùng tài khoản thử nghiệm vì trình duyệt có thể đọc các biến `VITE_*`. |

Tập lệnh `start-demo.ps1` tắt nút đăng nhập thử. Google Sign-In dùng cùng cấu hình máy chủ trong cả bản dùng thử và bản chạy thông thường.

### Đăng nhập và đăng ký bằng Google

1. Mở [Google Auth Platform](https://console.cloud.google.com/auth/clients), chọn hoặc tạo dự án. Nếu được yêu cầu, chọn **Get started**, điền tên ứng dụng, email hỗ trợ và email liên hệ. Chọn **External** để cho phép tài khoản Google bên ngoài tổ chức. Nếu cần giới hạn người thử nghiệm, thêm địa chỉ email trong **Audience → Test users**.
2. Vào **Clients → Create client**, chọn **Web application**. Trong **Authorized JavaScript origins**, thêm riêng `http://localhost` và `http://localhost:5173`. Khi triển khai, thêm địa chỉ HTTPS của giao diện. Luồng này dùng cửa sổ bật lên và callback JavaScript, không cần nhập đường dẫn chuyển hướng. Xem [hướng dẫn tạo Client ID của Google](https://developers.google.com/identity/gsi/web/guides/get-google-api-clientid).
3. Chọn **Create**, sao chép **Client ID** kết thúc bằng `.apps.googleusercontent.com` và thay giá trị dòng `GOOGLE_CLIENT_ID=` trong `backend/.env`. Chỉ cần mã công khai này. Không đưa Client Secret vào ứng dụng. Giao diện tự lấy Client ID từ API và không dùng `VITE_GOOGLE_CLIENT_ID` nữa.
4. Khởi động lại máy chủ API và mở [http://localhost:5173](http://localhost:5173). Nếu Google báo sai origin, kiểm tra đúng giao thức, tên máy và cổng đã khai báo. `127.0.0.1` và `localhost` là hai origin khác nhau.

Chọn **Đăng nhập bằng Google** hoặc **Đăng ký bằng Google** và chọn tài khoản Google có địa chỉ email đã xác minh. Ứng dụng hỗ trợ Gmail, Google Workspace và tài khoản Google dùng email khác. Lần đầu, ứng dụng tạo tài khoản và đăng nhập ngay. Nếu địa chỉ đã có tài khoản dùng mật khẩu, hãy nhập **mật khẩu Todo List AI** một lần để liên kết. Bạn vẫn có thể dùng mật khẩu cũ và giữ nguyên các dự án, công việc. Không nhập mật khẩu Google vào biểu mẫu Todo List AI.

Khi chưa cấu hình ở môi trường phát triển, bạn vẫn dùng được email và mật khẩu. Máy chủ từ chối xác thực Google cho đến khi có Client ID.

### Gửi lời mời và nhắc hạn qua email

1. Chọn hộp thư gửi của ứng dụng. Với Gmail, bật xác minh hai bước rồi tạo [mật khẩu ứng dụng](https://myaccount.google.com/apppasswords) theo [hướng dẫn của Google](https://support.google.com/accounts/answer/185833?hl=vi). Google Sign-In chỉ dùng để đăng nhập. Không dùng mật khẩu đăng nhập Gmail hoặc Client ID để gửi thư.
2. Sửa các dòng có sẵn trong `backend/.env`. Giữ mật khẩu riêng trên máy chủ, tránh đưa vào Git, chat hay tệp cấu hình giao diện.

```dotenv
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_EMAIL=your_email@gmail.com
SMTP_PASSWORD=your_gmail_app_password
FRONTEND_URL=http://localhost:5173
```

3. Thay hai giá trị mẫu bằng Gmail và mật khẩu ứng dụng của bạn. Cổng 587 dùng STARTTLS, cổng 465 dùng TLS ngay khi kết nối. **Bản `start-demo.ps1` luôn tắt gửi thư thật** để tránh gửi tới tài khoản mẫu. Dừng bản demo và [chạy với cấu hình của bạn](#chạy-với-cấu-hình-của-bạn). Khởi động lại API sau khi sửa `.env`.
4. Để thử trên cùng máy, mở thư bằng trình duyệt truy cập được `http://localhost:5173`. Khi mời người ở máy khác, đặt `FRONTEND_URL` thành địa chỉ HTTPS của giao diện mà họ truy cập được. Cấu hình `VITE_API_URL` trỏ đến API tương ứng và đăng ký origin mới với Google Sign-In.

**Lời mời.** Người nhận chọn **Xem lời mời** trong email, đăng nhập hoặc đăng ký bằng địa chỉ email nhận thư và chọn **Xác nhận tham gia**. Mỗi liên kết dùng được một lần trong 7 ngày. Mở liên kết hoặc xem trước thư không cấp quyền. Nếu đang dùng email khác, chọn **Đổi tài khoản**. Sau khi người nhận xác nhận, quản lý có thể dùng nút tải lại dự án để xem thành viên mới.

**Nhắc hạn.** Giữ API chạy để bộ lập lịch kiểm tra mỗi phút. Người phụ trách nhận một email khi công việc còn tối đa 24 giờ. Nếu tạo việc trong khoảng này hoặc máy chủ vừa khởi động lại, ứng dụng gửi ở lượt kiểm tra kế tiếp nếu chưa quá hạn. Thư ghi giờ Việt Nam (UTC+7). Máy chủ thử lại sau 5 phút nếu SMTP báo lỗi và việc vẫn còn hạn.

## Tra cứu API

Xem đầy đủ cấu trúc yêu cầu và phản hồi trong [Swagger UI](http://127.0.0.1:8000/docs). Ngoại trừ các tuyến đăng ký và đăng nhập, các tuyến `/api` bên dưới yêu cầu gửi tiêu đề HTTP `Authorization: Bearer <access_token>`.

### Tài khoản

| Phương thức và đường dẫn | Chức năng |
| --- | --- |
| `POST /api/auth/register` | Tạo tài khoản bằng `email` và `password`. |
| `POST /api/auth/login` | Đăng nhập bằng `email` và `password` để nhận `access_token`. |
| `GET /api/auth/google-config` | Trả về `client_id` công khai hoặc `null` nếu chưa cấu hình. |
| `POST /api/auth/google-login` | Nhận Google ID token trong trường `token` và trả JWT ứng dụng. Nếu nhận `409` với `detail.code=password_required`, gửi lại cùng `password` của tài khoản cũ để liên kết. |
| `GET /api/auth/me` | Xem tài khoản hiện tại, `groq_model` (hoặc `null`) và `has_hf_token` để hiển thị tùy chọn xóa token cũ. |
| `DELETE /api/users/hf-token` | Xóa token Hugging Face cũ của chính mình. Chat đã ngừng sử dụng token này. |

### Dự án và công việc

| Phương thức và đường dẫn | Chức năng |
| --- | --- |
| `GET /api/projects` | Liệt kê các dự án đang tham gia. Mỗi dự án có `id`, `name`, `role`, `manager_id`, `members` và `created_at`. |
| `POST /api/projects` | Tạo dự án với nội dung như `{"name":"Atlas"}`. Máy chủ gán vai trò quản lý cho người tạo. |
| `POST /api/projects/{project_id}/members` | Quản lý gửi lời mời bằng `{"email":"ten@gmail.com"}`. Trả dự án kèm `pending_emails` cho quản lý. Trùng thành viên hoặc lời mời trả `409`, thiếu cấu hình trả `503`, gửi thất bại trả `502`. |
| `POST /api/projects/{project_id}/invitations/cancel` | Quản lý thu hồi lời mời bằng `email`. |
| `POST /api/projects/invitations/preview`, `POST /api/projects/invitations/accept` | Gửi `token` từ liên kết khi đã đăng nhập đúng email. Xem tên dự án hoặc xác nhận và nhận dự án vừa tham gia. |
| `GET /api/todos` | Liệt kê công việc theo phạm vi, trạng thái và thứ tự đã chọn. |
| `POST /api/todos` | Tạo việc với `title` bắt buộc. Có thể bổ sung `description`, `deadline`, `project_id` và `assignee_id`. |
| `PUT /api/todos/{todo_id}` | Cập nhật các trường được gửi. Dùng `{"deadline":null}` để bỏ hạn chót hoặc `{"assignee_id":"<mã thành viên>"}` để giao lại việc. |
| `DELETE /api/todos/{todo_id}` | Xóa công việc trong phạm vi được phép. |

Với `GET /api/todos`, cách truyền tham số quyết định danh sách trả về.

| Tham số truy vấn | Phạm vi |
| --- | --- |
| Bỏ qua `project_id` | Mọi việc người đăng nhập phụ trách, gồm cả việc cá nhân và việc trong các dự án. |
| `project_id=personal` | Chỉ việc cá nhân. |
| `project_id=<mã dự án>` | Việc của người đăng nhập trong dự án đó. |
| `project_id=<mã dự án>&team=true` | Toàn bộ việc trong dự án, chỉ dành cho quản lý. |

Khi tạo việc cá nhân, bỏ qua cả `project_id` và `assignee_id` trong nội dung yêu cầu. Khi tạo việc trong dự án, lấy `project_id` từ `id` của dự án và `assignee_id` từ `id` của người nhận trong `members`. Nếu bỏ qua `assignee_id`, người tạo tự nhận việc.

Ví dụ yêu cầu `POST /api/todos` để giao việc trong dự án, với các mã minh họa cần thay bằng mã thực tế.

```json
{
  "project_id": "64a1b2c3d4e5f67890123450",
  "assignee_id": "507f1f77bcf86cd799439011",
  "title": "Tổng hợp doanh thu",
  "description": "Đối chiếu số liệu theo từng kênh bán hàng.",
  "deadline": "2027-01-15T17:00:00+07:00"
}
```

Trong phản hồi, `user_id` là mã người thực hiện và `created_by` là mã người tạo. Khi quản lý sửa hoặc xóa việc của người khác, cần thêm `?project_id=<mã dự án>` vào đường dẫn yêu cầu.

### Trò chuyện

| Phương thức và đường dẫn | Chức năng |
| --- | --- |
| `POST /api/chat` | Gửi `message` và tùy chọn `project_id`, `team`. Nếu bỏ qua `project_id`, trợ lý mặc định dùng không gian cá nhân, trừ khi câu lệnh nêu rõ dự án. |
| `GET /api/chat/history` | Đọc lịch sử của người đăng nhập. Dùng `project_id=personal` hoặc mã dự án để giới hạn phạm vi. |
| `DELETE /api/chat/history` | Xóa lịch sử trong phạm vi đã chọn. **Nếu bỏ qua `project_id`, toàn bộ lịch sử của người đăng nhập sẽ bị xóa.** |

Phản hồi của `POST /api/chat` có `response` là câu trả lời, `project_id` là dự án được xác định, `should_refresh` cho biết có cần tải lại dữ liệu và `show_team` cho biết có cần chuyển sang chế độ **Cả nhóm**. Khi `ask_email=true`, giao diện hiện ô mời thành viên cho quản lý.

### Phân trang, lọc và sắp xếp

`GET /api/todos` và `GET /api/chat/history` cùng trả về danh sách `items` và con trỏ `next_cursor`. Truyền giá trị `next_cursor` vào tham số `cursor` của lần gọi tiếp theo và giữ nguyên các bộ lọc. Giá trị `null` cho biết đã hết dữ liệu.

| Tham số | Áp dụng cho | Giá trị |
| --- | --- | --- |
| `limit` | Cả hai | Từ 1 đến 100, mặc định 10 mục mỗi trang. |
| `cursor` | Cả hai | Bỏ qua ở trang đầu. Với lịch sử chat, con trỏ dùng để lấy tin nhắn cũ hơn. |
| `status` | Công việc | `pending` (chưa làm), `in_progress` (đang làm), `completed` (đã xong), `overdue` (trễ hạn). |
| `sort` | Công việc | `created_at` (mặc định), `updated_at` hoặc `deadline`. |
| `order` | Công việc | `asc` (tăng dần) hoặc `desc` (giảm dần, mặc định). |

Ví dụ phản hồi của `GET /api/todos?status=pending&sort=deadline&order=asc` khi chỉ có một việc phù hợp.

```json
{
  "items": [
    {
      "id": "64a1b2c3d4e5f67890123456",
      "project_id": "64a1b2c3d4e5f67890123450",
      "user_id": "507f1f77bcf86cd799439011",
      "created_by": "507f1f77bcf86cd799439022",
      "title": "Tổng hợp doanh thu",
      "description": "Đối chiếu số liệu theo từng kênh bán hàng.",
      "status": "pending",
      "deadline": "2027-01-15T10:00:00Z",
      "created_at": "2027-01-12T08:00:00Z",
      "updated_at": "2027-01-12T08:00:00Z",
      "reminded": false
    }
  ],
  "next_cursor": null
}
```

Lịch sử chat trả về trang mới nhất trước. Trong mỗi trang, tin nhắn được sắp từ cũ đến mới.

```json
{
  "items": [
    {
      "sender": "user",
      "content": "Việc của tôi",
      "timestamp": "2027-01-12T08:05:00Z"
    },
    {
      "sender": "assistant",
      "content": "Không có công việc phù hợp.",
      "timestamp": "2027-01-12T08:05:01Z"
    }
  ],
  "next_cursor": null
}
```

Con trỏ sai, `limit` ngoài phạm vi hoặc giá trị `status`, `sort`, `order` không được hỗ trợ sẽ trả về lỗi `400`, ví dụ `{"detail":"Cursor không hợp lệ"}`.

## Lưu trữ và nhắc hạn

Máy chủ lưu thời gian theo UTC. Giao diện hiển thị hạn chót theo múi giờ của trình duyệt. Mỗi phút, bộ lập lịch kiểm tra các việc chưa làm hoặc đang làm để chuyển việc quá hạn sang `overdue` và nhắc những việc sẽ đến hạn trong 24 giờ tới. Việc đã hoàn thành giữ nguyên trạng thái. Khi đổi hạn hoặc đổi người thực hiện, hệ thống đặt lại cờ `reminded`.

Khi kết nối thành công, máy chủ tạo hoặc kiểm tra các chỉ mục MongoDB sau.

| Bộ sưu tập | Chỉ mục | Mục đích |
| --- | --- | --- |
| `users` | `{ email: 1 }` (duy nhất) | Ngăn đăng ký trùng email. |
| `users` | `{ google_sub: 1 }` (duy nhất, sparse) | Mỗi mã định danh Google chỉ liên kết với một tài khoản. |
| `projects` | `{ "members.id": 1, created_at: -1 }` | Tìm các dự án người dùng tham gia. |
| `projects` | `{ "invitations.digest": 1 }` | Tìm lời mời theo mã băm. |
| `todos` | `{ status: 1, deadline: 1 }` | Tìm việc sắp đến hạn để nhắc qua email. |
| `todos` | `{ user_id: 1, created_at: -1 }` | Liệt kê việc theo người thực hiện. |
| `todos` | `{ user_id: 1, status: 1, deadline: 1 }` | Lọc theo trạng thái và hạn chót. |
| `todos` | `{ project_id: 1, created_at: -1, _id: -1 }` | Xem việc của cả nhóm. |
| `todos` | `{ user_id: 1, project_id: 1, created_at: -1, _id: -1 }` | Xem việc của một người trong dự án. |
| `chat_messages` | `{ user_id: 1, timestamp: -1 }` | Truy vấn lịch sử trò chuyện. |

**Khi nâng cấp từ bản cá nhân**, các công việc và tin nhắn cũ thiếu `project_id` vẫn thuộc mục **Cá nhân**. Không cần chạy tập lệnh chuyển đổi dữ liệu. Nếu dữ liệu cũ có email trùng nhau, máy chủ ghi nhận lỗi tạo chỉ mục duy nhất và giữ nguyên dữ liệu để người quản trị xử lý.

## Kiểm thử và đóng gói

Từ thư mục gốc, chạy bộ kiểm thử máy chủ bằng lệnh phù hợp với hệ điều hành.

```powershell
# Windows
cd backend
.\venv\Scripts\python.exe -B -m pytest -v
```

```bash
# macOS hoặc Linux
cd backend
venv/bin/python -B -m pytest -v
```

Các kiểm thử tích hợp trong [test_projects.py](backend/tests/test_projects.py) và [test_google.py](backend/tests/test_google.py) tạo cơ sở dữ liệu tạm trên `127.0.0.1:27017` và dọn dữ liệu sau mỗi lần kiểm thử. Nếu MongoDB cục bộ không khả dụng, các kiểm thử này sẽ được bỏ qua. Kiểm thử mô phỏng phản hồi của Google và Groq.

Để kiểm tra mã giao diện và tạo bản phát hành trong `frontend/dist`, mở cửa sổ dòng lệnh tại thư mục gốc và chạy các lệnh sau.

```bash
cd frontend
npm run lint
npm run build
npm run test:ui
```
