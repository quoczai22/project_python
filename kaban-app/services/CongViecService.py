from datetime import datetime
from models.DuAn import DuAn
from models.CongViec import CongViec, CongViecKhan, CongViecThuong
from models.BinhLuan import BinhLuan
from exceptions import (
    DuLieuKhongHopLeError,
    KhongTimThayError,
    KhongCoQuyenError,
    LoiLuuTruError
)
from logger import logger
from config import TIEU_DE_VIEC_TOI_DA, MO_TA_VIEC_TOI_DA, BINH_LUAN_TOI_DA
from services.kiem_tra_dau_vao import kiem_tra_do_dai

# Trạng thái không được đặt trực tiếp khi tạo mới hoặc sửa: phải đi qua QuyTrinhService (có lý do, nhật ký).
TRANG_THAI_CHI_QUA_QUY_TRINH = ("Chưa hoàn thành", "Đã hủy")


class CongViecService:
    """
    Dịch vụ quản lý các thao tác trên công việc Kanban (CRUD, chuyển cột, bình luận, lọc).
    Tích hợp cơ chế Rollback đảm bảo tính toàn vẹn dữ liệu.
    """

    def __init__(self, du_an_service, xac_thuc_service, bo_luu_tru):
        self.du_an_service = du_an_service
        self.xac_thuc_service = xac_thuc_service
        self.bo_luu_tru = bo_luu_tru

    def _kiem_tra_nguoi_phu_trach(self, du_an: DuAn, nguoi_phu_trach):
        """Người phụ trách phải là thành viên dự án (hoặc tài khoản quản trị viên)."""
        if nguoi_phu_trach in du_an.thanh_vien_tham_gia:
            return
        la_quan_tri = any(tv.ten_dang_nhap == nguoi_phu_trach and tv.vai_tro == "quan_tri"
                          for tv in self.bo_luu_tru.doc_danh_sach_thanh_vien())
        if not la_quan_tri:
            raise DuLieuKhongHopLeError(
                f"Người phụ trách '{nguoi_phu_trach}' không thuộc dự án '{du_an.ma_du_an}'",
                truong_loi="nguoi_phu_trach", gia_tri=nguoi_phu_trach)

    def tao_cong_viec(self, du_an: DuAn, du_lieu: dict, la_cong_viec_khan: bool = False):
        """Tạo mới công việc kèm kiểm tra quyền, validation và Rollback nếu lưu lỗi."""
        if du_an is None:
            raise DuLieuKhongHopLeError("Chưa chọn dự án để tạo công việc")
        self.xac_thuc_service.kiem_tra_quyen_du_an(du_an, bat_loi=True)
        du_an.KiemTraChoPhepSua()

        if not isinstance(du_lieu, dict):
            raise DuLieuKhongHopLeError("Dữ liệu công việc phải là dictionary")

        ma_cong_viec = du_lieu.get("ma_cong_viec", du_lieu.get("MaCongViec"))
        tieu_de = du_lieu.get("tieu_de", du_lieu.get("TieuDe"))
        mo_ta = du_lieu.get("mo_ta", du_lieu.get("MoTa", ""))
        nguoi_phu_trach = du_lieu.get("nguoi_phu_trach", du_lieu.get("NguoiPhuTrach"))
        ngay_bat_dau = du_lieu.get("ngay_bat_dau", du_lieu.get("NgayBatDau"))
        ngay_ket_thuc = du_lieu.get("ngay_ket_thuc", du_lieu.get("NgayKetThuc"))
        kiem_tra_do_dai(tieu_de, TIEU_DE_VIEC_TOI_DA, "Tiêu đề công việc", "tieu_de")
        kiem_tra_do_dai(mo_ta, MO_TA_VIEC_TOI_DA, "Mô tả công việc", "mo_ta")
        trang_thai = du_lieu.get("trang_thai", du_lieu.get("TrangThai", "Cần làm"))
        muc_uu_tien = du_lieu.get("muc_uu_tien", du_lieu.get("MucUuTien", "Trung bình"))
        nhan = du_lieu.get("nhan", du_lieu.get("Nhan", "Backend"))
        if trang_thai in TRANG_THAI_CHI_QUA_QUY_TRINH:
            raise DuLieuKhongHopLeError(
                f"Không thể tạo việc mới ở trạng thái '{trang_thai}'; trạng thái này chỉ được đặt qua quy trình "
                "(đánh dấu Chưa hoàn thành / hủy công việc, kèm lý do)",
                truong_loi="trang_thai", gia_tri=trang_thai)
        nguoi_tao = self.xac_thuc_service.nguoi_dung_hien_tai
        if nguoi_tao.vai_tro == "thanh_vien" and nguoi_phu_trach != nguoi_tao.ten_dang_nhap:
            raise KhongCoQuyenError("Thành viên chỉ được tạo việc cho chính mình")
        if (nguoi_tao.vai_tro == "truong_nhom" and nguoi_phu_trach != nguoi_tao.ten_dang_nhap
                and nguoi_phu_trach not in du_an.nhom.get(nguoi_tao.ten_dang_nhap, [])):
            raise KhongCoQuyenError("Leader chỉ được tạo việc cho nhóm mình")
        if trang_thai != "Cần làm":
            raise DuLieuKhongHopLeError(
                f"Công việc mới chỉ được tạo ở trạng thái 'Cần làm' (đang chọn '{trang_thai}'). "
                "Hãy tạo ở 'Cần làm' rồi kéo/chuyển sang cột khác.",
                truong_loi="trang_thai", gia_tri=trang_thai)
        self._kiem_tra_nguoi_phu_trach(du_an, nguoi_phu_trach)
        du_an.kiem_tra_khoang_ngay_viec(ngay_bat_dau, ngay_ket_thuc)

        if la_cong_viec_khan or muc_uu_tien == "Khẩn":
            cv = CongViecKhan(
                ma_cong_viec=ma_cong_viec,
                tieu_de=tieu_de,
                mo_ta=mo_ta,
                nguoi_phu_trach=nguoi_phu_trach,
                ngay_bat_dau=ngay_bat_dau,
                ngay_ket_thuc=ngay_ket_thuc,
                trang_thai=trang_thai,
                nhan=nhan
            )
        else:
            cv = CongViecThuong(
                ma_cong_viec=ma_cong_viec,
                tieu_de=tieu_de,
                mo_ta=mo_ta,
                nguoi_phu_trach=nguoi_phu_trach,
                ngay_bat_dau=ngay_bat_dau,
                ngay_ket_thuc=ngay_ket_thuc,
                trang_thai=trang_thai,
                muc_uu_tien=muc_uu_tien,
                nhan=nhan
            )

        du_an.them_cong_viec(cv)
        cv.nguoi_tao = nguoi_tao.ten_dang_nhap if nguoi_tao else ""
        # Duyệt luôn khi admin tạo, hoặc Leader tạo cho thành viên trong nhóm mình.
        # Leader tự giao việc cho chính mình vẫn chờ admin duyệt (Leader không tự duyệt việc của mình).
        la_leader_giao_cho_nhom = (nguoi_tao is not None and nguoi_tao.vai_tro == "truong_nhom"
                                   and nguoi_phu_trach != nguoi_tao.ten_dang_nhap
                                   and nguoi_phu_trach in du_an.nhom.get(nguoi_tao.ten_dang_nhap, []))
        duyet_luon = (nguoi_tao is not None and nguoi_tao.vai_tro == "quan_tri") or la_leader_giao_cho_nhom
        cv.trang_thai_duyet = "da_duyet" if duyet_luon else "cho_duyet"

        try:
            self.du_an_service.luu_du_lieu()
            logger.info(f"Đã thêm công việc '{cv.ma_cong_viec}' vào dự án '{du_an.ma_du_an}'")
            return cv
        except Exception as err:
            du_an.xoa_cong_viec(cv.ma_cong_viec)  # ROLLBACK
            logger.error(f"Rollback: Đã gỡ bỏ công việc '{cv.ma_cong_viec}' do lỗi lưu trữ: {err}")
            raise LoiLuuTruError(f"Không thể lưu công việc mới: {err}", loi_goc=err)

    def cap_nhat_cong_viec(self, du_an: DuAn, ma_cong_viec: str, du_lieu_moi: dict):
        """Cập nhật công việc, kiểm tra quyền và ROLLBACK snapshot nếu lưu file lỗi."""
        if du_an is None:
            raise DuLieuKhongHopLeError("Đối tượng dự án không được là None")

        cv = du_an.tim_cong_viec_theo_ma(ma_cong_viec)
        if cv is None:
            raise KhongTimThayError(
                f"Không tìm thấy công việc '{ma_cong_viec}' trong dự án '{du_an.ma_du_an}'",
                loai_tai_nguyen="CongViec",
                khoa_tim_kiem=ma_cong_viec
            )

        self.xac_thuc_service.kiem_tra_quyen_cong_viec(cv, bat_loi=True, du_an=du_an)
        du_an.KiemTraChoPhepSua()
        if not isinstance(du_lieu_moi, dict):
            raise DuLieuKhongHopLeError("Dữ liệu cập nhật công việc phải là dictionary")
        # Trạng thái chỉ đổi qua chuyen_trang_thai() hoặc các hàm trong QuyTrinhService,
        # nếu không sẽ lách được bước duyệt Hoàn thành và việc ghi lý do Chưa hoàn thành.
        du_lieu_moi = dict(du_lieu_moi)
        for khoa in ("trang_thai", "TrangThai"):
            if khoa in du_lieu_moi:
                if du_lieu_moi[khoa] != cv.trang_thai:
                    raise KhongCoQuyenError(
                        "Không được đổi trạng thái qua chức năng sửa công việc; "
                        "hãy kéo thả cột hoặc dùng chức năng quy trình tương ứng")
                del du_lieu_moi[khoa]
        kiem_tra_do_dai(du_lieu_moi.get("tieu_de", du_lieu_moi.get("TieuDe")),
                        TIEU_DE_VIEC_TOI_DA, "Tiêu đề công việc", "tieu_de")
        kiem_tra_do_dai(du_lieu_moi.get("mo_ta", du_lieu_moi.get("MoTa")),
                        MO_TA_VIEC_TOI_DA, "Mô tả công việc", "mo_ta")
        nd = self.xac_thuc_service.nguoi_dung_hien_tai
        moi = du_lieu_moi.get("nguoi_phu_trach", du_lieu_moi.get("NguoiPhuTrach", cv.nguoi_phu_trach))
        if nd.vai_tro == "thanh_vien" and moi != nd.ten_dang_nhap:
            raise KhongCoQuyenError("Thành viên không được giao việc cho người khác")
        if nd.vai_tro == "truong_nhom" and moi != nd.ten_dang_nhap and moi not in du_an.nhom.get(nd.ten_dang_nhap, []):
            raise KhongCoQuyenError("Leader chỉ được giao việc cho nhóm mình")
        han_moi = du_lieu_moi.get("ngay_ket_thuc", du_lieu_moi.get("NgayKetThuc", cv.ngay_ket_thuc))
        if cv.da_qua_han() and han_moi != cv.ngay_ket_thuc:
            raise KhongCoQuyenError("Việc quá hạn phải xin gia hạn")
        if cv.trang_thai == "Đã hủy":
            raise KhongCoQuyenError("Không được sửa việc đã hủy")
        if moi != cv.nguoi_phu_trach:
            self._kiem_tra_nguoi_phu_trach(du_an, moi)
        bat_dau_moi = du_lieu_moi.get("ngay_bat_dau", du_lieu_moi.get("NgayBatDau", cv.ngay_bat_dau))
        if bat_dau_moi != cv.ngay_bat_dau or han_moi != cv.ngay_ket_thuc:
            du_an.kiem_tra_khoang_ngay_viec(
                bat_dau_moi if bat_dau_moi != cv.ngay_bat_dau else None,
                han_moi if han_moi != cv.ngay_ket_thuc else None)

        snapshot_cu = cv.to_dict()
        cv.cap_nhat_cong_viec(du_lieu_moi)

        try:
            self.du_an_service.luu_du_lieu()
            logger.info(f"Đã cập nhật công việc '{ma_cong_viec}' thành công")
            return cv
        except Exception as err:
            cv.cap_nhat_cong_viec(snapshot_cu)  # ROLLBACK
            logger.error(f"Rollback: Đã khôi phục trạng thái cũ cho '{ma_cong_viec}' do lỗi lưu trữ: {err}")
            raise LoiLuuTruError(f"Cập nhật công việc thất bại: {err}", loi_goc=err)

    def xoa_cong_viec(self, du_an: DuAn, ma_cong_viec: str):
        """Tương thích lời gọi cũ; giữ dữ liệu bằng xóa mềm."""
        from services.QuyTrinhService import QuyTrinhService
        return QuyTrinhService(self.du_an_service, self.xac_thuc_service,
                              self.bo_luu_tru).huy_cong_viec(du_an, ma_cong_viec, "Hủy công việc")

    def chuyen_trang_thai(self, du_an: DuAn, ma_cong_viec: str, trang_thai_moi: str):
        """Chuyển cột Kanban, ghi nhật ký và ROLLBACK nếu lưu thất bại."""
        if du_an is None:
            raise DuLieuKhongHopLeError("Đối tượng dự án không được là None")

        cv = du_an.tim_cong_viec_theo_ma(ma_cong_viec)
        if cv is None:
            raise KhongTimThayError(f"Không tìm thấy công việc '{ma_cong_viec}'", loai_tai_nguyen="CongViec", khoa_tim_kiem=ma_cong_viec)

        self.xac_thuc_service.kiem_tra_quyen_cong_viec(cv, bat_loi=True, du_an=du_an)
        du_an.KiemTraChoPhepSua()
        if cv.trang_thai_duyet != "da_duyet" or cv.trang_thai == "Đã hủy":
            raise KhongCoQuyenError("Công việc chưa được duyệt hoặc đã hủy")
        if cv.trang_thai == "Hoàn thành" and trang_thai_moi != "Hoàn thành":
            raise KhongCoQuyenError("Việc hoàn thành phải được duyệt mở lại")
        if trang_thai_moi == "Đã hủy":
            raise KhongCoQuyenError("Hãy dùng chức năng hủy công việc")
        if cv.trang_thai == "Chưa hoàn thành" or trang_thai_moi == "Chưa hoàn thành":
            raise KhongCoQuyenError("Không thể kéo thả trực tiếp vào hoặc ra trạng thái Chưa hoàn thành")
        if trang_thai_moi == "Hoàn thành":
            nd = self.xac_thuc_service.nguoi_dung_hien_tai
            duoc_duyet = (
                nd is not None and (
                    nd.vai_tro == "quan_tri" or (
                        nd.vai_tro == "truong_nhom"
                        and cv.nguoi_phu_trach != nd.ten_dang_nhap
                        and cv.nguoi_phu_trach in du_an.nhom.get(nd.ten_dang_nhap, [])
                    )
                )
            )
            if not duoc_duyet:
                raise KhongCoQuyenError(
                    "Chỉ người có quyền duyệt mới được chuyển công việc sang Hoàn thành; hãy chuyển tới Kiểm tra để chờ duyệt"
                )

        tre_han_cu = cv.hoan_thanh_tre
        tre_han = trang_thai_moi == "Hoàn thành" and cv.da_qua_han()
        trang_thai_cu, trang_thai_cap_nhat = cv.chuyen_trang_thai(trang_thai_moi)
        if tre_han:
            cv.hoan_thanh_tre = True

        ten_dang_nhap = getattr(self.xac_thuc_service.nguoi_dung_hien_tai, "ten_dang_nhap", "unknown")
        du_lieu_log = {
            "ten_dang_nhap": ten_dang_nhap,
            "thoi_gian": datetime.now().isoformat(),
            "ma_cong_viec": ma_cong_viec,
            "trang_thai_cu": trang_thai_cu,
            "trang_thai_moi": trang_thai_cap_nhat,
            "hoan_thanh_tre": tre_han,
        }
        try:
            self.du_an_service.luu_du_lieu()
            self.bo_luu_tru.ghi_nhat_ky(du_lieu_log)
            logger.info(f"Đã chuyển công việc '{ma_cong_viec}' từ '{trang_thai_cu}' sang '{trang_thai_cap_nhat}'")
            return trang_thai_cu, trang_thai_cap_nhat
        except Exception as err:
            cv.trang_thai = trang_thai_cu  # ROLLBACK
            cv.hoan_thanh_tre = tre_han_cu
            logger.error(f"Rollback: Đã phục hồi trạng thái cũ cho '{ma_cong_viec}' do lỗi lưu trữ: {err}")
            raise LoiLuuTruError(f"Chuyển trạng thái thất bại: {err}", loi_goc=err)

    def them_binh_luan_cong_viec(self, du_an: DuAn, ma_cong_viec: str, noi_dung: str):
        """Thêm bình luận vào công việc; kiểm tra quyền và Rollback nếu lưu lỗi."""
        self.xac_thuc_service.kiem_tra_quyen_du_an(du_an, bat_loi=True)
        du_an.KiemTraChoPhepSua()

        cv = du_an.tim_cong_viec_theo_ma(ma_cong_viec)
        if cv is None:
            raise KhongTimThayError(
                f"Không tìm thấy công việc '{ma_cong_viec}' trong dự án '{du_an.ma_du_an}'",
                loai_tai_nguyen="CongViec",
                khoa_tim_kiem=ma_cong_viec
            )
        kiem_tra_do_dai(noi_dung, BINH_LUAN_TOI_DA, "Nội dung bình luận", "noi_dung")

        nguoi_gui = getattr(self.xac_thuc_service.nguoi_dung_hien_tai, "ten_dang_nhap", "")
        bl = BinhLuan(nguoi_gui=nguoi_gui, noi_dung=noi_dung)
        cv.them_binh_luan(bl)

        try:
            self.du_an_service.luu_du_lieu()
            logger.info(f"Người dùng '{bl.nguoi_gui}' đã bình luận trên công việc '{ma_cong_viec}'")
            return bl
        except Exception as err:
            cv.xoa_binh_luan(bl.ma_binh_luan)  # ROLLBACK
            logger.error(f"Rollback: Đã gỡ bỏ bình luận '{bl.ma_binh_luan}' do lỗi lưu trữ: {err}")
            raise LoiLuuTruError(f"Thêm bình luận thất bại: {err}", loi_goc=err)

    # ==================== ĐỒNG BỘ BÌNH LUẬN TỪ MÁY KHÁC (WebSocket) ====================
    def ap_dung_binh_luan_tu_xa(self, du_an: DuAn, ma_cong_viec: str, du_lieu_bl: dict):
        """Ghi bình luận nhận từ server vào công việc. Bỏ qua nếu đã có (trùng mã).

        Trả về BinhLuan vừa thêm, hoặc None nếu không có gì thay đổi.
        """
        cv = du_an.tim_cong_viec_theo_ma(ma_cong_viec) if du_an else None
        if cv is None:
            return None
        bl = BinhLuan.from_dict(du_lieu_bl)
        if any(b.ma_binh_luan == bl.ma_binh_luan for b in cv.danh_sach_binh_luan):
            return None
        cv.them_binh_luan(bl)
        try:
            self.du_an_service.luu_du_lieu()
        except Exception as err:
            cv.xoa_binh_luan(bl.ma_binh_luan)  # ROLLBACK
            raise LoiLuuTruError(f"Lưu bình luận đồng bộ thất bại: {err}", loi_goc=err)
        logger.info(f"Đã nhận bình luận '{bl.ma_binh_luan}' của '{bl.nguoi_gui}' trên '{ma_cong_viec}'")
        return bl

    def ap_dung_xoa_binh_luan_tu_xa(self, du_an: DuAn, ma_cong_viec: str, ma_binh_luan: str):
        """Xóa bình luận theo thông báo từ server. Trả về True nếu có xóa."""
        cv = du_an.tim_cong_viec_theo_ma(ma_cong_viec) if du_an else None
        if cv is None or not any(b.ma_binh_luan == ma_binh_luan for b in cv.danh_sach_binh_luan):
            return False
        bl = cv.xoa_binh_luan(ma_binh_luan)
        try:
            self.du_an_service.luu_du_lieu()
        except Exception as err:
            cv.them_binh_luan(bl)  # ROLLBACK
            raise LoiLuuTruError(f"Lưu thao tác xóa bình luận đồng bộ thất bại: {err}", loi_goc=err)
        return True

    def xoa_binh_luan_cong_viec(self, du_an: DuAn, ma_cong_viec: str, ma_binh_luan: str):
        """Xóa bình luận khỏi công việc (người tạo hoặc quản trị viên có quyền)."""
        self.xac_thuc_service.kiem_tra_quyen_du_an(du_an, bat_loi=True)
        du_an.KiemTraChoPhepSua()

        cv = du_an.tim_cong_viec_theo_ma(ma_cong_viec)
        if cv is None:
            raise KhongTimThayError(f"Không tìm thấy công việc '{ma_cong_viec}'", loai_tai_nguyen="CongViec", khoa_tim_kiem=ma_cong_viec)

        bl = next((b for b in cv.danh_sach_binh_luan if b.ma_binh_luan == ma_binh_luan), None)
        if bl is None:
            raise KhongTimThayError(f"Không tìm thấy bình luận '{ma_binh_luan}'", loai_tai_nguyen="BinhLuan", khoa_tim_kiem=ma_binh_luan)

        nguoi_hien_tai = getattr(self.xac_thuc_service.nguoi_dung_hien_tai, "ten_dang_nhap", "")
        if bl.nguoi_gui != nguoi_hien_tai and not self.xac_thuc_service.co_quyen_xoa():
            raise KhongCoQuyenError(
                f"Người dùng '{nguoi_hien_tai}' không có quyền xóa bình luận này",
                nguoi_dung=nguoi_hien_tai,
                hanh_dong="XOA_BINH_LUAN"
            )

        bl_bi_xoa = cv.xoa_binh_luan(ma_binh_luan)

        try:
            self.du_an_service.luu_du_lieu()
            logger.info(f"Đã xóa bình luận '{ma_binh_luan}' khỏi công việc '{ma_cong_viec}'")
            return bl_bi_xoa
        except Exception as err:
            cv.them_binh_luan(bl_bi_xoa)  # ROLLBACK
            logger.error(f"Rollback: Đã khôi phục bình luận '{ma_binh_luan}' do lỗi lưu trữ: {err}")
            raise LoiLuuTruError(f"Xóa bình luận thất bại: {err}", loi_goc=err)

    def tim_kiem_cong_viec(self, du_an: DuAn, tu_khoa: str):
        """Tìm kiếm công việc theo từ khóa tiêu đề hoặc mã việc trong dự án."""
        if du_an is None or not hasattr(du_an, "danh_sach_cong_viec"):
            return []

        if not tu_khoa or not str(tu_khoa).strip():
            return list(du_an.danh_sach_cong_viec)

        tu_khoa_str = str(tu_khoa).lower().strip()
        return [
            cv for cv in du_an.danh_sach_cong_viec
            if tu_khoa_str in str(cv.tieu_de or "").lower()
            or tu_khoa_str in str(cv.ma_cong_viec or "").lower()
        ]

    def loc_theo_thanh_vien(self, du_an: DuAn, ten_dang_nhap: str):
        """Lọc danh sách công việc theo tên người phụ trách trong dự án."""
        if du_an is None or not hasattr(du_an, "danh_sach_cong_viec") or not ten_dang_nhap:
            return []

        user_str = str(ten_dang_nhap).strip().lower()
        return [
            cv for cv in du_an.danh_sach_cong_viec
            if str(cv.nguoi_phu_trach or "").strip().lower() == user_str
        ]

    def loc_theo_nhan(self, du_an: DuAn, ten_nhan: str):
        """Lọc danh sách công việc theo nhãn trong dự án."""
        if du_an is None or not hasattr(du_an, "danh_sach_cong_viec") or not ten_nhan:
            return []

        return [
            cv for cv in du_an.danh_sach_cong_viec
            if cv.nhan == ten_nhan
        ]

    def loc_theo_muc_uu_tien(self, du_an: DuAn, muc_uu_tien: str):
        """Lọc danh sách công việc theo mức ưu tiên trong dự án."""
        if du_an is None or not hasattr(du_an, "danh_sach_cong_viec") or not muc_uu_tien:
            return []

        return [
            cv for cv in du_an.danh_sach_cong_viec
            if cv.muc_uu_tien == muc_uu_tien
        ]
