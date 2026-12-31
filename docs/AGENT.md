# ToDoList AI · Ngữ cảnh bàn giao cho agent

**Cập nhật ngày 31/12/2026** · Thư mục gốc `D:\ToDoList` · Windows, PowerShell · Nhánh `main`.

## Đọc trong một phút

- Ứng dụng tiếng Việt quản lý công việc **cá nhân và nhiều dự án**. Người tạo dự án là quản lý. Vai trò của một tài khoản có thể khác nhau giữa các dự án. Cả giao diện lẫn chat đã hỗ trợ tạo dự án, gửi thư mời, giao việc và giao lại việc.
- **Giao diện mới** dùng nền sáng, xanh ngọc đậm và điểm nhấn vàng. Bảng công việc và trợ lý AI chuyển từ hai cột sang một cột khi màn hình rộng tối đa 930 px. Xem [hướng dẫn UI/UX](#uiux) trước khi sửa bố cục.
- **Trước khi sửa**, chạy `git status --short --branch`, `git log -1 --oneline` và `git diff`. Kiểm tra cả `git diff --cached` và các tệp có dấu `??` để giữ lại thay đổi đang làm.
- **Quyền truy cập nằm ở máy chủ.** Dùng chung [dịch vụ dự án](../backend/app/services/project_service.py) và [dịch vụ công việc](../backend/app/services/todo_service.py) cho cả API lẫn chat. Trong `todos`, `user_id` là **người thực hiện**, `created_by` là **người tạo**. Người đang gửi yêu cầu được xác định từ JWT.
- **MongoDB cục bộ.** FastAPI mặc định dùng `todolist_db`, nơi có cả dữ liệu người dùng và dữ liệu mẫu trên máy này. `start-demo.ps1` dùng riêng `todolist_demo`. Kiểm thử tích hợp tự tạo cơ sở dữ liệu tạm. Xem [cấu hình và dữ liệu mẫu](#mongodb-cục-bộ) trước khi ghi hoặc xóa dữ liệu.
- **Mốc kiểm chứng gần nhất** gồm 52 kiểm thử backend và 18 kiểm thử giao diện đạt. ESLint và Vite build thành công. Playwright dùng API và Google Identity Services mô phỏng. Xem [cách chạy lại](#kiểm-thử-và-giới-hạn-hiện-tại).

## Các thay đổi cần biết khi nâng cấp

| Chức năng | Hành vi hiện tại | Cấu hình và lưu ý |
| --- | --- | --- |
| Google Sign-In | Đăng nhập và đăng ký chấp nhận email Google đã xác minh, kể cả tên miền trường học và công ty. Đăng ký bằng mật khẩu và lời mời cũng dùng chung kiểu `AccountEmail`. | Chỉ đặt `GOOGLE_CLIENT_ID` trong `backend/.env`. Giao diện lấy mã công khai từ API. Không cần `VITE_GOOGLE_CLIENT_ID` hay Client Secret. Xem [cách đăng ký origin](HUONG_DAN.md#đăng-nhập-và-đăng-ký-bằng-google). |
| Lời mời | `POST /projects/{project_id}/members` gửi email. Người nhận chưa có quyền xem dự án hoặc nhận việc cho đến khi xác nhận. Quản lý có thể thu hồi rồi mời lại. | Cấu hình `SMTP_HOST`, `SMTP_PORT`, `SMTP_EMAIL`, `SMTP_PASSWORD` và `FRONTEND_URL`. Nếu thiếu SMTP, API trả `503`. Nếu gửi thất bại, API trả `502` và gỡ lời mời vừa tạo. |
| Nhắc hạn | Bộ lập lịch kiểm tra khi API khởi động và mỗi phút sau đó. Người phụ trách nhận thư khi còn tối đa 24 giờ, kể cả việc mới tạo trong khoảng này. Thư hiển thị giờ Việt Nam (UTC+7). | Giữ API chạy. Đổi hạn hoặc giao lại việc sẽ đặt lại cờ nhắc. Chỉ sửa tiêu đề hay gửi lại cùng hạn không làm phát sinh thư mới. Xem [cấu hình gửi thư](HUONG_DAN.md#gửi-lời-mời-và-nhắc-hạn-qua-email). |
| Trợ lý AI | Mọi tài khoản dùng chung `GROQ_API_KEY` trên máy chủ. Mô hình mặc định là `openai/gpt-oss-120b`. Không có khóa thì vẫn dùng được lệnh nhanh. | Không đưa khóa vào biến `VITE_*`, phản hồi API, lịch sử hay trạng thái LangGraph. `HF_TOKEN`, `HF_MODEL` và token cá nhân cũ không còn được dùng. Đã bỏ `PUT /users/hf-token`. Người dùng vẫn có thể xóa token cũ trong **Thông tin trợ lý**. |

Khởi động lại FastAPI sau khi sửa cấu hình. Khi kết nối MongoDB, ứng dụng kiểm tra các chỉ mục mới trên `users.google_sub`, `projects.invitations.digest` và `todos(status, deadline)`. Các thành viên hiện tại giữ nguyên quyền, không cần gửi lại lời mời. Công việc cá nhân cũ không cần chuyển đổi dữ liệu.

## Sửa chức năng nào thì bắt đầu ở đâu?

| Nhu cầu | Điểm vào và trách nhiệm |
| --- | --- |
| Đăng nhập, chọn dự án, tải việc, lọc, phân trang, gửi chat | [App.jsx](../frontend/src/App.jsx) quản lý trạng thái React 19, gọi API bằng `fetch` và xử lý phản hồi. [main.jsx](../frontend/src/main.jsx) khởi tạo ứng dụng. |
| Thanh dự án, danh sách thành viên, người thực hiện | [Projects.jsx](../frontend/src/Projects.jsx) chứa `Projects`, `Invitation` và `Assignee`. Điện thoại dùng menu chọn dự án. [index.css](../frontend/src/index.css) chứa kiểu hiển thị chính. |
| Đăng nhập và thành phần dùng chung | [Interface.jsx](../frontend/src/Interface.jsx) chứa `Auth`, `Brand`, `Notice`, `Modal` và `DeleteButton`. |
| Google Sign-In | [GoogleButton.jsx](../frontend/src/GoogleButton.jsx) nạp SDK và hiển thị nút. [google.py](../backend/app/routers/google.py) xác minh ID token, tạo hoặc liên kết tài khoản và cấp JWT. |
| Tiến độ, từng việc và nhãn trạng thái | [Tasks.jsx](../frontend/src/Tasks.jsx) chứa `Overview` và `Task`. [statuses.js](../frontend/src/statuses.js) cung cấp nhãn tiếng Việt cho thống kê, bộ lọc, từng việc và biểu mẫu chỉnh sửa. |
| Kiểm thử giao diện | [playwright.config.js](../frontend/playwright.config.js) cấu hình trình duyệt và máy chủ. [workspace.spec.js](../frontend/tests/workspace.spec.js) chứa dữ liệu mẫu, các thao tác và phần chụp ảnh. |
| Xác thực và cấu hình | [main.py](../backend/app/main.py) tạo FastAPI, gắn router, xử lý đăng nhập, thông tin mô hình và vòng đời ứng dụng. [auth.py](../backend/app/auth.py) xử lý bcrypt, JWT và `get_current_user`. [config.py](../backend/app/config.py) đọc cấu hình. [limiter.py](../backend/app/limiter.py) dùng SlowAPI. |
| Dự án, thành viên và vai trò | [routers/projects.py](../backend/app/routers/projects.py) gọi `list_projects`, `create_project` cùng `invite_member`, `cancel_invitation` và `respond_to_invitation`. Kiểm tra quyền tại `require_project` và `check_assignee` trong `project_service.py`. |
| Tạo, đọc, sửa, xóa công việc | [routers/todos.py](../backend/app/routers/todos.py) gọi `TodoService`. Bắt đầu từ `task_scope` khi thay đổi quyền truy cập, từ [models.py](../backend/app/models.py) khi thay đổi dữ liệu vào hoặc ra. |
| Chat và công cụ của trợ lý | [routers/chat.py](../backend/app/routers/chat.py) chuẩn bị ngữ cảnh. [commands.py](../backend/app/agent/commands.py) nhận diện lệnh nhanh. [graph.py](../backend/app/agent/graph.py) điều phối LangGraph. [groq.py](../backend/app/agent/groq.py) gọi Groq và kiểm tra định dạng kế hoạch. [prompts.py](../backend/app/agent/prompts.py) mô tả công cụ. [tools.py](../backend/app/agent/tools.py) thực thi qua dịch vụ chung. |
| MongoDB, phân trang, hạn chót | [database.py](../backend/app/database.py) quản lý Motor và 10 chỉ mục. [utils.py](../backend/app/utils.py) xử lý UTC và con trỏ. [scheduler.py](../backend/app/scheduler.py) chạy tác vụ định kỳ. [mail.py](../backend/app/mail.py) gửi lời mời và nhắc hạn bằng SMTP có TLS. Thiếu cấu hình sẽ không gửi thư. |

## Dữ liệu và phân quyền

MongoDB dùng `ObjectId` cho `_id`. Hàm `serialize_doc` đổi `_id` thành `id` dạng chuỗi khi trả về API. Các trường tham chiếu giữa tài liệu lưu ID dạng chuỗi.

| Tập dữ liệu | Trường và quy tắc quan trọng |
| --- | --- |
| `users` | `email` duy nhất, `hashed_password`, `created_at`, tùy chọn `hf_token` và `google_sub` (chỉ mục duy nhất, sparse). Tài khoản chỉ đăng ký qua Google có thể có `hashed_password=null`. Chỉ trả thông tin công khai theo lược đồ phản hồi. |
| `projects` | `name`, `manager_id`, `members` gồm các cặp `id` và `email`, `created_at`. Quản lý cũng nằm trong `members`. `role` được tính khi trả kết quả. Tên dự án có thể trùng. |
| `todos` | `project_id`, `user_id`, `created_by`, `title`, `description`, `status`, `deadline`, `reminded`, `created_at`, `updated_at`. Việc cũ thiếu `project_id` và việc có `project_id=null` đều là việc cá nhân. |
| `chat_messages` | `user_id` là chủ hội thoại. `project_id`, `team`, `sender`, `content`, `timestamp` xác định ngữ cảnh. Lịch sử luôn riêng theo người dùng, kể cả khi xem việc cả nhóm. |

**Quy tắc cần giữ khi thay đổi mã**

1. Người dùng chỉ thấy dự án có mình trong `members`. Quản lý có thể mời địa chỉ email chưa đăng ký. Lưu email, mã băm và hạn 7 ngày trong `projects.invitations`. Không trả mã qua API hay chat. Chỉ quản lý xem được `pending_emails`. Khi người nhận đăng nhập đúng email và xác nhận, thêm vào `members` và xóa lời mời trong cùng thao tác ghi MongoDB.
2. Thành viên xem việc mình phụ trách, có thể tạo việc cho mình và sửa hoặc xóa việc do mình tạo khi vẫn đang phụ trách. Với việc do người khác giao, họ chỉ được thay đổi `status`.
3. Quản lý được xem, sửa, xóa và giao lại việc của nhóm trong **đúng dự án đã xác thực**. Khi mở rộng truy vấn ngoài `user_id` của người đăng nhập, luôn giữ điều kiện `project_id`. Quyền quản lý không cho phép xem việc cá nhân hoặc lịch sử chat của người khác.
4. API nhận `assignee_id` và kiểm tra người nhận thuộc dự án. Giao lại thay đổi `user_id`, giữ `created_by` và đặt lại `reminded=false`. Với `deadline`, bỏ qua trường để giữ nguyên, gửi `null` để xóa hạn.
5. Máy chủ lưu thời gian UTC, trình duyệt hiển thị theo múi giờ địa phương. Mỗi phút, APScheduler kiểm tra việc `pending` hoặc `in_progress` để đánh dấu `overdue` và nhắc hạn trong 24 giờ tới. Chỉ đặt `reminded=true` khi SMTP nhận thư. Khóa `reminder_lock_until` hết hạn sau 5 phút để thử lại nếu gửi lỗi. Không thay đổi việc `completed`. Truy vấn GET chỉ đọc.

## Hợp đồng API dễ nhầm

Các đường dẫn dưới đây có tiền tố `/api`. Sau đăng nhập, gửi `Authorization: Bearer <access_token>`. Xem [hướng dẫn API](HUONG_DAN.md#tra-cứu-api) để lấy ví dụ JSON hoặc [Swagger UI](http://127.0.0.1:8000/docs) khi máy chủ đang chạy.

| Yêu cầu | Hành vi |
| --- | --- |
| `POST /auth/register`, `POST /auth/login`, `GET /auth/me` | Đăng ký bằng email, đăng nhập, kiểm tra tài khoản, `groq_model` và `has_hf_token`. JWT chứa email trong `sub`. |
| `GET /auth/google-config`, `POST /auth/google-login` | Lấy Client ID công khai và gửi ID token. Tài khoản đã có mật khẩu nhận `409` với `detail.code=password_required` để xác nhận liên kết lần đầu. Các lần sau tìm theo `google_sub`. Đăng nhập Google yêu cầu email đã xác minh và hỗ trợ cả tên miền ngoài Gmail. |
| `DELETE /users/hf-token` | Xóa mã Hugging Face cũ của chính người dùng. |
| `GET /projects`, `POST /projects`, `POST /projects/{project_id}/members` | Xem danh sách dự án tham gia, tạo dự án bằng `name`, gửi lời mời bằng `email`. |
| `POST /projects/invitations/preview`, `POST /projects/invitations/accept` | Gửi `token` từ phần `#invite=` của liên kết trong thư để xem hoặc xác nhận. Quản lý có thể dùng `POST /projects/{project_id}/invitations/cancel` với `email` để thu hồi. |
| `GET /todos` | Bỏ `project_id` để lấy mọi việc người dùng phụ trách. `project_id=personal` chỉ lấy việc riêng. ID dự án lọc việc của mình trong dự án. Thêm `team=true` để quản lý xem cả nhóm. |
| `POST /todos` | Gửi `title` và tùy chọn `description`, `deadline`, `project_id`, `assignee_id` trong JSON. Việc cá nhân dùng `null` hoặc bỏ hai trường ID. |
| `PUT /todos/{todo_id}`, `DELETE /todos/{todo_id}` | Truyền `project_id` qua chuỗi truy vấn khi quản lý thao tác trên việc của người khác. Giao lại bằng `assignee_id` trong nội dung PUT. |
| `POST /chat` | Gửi `message`, `project_id` dạng ID hoặc `null`, và `team`. Mặc định là cá nhân nếu không chọn hoặc nêu rõ dự án. |
| `GET /chat/history`, `DELETE /chat/history` | Dùng `project_id=personal` hoặc ID dự án. **Bỏ tham số khi DELETE sẽ xóa toàn bộ lịch sử của tài khoản trên mọi không gian.** |

Danh sách việc và lịch sử chat trả `{items, next_cursor}`. `limit` mặc định 10, hợp lệ từ 1 đến 100. Giữ nguyên phạm vi và bộ lọc khi gửi `cursor`. Dùng `status`, `sort` (`created_at`, `updated_at`, `deadline`) và `order` (`asc`, `desc`) cho công việc. Chat tải trang mới nhất trước, mỗi trang xếp từ cũ đến mới.

## Theo dấu một lệnh giao việc

Ví dụ người quản lý gửi `Giao việc Báo cáo cho ten@gmail.com trong dự án Atlas`.

1. `App.jsx` gửi tin nhắn cùng dự án và chế độ xem. `select_workspace` chỉ tìm trong các dự án người dùng tham gia. Nếu tên không xác định duy nhất, yêu cầu chọn dự án trên giao diện.
2. Router chat dùng `team_scope` và `TodoService.get_user_todos` để lấy tối đa 100 việc gần nhất. Ngữ cảnh hội thoại gồm tối đa 10 tin trước đó có cùng `user_id`, `project_id` và `team`. Lịch sử hiển thị trên giao diện lọc theo tài khoản và dự án.
3. `llm_node` thử lệnh nhanh tiếng Việt trước. Câu tự do dùng `GROQ_MODEL` (mặc định `openai/gpt-oss-120b`) và `GROQ_API_KEY` của máy chủ cho mọi tài khoản. Không đưa khóa vào trạng thái LangGraph. Yêu cầu, lịch sử gần đây và dữ liệu việc trong phạm vi có thể được gửi tới nhà cung cấp.
4. `tool_node` xử lý `WorkspaceTool` để tra cứu, `InforTool` để trả lời hoặc `ActionTool` để ghi. Không tin `user_id` do mô hình đưa ra. Kiểm tra dự án, email trong yêu cầu và ID việc trong ngữ cảnh trước khi gọi dịch vụ. Khi thêm hành động mới, cập nhật lệnh nhanh, mô tả công cụ, xử lý trong đồ thị, dịch vụ và kiểm thử tương ứng.
5. Phản hồi gồm `response`, `project_id`, `should_refresh`, `show_team` và `ask_email` để yêu cầu quản lý nhập địa chỉ mời. Giao diện có thể đổi dự án, tải lại danh sách hoặc mở **Cả nhóm**. Khi sửa `selectProject`, giữ cơ chế bỏ phản hồi cũ bằng `todoRequest`, `historyRequest` và `projectRequest`.

## Kiểm tra luồng mời thành viên qua chat

1. Chọn một dự án do tài khoản hiện tại quản lý. Gửi `Thêm thành viên vào dự án` hoặc chọn **Mời thành viên**. Agent trả `ask_email=true` và giao diện hiện ô nhập email ở tin nhắn mới nhất. Bước này chưa gửi thư và không gọi Groq.
2. Khi bấm **Gửi lời mời**, giao diện gửi lệnh `Mời <email>`. Máy chủ kiểm tra lệnh, email và quyền quản lý trước khi gửi. Cả giao diện và chat dùng chung `invite_member`. Kiểm tra trường hợp trùng địa chỉ, không có dự án hoặc người gửi chỉ là thành viên.
3. Khi người nhận mở liên kết, `App.jsx` đọc `#invite=` và giữ lời mời qua bước đăng nhập. Xem trước chỉ trả tên dự án. Thử đổi tài khoản, xác nhận bằng đúng email rồi kiểm tra liên kết cũ không còn dùng được. Không ghi liên kết thật vào log, ảnh chụp hoặc tài liệu.

## MongoDB cục bộ

Ứng dụng dùng MongoDB Community trên máy và không cần tài khoản Atlas. [Cấu hình mặc định](../backend/app/config.py) và [tệp mẫu](../backend/.env.example) dùng cùng hai giá trị sau. Nếu `backend/.env` vẫn trỏ tới Atlas, cập nhật hai dòng này và khởi động lại FastAPI. Biến môi trường của tiến trình được ưu tiên hơn tệp `.env`.

```dotenv
MONGODB_URL=mongodb://127.0.0.1:27017
MONGODB_DB_NAME=todolist_db
```

| Cách chạy | Cơ sở dữ liệu | Dữ liệu trên máy này |
| --- | --- | --- |
| Chạy FastAPI trực tiếp | `todolist_db` | Giữ nguyên 25 bản ghi cũ và bổ sung dữ liệu mẫu mới ngày 31/12/2026. |
| Chạy [start-demo.ps1](../start-demo.ps1) | `todolist_demo` | Bộ dùng thử riêng, ban đầu có 5 tài khoản, 3 dự án, 21 việc nhóm và 5 việc cá nhân. Tập lệnh tắt gửi thư thật. |

**Dữ liệu mới trong `todolist_db`** được tạo theo cấu trúc ứng dụng, không sao chép từ Atlas. Bộ mẫu gồm 5 tài khoản, 3 dự án, 21 việc nhóm, 13 việc cá nhân và 40 tin nhắn. Các công việc có đủ bốn trạng thái và được đặt `reminded=true` khi nạp để tránh gửi thư nhắc hạn. Đổi hạn hoặc giao lại việc có thể bật lại nhắc hạn.

- Minh quản lý **Website bán hàng** (8 việc) và **Ứng dụng giao hàng** (7 việc). Lan quản lý **Chiến dịch Tết** (6 việc). An là thành viên của cả ba dự án.
- Đã kiểm tra đăng nhập và lịch sử chat qua API. Trong **Website bán hàng**, Minh xem được 8 việc ở chế độ **Cả nhóm**. API trả `403` khi An yêu cầu cùng chế độ.
- Mã nguồn không kèm dữ liệu MongoDB. Khởi động ứng dụng không tự nạp dữ liệu mẫu. Giữ `backend/.env`, tệp đăng nhập mẫu trong `secrets/` và bản sao lưu trong `mongodb/` ngoài Git. Dùng cơ sở dữ liệu tạm khi kiểm thử thao tác ghi hoặc xóa.

## Chạy dự án trên máy này

Từ thư mục gốc, kiểm tra MongoDB và các cổng trước khi mở thêm tiến trình.

```powershell
Get-Service MongoDB
netstat -ano | Select-String ':(5173|8000|27017)\s+.*LISTENING'
```

- **Dùng thử** · Nếu cổng `5173` và `8000` trống, chạy `.\start-demo.ps1`. Mở [giao diện](http://127.0.0.1:5173/) và [API](http://127.0.0.1:8000/). [Tập lệnh](../start-demo.ps1) dùng MongoDB cục bộ trên cổng `27017`, tắt gửi email thật, tạo khóa JWT mới mỗi lần chạy và giữ nguyên `.env`. Cần đăng nhập lại sau khi khởi động lại.
- **Phát triển** · Nếu chưa có thư viện, tạo `backend\venv` bằng `python -m venv backend\venv`, chạy `.\backend\venv\Scripts\python.exe -m pip install -r backend\requirements.txt` và `npm ci --prefix frontend`. Dùng [mẫu máy chủ](../backend/.env.example) và [mẫu giao diện](../frontend/.env.example) cho tệp `.env` chưa tồn tại. Máy đã kiểm thử dùng Python 3.14 và Node.js 24.

**Chạy với `todolist_db`** · Dừng bản dùng thử nếu đang chạy. Không bật SMTP thật khi thử với dữ liệu mẫu.

Mở hai cửa sổ PowerShell từ thư mục gốc khi các cổng còn trống. Truy cập [http://localhost:5173](http://localhost:5173/) để khớp origin của Google Sign-In. Liên kết mời dùng `localhost` chỉ hoạt động trên máy chạy ứng dụng. Khi triển khai cho máy khác, cấu hình địa chỉ HTTPS truy cập được cho giao diện, API, CORS và Google.

```powershell
# Cửa sổ 1
cd backend
$env:FRONTEND_URL = 'http://localhost:5173'
.\venv\Scripts\python.exe -B -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

```powershell
# Cửa sổ 2
cd frontend
npm run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

## Kiểm thử và giới hạn hiện tại

Chạy từ thư mục gốc. Các lệnh dưới đây trả về thư mục ban đầu sau khi hoàn tất.

```powershell
Push-Location backend
.\venv\Scripts\python.exe -B -m pytest -q --tb=short -rs
Pop-Location
Push-Location frontend
npm run lint
npm run build
npm run test:ui
Pop-Location
git diff --check
git diff --cached --check
```

- **Backend ngày 31/12/2026** · 52 kiểm thử đạt, không bỏ qua. Có 12 cảnh báo về API cũ và bộ nhớ đệm pytest. Tùy chọn `-B` tránh ghi đè các tệp `.pyc` đã được Git theo dõi.
- **Frontend ngày 31/12/2026** · ESLint, Vite build và 18/18 kiểm thử Playwright đạt. Từ thư mục gốc, dùng `npm run test:ui --prefix frontend` để chỉ chạy kiểm thử giao diện. Cần Chrome đã cài sẵn. Playwright dùng lại Vite tại `127.0.0.1:5173` hoặc tự khởi động nếu cổng trống. Các yêu cầu `/api/**` được mô phỏng trong trình duyệt nên không cần chạy FastAPI hay MongoDB.
- [test_google.py](../backend/tests/test_google.py) mô phỏng bước xác minh Google, gồm 8 ca dùng MongoDB tạm. [google.spec.js](../frontend/tests/google.spec.js) kiểm thử đăng ký, đăng nhập lại, liên kết và tải lại SDK.
- [test_projects.py](../backend/tests/test_projects.py) có 7 kiểm thử tích hợp dùng SMTP mô phỏng và MongoDB tại `127.0.0.1:27017`, tự tạo rồi dọn cơ sở dữ liệu `todolist_test_<uuid>`. Nếu MongoDB không khả dụng, các ca này sẽ bị bỏ qua. Các tệp khác trong [backend/tests](../backend/tests/) kiểm tra bảo mật, quyền sở hữu, chỉ mục, phân trang, múi giờ và quá hạn.
- [test_groq.py](../backend/tests/test_groq.py) kiểm tra cấu trúc yêu cầu, cách xử lý lỗi truy cập, giới hạn tần suất và lỗi dịch vụ. [groq.py](../backend/app/agent/groq.py) chỉ nhận kế hoạch JSON có từ 1 đến 15 phần tử trong `calls`. Khi thay đổi cấu trúc, cập nhật cả `ToolPlan`, prompt và kiểm thử.
- **Kiểm tra dịch vụ thật** · Groq đã trả lời câu hỏi mẫu và tạo đúng một công việc qua API với cơ sở dữ liệu tạm. Đã tải hai nút Google, kiểm tra kết nối lấy chứng chỉ Google và đăng nhập SMTP Gmail qua STARTTLS. Bộ kiểm thử tự động mô phỏng các dịch vụ ngoài. Chưa xác nhận đăng nhập Google bằng tài khoản cá nhân hoặc thư đến hộp thư thật.
- **Kết nối Google khi chạy demo** · Mở giao diện tại `http://localhost:5173` nếu đây là origin đã đăng ký. Tiến trình FastAPI cần kết nối HTTPS tới `https://www.googleapis.com/oauth2/v1/certs` để lấy chứng chỉ. Nếu chạy trong môi trường chặn mạng, nút Google có thể vẫn hiện nhưng API trả 503. Khi đó khởi động lại API trong môi trường được phép truy cập Google. Có thể kiểm tra bằng một yêu cầu `POST /api/auth/google-login` với `{"token":"invalid-test-token"}`. Khi đã cấu hình và tải được chứng chỉ, API sẽ từ chối mã thử với 400. Phép thử này không tạo tài khoản.
- **Giới hạn** · Chưa có API xóa thành viên, chuyển quyền quản lý hoặc đổi tên và xóa dự án. Thay đổi từ tài khoản khác cần tải lại. Thống kê tiến độ tính theo các việc đang hiển thị. Nếu bổ sung quyền rời dự án, phải xem lại cả truy vấn không truyền `project_id` và cách xử lý việc còn được giao.
- **Bảo mật** · JWT hiện ở `localStorage`, mã Hugging Face cũ trong MongoDB chỉ còn tùy chọn xóa. Không ghi mật khẩu, JWT, mã nhà cung cấp hoặc nội dung `.env` vào tài liệu, log hay phản hồi lỗi. Giữ kiểm tra cấu hình `production`, danh sách CORS cụ thể, xác thực, hạn mức và kiểm tra Pydantic. Tắt `VITE_DEV_DEMO_ENABLED` khi triển khai.
- **Khóa ký JWT** · Trước khi dùng dữ liệu thật, kiểm tra `SECRET_KEY` có ít nhất 32 ký tự, được tạo ngẫu nhiên cho môi trường đang chạy và khác các giá trị trong `PLACEHOLDER_SECRETS` hoặc tệp mẫu. Chỉ kiểm tra kết quả đúng hay sai, tránh in giá trị. Khi đổi khóa, khởi động lại API và đăng nhập lại.

## UI/UX

Giao diện hiển thị vai trò theo dự án, lời mời chờ xác nhận và mô hình Groq hiện tại. Máy chủ luôn kiểm tra quyền trước khi thay đổi dữ liệu.

### Màu sắc, chữ và hình ảnh

- [main.jsx](../frontend/src/main.jsx) nạp [index.css](../frontend/src/index.css). Chỉnh màu dùng chung ở `:root`, gồm `--brand` (xanh ngọc `#10584c`), `--ink` (chữ chính) và `--muted` (chữ phụ). Mỗi trạng thái có màu chữ, nền và chấm riêng qua `--tone`, `--tint`, `--dot`. Giữ nhãn chữ để người dùng phân biệt trạng thái ngay cả khi khó nhận biết màu.
- Manrope dùng cho nội dung và điều khiển. Lora dùng cho câu giới thiệu, tên không gian trên ảnh nền và lời chào của trợ lý. Hai phông được đóng gói qua `@fontsource-variable` trong [package.json](../frontend/package.json).
- [Logo](../frontend/public/todo.svg) dùng chung cho `Brand` và biểu tượng tab trong [index.html](../frontend/index.html). Màn hình đăng nhập và bảng tiến độ dùng hai cách cắt cùng một ảnh `bay.webp`. Khi thay ảnh, kiểm tra độ tương phản của chữ trên cả hai màn hình.

### Bố cục theo chiều rộng màn hình

| Chiều rộng | Hành vi |
| --- | --- |
| Trên 930 px | Danh sách việc ở bên trái. Khung chat bên phải giữ vị trí khi cuộn. Từ 1150 px trở xuống, thanh dự án ẩn nhãn vai trò bên cạnh tên dự án. |
| 721–930 px | Khung chat nằm dưới danh sách. Liên kết **Trợ lý AI** trên thanh đầu trang dẫn tới `#assistant`. Trong khung chat có liên kết về `#tasks`. Thanh dự án vẫn dùng các nút. |
| Tối đa 720 px | Tranh nằm trên biểu mẫu đăng nhập. Menu **Chọn không gian** thay dãy nút dự án. Thanh tiến độ vẫn hiển thị đủ bốn trạng thái, nút sửa và xóa xếp dọc. |
| Tối đa 390 px | Ẩn ảnh đại diện và thu gọn thanh trên cùng để giữ chỗ cho trợ lý và đăng xuất. |

### Hành vi cần giữ khi chỉnh giao diện

- **Đăng nhập và đăng ký** · Khi đổi chế độ, `Auth` giữ địa chỉ email, xóa mật khẩu và đưa ô nhập về chế độ ẩn. `GoogleButton` tải Google Sign-In khi chưa đăng nhập và máy chủ đã cấu hình `GOOGLE_CLIENT_ID`. Nút dùng thử phụ thuộc `VITE_DEV_DEMO_ENABLED`.
- **Tiến độ** · `Overview` tính tỷ lệ từ số việc `completed` trên số việc đã tải trong bộ lọc hiện tại. Khi còn `todoNextCursor` hoặc đang lọc trạng thái, nhãn ghi rõ “đang hiển thị”. Danh sách trống có nút tạo việc đầu tiên hoặc quay về tất cả công việc.
- **Thao tác với việc** · Nhấn tiêu đề hoặc nút bút chì để sửa. Ô đánh dấu chuyển giữa hoàn thành và chưa làm. Biểu mẫu tạo và sửa dùng chung trong `App.jsx`. Với việc do người khác giao cho thành viên, `statusOnly` khóa các trường ngoài trạng thái, ẩn nút xóa và chỉ gửi `status` khi cập nhật.
- **Hộp thoại** · `Modal` dùng `<dialog>` và `showModal()`. Phím Esc và nút đóng hoạt động khi `busy` là sai. `DeleteButton` yêu cầu xác nhận trước khi xóa việc, lịch sử chat của không gian hiện tại hoặc token Hugging Face. Giữ nhãn cho các nút chỉ có biểu tượng, viền tiêu điểm bàn phím và hỗ trợ `prefers-reduced-motion`.

### Kiểm tra sau khi sửa UI/UX

Playwright chạy 9 kịch bản trên mỗi cấu hình Chrome máy tính và điện thoại mô phỏng.

1. `workspace` kiểm tra hiện mật khẩu, đổi chế độ đăng ký, đăng nhập, thêm việc, hủy rồi xác nhận xóa, lọc trễ hạn, chuyển dự án, quyền sửa của thành viên, đóng hộp thoại bằng Esc và gửi lệnh nhanh.
2. `responsive layout and long content` kiểm tra tiêu đề dài 200 ký tự và phát hiện tràn ngang ở trang và hàng bộ lọc. Ngoài hai kích thước chính 1440 × 900 và 375 × 812, bộ thử dùng các chiều rộng 320, 720, 768, 931, 1024 và 1280 px.
3. Bốn kịch bản còn lại trong `workspace.spec.js` kiểm tra mời và thu hồi, xác nhận sau khi đăng nhập, đăng ký bằng email công ty và gửi lời mời từ khung chat có hiển thị tên mô hình Groq.
4. Ba kịch bản trong `google.spec.js` kiểm tra đăng ký và đăng nhập lại, liên kết bằng mật khẩu và thử lại khi SDK Google không tải được.

Ảnh chụp nằm trong `frontend/test-results/`. Bộ thử không tự so sánh hình ảnh. Khi sửa CSS, xem lại ảnh đăng nhập, danh sách và hộp thoại để phát hiện chữ khó đọc, nút bị che hoặc nhãn bị cắt. Các ca này không xác minh dịch vụ Google, Groq hay phân quyền máy chủ thực tế.

<details>
<summary>Tranh nền và câu lệnh tạo ảnh</summary>

[Tranh vịnh biển](../frontend/src/assets/bay.webp) được tạo bằng imagegen tích hợp rồi nén sang WebP.

> Portrait 4:5 full bleed editorial art print. A single exquisite atmospheric illustration of a tranquil Vietnamese bay at sunrise, elegant contemporary Japanese woodblock poster meets layered gouache and subtle silk screen grain on fine paper. Overlapping ridges of steep forested mountains, receding in soft mist from deep dark petrol teal through shades of jade and celadon into a luminous pale butter cream sky. Layers form beautiful sinuous diagonal shapes. A distinct large perfectly round soft apricot orange sun in upper right third, a few small delicately painted dark birds in flight to the left. A single tiny warm ivory triangular sail on a small wooden boat just right of center about 57 percent down, casting a reflection in calm shimmering jade water with broken horizontal strokes of gold light. Dark pine trees framing the water from the left foreground and sweeping forested silhouettes across the bottom. Bottom quarter predominantly rich dark teal shadow, calm and uncluttered for overlay text later. Beautiful tactile painterly edges, restrained palette, sophisticated, minimalist with beautiful detail. No lettering, no text, no symbols, no stamp, no border, no mockup.

</details>

## Bàn giao sau mỗi thay đổi

Đối chiếu yêu cầu với mã và kiểm thử hiện hành. Giữ các chỉnh sửa có sẵn và chỉ commit, đẩy mã, triển khai hoặc xóa dữ liệu khi được yêu cầu. Nêu phạm vi dự kiến trước khi sửa, bổ sung kiểm thử cho hành vi thay đổi và ghi rõ ảnh hưởng tới dữ liệu hoặc hợp đồng API trước khi chuyển đổi.

Cập nhật mốc kiểm chứng, tệp liên quan và giới hạn trong tài liệu này khi hành vi thay đổi. Các ghi chú [bảo mật](phase-1-security-summary.md), [dữ liệu và API](phase-2-data-api-summary.md) và [tiến độ](phase-2-progress.md) lưu lại lịch sử. Các mục cũ mô tả bản cá nhân có thể khác với quy tắc dự án hiện hành. Khi có mâu thuẫn, kiểm tra lại mã nguồn, kết quả thử và yêu cầu mới nhất của người dùng.
