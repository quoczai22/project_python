"""Tính năng mở rộng kiểu Trello (đợt 1): checklist trong thẻ, sao chép / chuyển thẻ giữa dự án,
lưu trữ (archive) và khôi phục dự án.

Mọi thao tác đều kiểm tra quyền, chặn dự án đang lưu trữ, Rollback khi lưu lỗi và ghi nhật ký nối thêm.
"""
import re
from datetime import datetime

from exceptions import DuLieuKhongHopLeError, KhongCoQuyenError, KhongTimThayError, LoiLuuTruError
from logger import logger

# Trạng thái không được sửa checklist: phải mở lại / khôi phục công việc trước.
TRANG_THAI_KHOA_CHECKLIST = ("Hoàn thành", "Chưa hoàn thành", "Đã hủy")
# Chỉ chuyển sang dự án khác khi việc chưa vào bước duyệt và chưa kết thúc.
TRANG_THAI_DUOC_CHUYEN_DU_AN = ("Cần làm", "Đang làm")


class MoRongKanbanService:
    def __init__(self, du_an_service, cong_viec_service, xac_thuc, bo_luu_tru):
        self.duAnService = du_an_service
        self.congViecService = cong_viec_service
        self.xacThuc = xac_thuc
        self.boLuuTru = bo_luu_tru

    # ==================== TIỆN ÍCH CHUNG ====================
    def _NguoiHienTai(self):
        nguoiDung = self.xacThuc.nguoi_dung_hien_tai
        if nguoiDung is None:
            raise KhongCoQuyenError("Bạn chưa đăng nhập vào hệ thống")
        return nguoiDung

    @staticmethod
    def _TimViec(duAn, maCongViec):
        congViec = duAn.tim_cong_viec_theo_ma(maCongViec) if duAn is not None else None
        if congViec is None:
            raise KhongTimThayError(f"Không tìm thấy công việc '{maCongViec}'",
                                    loai_tai_nguyen="CongViec", khoa_tim_kiem=maCongViec)
        return congViec

    @staticmethod
    def SinhMaCongViec(duAn):
        """Sinh mã CV-xxx tiếp theo chưa dùng trong dự án."""
        soDaDung = [int(m.group(1)) for cv in duAn.cong_viec
                    if (m := re.fullmatch(r"CV-(\d+)", str(cv.ma_cong_viec)))]
        return f"CV-{(max(soDaDung) + 1 if soDaDung else 1):03d}"

    def _GhiNhatKy(self, hanhDong, **chiTiet):
        duLieu = {"hanh_dong": hanhDong, "ten_dang_nhap": self._NguoiHienTai().ten_dang_nhap,
                  "thoi_gian": datetime.now().isoformat()}
        duLieu.update(chiTiet)
        self.boLuuTru.ghi_nhat_ky(duLieu)

    # ==================== CHECKLIST ====================
    def _ChuanBiSuaChecklist(self, duAn, maCongViec):
        congViec = self._TimViec(duAn, maCongViec)
        self.xacThuc.kiem_tra_quyen_cong_viec(congViec, bat_loi=True, du_an=duAn)
        duAn.KiemTraChoPhepSua()
        if congViec.trang_thai in TRANG_THAI_KHOA_CHECKLIST:
            raise KhongCoQuyenError(
                f"Không sửa checklist khi công việc ở trạng thái '{congViec.trang_thai}'; "
                "hãy mở lại hoặc khôi phục công việc trước")
        return congViec

    def _LuuChecklist(self, congViec, checklistCu, moTa):
        try:
            self.duAnService.luu_du_lieu()
        except Exception as loi:
            congViec.checklist = checklistCu  # ROLLBACK
            logger.error(f"Rollback checklist '{congViec.ma_cong_viec}' do lỗi lưu trữ: {loi}")
            raise LoiLuuTruError(f"{moTa} thất bại: {loi}", loi_goc=loi)
        logger.info(f"{moTa} trên công việc '{congViec.ma_cong_viec}'")

    def ThemMucChecklist(self, duAn, maCongViec, noiDung):
        congViec = self._ChuanBiSuaChecklist(duAn, maCongViec)
        checklistCu = [dict(m) for m in congViec.checklist]
        muc = congViec.ThemMucChecklist(noiDung)
        self._LuuChecklist(congViec, checklistCu, "Thêm mục checklist")
        return muc

    def DanhDauMucChecklist(self, duAn, maCongViec, maMuc, daXong=True):
        congViec = self._ChuanBiSuaChecklist(duAn, maCongViec)
        checklistCu = [dict(m) for m in congViec.checklist]
        muc = congViec.DanhDauMucChecklist(maMuc, daXong)
        self._LuuChecklist(congViec, checklistCu, "Đánh dấu mục checklist")
        return muc

    def SuaMucChecklist(self, duAn, maCongViec, maMuc, noiDungMoi):
        congViec = self._ChuanBiSuaChecklist(duAn, maCongViec)
        checklistCu = [dict(m) for m in congViec.checklist]
        muc = congViec.SuaMucChecklist(maMuc, noiDungMoi)
        self._LuuChecklist(congViec, checklistCu, "Sửa mục checklist")
        return muc

    def XoaMucChecklist(self, duAn, maCongViec, maMuc):
        congViec = self._ChuanBiSuaChecklist(duAn, maCongViec)
        checklistCu = [dict(m) for m in congViec.checklist]
        muc = congViec.XoaMucChecklist(maMuc)
        self._LuuChecklist(congViec, checklistCu, "Xóa mục checklist")
        return muc

    # ==================== SAO CHÉP THẺ ====================
    def SaoChepCongViec(self, duAnNguon, maCongViec, duAnDich=None, nguoiPhuTrach=None):
        """Tạo thẻ mới ở trạng thái 'Cần làm' từ thẻ có sẵn (cùng dự án hoặc dự án khác).

        Thẻ mới đi qua đúng luật tạo việc (quyền theo vai trò, chờ duyệt nếu không phải admin).
        Sao chép mô tả, ưu tiên, nhãn, hạn và checklist (mọi mục về chưa xong); không chép bình luận, lịch sử.
        """
        nguoiDung = self._NguoiHienTai()
        self.xacThuc.kiem_tra_quyen_du_an(duAnNguon, bat_loi=True)
        congViecGoc = self._TimViec(duAnNguon, maCongViec)
        duAnDich = duAnDich or duAnNguon
        if nguoiPhuTrach is None:
            # Thành viên thường chỉ được tạo việc cho chính mình.
            nguoiPhuTrach = (nguoiDung.ten_dang_nhap if nguoiDung.vai_tro == "thanh_vien"
                             else congViecGoc.nguoi_phu_trach)
        duLieu = {
            "ma_cong_viec": self.SinhMaCongViec(duAnDich),
            "tieu_de": f"{congViecGoc.tieu_de} (bản sao)",
            "mo_ta": congViecGoc.mo_ta,
            "nguoi_phu_trach": nguoiPhuTrach,
            "ngay_bat_dau": congViecGoc.ngay_bat_dau,
            "ngay_ket_thuc": congViecGoc.ngay_ket_thuc,
            "trang_thai": "Cần làm",
            "muc_uu_tien": congViecGoc.muc_uu_tien,
            "nhan": congViecGoc.nhan,
        }
        congViecMoi = self.congViecService.tao_cong_viec(duAnDich, duLieu)
        if congViecGoc.checklist:
            congViecMoi.checklist = [{"MaMuc": m["MaMuc"], "NoiDung": m["NoiDung"], "DaXong": False}
                                     for m in congViecGoc.checklist]
            try:
                self.duAnService.luu_du_lieu()
            except Exception as loi:
                duAnDich.xoa_cong_viec(congViecMoi.ma_cong_viec)  # ROLLBACK cả thẻ mới
                try:
                    self.duAnService.luu_du_lieu()
                except Exception:
                    pass
                raise LoiLuuTruError(f"Sao chép công việc thất bại: {loi}", loi_goc=loi)
        self._GhiNhatKy("sao_chep_cong_viec", ma_du_an=duAnDich.ma_du_an,
                        ma_cong_viec=congViecMoi.ma_cong_viec,
                        chi_tiet=f"Từ {duAnNguon.ma_du_an}/{congViecGoc.ma_cong_viec}")
        return congViecMoi

    # ==================== CHUYỂN THẺ SANG DỰ ÁN KHÁC ====================
    def ChuyenCongViecSangDuAn(self, duAnNguon, maCongViec, duAnDich):
        """Chuyển nguyên thẻ (giữ bình luận, checklist, lịch sử) sang dự án khác.

        Quyền: admin; hoặc Leader có quyền trên thẻ ở dự án nguồn, truy cập được dự án đích và
        người phụ trách là chính Leader hoặc thuộc nhóm của Leader ở dự án đích.
        Đổi mã thẻ nếu mã đã tồn tại ở dự án đích. Trả về công việc sau khi chuyển.
        """
        nguoiDung = self._NguoiHienTai()
        if duAnDich is None or duAnNguon is None:
            raise DuLieuKhongHopLeError("Phải chọn dự án nguồn và dự án đích")
        if duAnDich is duAnNguon or duAnDich.ma_du_an == duAnNguon.ma_du_an:
            raise DuLieuKhongHopLeError("Dự án đích phải khác dự án hiện tại")
        congViec = self._TimViec(duAnNguon, maCongViec)
        duAnNguon.KiemTraChoPhepSua()
        duAnDich.KiemTraChoPhepSua()

        if nguoiDung.vai_tro != "quan_tri":
            laLeaderHopLe = (
                nguoiDung.vai_tro == "truong_nhom"
                and self.xacThuc.kiem_tra_quyen_cong_viec(congViec, du_an=duAnNguon)
                and self.xacThuc.kiem_tra_quyen_du_an(duAnDich)
                and (congViec.nguoi_phu_trach == nguoiDung.ten_dang_nhap
                     or congViec.nguoi_phu_trach in duAnDich.nhom.get(nguoiDung.ten_dang_nhap, []))
            )
            if not laLeaderHopLe:
                raise KhongCoQuyenError(
                    "Chỉ admin, hoặc Leader quản lý người phụ trách ở cả hai dự án, được chuyển công việc sang dự án khác",
                    nguoi_dung=nguoiDung.ten_dang_nhap, hanh_dong="CHUYEN_DU_AN")
        if congViec.trang_thai not in TRANG_THAI_DUOC_CHUYEN_DU_AN:
            raise DuLieuKhongHopLeError(
                f"Chỉ chuyển được công việc ở trạng thái {', '.join(TRANG_THAI_DUOC_CHUYEN_DU_AN)} "
                f"(hiện tại: '{congViec.trang_thai}')", truong_loi="trang_thai", gia_tri=congViec.trang_thai)
        if congViec.yeu_cau_mo_lai or congViec.yeu_cau_gia_han:
            raise DuLieuKhongHopLeError("Công việc đang có yêu cầu chờ duyệt; hãy xử lý yêu cầu trước khi chuyển")
        self.congViecService._kiem_tra_nguoi_phu_trach(duAnDich, congViec.nguoi_phu_trach)

        maCu = congViec.ma_cong_viec
        maMoi = maCu if duAnDich.tim_cong_viec_theo_ma(maCu) is None else self.SinhMaCongViec(duAnDich)
        duAnNguon.xoa_cong_viec(maCu)
        congViec.ma_cong_viec = maMoi
        duAnDich.them_cong_viec(congViec)
        try:
            self.duAnService.luu_du_lieu()
        except Exception as loi:
            duAnDich.xoa_cong_viec(maMoi)  # ROLLBACK
            congViec.ma_cong_viec = maCu
            duAnNguon.them_cong_viec(congViec)
            logger.error(f"Rollback chuyển '{maCu}' sang '{duAnDich.ma_du_an}' do lỗi lưu trữ: {loi}")
            raise LoiLuuTruError(f"Chuyển công việc sang dự án khác thất bại: {loi}", loi_goc=loi)
        self._GhiNhatKy("chuyen_du_an", ma_du_an=duAnDich.ma_du_an, ma_cong_viec=maMoi,
                        chi_tiet=f"Từ {duAnNguon.ma_du_an}/{maCu}")
        logger.info(f"Đã chuyển '{duAnNguon.ma_du_an}/{maCu}' sang '{duAnDich.ma_du_an}/{maMoi}'")
        return congViec

    # ==================== LƯU TRỮ DỰ ÁN ====================
    def _KiemTraAdmin(self, hanhDong):
        nguoiDung = self._NguoiHienTai()
        if nguoiDung.vai_tro != "quan_tri":
            raise KhongCoQuyenError("Chỉ admin được lưu trữ hoặc khôi phục dự án",
                                    nguoi_dung=nguoiDung.ten_dang_nhap, hanh_dong=hanhDong)
        return nguoiDung

    def _DatTrangThaiLuuTru(self, duAn, daLuuTru, nguoi, thoiGian):
        duAn.da_luu_tru, duAn.nguoi_luu_tru, duAn.thoi_gian_luu_tru = daLuuTru, nguoi, thoiGian

    def LuuTruDuAn(self, maDuAn):
        """Ẩn dự án khỏi bảng và chuyển sang chỉ đọc; dữ liệu giữ nguyên để khôi phục."""
        nguoiDung = self._KiemTraAdmin("LUU_TRU_DU_AN")
        duAn = self.duAnService.tim_du_an_hoac_loi(maDuAn)
        if duAn.da_luu_tru:
            raise DuLieuKhongHopLeError(f"Dự án '{maDuAn}' đã được lưu trữ trước đó")
        trangThaiCu = (duAn.da_luu_tru, duAn.nguoi_luu_tru, duAn.thoi_gian_luu_tru)
        self._DatTrangThaiLuuTru(duAn, True, nguoiDung.ten_dang_nhap, datetime.now().isoformat(timespec="seconds"))
        try:
            self.duAnService.luu_du_lieu()
        except Exception as loi:
            self._DatTrangThaiLuuTru(duAn, *trangThaiCu)  # ROLLBACK
            raise LoiLuuTruError(f"Lưu trữ dự án thất bại: {loi}", loi_goc=loi)
        self._GhiNhatKy("luu_tru_du_an", ma_du_an=maDuAn)
        logger.info(f"Đã lưu trữ dự án '{maDuAn}'")
        return duAn

    def KhoiPhucDuAn(self, maDuAn):
        self._KiemTraAdmin("KHOI_PHUC_DU_AN")
        duAn = self.duAnService.tim_du_an_hoac_loi(maDuAn)
        if not duAn.da_luu_tru:
            raise DuLieuKhongHopLeError(f"Dự án '{maDuAn}' không ở trạng thái lưu trữ")
        trangThaiCu = (duAn.da_luu_tru, duAn.nguoi_luu_tru, duAn.thoi_gian_luu_tru)
        self._DatTrangThaiLuuTru(duAn, False, "", "")
        try:
            self.duAnService.luu_du_lieu()
        except Exception as loi:
            self._DatTrangThaiLuuTru(duAn, *trangThaiCu)  # ROLLBACK
            raise LoiLuuTruError(f"Khôi phục dự án thất bại: {loi}", loi_goc=loi)
        self._GhiNhatKy("khoi_phuc_du_an", ma_du_an=maDuAn)
        logger.info(f"Đã khôi phục dự án '{maDuAn}'")
        return duAn

    def LayDanhSachDuAnDangHoatDong(self):
        return [da for da in self.duAnService.danh_sach_du_an if not da.da_luu_tru]

    def LayDanhSachDuAnDaLuuTru(self):
        """Dự án đã lưu trữ mà người dùng hiện tại có quyền xem."""
        return [da for da in self.duAnService.danh_sach_du_an
                if da.da_luu_tru and self.xacThuc.kiem_tra_quyen_du_an(da)]
