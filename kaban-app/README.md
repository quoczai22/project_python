# Ứng dụng quản lý công việc Kanban

Chế độ LAN cho toàn ứng dụng (server riêng, API và WebSocket): [DONG_BO_TOAN_UNG_DUNG.md](DONG_BO_TOAN_UNG_DUNG.md). Chạy desktop với `--lan http://IP-may-chu:8766`; chạy không có `--lan` để dùng dữ liệu cục bộ như trước.

Ứng dụng desktop Python/CustomTkinter dùng JSON cục bộ. Chạy từ thư mục `kaban-app`:

```powershell
pip install -r requirements.txt
python main.py
python -m unittest discover -s tests
```

Tài khoản mẫu khi chưa có file dữ liệu: `admin / 123456` và `khoa / 123456`. Hãy đổi mật khẩu mẫu trước khi dùng dữ liệu thật.

## Chức năng

- Dự án, cột Kanban, công việc thường/khẩn, bình luận, tìm kiếm/lọc và kéo thả.
- Admin quản lý tài khoản, cấp hoặc thu hồi Leader, khóa tài khoản, phân thành viên vào nhóm. Mỗi dự án có thể có nhiều Leader; mỗi thành viên thuộc tối đa một nhóm.
- Việc do thành viên tạo chờ Leader nhóm duyệt; việc do Leader tạo chờ Admin duyệt. Việc chờ duyệt không hiện trên bảng.
- Người phụ trách có thể xin mở lại việc hoàn thành hoặc gia hạn việc quá hạn. Người có quyền duyệt xác nhận yêu cầu; gia hạn tối đa ba lần.
- Hủy công việc là xóa mềm: giữ dữ liệu, lý do và thời gian hủy; có màn hình khôi phục. Nhật ký JSONL nối thêm nằm cạnh `data/nhat_ky.json`.
- Gỡ thành viên bị chặn nếu còn việc chưa hoàn thành; việc hoàn thành giữ tên người phụ trách đã rời dự án.
- Thống kê, báo cáo TXT/CSV; nhập công việc mẫu từ DummyJSON Todos. API bổ sung: ngày lễ Việt Nam của Tallyfy để tính hạn làm việc, câu động viên DummyJSON, tài khoản demo JSONPlaceholder.

### Mở rộng kiểu Trello

- **Checklist trong thẻ:** thêm, sửa, đánh dấu xong, xóa mục ngay trong hộp thoại chi tiết thẻ; hiển thị tiến độ dạng `(2/3)`. Tối đa 50 mục, mỗi mục tối đa 200 ký tự. Không sửa được khi thẻ ở Hoàn thành, Chưa hoàn thành hoặc Đã hủy (phải mở lại/khôi phục trước).
- **Sao chép thẻ** (menu Công việc hoặc chuột phải): tạo thẻ mới ở "Cần làm" trong cùng dự án hoặc dự án khác, giữ mô tả, ưu tiên, nhãn, hạn và checklist (mọi mục về chưa xong); không chép bình luận. Thẻ mới theo đúng luật tạo việc và chờ duyệt.
- **Chuyển thẻ sang dự án khác:** giữ bình luận, checklist, lịch sử; tự cấp mã mới nếu trùng. Chỉ Admin, hoặc Leader quản lý người phụ trách ở cả hai dự án; chỉ thẻ ở "Cần làm"/"Đang làm" không có yêu cầu chờ duyệt; người phụ trách phải thuộc dự án đích.
- **Lưu trữ dự án** (menu Dự án, chỉ Admin): dự án bị ẩn khỏi bảng và tìm kiếm, chuyển sang chỉ đọc hoàn toàn (kể cả nhóm/Leader); xem và khôi phục ở "Dự án đã lưu trữ...".
- **Thông báo trong ứng dụng:** nút "Thông báo (n)" trên thanh công cụ, đỏ khi có thông báo chưa đọc, cam khi chỉ có việc sắp tới hạn. Nhấp đúp một thông báo để mở thẻ liên quan.

  | Sự kiện | Người nhận |
  |---|---|
  | Giao việc, đổi người phụ trách | Người phụ trách |
  | Việc mới chờ duyệt, chuyển sang Kiểm tra, xin mở lại/gia hạn | Leader của nhóm (không có Leader thì Admin) |
  | Kết quả duyệt việc mới, hoàn thành, mở lại, gia hạn | Người tạo việc / người gửi yêu cầu |
  | Hủy, đánh dấu Chưa hoàn thành, chuyển dự án, bình luận | Người phụ trách |
  | `@tên_đăng_nhập` trong bình luận | Người được nhắc (thành viên dự án hoặc Admin) |

  Người thao tác không nhận thông báo về chính mình. Mục "sắp tới hạn" liệt kê việc của bạn đã quá hạn hoặc còn ≤ 2 ngày. Lỗi ghi thông báo không làm hỏng thao tác chính.

## Cấu trúc chính

- `models/`: dự án, công việc, người dùng và bình luận.
- `services/`: nghiệp vụ, lưu JSON/backup, API và nhật ký.
- `ui/`: giao diện Kanban, các dialog và thống kê.
- `tests/`: kiểm thử tự động. Dùng `python -m unittest discover -s tests` để xem số ca và kết quả hiện tại.
- `data/`: dữ liệu cục bộ:
  - `data/du_an.json`: dữ liệu dự án và công việc.
  - `data/du_lieu_moc.json`: tài khoản người dùng (mật khẩu đã băm SHA-256 + salt) và yêu cầu sửa thông tin.
  - `data/nhat_ky.jsonl`: nhật ký hoạt động nối thêm (append-only, không đưa lên Git).
  - `data/viec_chua_hoan_thanh.jsonl`: lưu trữ nối thêm bản đầy đủ các công việc bị hủy hoặc đánh dấu Chưa hoàn thành (append-only, không đưa lên Git).
  - `data/thong_bao.json`: thông báo trong ứng dụng của từng máy (giữ tối đa 1000 bản ghi, không đưa lên Git).
  - `data/backup/`: bản sao lưu tự động trước mỗi lần ghi (giữ 10 bản mới nhất mỗi file, không đưa lên Git).

## Bản build Windows (.exe)

GitHub Actions (`.github/workflows/build-exe.yml`) chạy kiểm tra tĩnh (`python tools/kiem_tra_tinh.py`: pyflakes + import thử mọi module), chạy toàn bộ test rồi build `KanbanApp.exe` và `KanbanServer.exe` bằng PyInstaller cho mỗi lần push/PR vào `main`. Gói exe client **chỉ chứa file cấu hình** (`api_todos.json`, `chat_cau_hinh.json`), không chứa tài khoản, dự án, nhật ký hay thông báo. Ở chế độ cục bộ, lần chạy đầu tự tạo tài khoản mẫu `admin / 123456`, `khoa / 123456`. Ở chế độ `--lan`, tài khoản và dự án được đọc từ thư mục dữ liệu trên máy chủ; server cần tham số `--data-dir`.

API cần kết nối Internet. Mọi luồng API có timeout và hiển thị lỗi khi nguồn không khả dụng; dữ liệu dự án vẫn dùng được ngoại tuyến.
