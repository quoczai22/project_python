from abc import ABC, abstractmethod
from datetime import datetime
import re
from config import NHAN_HOP_LE, MUC_UU_TIEN_HOP_LE, TRANG_THAI_HOP_LE
from exceptions import DuLieuKhongHopLeError, KhongTimThayError
from logger import logger
TRANG_THAI_DANG_XU_LY = ("Đang làm", "Kiểm tra")
SO_MUC_CHECKLIST_TOI_DA = 50
SO_KY_TU_MUC_CHECKLIST_TOI_DA = 200

class CongViec(ABC):
    """
    Lớp cơ sở trừu tượng (Abstract Base Class) đại diện cho một công việc.
    
    1. TÍNH TRỪU TƯỢNG (Abstraction):
       - Định nghĩa giao diện chung cho mọi loại công việc qua abc.ABC.
       - Chứa các phương thức trừu tượng (@abstractmethod) như `canh_bao()` và `lay_loai_cong_viec()`.
       
    2. TÍNH ĐÓNG GÓI (Encapsulation) & XỬ LÝ LỖI (Error Handling):
       - Toàn bộ dữ liệu được lưu ở các biến nội bộ có tiền tố gạch dưới (_ma_cong_viec, _tieu_de,...).
       - Quản lý danh sách bình luận (BinhLuan) trên thẻ công việc.
       - Kiểm tra hợp lệ nghiêm ngặt và ném DuLieuKhongHopLeError.
    """

    def __init__(self, ma_cong_viec, tieu_de, mo_ta, nguoi_phu_trach,
                 ngay_bat_dau, ngay_ket_thuc, trang_thai="Cần làm",
                 muc_uu_tien="Trung bình", nhan="Backend", danh_sach_binh_luan=None):
        # Đóng gói: khởi tạo thông qua setters để kích hoạt validation
        self.ma_cong_viec = ma_cong_viec
        self.tieu_de = tieu_de
        self.mo_ta = mo_ta
        self.nguoi_phu_trach = nguoi_phu_trach
        self.ngay_bat_dau = ngay_bat_dau
        self.ngay_ket_thuc = ngay_ket_thuc
        self.trang_thai = trang_thai
        self.muc_uu_tien = muc_uu_tien
        self.nhan = nhan
        self.danh_sach_binh_luan = danh_sach_binh_luan if danh_sach_binh_luan is not None else []
        self.trang_thai_duyet = "da_duyet"
        self.nguoi_tao = ""
        self.lich_su_gia_han = []
        self.ly_do_huy = self.nguoi_huy = self.thoi_gian_huy = ""
        self.trang_thai_truoc_huy = ""
        self.yeu_cau_mo_lai = None
        self.yeu_cau_gia_han = None
        self.yeu_cau_bi_tu_choi = None  # yêu cầu gia hạn/mở lại bị từ chối, chờ người gửi bấm Gửi lại
        self.hoan_thanh_tre = False
        self.ly_do_tu_choi_hoan_thanh = ""
        self.ly_do_chua_hoan_thanh = ""
        self.nguoi_danh_dau = ""
        self.thoi_gian_danh_dau = ""
        self.trang_thai_truoc = ""
        self.checklist = []

    # ==================== ĐÓNG GÓI & VALIDATION (PROPERTIES) ====================
    @property
    def ma_cong_viec(self):
        return getattr(self, "_ma_cong_viec", None)

    @ma_cong_viec.setter
    def ma_cong_viec(self, ma_cong_viec):
        if not ma_cong_viec or not re.match(r"^CV-\d{3,}$", str(ma_cong_viec)):
            raise DuLieuKhongHopLeError(
                f"Mã công việc '{ma_cong_viec}' sai định dạng. Yêu cầu định dạng 'CV-xxx' (VD: CV-001)",
                truong_loi="ma_cong_viec",
                gia_tri=ma_cong_viec
            )
        self._ma_cong_viec = str(ma_cong_viec)

    @property
    def tieu_de(self):
        return getattr(self, "_tieu_de", "")

    @tieu_de.setter
    def tieu_de(self, tieu_de):
        if not tieu_de or not str(tieu_de).strip():
            raise DuLieuKhongHopLeError(
                "Tiêu đề công việc không được để trống",
                truong_loi="tieu_de",
                gia_tri=tieu_de
            )
        self._tieu_de = str(tieu_de).strip()

    @property
    def mo_ta(self):
        return getattr(self, "_mo_ta", "")

    @mo_ta.setter
    def mo_ta(self, mo_ta):
        self._mo_ta = str(mo_ta) if mo_ta is not None else ""

    @property
    def nguoi_phu_trach(self):
        return getattr(self, "_nguoi_phu_trach", "")

    @nguoi_phu_trach.setter
    def nguoi_phu_trach(self, nguoi_phu_trach):
        if not nguoi_phu_trach or not str(nguoi_phu_trach).strip():
            raise DuLieuKhongHopLeError(
                "Người phụ trách công việc không được để trống",
                truong_loi="nguoi_phu_trach",
                gia_tri=nguoi_phu_trach
            )
        self._nguoi_phu_trach = str(nguoi_phu_trach).strip()

    @property
    def ngay_bat_dau(self):
        return getattr(self, "_ngay_bat_dau", None)

    @ngay_bat_dau.setter
    def ngay_bat_dau(self, ngay_bat_dau):
        if not ngay_bat_dau or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(ngay_bat_dau)):
            raise DuLieuKhongHopLeError(
                f"Ngày bắt đầu '{ngay_bat_dau}' không hợp lệ. Yêu cầu định dạng YYYY-MM-DD",
                truong_loi="ngay_bat_dau",
                gia_tri=ngay_bat_dau
            )
        try:
            datetime.strptime(str(ngay_bat_dau), "%Y-%m-%d")
        except ValueError as loi:
            raise DuLieuKhongHopLeError(
                f"Ngày bắt đầu không tồn tại trong lịch: {loi}",
                truong_loi="ngay_bat_dau",
                gia_tri=ngay_bat_dau
            )
        self._ngay_bat_dau = str(ngay_bat_dau)

    @property
    def ngay_ket_thuc(self):
        return getattr(self, "_ngay_ket_thuc", None)

    @ngay_ket_thuc.setter
    def ngay_ket_thuc(self, ngay_ket_thuc):
        if not ngay_ket_thuc or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(ngay_ket_thuc)):
            raise DuLieuKhongHopLeError(
                f"Ngày kết thúc '{ngay_ket_thuc}' không hợp lệ. Yêu cầu định dạng YYYY-MM-DD",
                truong_loi="ngay_ket_thuc",
                gia_tri=ngay_ket_thuc
            )
        try:
            ngay_ket_thuc_val = datetime.strptime(str(ngay_ket_thuc), "%Y-%m-%d").date()
        except ValueError as loi:
            raise DuLieuKhongHopLeError(
                f"Ngày kết thúc không tồn tại trong lịch: {loi}",
                truong_loi="ngay_ket_thuc",
                gia_tri=ngay_ket_thuc
            )

        if hasattr(self, "_ngay_bat_dau") and self._ngay_bat_dau:
            ngay_bat_dau_val = datetime.strptime(self._ngay_bat_dau, "%Y-%m-%d").date()
            if ngay_ket_thuc_val < ngay_bat_dau_val:
                raise DuLieuKhongHopLeError(
                    f"Ngày kết thúc ({ngay_ket_thuc}) không được trước ngày bắt đầu ({self._ngay_bat_dau})",
                    truong_loi="ngay_ket_thuc",
                    gia_tri=ngay_ket_thuc
                )

        self._ngay_ket_thuc = str(ngay_ket_thuc)

    @property
    def trang_thai(self):
        return getattr(self, "_trang_thai", "Cần làm")

    @trang_thai.setter
    def trang_thai(self, trang_thai):
        if trang_thai not in TRANG_THAI_HOP_LE:
            raise DuLieuKhongHopLeError(
                f"Trạng thái '{trang_thai}' không hợp lệ. Giá trị hợp lệ: {', '.join(TRANG_THAI_HOP_LE)}",
                truong_loi="trang_thai",
                gia_tri=trang_thai
            )
        self._trang_thai = trang_thai

    @property
    def muc_uu_tien(self):
        return getattr(self, "_muc_uu_tien", "Trung bình")

    @muc_uu_tien.setter
    def muc_uu_tien(self, muc_uu_tien):
        if muc_uu_tien not in MUC_UU_TIEN_HOP_LE:
            raise DuLieuKhongHopLeError(
                f"Mức ưu tiên '{muc_uu_tien}' không hợp lệ. Giá trị hợp lệ: {', '.join(MUC_UU_TIEN_HOP_LE)}",
                truong_loi="muc_uu_tien",
                gia_tri=muc_uu_tien
            )
        self._muc_uu_tien = muc_uu_tien

    @property
    def nhan(self):
        return getattr(self, "_nhan", None)

    @nhan.setter
    def nhan(self, nhan):
        if nhan is not None and nhan not in NHAN_HOP_LE:
            raise DuLieuKhongHopLeError(
                f"Nhãn '{nhan}' không hợp lệ. Giá trị hợp lệ: {', '.join(NHAN_HOP_LE)}",
                truong_loi="nhan",
                gia_tri=nhan
            )
        self._nhan = nhan

    @property
    def danh_sach_binh_luan(self):
        return getattr(self, "_danh_sach_binh_luan", [])

    @danh_sach_binh_luan.setter
    def danh_sach_binh_luan(self, value):
        if not isinstance(value, list):
            raise DuLieuKhongHopLeError("Danh sách bình luận phải là list", truong_loi="danh_sach_binh_luan")
        self._danh_sach_binh_luan = value

    # ==================== CHECKLIST (DANH SÁCH VIỆC CON) ====================
    @property
    def checklist(self):
        return getattr(self, "_checklist", [])

    @checklist.setter
    def checklist(self, value):
        """Mỗi mục: {"MaMuc": "CL-1", "NoiDung": str, "DaXong": bool}.

        Khi nạp dữ liệu: bỏ mục sai cấu trúc, cấp mã mới cho mục trùng/sai mã,
        cắt nội dung quá dài và chỉ giữ tối đa SO_MUC_CHECKLIST_TOI_DA mục (có ghi log cảnh báo).
        """
        if not isinstance(value, list):
            raise DuLieuKhongHopLeError("Checklist phải là list", truong_loi="checklist")
        hopLe = [m for m in value if isinstance(m, dict) and str(m.get("NoiDung", "")).strip()]
        if len(hopLe) > SO_MUC_CHECKLIST_TOI_DA:
            logger.warning(f"Checklist của '{self.ma_cong_viec}' có {len(hopLe)} mục, chỉ giữ "
                           f"{SO_MUC_CHECKLIST_TOI_DA} mục đầu")
            hopLe = hopLe[:SO_MUC_CHECKLIST_TOI_DA]
        maHopLe = [str(m.get("MaMuc", "")).strip() for m in hopLe]
        soLonNhat = max([int(ma[3:]) for ma in maHopLe if re.fullmatch(r"CL-\d+", ma)] or [0])
        daDung, danhSachHopLe = set(), []
        for muc, maMuc in zip(hopLe, maHopLe):
            if not re.fullmatch(r"CL-\d+", maMuc) or maMuc in daDung:
                soLonNhat += 1
                maMuc = f"CL-{soLonNhat}"
            daDung.add(maMuc)
            noiDung = str(muc["NoiDung"]).strip()
            if len(noiDung) > SO_KY_TU_MUC_CHECKLIST_TOI_DA:
                logger.warning(f"Cắt bớt mục checklist {maMuc} của '{self.ma_cong_viec}' quá "
                               f"{SO_KY_TU_MUC_CHECKLIST_TOI_DA} ký tự")
                noiDung = noiDung[:SO_KY_TU_MUC_CHECKLIST_TOI_DA]
            danhSachHopLe.append({"MaMuc": maMuc, "NoiDung": noiDung, "DaXong": muc.get("DaXong") in (True, "true", "True", "1")})
        self._checklist = danhSachHopLe

    @staticmethod
    def _KiemTraNoiDungMuc(noiDung):
        noiDungSach = str(noiDung or "").strip()
        if not noiDungSach:
            raise DuLieuKhongHopLeError("Nội dung mục checklist không được để trống", truong_loi="checklist")
        if len(noiDungSach) > SO_KY_TU_MUC_CHECKLIST_TOI_DA:
            raise DuLieuKhongHopLeError(
                f"Nội dung mục checklist tối đa {SO_KY_TU_MUC_CHECKLIST_TOI_DA} ký tự", truong_loi="checklist")
        return noiDungSach

    def _TimMucChecklist(self, maMuc):
        muc = next((m for m in self._checklist if m["MaMuc"] == maMuc), None)
        if muc is None:
            raise KhongTimThayError(f"Không tìm thấy mục checklist '{maMuc}' trong công việc '{self.ma_cong_viec}'",
                                    loai_tai_nguyen="Checklist", khoa_tim_kiem=maMuc)
        return muc

    def ThemMucChecklist(self, noiDung):
        """Thêm một mục chưa xong vào cuối checklist; trả về dict mục vừa thêm."""
        noiDungSach = self._KiemTraNoiDungMuc(noiDung)
        if len(self._checklist) >= SO_MUC_CHECKLIST_TOI_DA:
            raise DuLieuKhongHopLeError(f"Checklist tối đa {SO_MUC_CHECKLIST_TOI_DA} mục", truong_loi="checklist")
        soDaDung = [int(m["MaMuc"][3:]) for m in self._checklist if re.fullmatch(r"CL-\d+", m["MaMuc"])]
        muc = {"MaMuc": f"CL-{(max(soDaDung) + 1) if soDaDung else 1}", "NoiDung": noiDungSach, "DaXong": False}
        self._checklist.append(muc)
        return muc

    def DanhDauMucChecklist(self, maMuc, daXong=True):
        if not isinstance(daXong, bool):
            raise DuLieuKhongHopLeError("Trạng thái mục checklist phải là True/False", truong_loi="checklist",
                                        gia_tri=daXong)
        muc = self._TimMucChecklist(maMuc)
        muc["DaXong"] = daXong
        return muc

    def SuaMucChecklist(self, maMuc, noiDung):
        muc = self._TimMucChecklist(maMuc)
        muc["NoiDung"] = self._KiemTraNoiDungMuc(noiDung)
        return muc

    def XoaMucChecklist(self, maMuc):
        muc = self._TimMucChecklist(maMuc)
        self._checklist.remove(muc)
        return muc

    def TinhTienDoChecklist(self):
        """Trả về (số mục đã xong, tổng số mục)."""
        return sum(1 for m in self._checklist if m["DaXong"]), len(self._checklist)

    # ==================== PHƯƠNG THỨC BÌNH LUẬN ====================
    def them_binh_luan(self, binh_luan):
        """Thêm một đối tượng BinhLuan vào thẻ công việc."""
        from models.BinhLuan import BinhLuan
        if not isinstance(binh_luan, BinhLuan):
            raise DuLieuKhongHopLeError("Bình luận thêm vào phải là đối tượng BinhLuan")
        self._danh_sach_binh_luan.append(binh_luan)
        return True

    def xoa_binh_luan(self, ma_binh_luan: str):
        """Xóa bình luận theo mã."""
        bl = next((b for b in self._danh_sach_binh_luan if b.ma_binh_luan == ma_binh_luan), None)
        if bl is None:
            raise KhongTimThayError(
                f"Không tìm thấy bình luận '{ma_binh_luan}' trong công việc '{self.ma_cong_viec}'",
                loai_tai_nguyen="BinhLuan",
                khoa_tim_kiem=ma_binh_luan
            )
        self._danh_sach_binh_luan.remove(bl)
        return bl

    # ==================== TÍNH TRỪU TƯỢNG & ĐA HÌNH ====================
    @abstractmethod
    def canh_bao(self) -> str:
        """Phương thức trừu tượng cảnh báo thời hạn. Các lớp con bắt buộc phải triển khai."""
        pass

    @abstractmethod
    def lay_loai_cong_viec(self) -> str:
        """Trả về tên phân loại của công việc."""
        pass

    # ==================== PHƯƠNG THỨC NGHIỆP VỤ ====================
    def cap_nhat_cong_viec(self, data: dict):
        """Cập nhật dữ liệu công việc từ dictionary."""
        if not isinstance(data, dict):
            raise DuLieuKhongHopLeError("Dữ liệu cập nhật công việc phải là dictionary")

        if "TieuDe" in data or "tieu_de" in data:
            self.tieu_de = data.get("TieuDe", data.get("tieu_de"))
        if "MoTa" in data or "mo_ta" in data:
            self.mo_ta = data.get("MoTa", data.get("mo_ta"))
        if "NguoiPhuTrach" in data or "nguoi_phu_trach" in data:
            self.nguoi_phu_trach = data.get("NguoiPhuTrach", data.get("nguoi_phu_trach"))
        if "NgayBatDau" in data or "ngay_bat_dau" in data:
            self.ngay_bat_dau = data.get("NgayBatDau", data.get("ngay_bat_dau"))
        if "NgayKetThuc" in data or "ngay_ket_thuc" in data:
            self.ngay_ket_thuc = data.get("NgayKetThuc", data.get("ngay_ket_thuc"))
        if "TrangThai" in data or "trang_thai" in data:
            self.trang_thai = data.get("TrangThai", data.get("trang_thai"))
        if "MucUuTien" in data or "muc_uu_tien" in data:
            self.muc_uu_tien = data.get("MucUuTien", data.get("muc_uu_tien"))
        if "Nhan" in data or "nhan" in data:
            self.nhan = data.get("Nhan", data.get("nhan"))

    def to_dict(self):
        """Chuyển đổi thông tin đối tượng sang dictionary để lưu trữ."""
        return {
            "LoaiCongViec": self.__class__.__name__,
            "MaCongViec": self.ma_cong_viec,
            "TieuDe": self.tieu_de,
            "MoTa": self.mo_ta,
            "NguoiPhuTrach": self.nguoi_phu_trach,
            "NgayBatDau": self.ngay_bat_dau,
            "NgayKetThuc": self.ngay_ket_thuc,
            "TrangThai": self.trang_thai,
            "MucUuTien": self.muc_uu_tien,
            "Nhan": self.nhan,
            "DanhSachBinhLuan": [bl.to_dict() for bl in self.danh_sach_binh_luan],
            "TrangThaiDuyet": self.trang_thai_duyet,
            "NguoiTao": self.nguoi_tao,
            "LichSuGiaHan": list(self.lich_su_gia_han),
            "LyDoHuy": self.ly_do_huy,
            "NguoiHuy": self.nguoi_huy,
            "ThoiGianHuy": self.thoi_gian_huy,
            "TrangThaiTruocHuy": self.trang_thai_truoc_huy,
            "YeuCauMoLai": self.yeu_cau_mo_lai,
            "YeuCauGiaHan": self.yeu_cau_gia_han,
            "YeuCauBiTuChoi": self.yeu_cau_bi_tu_choi,
            "HoanThanhTre": self.hoan_thanh_tre,
            "LyDoTuChoiHoanThanh": self.ly_do_tu_choi_hoan_thanh,
            "LyDoChuaHoanThanh": self.ly_do_chua_hoan_thanh,
            "NguoiDanhDau": self.nguoi_danh_dau,
            "ThoiGianDanhDau": self.thoi_gian_danh_dau,
            "TrangThaiTruoc": self.trang_thai_truoc,
            "Checklist": [dict(muc) for muc in self.checklist]
        }

    @classmethod
    def from_dict(cls, data):
        """Factory Method: Khởi tạo đối tượng cụ thể phù hợp từ dictionary."""
        if not isinstance(data, dict):
            raise DuLieuKhongHopLeError("Dữ liệu công việc phải là dictionary")

        from models.BinhLuan import BinhLuan
        du_lieu_bl = data.get("DanhSachBinhLuan", [])
        danh_sach_bl = []
        if isinstance(du_lieu_bl, list):
            for bl_item in du_lieu_bl:
                if isinstance(bl_item, dict):
                    danh_sach_bl.append(BinhLuan.from_dict(bl_item))

        loai = data.get("LoaiCongViec")
        muc_uu_tien = data.get("MucUuTien")

        if loai == "CongViecKhan" or muc_uu_tien == "Khẩn":
            from .CongViecKhan import CongViecKhan
            cv = CongViecKhan(
                ma_cong_viec=data.get("MaCongViec"),
                tieu_de=data.get("TieuDe"),
                mo_ta=data.get("MoTa", ""),
                nguoi_phu_trach=data.get("NguoiPhuTrach"),
                ngay_bat_dau=data.get("NgayBatDau"),
                ngay_ket_thuc=data.get("NgayKetThuc"),
                trang_thai=data.get("TrangThai", "Cần làm"),
                nhan=data.get("Nhan"),
                danh_sach_binh_luan=danh_sach_bl
            )

        else:
            from .CongViecThuong import CongViecThuong
            cv = CongViecThuong(
            ma_cong_viec=data.get("MaCongViec"),
            tieu_de=data.get("TieuDe"),
            mo_ta=data.get("MoTa", ""),
            nguoi_phu_trach=data.get("NguoiPhuTrach"),
            ngay_bat_dau=data.get("NgayBatDau"),
            ngay_ket_thuc=data.get("NgayKetThuc"),
            trang_thai=data.get("TrangThai", "Cần làm"),
            muc_uu_tien=data.get("MucUuTien", "Trung bình"),
            nhan=data.get("Nhan"),
            danh_sach_binh_luan=danh_sach_bl
            )
        for attr, key, default in (
            ("trang_thai_duyet", "TrangThaiDuyet", "da_duyet"),
            ("nguoi_tao", "NguoiTao", ""),
            ("lich_su_gia_han", "LichSuGiaHan", []),
            ("ly_do_huy", "LyDoHuy", ""),
            ("nguoi_huy", "NguoiHuy", ""),
            ("thoi_gian_huy", "ThoiGianHuy", ""),
            ("trang_thai_truoc_huy", "TrangThaiTruocHuy", ""),
            ("yeu_cau_mo_lai", "YeuCauMoLai", None),
            ("yeu_cau_gia_han", "YeuCauGiaHan", None),
            ("yeu_cau_bi_tu_choi", "YeuCauBiTuChoi", None),
            ("hoan_thanh_tre", "HoanThanhTre", False),
            ("ly_do_tu_choi_hoan_thanh", "LyDoTuChoiHoanThanh", ""),
            ("ly_do_chua_hoan_thanh", "LyDoChuaHoanThanh", ""),
            ("nguoi_danh_dau", "NguoiDanhDau", ""),
            ("thoi_gian_danh_dau", "ThoiGianDanhDau", ""),
            ("trang_thai_truoc", "TrangThaiTruoc", ""),
        ):
            setattr(cv, attr, data.get(key, default))
        duLieuChecklist = data.get("Checklist", [])
        cv.checklist = [dict(muc) for muc in duLieuChecklist if isinstance(muc, dict)] \
            if isinstance(duLieuChecklist, list) else []
        return cv

    def chuyen_trang_thai(self, trang_thai_moi):
        trang_thai_cu = self.trang_thai
        self.trang_thai = trang_thai_moi
        return trang_thai_cu, trang_thai_moi

    def tinh_ngay_con_lai(self):
        if not self.ngay_ket_thuc:
            return None
        hom_nay = datetime.now().date()
        ket_thuc = datetime.strptime(self.ngay_ket_thuc, "%Y-%m-%d").date()
        return (ket_thuc - hom_nay).days

    def tinh_ngay_da_qua(self):
        if not self.ngay_bat_dau:
            return None
        hom_nay = datetime.now().date()
        bat_dau = datetime.strptime(self.ngay_bat_dau, "%Y-%m-%d").date()
        return (hom_nay - bat_dau).days


    def can_chu_y(self) -> bool:
        """Việc chưa xong và (ưu tiên Khẩn hoặc đã quá hạn)."""
        return (not self.is_hoan_thanh()) and (self.muc_uu_tien == "Khẩn" or self.da_qua_han())

    def da_qua_han(self):
            if self.is_hoan_thanh():         
                return False
            ngay_con_lai = self.tinh_ngay_con_lai()
            return ngay_con_lai is not None and ngay_con_lai < 0

    def is_hoan_thanh(self):
        return self.trang_thai.lower() == "hoàn thành"

    def __str__(self):
        return (f"{self.__class__.__name__}(MaCongViec={self.ma_cong_viec}, "
                f"TieuDe='{self.tieu_de}', TrangThai='{self.trang_thai}', "
                f"MucUuTien='{self.muc_uu_tien}', Nhan='{self.nhan}', "
                f"SoBinhLuan={len(self.danh_sach_binh_luan)})")

    def __repr__(self):
        return self.__str__()
