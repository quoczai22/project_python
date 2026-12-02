"""AppMenuBar: Thành phần MenuBar hệ thống, dự án và công việc."""
import tkinter as tk


class AppMenuBar(tk.Menu):
    """
    Thanh menu chính của ứng dụng Kanban:
    - Menu Hệ thống (Đổi mật khẩu, Đăng xuất, Thoát)
    - Menu Dự án (Tạo dự án mới, Quản lý thành viên, Xuất báo cáo, Xóa dự án)
    - Menu Công việc (Thêm công việc, Lấy mẫu từ API, Xem thống kê)
    """

    def __init__(self, master, callbacks=None):
        super().__init__(master)
        self.master = master
        self.cb = callbacks or {}

        self._dung_menu()

    def _dung_menu(self):
        cau_truc = [
            ("Hệ thống", [
                ("Thông tin cá nhân...", self.cb.get("thong_tin_ca_nhan")),
                ("Yêu cầu sửa thông tin...", self.cb.get("duyet_sua_thong_tin")),
                ("Xuất nhật ký hoạt động (CSV/TXT)...", self.cb.get("xuat_nhat_ky")),
                ("Đổi mật khẩu...", self.cb.get("doi_mat_khau")),
                ("Đăng xuất", self.cb.get("dang_xuat")),
                None,
                ("Thoát", self.cb.get("thoat", self.master.destroy))
            ]),
            ("Dự án", [
                ("Tạo dự án mới", self.cb.get("tao_du_an")),
                ("Quản lý thành viên", self.cb.get("quan_ly_thanh_vien")),
                ("Sửa thời gian dự án...", self.cb.get("sua_thoi_gian_du_an")),
                ("Xuất báo cáo tiến độ ra file...", self.cb.get("xuat_bao_cao")),
                ("Xuất tất cả dự án (CSV/TXT)...", self.cb.get("xuat_tat_ca_du_an")),
                ("Dự án đã lưu trữ...", self.cb.get("du_an_luu_tru")),
                None,
                ("Lưu trữ dự án hiện tại", self.cb.get("luu_tru_du_an")),
                ("Xóa dự án hiện tại", self.cb.get("xoa_du_an"))
            ]),
            ("Công việc", [
                ("Thêm công việc mới...", self.cb.get("them_cong_viec")),
                ("Tìm kiếm mọi dự án...", self.cb.get("tim_toan_bo")),
                ("Lấy mẫu từ API...", self.cb.get("nhap_tu_api")),
                ("Nhập / Khôi phục từ Backup...", self.cb.get("nhap_tu_backup")),
                ("Duyệt và khôi phục...", self.cb.get("quy_trinh")),
                ("Sao chép thẻ đang chọn...", self.cb.get("sao_chep_the")),
                ("Chuyển thẻ sang dự án khác...", self.cb.get("chuyen_the_du_an")),
                None,
                ("Xem thống kê", self.cb.get("mo_thong_ke"))
            ])
        ]

        for nhan, cac_muc in cau_truc:
            m = tk.Menu(self, tearoff=0)
            self.add_cascade(label=nhan, menu=m)
            for item in cac_muc:
                if item is None:
                    m.add_separator()
                else:
                    fn = item[1]
                    m.add_command(label=item[0], command=fn if fn else lambda: None)
