# Chế độ LAN cho toàn ứng dụng Kanban

## Cách hoạt động

Khi chạy `main.py --lan http://IP:8766`, giao diện CustomTkinter dùng `QuanLyKanbanLan`. Các lệnh ghi từ giao diện đi qua RPC có danh sách cho phép đến `lan_server.py`. Server tạo phiên nghiệp vụ riêng cho từng request, xác thực token, kiểm quyền, đọc và ghi JSON trong **một thư mục dữ liệu trên máy chủ**. Client chỉ giữ bản dữ liệu để hiển thị; `BoLuuTruLan` chặn ghi dự án, tài khoản, nhật ký và thông báo trên máy khách.

Sau khi ghi thành công, server phát sự kiện WebSocket. Giao diện nhận sự kiện trên luồng nền rồi tải snapshot mới và vẽ lại bằng `after()` của Tkinter. Nếu hai máy cùng sửa từ bản cũ, RPC trả lỗi 409 và client tải lại dữ liệu. Bình luận trong thẻ, checklist, quyền, quy trình duyệt, thông báo, thống kê và kéo thả vẫn dùng các hàm `QuanLyKanban` hiện có, nhưng lệnh ghi được chạy trên server.

Chế độ chạy cũ `python main.py` vẫn dùng JSON cục bộ. `chat_server.py` là kênh bình luận LAN cũ; chế độ `--lan` dùng bình luận và sự kiện trên server mới, không nối chat cũ.

## Chạy trên máy chủ

Máy chủ có thể là máy riêng trong LAN, không cần là máy quản trị. Cài Python và `requirements.txt`. Tạo thư mục dữ liệu riêng, ví dụ `D:\kanban-data`, chứa ít nhất `du_an.json` và `du_lieu_moc.json`. Chép từ bản demo nếu cần; sao lưu trước khi dùng dữ liệu thật và đổi mật khẩu mẫu.

```powershell
cd kaban-app
python -m pip install -r requirements.txt
python lan_server.py --host 0.0.0.0 --port 8766 --ws-port 8767 --data-dir "D:\kanban-data"
```

Trên Windows cũng có thể chạy `start_lan_server.bat D:\kanban-data`. Nếu đã đóng gói `KanbanServer.exe`, batch sẽ dùng file exe. Mở TCP **8766** (API) và **8767** (WebSocket) trên máy chủ trong mạng Private; không cần tắt toàn bộ tường lửa. Kiểm tra từ máy khách: `http://IP-may-chu:8766/health`.

Gói Windows có `server_data_demo` sạch: dự án trống, tài khoản `admin / 123456` và `khoa / 123456`. Mở `start_lan_server.bat` không kèm tham số để thử nhanh với dữ liệu demo. Đổi mật khẩu mẫu trước khi dùng dữ liệu thật; để dùng dữ liệu nhóm đã có, chỉ định một thư mục dữ liệu khác cho batch.

## Chạy trên từng máy nhân viên và quản trị

Mỗi máy cài dependencies và chạy cùng một địa chỉ server:

```powershell
cd kaban-app
python main.py --lan http://IP-may-chu:8766
```

File `KanbanApp.exe` cũng nhận tham số `--lan http://IP-may-chu:8766`. Mặc định WebSocket ở `ws://IP-may-chu:8767`; nếu đổi cổng, thêm `--lan-ws ws://IP-may-chu:<port>`. Mỗi người đăng nhập bằng tài khoản của mình. Máy khách không cần chép `du_an.json` hay tài khoản vào cạnh exe khi dùng `--lan`.

Trong gói Windows, có thể mở `start_lan_client.bat`, nhập địa chỉ server khi được hỏi rồi đăng nhập trong ứng dụng.

## Hợp đồng API

| Phương thức | Đường dẫn | Nội dung |
| --- | --- | --- |
| GET | `/health` | Kiểm tra server |
| POST | `/api/v1/login` | Đăng nhập, trả Bearer token |
| POST | `/api/v1/register` | Đăng ký tài khoản thành viên theo luồng hiện có |
| GET | `/api/v1/snapshot` | Dự án có quyền xem, người dùng công khai, thông báo và nhật ký phù hợp |
| POST | `/api/v1/rpc` | Lệnh nghiệp vụ trong `services/lan_rpc.py`; yêu cầu `base_revision` |
| GET | `/api/v1/projects`, `/api/v1/projects/DA-001` | Đọc dự án |
| POST | `/api/v1/projects` | Admin tạo dự án |
| GET/POST | `/api/v1/projects/DA-001/tasks` | Đọc/tạo công việc |
| POST | `/api/v1/projects/DA-001/members` | Thêm thành viên theo quyền |
| GET | `/api/v1/events?since=N` | Bù sự kiện khi cần |

WebSocket ở cổng 8767 nhận thông điệp đầu `{"token":"..."}`; sau `san_sang`, server chỉ phát `du_lieu_thay_doi` cho người còn quyền xem dự án. Sự kiện không chứa dữ liệu công việc hoặc mật khẩu. Client tải snapshot mới qua API.

## Giới hạn triển khai

- HTTP và WebSocket hiện chưa mã hóa. Chỉ dùng trên LAN tin cậy; muốn triển khai doanh nghiệp thật cần HTTPS/WSS, chính sách cấp tài khoản, mật khẩu mạnh hơn và giám sát server.
- JSON trên server được xử lý tuần tự trong một tiến trình. Không chạy hai tiến trình server cùng trỏ vào một thư mục dữ liệu. Nếu cần nhiều người đồng thời hoặc mở rộng nhiều server, chuyển kho dữ liệu sang DB có giao dịch.
- Token và lịch sử sự kiện ở bộ nhớ server. Sau khi khởi động lại server, người dùng đăng nhập lại và client tải snapshot mới. Sao lưu JSON trên server định kỳ.
- Nếu hai máy không định tuyến được tới nhau (`DestinationNetworkUnreachable`), cần đổi sang mạng có thể kết nối hoặc cấu hình mạng; code ứng dụng không sửa được lỗi định tuyến.

## Kiểm thử

```powershell
cd kaban-app
python -m unittest discover -s tests
python tools/kiem_tra_tinh.py
```

`tests/test_lan_server.py` kiểm thử hai phiên desktop, API, WebSocket, quyền, xung đột dữ liệu, bình luận, checklist, kéo thả và mở giao diện Tkinter.
