# TESTCASES – Kiểm thử ứng dụng Kanban

**Cách chạy:**

```bash
cd kaban-app
python -m unittest discover tests -v
```

Các ca kiểm thử API đều giả lập phản hồi mạng bằng `unittest.mock`; không phụ thuộc Internet. Mọi test ghi dữ liệu đều chạy trên thư mục tạm, không ghi đè `data/` thật.

## 1. Phần việc của Phú – thống kê, API, tích hợp

**Phạm vi:** `services/thong_ke.py`, `services/quote_api.py`, API nhập Todos, tầng JSON và facade `QuanLyKanban`.

| ID | Nhóm | Đầu vào / thao tác | Kết quả mong đợi | Kết quả thực tế | Trạng thái |
|---|---|---|---|---|---|
| TK01 | Thống kê | Dự án không có công việc | Tổng = 0, tỷ lệ hoàn thành = 0% | Đúng | PASS |
| TK02 | Thống kê | 1 việc hoàn thành, 1 việc cần làm | Tổng 2; hoàn thành 1; chưa hoàn thành 1 | Đúng | PASS |
| TK03 | Thống kê | Hạn trước ngày hiện tại, trạng thái chưa xong | Tăng số việc quá hạn | Đúng | PASS |
| TK04 | Thống kê | Hạn đúng ngày hiện tại | Không tính quá hạn | Đúng | PASS |
| TK05 | Thống kê | Việc hoàn thành có hạn trong quá khứ | Không tính quá hạn | Đúng | PASS |
| TK06 | Thống kê | Ngày kết thúc bị thiếu | Không làm crash; tăng ngày không hợp lệ | Đúng | PASS |
| TK07 | Thống kê | Ngày kết thúc sai định dạng | Không làm crash; tăng ngày không hợp lệ | Đúng | PASS |
| TK08 | Thống kê | Người phụ trách rỗng | Gom vào nhóm Chưa phân công | Đúng | PASS |
| TK09 | Báo cáo | Xuất CSV | Có tổng quan, chưa hoàn thành, hạn không hợp lệ | Đúng | PASS |
| TK10 | Báo cáo | Xuất TXT | Có tên dự án và chi tiết công việc | Đúng | PASS |
| API01 | API | URL không dùng HTTP/HTTPS | Trả thông báo lỗi | Đúng | PASS |
| API02 | API | Timeout bằng 0 | Trả thông báo lỗi | Đúng | PASS |
| API03 | API | API trả JSON hợp lệ | Đọc được dữ liệu JSON | Đúng | PASS |
| API04 | API | Mất mạng | Bắt lỗi, không làm dừng ứng dụng | Đúng | PASS |
| API05 | API | Timeout khi gọi API | Bắt lỗi timeout | Đúng | PASS |
| API06 | API | Máy chủ trả HTTP 500 | Bắt lỗi HTTP | Đúng | PASS |
| API07 | API | Phản hồi không phải JSON | Bắt lỗi giải mã | Đúng | PASS |
| API08 | JSON | Ghi dữ liệu qua tầng lưu trữ | Gọi `ghi_json` với dữ liệu nhận được | Đúng | PASS |
| API09 | JSON | Tầng lưu trữ từ chối ghi | Trả thông báo không lưu được | Đúng | PASS |
| INT01 | Tích hợp | Khởi tạo `QuanLyKanban` với file tạm | Facade hoạt động, trả danh sách dự án | Đúng | PASS |
| INT02 | Tích hợp | Admin đăng nhập và tạo dự án đúng định dạng | Tạo được dự án và trả đúng mã | Đúng | PASS |

## 2. Phần mở rộng kiểu Trello – checklist, sao chép/chuyển thẻ, lưu trữ, thông báo

**Phạm vi:** `services/MoRongKanbanService.py`, `services/ThongBaoService.py`, `models/CongViec/CongViecBase.py` (checklist), `models/DuAn.py` (lưu trữ), `main.py` (dữ liệu mẫu khi chạy exe). Test nằm trong `tests/test_mo_rong_trello.py`, `tests/test_thong_bao.py`, `tests/test_dong_goi.py`.

| ID | Nhóm | Đầu vào / thao tác | Kết quả mong đợi | Kết quả thực tế | Trạng thái |
|---|---|---|---|---|---|
| CL01 | Checklist | Thêm, đánh dấu, sửa, xóa mục rồi nạp lại file | Mã `CL-n` tăng dần, tiến độ đúng, dữ liệu còn sau khi nạp lại | Đúng | PASS |
| CL02 | Checklist | Nội dung rỗng, chỉ khoảng trắng, 201 ký tự; mã mục không tồn tại; người ngoài dự án | Báo lỗi dữ liệu / không tìm thấy / không có quyền | Đúng | PASS |
| CL03 | Checklist | Thêm mục khi việc đã hủy | Bị chặn, phải khôi phục trước | Đúng | PASS |
| CL04 | Checklist | Lỗi ghi file khi thêm mục | Rollback, checklist giữ nguyên | Đúng | PASS |
| CL05 | Checklist | File JSON cũ không có `Checklist`; mục thiếu mã hoặc sai cấu trúc | Đọc được; mục thiếu mã được cấp mã mới, mục rác bị bỏ | Đúng | PASS |
| CL06 | Checklist | File sửa tay: mã trùng, nội dung 300 ký tự, 64 mục, `DaXong` dạng chuỗi | Mã không trùng, cắt còn 200 ký tự, giữ 50 mục, `DaXong` đúng | Đúng | PASS |
| CL07 | Checklist | Đánh dấu với `"false"`, `"true"`, `0`, `None` | Báo lỗi, chỉ nhận True/False | Đúng | PASS |
| SC01 | Sao chép | Sao chép trong dự án và sang dự án khác | Thẻ mới "Cần làm", tiêu đề kèm "(bản sao)", checklist về chưa xong, không chép bình luận, có nhật ký | Đúng | PASS |
| SC02 | Sao chép | Thành viên thường sao chép | Thẻ mới thuộc chính người đó, ở trạng thái chờ duyệt | Đúng | PASS |
| SC03 | Sao chép | Người không thuộc dự án nguồn | Không có quyền | Đúng | PASS |
| CD01 | Chuyển dự án | Admin chuyển thẻ có bình luận, checklist sang dự án đã có mã trùng | Giữ bình luận/checklist, cấp mã mới, ghi nhật ký, nạp lại đúng | Đúng | PASS |
| CD02 | Chuyển dự án | Cùng dự án; thành viên thường; Leader hợp lệ; thẻ ở Kiểm tra; người phụ trách không thuộc dự án đích | Chặn / chặn / cho phép / chặn / chặn | Đúng | PASS |
| CD03 | Chuyển dự án | Lỗi ghi file khi chuyển | Rollback, thẻ vẫn ở dự án nguồn | Đúng | PASS |
| LT01 | Lưu trữ | Lưu trữ rồi khôi phục dự án | Ẩn khỏi danh sách hoạt động và tìm kiếm, ghi người/thời gian, khôi phục được, có nhật ký | Đúng | PASS |
| LT02 | Lưu trữ | Tạo/sửa/chuyển/hủy việc, bình luận, checklist, thêm thành viên trên dự án lưu trữ | Tất cả bị chặn; vẫn sao chép thẻ ra dự án khác được | Đúng | PASS |
| LT03 | Lưu trữ | Cấp Leader, phân nhóm, chuyển nhóm, tạo tài khoản Leader trên dự án lưu trữ | Bị chặn, không tạo dở tài khoản | Đúng | PASS |
| LT04 | Lưu trữ | Leader lưu trữ; lỗi ghi file khi lưu trữ | Không có quyền; rollback | Đúng | PASS |
| LT05 | Lưu trữ | Cờ `DaLuuTru` trong JSON là `"false"`, `"true"`, `0`, `1`, `None` | Đọc đúng kiểu (chuỗi `"false"` là chưa lưu trữ) | Đúng | PASS |
| TB01 | Thông báo | Giao việc rồi đổi người phụ trách | Cả hai người phụ trách nhận "Giao việc"; người thao tác không nhận | Đúng | PASS |
| TB02 | Thông báo | Bình luận có `@lead`, `@worker2` lặp, người ngoài dự án, tên không tồn tại, email, tự nhắc mình | Chỉ thành viên hợp lệ nhận đúng 1 thông báo nhắc tên | Đúng | PASS |
| TB03 | Thông báo | Leader bình luận và nhắc `@admin` | Người phụ trách nhận "Bình luận", admin nhận "Nhắc tên" | Đúng | PASS |
| TB04 | Thông báo | Thành viên tạo việc → Leader duyệt → chuyển Kiểm tra → từ chối hoàn thành | Leader nhận chờ duyệt; người làm nhận kết quả kèm lý do | Đúng | PASS |
| TB05 | Thông báo | Xin gia hạn rồi được duyệt | Leader nhận yêu cầu, người xin nhận "được chấp nhận" | Đúng | PASS |
| TB06 | Thông báo | Hủy việc | Người phụ trách nhận thông báo kèm lý do | Đúng | PASS |
| TB07 | Thông báo | Đánh dấu đã đọc từng cái / tất cả; người khác đánh dấu hộ | Số chưa đọc giảm đúng, mới nhất trước; người khác bị từ chối | Đúng | PASS |
| TB08 | Thông báo | Ghi vượt giới hạn số thông báo | Chỉ giữ bản ghi mới nhất | Đúng | PASS |
| TB09 | Thông báo | Ghi file thông báo bị lỗi | Thao tác chính (tạo việc) vẫn thành công | Đúng | PASS |
| TB10 | Thông báo | File `thong_bao.json` hỏng | Không crash, coi như chưa có thông báo | Đúng | PASS |
| TB11 | Thông báo | Việc còn 1 ngày, 10 ngày, quá hạn 2 ngày, của người khác, đã hủy; dự án lưu trữ | Chỉ hiện việc quá hạn và còn 1 ngày của mình, gấp nhất trước; dự án lưu trữ không nhắc | Đúng | PASS |
| DG01 | Bản exe | Chạy exe lần đầu | Chép file cấu hình mẫu ra `data/` cạnh exe | Đúng | PASS |
| DG02 | Bản exe | Người dùng đã sửa file cấu hình | Không ghi đè; chỉ chép file còn thiếu | Đúng | PASS |
| DG03 | Bản exe | Chạy bằng `python main.py` | Bỏ qua bước chép | Đúng | PASS |

## 3. Thay đổi ngày 02/12/2026 – thời gian dự án, giao diện duyệt, tài khoản demo, luật Leader

**Phạm vi:** `models/DuAn.py`, `services/DuAnService.py`, `services/QuanLyKaban.py`, `services/CongViecService.py`, `services/api_mo_rong.py`, `ui/components/workflow_tabs.py`, `ui/components/topbar.py`. Test nằm trong `tests/test_thoi_gian_du_an.py`, `tests/test_tab_cho_duyet.py`, `tests/test_api_mo_rong.py`, `tests/test_quy_trinh.py`.

| ID | Nhóm | Đầu vào / thao tác | Kết quả mong đợi | Kết quả thực tế | Trạng thái |
|---|---|---|---|---|---|
| TG01 | Thời gian dự án | Dự án tạo không truyền ngày; JSON cũ không có `NgayBatDau`, `HanKetThuc` | Ngày bắt đầu = ngày tạo, hạn để trống, `so_ngay_con_lai()` là None; đọc được | Đúng | PASS |
| TG02 | Thời gian dự án | Hạn trước ngày bắt đầu; ngày sai định dạng; `2026-02-30` | Báo lỗi dữ liệu, giá trị cũ giữ nguyên | Đúng | PASS |
| TG03 | Thời gian dự án | Số ngày còn lại tại các ngày trước hạn, đúng hạn, quá hạn 2 ngày | 8 / 0 / -2 | Đúng | PASS |
| TG04 | Thời gian dự án | Tạo dự án kèm ngày rồi nạp lại file; tạo với hạn sai | Giá trị còn sau khi nạp lại; hạn sai thì không thêm dự án | Đúng | PASS |
| TG05 | Thời gian dự án | Admin sửa thời gian; thành viên sửa; dự án lưu trữ | Admin được và có nhật ký `sua_thoi_gian_du_an`; thành viên và dự án lưu trữ bị chặn | Đúng | PASS |
| TG06 | Thời gian dự án | Lỗi ghi file khi sửa thời gian | Rollback, giữ giá trị cũ, báo lỗi lưu trữ | Đúng | PASS |
| DY01 | Tab Chờ duyệt | Việc ở cột Kiểm tra đang xin gia hạn | Hiện "Chờ duyệt gia hạn", không hiện "Chờ duyệt hoàn thành" | Đúng | PASS |
| DY02 | Tab Chờ duyệt | Thứ tự ưu tiên loại yêu cầu: tạo, bị từ chối, gia hạn, mở lại, hoàn thành; việc đã hủy | Mỗi việc đúng một loại; việc đã hủy và việc không chờ gì thì không hiện | Đúng | PASS |
| DY03 | Tab Chờ duyệt | Bấm Duyệt / Từ chối với việc đang xin gia hạn | Chỉ duyệt hoặc từ chối gia hạn; việc vẫn ở Kiểm tra | Đúng | PASS |
| DY04 | Tab Chờ duyệt | Bấm Duyệt với việc chờ hoàn thành, không xin gì khác | Chuyển sang Hoàn thành | Đúng | PASS |
| TD01 | Tài khoản demo | API JSONPlaceholder lỗi mạng, dữ liệu sai dạng, thiếu `name`/`email` | Trả lỗi hoặc danh sách rỗng, không crash | Đúng | PASS |
| TD02 | Tài khoản demo | Danh sách có tài khoản có sẵn cùng email, trùng tên khác email, đã ở dự án, chưa có | Thêm vào dự án / bỏ qua / bỏ qua / tạo mới kèm mật khẩu và thêm vào dự án | Đúng | PASS |
| TD03 | Tài khoản demo | Chạy lại lần hai | Không tạo trùng, không thêm lại | Đúng | PASS |
| LD01 | Duyệt khi tạo việc | Leader tạo việc cho thành viên trong nhóm mình | Duyệt luôn; thành viên chuyển "Đang làm" được ngay | Đúng | PASS |
| LD02 | Duyệt khi tạo việc | Leader tự giao cho mình; thành viên tạo việc | Vẫn chờ duyệt (Admin duyệt việc của Leader, Leader duyệt việc của thành viên) | Đúng | PASS |
| LD03 | Cấp Leader | Cấp Leader cho người đang ở nhóm của Leader khác; lỗi ghi file khi cấp | Người đó bị gỡ khỏi nhóm cũ, Leader cũ không còn duyệt được việc của họ; lỗi ghi thì rollback nhóm | Đúng | PASS |

> Giao diện (bố cục thanh tiêu đề, tab Chờ duyệt) đã được chạy thử bằng Tk thật và chụp màn hình ở 1280 px và 1024 px, nhưng chưa có bộ test tự động cho bố cục.

## Kết quả chạy tự động

- Lần ghi nhận gần nhất (02/12/2026, nhánh `main` commit `dbeafd8`): **231 test – PASS 231 – FAIL 0**.
- Lệnh: `python -m unittest discover tests` (CI GitHub Actions chạy đúng lệnh này trước khi build exe).
- Thời gian chạy: khoảng 20–80 giây tùy máy (test chat dùng WebSocket và test thông báo ghi file chiếm phần lớn).
- Xem tên và kết quả từng ca: `python -m unittest discover tests -v`.

> Ghi chú: Đây là kết quả kiểm thử tự động trong môi trường phát triển. Giao diện Tkinter và kết nối API thật cần được chạy thử trên máy trình diễn để xác nhận thao tác trực quan và tình trạng mạng tại thời điểm demo.

