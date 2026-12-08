"""Tạo bộ dữ liệu DEMO đầy đủ (nhiều dự án, nhóm, việc ở mọi trạng thái, yêu cầu duyệt, thông báo).

Dữ liệu được sinh bằng chính các service của ứng dụng (đăng nhập đúng người, đúng quyền), nên luôn hợp lệ
với mọi quy tắc nghiệp vụ. Ngày tháng tính theo hôm nay, kết quả lặp lại được nhờ --seed.

Ví dụ:
    python tools/tao_du_lieu_demo_day_du.py D:\\kanban-demo          # tạo thư mục mới (không ghi đè)
    python main.py --lan ...  với  lan_server.py --data-dir D:\\kanban-demo

Công cụ KHÔNG ghi vào thư mục data/ của ứng dụng trừ khi bạn tự chỉ định; từ chối nếu thư mục đích đã có dữ liệu.
Tất cả tài khoản demo dùng mật khẩu 123456: hãy đổi trước khi dùng dữ liệu thật.
"""

import argparse
import json
import logging
import random
import shutil
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from exceptions import KanbanException  # noqa: E402
from logger import logger  # noqa: E402
from services.QuanLyKaban import QuanLyKanban  # noqa: E402

MAT_KHAU = "123456"

LEADERS = [
    ("leader_minh", "Nguyễn Văn Minh"),
    ("leader_lan", "Trần Thị Lan"),
    ("leader_hung", "Lê Quốc Hùng"),
]
MEMBERS = [
    ("anpv", "Phạm Văn An"), ("binh", "Hoàng Thị Bình"), ("chi_vk", "Vũ Khánh Chi"), ("dung", "Đặng Tiến Dũng"),
    ("embt", "Bùi Thanh Em"), ("phuc", "Ngô Hồng Phúc"), ("giang", "Đỗ Thu Giang"), ("hanh", "Lý Minh Hạnh"),
    ("khoi", "Trương Gia Khôi"), ("linh", "Phan Mai Linh"), ("mai", "Võ Ngọc Mai"), ("nam_dh", "Dương Hải Nam"),
    ("oanh", "Huỳnh Kim Oanh"), ("phat", "Mai Tấn Phát"), ("quynh", "Lâm Diễm Quỳnh"), ("son_ct", "Châu Thanh Sơn"),
    ("tam_tm", "Tạ Minh Tâm"), ("uyen", "Cao Phương Uyên"), ("vinh", "Đinh Quang Vinh"), ("xuan", "Hồ Thu Xuân"),
]

NHAN = ["Backend", "Giao diện", "Lỗi", "Tài liệu", "Kiểm thử"]
UU_TIEN = ["Thấp", "Trung bình", "Trung bình", "Cao"]

TIEU_DE = {
    "DA-001": ["Thiết kế cơ sở dữ liệu sách", "API tra cứu sách", "Màn hình đăng nhập", "Chức năng mượn sách",
               "Chức năng trả sách và tính phạt", "Quản lý độc giả", "Báo cáo sách quá hạn", "Tìm kiếm nâng cao",
               "Phân quyền thủ thư", "Nhập sách từ file Excel", "Gửi email nhắc hạn trả", "Giao diện trang chủ",
               "Kiểm thử luồng mượn trả", "Tối ưu truy vấn danh mục", "Viết tài liệu hướng dẫn", "Sao lưu dữ liệu định kỳ",
               "In thẻ thư viện", "Thống kê lượt mượn theo tháng", "Sửa lỗi lệch giờ máy chủ", "Triển khai máy chủ thử nghiệm",
               "Đánh giá bảo mật", "Hỗ trợ mã vạch"],
    "DA-002": ["Khảo sát nhu cầu thí sinh", "Thiết kế bố cục trang chủ", "Trang thông tin ngành đào tạo", "Biểu mẫu đăng ký xét tuyển",
               "Tích hợp bản đồ khuôn viên", "Tối ưu tốc độ tải ảnh", "Viết nội dung giới thiệu", "Kiểm thử trên điện thoại",
               "Cấu hình tên miền", "Chuẩn SEO cơ bản", "Trang hỏi đáp", "Chatbot tư vấn", "Thống kê truy cập", "Sửa lỗi hiển thị menu"],
    "DA-003": ["Mô hình đặt lịch phòng", "Giao diện lịch tuần", "Chống trùng lịch", "Thông báo nhắc lịch", "Quản lý danh mục phòng",
               "Đăng nhập bằng tài khoản trường", "Báo cáo hiệu suất sử dụng phòng", "Kiểm thử xung đột đặt phòng",
               "Phê duyệt đặt phòng", "Xuất lịch ra PDF", "Hướng dẫn sử dụng"],
    "DA-004": ["Thiết kế phiếu khảo sát", "Thu thập phản hồi lớp A", "Thu thập phản hồi lớp B", "Làm sạch dữ liệu khảo sát",
               "Phân tích kết quả", "Vẽ biểu đồ tổng hợp", "Viết báo cáo cuối kỳ", "Soạn slide thuyết trình",
               "Họp nghiệm thu", "Lưu trữ hồ sơ", "Đối chiếu số liệu với phòng đào tạo", "Chỉnh sửa theo góp ý"],
    "DA-005": ["Lập kế hoạch ngày hội", "Liên hệ nhà tài trợ", "Thiết kế poster", "Đăng ký gian hàng", "Chuẩn bị sân khấu",
               "Phân công tình nguyện viên", "Truyền thông mạng xã hội", "Dự trù kinh phí"],
    "DA-006": ["Rà soát tài liệu cũ", "Gộp dữ liệu hai học kỳ", "Chuyển sang định dạng mới", "Kiểm tra lại số liệu", "Đóng gói bàn giao"],
}

BINH_LUAN = [
    "{ai} xem giúp mình phần này nhé.", "Đã cập nhật, nhờ {ai} kiểm tra lại.", "Phần này cần thêm thời gian, {ai} nghĩ sao?",
    "Mình đã gửi tài liệu liên quan cho {ai}.", "Cảm ơn {ai}, mình sẽ sửa trong hôm nay.", "Tạm thời bị chặn vì chờ dữ liệu từ {ai}.",
    "Đã hoàn thành bản nháp đầu tiên.", "Cần họp nhanh để thống nhất hướng làm.", "Đã đối chiếu xong, không có sai lệch.",
]
MUC_CHECKLIST = ["Phân tích yêu cầu", "Làm bản nháp", "Tự kiểm tra", "Gửi người duyệt", "Sửa theo góp ý", "Cập nhật tài liệu"]
LY_DO_GIA_HAN = ["Cần thêm thời gian kiểm thử", "Chờ dữ liệu từ nhóm khác", "Phát sinh yêu cầu mới", "Thành viên nghỉ ốm"]
LY_DO_MO_LAI = ["Phát hiện lỗi sau khi nghiệm thu", "Khách hàng yêu cầu chỉnh sửa", "Thiếu một phần tài liệu"]

# Tình huống của một việc và trọng số xuất hiện (tên -> hàm xử lý trong lớp Sinh).
TINH_HUONG = [
    ("cho_lam", 9), ("dang_lam", 9), ("kiem_tra", 8), ("hoan_thanh", 9), ("hoan_thanh_tre", 3),
    ("tu_choi_hoan_thanh", 3), ("qua_han", 6), ("xin_gia_han", 3), ("gia_han_duyet", 3), ("gia_han_tu_choi", 3),
    ("mo_lai_cho", 2), ("mo_lai_tu_choi", 2), ("mo_lai_duyet", 2), ("chua_hoan_thanh", 4), ("huy", 3),
    ("tv_tao_cho_duyet", 3), ("tv_tao_bi_tu_choi", 2), ("tv_tao_gui_lai", 2), ("khan", 3),
]


class Sinh:
    def __init__(self, ql, rng):
        self.ql, self.rng = ql, rng
        self.hom_nay = date.today()
        self.loi = []
        self.so_buoc = 0
        self.dem_cv = {}

    # ---------- tiện ích ----------
    def iso(self, n):
        return (self.hom_nay + timedelta(days=n)).isoformat()

    def dn(self, ten):
        self.ql.dang_nhap(ten, MAT_KHAU)

    def thu(self, mo_ta, ham):
        try:
            kq = ham()
            self.so_buoc += 1
            return kq
        except KanbanException as err:
            self.loi.append(f"{mo_ta}: {err.thong_diep}")
            return None

    def ma_moi(self, du_an):
        so = self.dem_cv.get(du_an.ma_du_an, 0) + 1
        self.dem_cv[du_an.ma_du_an] = so
        return f"CV-{so:03d}"

    def nguoi_duyet(self, du_an, thanh_vien):
        for leader, ds in du_an.nhom.items():
            if thanh_vien in ds:
                return leader
        return "admin"

    # ---------- tài khoản ----------
    def tao_tai_khoan(self):
        for ten, ho_ten in LEADERS + MEMBERS:
            self.thu(f"đăng ký {ten}", lambda t=ten, h=ho_ten: self.ql.dang_ky(t, MAT_KHAU, h, f"{t}@demo.kanban.vn"))

    # ---------- dự án ----------
    def tao_du_an(self, ma, ten, bd, hk, nhom, them_ngoai_nhom=()):
        self.dn("admin")
        da = self.thu(f"tạo {ma}", lambda: self.ql.tao_du_an(ma, ten, None, self.iso(bd), self.iso(hk)))
        thanh_vien = [m for ds in nhom.values() for m in ds] + list(them_ngoai_nhom)
        for ten_dn in list(nhom) + thanh_vien:
            self.thu(f"thêm {ten_dn} vào {ma}", lambda t=ten_dn: self.ql.them_thanh_vien_du_an(da, t))
        for leader, ds in nhom.items():
            self.thu(f"cấp Leader {leader}", lambda l=leader: self.ql.cap_quyen_truong_nhom(da, l))
            for m in ds:
                self.thu(f"gán {m} vào nhóm {leader}", lambda l=leader, mm=m: self.ql.gan_thanh_vien_nhom(da, l, mm))
        return da

    def mot_viec(self, du_an, tieu_de, nguoi, s, e, tinh_huong, bd_du_an, hk_du_an):
        """Tạo một việc và đưa nó tới trạng thái của tình huống. s, e: lệch ngày so với hôm nay."""
        ma = self.ma_moi(du_an)
        khan = tinh_huong == "khan"
        tv_tu_tao = tinh_huong.startswith("tv_tao")
        qua_han_can = tinh_huong in ("qua_han", "xin_gia_han", "gia_han_duyet", "gia_han_tu_choi", "chua_hoan_thanh",
                                     "hoan_thanh_tre")
        if qua_han_can:
            e = min(e, -1)
            s = min(s, e - 2)
        s = max(s, bd_du_an)
        e = min(max(e, s + 1), hk_du_an)
        du_lieu = {"ma_cong_viec": ma, "tieu_de": tieu_de, "mo_ta": f"{tieu_de}. Việc demo, tình huống: {tinh_huong}.",
                   "nguoi_phu_trach": nguoi, "ngay_bat_dau": self.iso(s), "ngay_ket_thuc": self.iso(e),
                   "muc_uu_tien": "Khẩn" if khan else self.rng.choice(UU_TIEN), "nhan": self.rng.choice(NHAN)}
        # Người tạo: thành viên tự tạo cho mình (chờ duyệt), còn lại Admin tạo (duyệt luôn)
        self.dn(nguoi if tv_tu_tao else "admin")
        cv = self.thu(f"tạo {ma}", lambda: self.ql.tao_cong_viec(du_an, du_lieu))
        if cv is None:
            return None
        duyet = self.nguoi_duyet(du_an, nguoi)

        if tv_tu_tao:
            if tinh_huong in ("tv_tao_bi_tu_choi", "tv_tao_gui_lai"):
                self.dn(duyet)
                self.thu(f"từ chối tạo {ma}", lambda: self.ql.duyet_cong_viec(du_an, ma, False))
                if tinh_huong == "tv_tao_gui_lai":
                    self.dn(nguoi)
                    self.thu(f"gửi lại {ma}", lambda: self.ql.gui_lai_cong_viec(du_an, ma))
            return cv

        # checklist (chỉ thêm được khi việc còn ở Cần làm/Đang làm)
        if self.rng.random() < 0.35:
            self.dn("admin")
            for noi_dung in self.rng.sample(MUC_CHECKLIST, self.rng.randint(2, 5)):
                muc = self.thu(f"checklist {ma}", lambda n=noi_dung: self.ql.ThemMucChecklist(du_an, ma, n))
                if muc and self.rng.random() < 0.5:
                    self.thu(f"tick checklist {ma}", lambda m=muc: self.ql.DanhDauMucChecklist(du_an, ma, m["MaMuc"], True))

        def chuyen(ten_dn, cot):
            self.dn(ten_dn)
            self.thu(f"{ma} -> {cot}", lambda: self.ql.chuyen_trang_thai(du_an, ma, cot))

        def han_moi():
            toi_da = (date.fromisoformat(self.iso(hk_du_an)) - self.hom_nay).days
            return self.iso(min(self.rng.randint(4, 21), max(toi_da, 1)))

        th = tinh_huong
        if th in ("dang_lam", "khan", "tu_choi_hoan_thanh", "xin_gia_han", "gia_han_duyet", "gia_han_tu_choi",
                  "qua_han", "kiem_tra", "hoan_thanh", "hoan_thanh_tre", "mo_lai_cho", "mo_lai_tu_choi", "mo_lai_duyet",
                  "chua_hoan_thanh") and self.rng.random() < 0.9:
            if th in ("dang_lam", "khan", "qua_han", "xin_gia_han", "gia_han_duyet", "gia_han_tu_choi") or self.rng.random() < 0.7:
                chuyen(nguoi, "Đang làm")
            if th in ("kiem_tra", "tu_choi_hoan_thanh", "hoan_thanh", "hoan_thanh_tre", "mo_lai_cho", "mo_lai_tu_choi",
                      "mo_lai_duyet"):
                chuyen(nguoi, "Kiểm tra")
        if th == "tu_choi_hoan_thanh":
            self.dn(duyet)
            self.thu(f"từ chối hoàn thành {ma}",
                     lambda: self.ql.duyet_hoan_thanh(du_an, ma, False, "Chưa đạt yêu cầu, cần sửa lại"))
        elif th in ("hoan_thanh", "hoan_thanh_tre", "mo_lai_cho", "mo_lai_tu_choi", "mo_lai_duyet"):
            self.dn(duyet)
            self.thu(f"duyệt hoàn thành {ma}", lambda: self.ql.duyet_hoan_thanh(du_an, ma, True))
        if th in ("mo_lai_cho", "mo_lai_tu_choi", "mo_lai_duyet"):
            self.dn(nguoi)
            self.thu(f"xin mở lại {ma}", lambda: self.ql.yeu_cau_mo_lai(du_an, ma, self.rng.choice(LY_DO_MO_LAI)))
            if th != "mo_lai_cho":
                self.dn(duyet)
                self.thu(f"duyệt mở lại {ma}", lambda: self.ql.duyet_mo_lai(du_an, ma, th == "mo_lai_duyet"))
        if th in ("xin_gia_han", "gia_han_duyet", "gia_han_tu_choi"):
            self.dn(nguoi)
            self.thu(f"xin gia hạn {ma}", lambda: self.ql.yeu_cau_gia_han(du_an, ma, han_moi(), self.rng.choice(LY_DO_GIA_HAN)))
            if th != "xin_gia_han":
                self.dn(duyet)
                self.thu(f"duyệt gia hạn {ma}", lambda: self.ql.duyet_gia_han(du_an, ma, th == "gia_han_duyet"))
        if th == "chua_hoan_thanh":
            self.dn(duyet)
            self.thu(f"đánh dấu chưa hoàn thành {ma}",
                     lambda: self.ql.danh_dau_chua_hoan_thanh(du_an, ma, "Quá hạn, thành viên không còn thời gian thực hiện"))
        if th == "huy":
            self.dn(duyet)
            self.thu(f"hủy {ma}", lambda: self.ql.huy_cong_viec(du_an, ma, "Yêu cầu thay đổi, không còn cần thiết"))
        return cv

    def binh_luan(self, du_an, cac_viec):
        thanh_vien = list(du_an.thanh_vien_tham_gia)
        for cv in cac_viec:
            if cv is None or self.rng.random() > 0.4:
                continue
            for _ in range(self.rng.randint(1, 3)):
                ai = self.rng.choice(thanh_vien)
                nguoi_viet = self.rng.choice(thanh_vien + ["admin"])
                mau = self.rng.choice(BINH_LUAN).format(ai=f"@{ai}")
                self.dn(nguoi_viet)
                self.thu(f"bình luận {cv.ma_cong_viec}", lambda m=mau: self.ql.them_binh_luan_cong_viec(du_an, cv.ma_cong_viec, m))

    def noi_dung_du_an(self, du_an, so_viec, bd, hk, cho_phep=None, het_han=False):
        thanh_vien = [m for m in du_an.thanh_vien_tham_gia if m not in {l for l, _ in LEADERS}] or ["khoa"]
        tieu_de = list(TIEU_DE[du_an.ma_du_an])
        self.rng.shuffle(tieu_de)
        cac_viec = []
        danh_sach_th = [t for t, _ in TINH_HUONG if cho_phep is None or t in cho_phep]
        trong_so = [w for t, w in TINH_HUONG if cho_phep is None or t in cho_phep]
        for i in range(so_viec):
            nguoi = thanh_vien[i % len(thanh_vien)]
            th = danh_sach_th[i] if (cho_phep is None and i < len(danh_sach_th)) else self.rng.choices(danh_sach_th, weights=trong_so)[0]
            if het_han:
                s = self.rng.randint(bd + 1, max(bd + 2, hk - 8))
                e = self.rng.randint(s + 2, hk)
            elif th in ("qua_han", "xin_gia_han", "gia_han_duyet", "gia_han_tu_choi", "chua_hoan_thanh", "hoan_thanh_tre"):
                s = self.rng.randint(bd + 1, -10)
                e = self.rng.randint(s + 3, -1)
            else:
                s = self.rng.randint(max(bd, -20), 0)
                e = self.rng.randint(min(2, hk), max(hk, 1))
            cac_viec.append(self.mot_viec(du_an, tieu_de[i % len(tieu_de)] + ("" if i < len(tieu_de) else f" (đợt {i // len(tieu_de) + 1})"),
                                          nguoi, s, e, th, bd, hk))
        self.binh_luan(du_an, cac_viec)

    # ---------- yêu cầu sửa thông tin ----------
    def sua_thong_tin(self):
        self.dn("anpv")
        self.thu("an xin sửa thông tin", lambda: self.ql.yeu_cau_sua_thong_tin("Phạm Văn An (Trưởng ban)", "an.moi@demo.kanban.vn"))
        self.dn("binh")
        self.thu("binh xin sửa thông tin", lambda: self.ql.yeu_cau_sua_thong_tin("Hoàng Thị Bình", "binh.moi@demo.kanban.vn"))
        self.dn("leader_lan")
        self.thu("lan xin sửa thông tin", lambda: self.ql.yeu_cau_sua_thong_tin("Trần Thị Lan (Phó phòng)", "lan.moi@demo.kanban.vn"))
        self.dn("admin")
        self.thu("từ chối sửa thông tin của leader_lan", lambda: self.ql.duyet_sua_thong_tin("leader_lan", False, "Họ tên cần đúng với hồ sơ"))
        self.thu("duyệt sửa thông tin của binh", lambda: self.ql.duyet_sua_thong_tin("binh", True))

    def doc_mot_phan_thong_bao(self):
        for ten in ("admin", "anpv", "leader_minh", "chi_vk"):
            self.dn(ten)
            self.thu(f"đọc thông báo {ten}", lambda: self.ql.DanhDauTatCaThongBaoDaDoc())


def main():
    parser = argparse.ArgumentParser(description="Tạo dữ liệu demo đầy đủ cho Kanban (không ghi đè dữ liệu có sẵn)")
    parser.add_argument("thu_muc", help="Thư mục đích (tạo mới hoặc rỗng)")
    parser.add_argument("--seed", type=int, default=20261208, help="Hạt giống ngẫu nhiên để lặp lại kết quả")
    args = parser.parse_args()

    dich = Path(args.thu_muc).resolve()
    dich.mkdir(parents=True, exist_ok=True)
    du_an_file, tai_khoan_file = dich / "du_an.json", dich / "du_lieu_moc.json"
    if du_an_file.exists() or tai_khoan_file.exists():
        parser.error("Thư mục đã có dữ liệu; không ghi đè. Hãy chọn thư mục khác hoặc xóa dữ liệu cũ")

    logger.setLevel(logging.ERROR)
    for handler in logger.handlers:
        handler.setLevel(logging.ERROR)
    du_an_file.write_text("[]", encoding="utf-8")
    ql = QuanLyKanban(str(du_an_file), str(tai_khoan_file))
    ql.bo_luu_tru.ten_file_nhat_ky = str(dich / "nhat_ky.json")
    ql.bo_luu_tru.ten_file_viec_chua_hoan_thanh = str(dich / "viec_chua_hoan_thanh.jsonl")
    sinh = Sinh(ql, random.Random(args.seed))

    sinh.tao_tai_khoan()
    ten = lambda ds: [m for m, _ in ds]
    leaders, members = ten(LEADERS), ten(MEMBERS)
    nhom1 = {leaders[0]: members[0:5], leaders[1]: members[5:10], leaders[2]: members[10:15]}
    nhom2 = {leaders[0]: members[3:8], leaders[1]: members[8:13]}
    nhom3 = {leaders[2]: members[12:18]}
    nhom4 = {leaders[1]: members[0:4], leaders[0]: members[4:8]}
    nhom5 = {leaders[2]: members[15:20]}

    da1 = sinh.tao_du_an("DA-001", "Hệ thống quản lý thư viện", -75, 45, nhom1, ["khoa"])
    sinh.noi_dung_du_an(da1, 22, -75, 45)
    da2 = sinh.tao_du_an("DA-002", "Website tuyển sinh", -50, 20, nhom2)
    sinh.noi_dung_du_an(da2, 14, -50, 20)
    da3 = sinh.tao_du_an("DA-003", "Ứng dụng đặt lịch phòng học", -30, 60, nhom3)
    sinh.noi_dung_du_an(da3, 11, -30, 60)
    da4 = sinh.tao_du_an("DA-004", "Khảo sát và báo cáo cuối kỳ", -90, -10, nhom4)
    sinh.noi_dung_du_an(da4, 12, -90, -10, het_han=True,
                        cho_phep=("hoan_thanh_tre", "chua_hoan_thanh", "huy", "qua_han", "tu_choi_hoan_thanh", "mo_lai_cho"))
    da5 = sinh.tao_du_an("DA-005", "Chiến dịch ngày hội câu lạc bộ", 0, 14, nhom5)
    sinh.noi_dung_du_an(da5, 8, 0, 14, cho_phep=("cho_lam", "dang_lam", "kiem_tra", "khan", "tv_tao_cho_duyet",
                                                  "tv_tao_bi_tu_choi", "tv_tao_gui_lai", "hoan_thanh"))
    da6 = sinh.tao_du_an("DA-006", "Dự án đã lưu trữ (mẫu)", -120, -60, {leaders[2]: members[18:20]})
    sinh.noi_dung_du_an(da6, 5, -120, -60, het_han=True, cho_phep=("hoan_thanh_tre", "huy", "chua_hoan_thanh"))
    sinh.dn("admin")
    sinh.thu("lưu trữ DA-006", lambda: ql.LuuTruDuAn("DA-006"))

    sinh.sua_thong_tin()
    sinh.doc_mot_phan_thong_bao()

    # Chỉ giữ MỘT bản sao lưu sạch cuối cùng (các bản trung gian khi sinh dữ liệu không có ý nghĩa)
    shutil.rmtree(dich / "backup", ignore_errors=True)
    ql.tao_ban_sao_luu()

    (dich / "DOC_TRUOC_KHI_CHAY.txt").write_text(
        "DU LIEU DEMO DAY DU (sinh boi tools/tao_du_lieu_demo_day_du.py).\n"
        "Mat khau MOI tai khoan: 123456 (hay doi truoc khi dung du lieu that).\n"
        "Quan tri: admin | Leader: leader_minh, leader_lan, leader_hung | Thanh vien: khoa, "
        + ", ".join(members) + ".\n", encoding="utf-8")

    tong = trang_thai = {}
    ql.dang_nhap("admin", MAT_KHAU)
    da_ds = ql.lay_danh_sach_du_an()
    trang_thai, duyet = {}, {"cho_duyet": 0, "tu_choi": 0}
    mo, gh, bt, cl, bl = 0, 0, 0, 0, 0
    for da in da_ds:
        for cv in da.cong_viec:
            trang_thai[cv.trang_thai] = trang_thai.get(cv.trang_thai, 0) + 1
            if cv.trang_thai_duyet in duyet:
                duyet[cv.trang_thai_duyet] += 1
            mo += bool(cv.yeu_cau_mo_lai)
            gh += bool(cv.yeu_cau_gia_han)
            bt += bool(cv.yeu_cau_bi_tu_choi)
            cl += len(cv.checklist)
            bl += len(cv.danh_sach_binh_luan)
    tong = sum(len(d.cong_viec) for d in da_ds)
    print(f"Đã tạo dữ liệu demo tại: {dich}")
    print(f"  {len(da_ds)} dự án, {tong} việc, {len(ql.lay_danh_sach_nguoi_dung())} tài khoản, {sinh.so_buoc} thao tác nghiệp vụ")
    print(f"  Trạng thái: {trang_thai}")
    print(f"  Chờ duyệt tạo: {duyet['cho_duyet']} | bị từ chối tạo: {duyet['tu_choi']} | xin mở lại: {mo} | "
          f"xin gia hạn: {gh} | yêu cầu bị từ chối chờ gửi lại: {bt}")
    print(f"  Checklist: {cl} mục | bình luận: {bl}")
    print(f"  Số thao tác bị chặn đúng luật (bình thường): {len(sinh.loi)}")
    for dong in sinh.loi[:15]:
        print("   -", dong)
    print("Chạy server LAN:  python lan_server.py --host 0.0.0.0 --port 8766 --ws-port 8767 --data-dir", f'"{dich}"')
    print("Tất cả tài khoản dùng mật khẩu 123456 (admin, leader_minh, leader_lan, leader_hung, khoa, anpv, binh, ...).")
    json.dumps(0)


if __name__ == "__main__":
    main()
