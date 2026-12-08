"""Thông báo trong ứng dụng (đợt 2): lưu thông báo theo người nhận, @nhắc tên trong bình luận,
nhắc việc sắp tới hạn.

- Thông báo lưu ở file JSON `thong_bao.json` cạnh file dự án (cùng thư mục data/).
- Việc gửi thông báo không bao giờ làm hỏng thao tác chính: lỗi chỉ ghi log.
- Thông báo "sắp tới hạn" được tính trực tiếp từ dữ liệu công việc, không lưu file.
"""
import os
import re
import uuid
from datetime import datetime

from exceptions import KhongCoQuyenError, KhongTimThayError
from logger import logger

SO_THONG_BAO_TOI_DA = 1000          # giữ tối đa 1000 thông báo mới nhất trong file
SO_NGAY_NHAC_HAN = 2                # nhắc việc còn <= 2 ngày tới hạn
MAU_NHAC_TEN = re.compile(r"(?<![\w@])@([A-Za-z0-9_]{3,20})\b")
TRANG_THAI_DA_KET_THUC = ("Hoàn thành", "Chưa hoàn thành", "Đã hủy")

# Loại thông báo (khóa "Loai" trong file JSON).
LOAI_GIAO_VIEC = "giao_viec"
LOAI_NHAC_TEN = "nhac_ten"
LOAI_BINH_LUAN = "binh_luan"
LOAI_CHO_DUYET = "cho_duyet"
LOAI_KET_QUA_DUYET = "ket_qua_duyet"
LOAI_TRANG_THAI = "trang_thai"
LOAI_SUA_THONG_TIN = "sua_thong_tin"


class ThongBaoService:
    def __init__(self, du_an_service, xac_thuc, bo_luu_tru, ten_file_thong_bao=None):
        self.duAnService = du_an_service
        self.xacThuc = xac_thuc
        self.boLuuTru = bo_luu_tru
        if ten_file_thong_bao is None:
            thuMucDuAn = os.path.dirname(getattr(bo_luu_tru, "ten_file_du_an", "") or "")
            ten_file_thong_bao = os.path.join(thuMucDuAn, "thong_bao.json") if thuMucDuAn else "thong_bao.json"
        self.tenFileThongBao = ten_file_thong_bao

    # ==================== ĐỌC / GHI ====================
    def _DocTatCa(self):
        try:
            duLieu = self.boLuuTru.doc_json(self.tenFileThongBao)
        except Exception:
            return []  # chưa có file hoặc file hỏng không khôi phục được: coi như chưa có thông báo
        return [tb for tb in duLieu if isinstance(tb, dict)] if isinstance(duLieu, list) else []

    def _GhiTatCa(self, danhSach):
        self.boLuuTru.ghi_json(self.tenFileThongBao, danhSach[-SO_THONG_BAO_TOI_DA:])

    def _NguoiHienTai(self):
        nguoiDung = self.xacThuc.nguoi_dung_hien_tai
        if nguoiDung is None:
            raise KhongCoQuyenError("Bạn chưa đăng nhập vào hệ thống")
        return nguoiDung

    # ==================== GỬI THÔNG BÁO ====================
    def GuiThongBao(self, danhSachNguoiNhan, loai, noiDung, duAn=None, congViec=None):
        """Tạo thông báo cho từng người nhận (bỏ người đang thao tác và tên trùng).

        Không ném lỗi: trả về danh sách thông báo đã ghi (rỗng nếu lỗi hoặc không có ai nhận).
        """
        try:
            nguoiGui = getattr(self.xacThuc.nguoi_dung_hien_tai, "ten_dang_nhap", "")
            nguoiNhanHopLe = []
            for ten in danhSachNguoiNhan:
                ten = str(ten or "").strip()
                if ten and ten != nguoiGui and ten not in nguoiNhanHopLe:
                    nguoiNhanHopLe.append(ten)
            if not nguoiNhanHopLe:
                return []
            thoiGian = datetime.now().isoformat(timespec="seconds")
            thongBaoMoi = [{
                "MaThongBao": f"TB-{uuid.uuid4().hex[:12]}",
                "NguoiNhan": ten,
                "NguoiGui": nguoiGui,
                "Loai": loai,
                "NoiDung": str(noiDung),
                "MaDuAn": getattr(duAn, "ma_du_an", "") or "",
                "MaCongViec": getattr(congViec, "ma_cong_viec", "") or "",
                "ThoiGian": thoiGian,
                "DaDoc": False,
            } for ten in nguoiNhanHopLe]
            self._GhiTatCa(self._DocTatCa() + thongBaoMoi)
            return thongBaoMoi
        except Exception as loi:
            logger.error(f"Không gửi được thông báo '{loai}': {loi}")
            return []

    def TimNguoiDuocNhacTen(self, duAn, noiDung):
        """Tên đăng nhập được @nhắc trong nội dung và có quyền xem dự án (thành viên hoặc admin)."""
        danhSachNguoiDung = {nd.ten_dang_nhap: nd for nd in self.boLuuTru.doc_danh_sach_thanh_vien()}
        ketQua = []
        for ten in MAU_NHAC_TEN.findall(str(noiDung or "")):
            nguoiDung = danhSachNguoiDung.get(ten)
            if nguoiDung is None or ten in ketQua:
                continue
            if ten in duAn.thanh_vien_tham_gia or nguoiDung.vai_tro == "quan_tri":
                ketQua.append(ten)
        return ketQua

    def TimNguoiDuyet(self, duAn, tenNguoi):
        """Leader có tenNguoi trong nhóm; nếu không có Leader nào thì là các admin."""
        leader = [ld for ld, thanhVien in duAn.nhom.items() if tenNguoi in thanhVien]
        if leader:
            return leader
        return [nd.ten_dang_nhap for nd in self.boLuuTru.doc_danh_sach_thanh_vien() if nd.vai_tro == "quan_tri"]

    # ==================== ĐỌC THÔNG BÁO CỦA NGƯỜI DÙNG ====================
    def LayThongBaoCuaToi(self, chiChuaDoc=False):
        """Thông báo của người đang đăng nhập, mới nhất trước."""
        nguoiDung = self.xacThuc.nguoi_dung_hien_tai
        if nguoiDung is None:
            return []
        # File lưu theo thứ tự ghi, nên đảo ngược thứ tự file là mới nhất trước (kể cả khi trùng giây).
        ketQua = [tb for tb in reversed(self._DocTatCa()) if tb.get("NguoiNhan") == nguoiDung.ten_dang_nhap
                  and (not chiChuaDoc or not tb.get("DaDoc"))]
        return ketQua

    def DemThongBaoChuaDoc(self):
        return len(self.LayThongBaoCuaToi(chiChuaDoc=True))

    def DanhDauDaDoc(self, maThongBao):
        nguoiDung = self._NguoiHienTai()
        danhSach = self._DocTatCa()
        thongBao = next((tb for tb in danhSach if tb.get("MaThongBao") == maThongBao), None)
        if thongBao is None or thongBao.get("NguoiNhan") != nguoiDung.ten_dang_nhap:
            raise KhongTimThayError(f"Không tìm thấy thông báo '{maThongBao}'",
                                    loai_tai_nguyen="ThongBao", khoa_tim_kiem=maThongBao)
        if not thongBao.get("DaDoc"):
            thongBao["DaDoc"] = True
            self._GhiTatCa(danhSach)
        return thongBao

    def DanhDauTatCaDaDoc(self):
        nguoiDung = self._NguoiHienTai()
        danhSach = self._DocTatCa()
        soDanhDau = 0
        for thongBao in danhSach:
            if thongBao.get("NguoiNhan") == nguoiDung.ten_dang_nhap and not thongBao.get("DaDoc"):
                thongBao["DaDoc"] = True
                soDanhDau += 1
        if soDanhDau:
            self._GhiTatCa(danhSach)
        return soDanhDau

    def LayViecSapToiHan(self, soNgay=SO_NGAY_NHAC_HAN):
        """Việc của người đang đăng nhập chưa kết thúc và đã quá hạn hoặc còn <= soNgay ngày.

        Trả về list (du_an, cong_viec, so_ngay_con_lai), việc gấp nhất trước.
        """
        nguoiDung = self.xacThuc.nguoi_dung_hien_tai
        if nguoiDung is None:
            return []
        ketQua = []
        for duAn in self.duAnService.danh_sach_du_an:
            if getattr(duAn, "da_luu_tru", False) or not self.xacThuc.kiem_tra_quyen_du_an(duAn):
                continue
            for congViec in duAn.cong_viec:
                if (congViec.nguoi_phu_trach != nguoiDung.ten_dang_nhap
                        or congViec.trang_thai in TRANG_THAI_DA_KET_THUC
                        or getattr(congViec, "trang_thai_duyet", "da_duyet") != "da_duyet"):
                    continue
                soNgayConLai = congViec.tinh_ngay_con_lai()
                if soNgayConLai is not None and soNgayConLai <= soNgay:
                    ketQua.append((duAn, congViec, soNgayConLai))
        return sorted(ketQua, key=lambda muc: muc[2])

    # ==================== SỰ KIỆN NGHIỆP VỤ (facade gọi sau khi thao tác thành công) ====================
    @staticmethod
    def _TenViec(congViec):
        return f"{congViec.ma_cong_viec} \"{congViec.tieu_de}\""

    def SauKhiTaoCongViec(self, duAn, congViec):
        self.GuiThongBao([congViec.nguoi_phu_trach], LOAI_GIAO_VIEC,
                         f"Bạn được giao {self._TenViec(congViec)} trong {duAn.ma_du_an}", duAn, congViec)
        if congViec.trang_thai_duyet == "cho_duyet":
            self.GuiThongBao(self.TimNguoiDuyet(duAn, congViec.nguoi_tao), LOAI_CHO_DUYET,
                             f"{congViec.nguoi_tao} tạo {self._TenViec(congViec)}, đang chờ duyệt", duAn, congViec)

    def SauKhiDoiNguoiPhuTrach(self, duAn, congViec, nguoiCu):
        if congViec.nguoi_phu_trach != nguoiCu:
            self.GuiThongBao([congViec.nguoi_phu_trach], LOAI_GIAO_VIEC,
                             f"Bạn được giao {self._TenViec(congViec)} trong {duAn.ma_du_an}", duAn, congViec)

    def SauKhiBinhLuan(self, duAn, congViec, binhLuan):
        nguoiDuocNhac = self.TimNguoiDuocNhacTen(duAn, binhLuan.noi_dung)
        tomTat = binhLuan.noi_dung if len(binhLuan.noi_dung) <= 80 else binhLuan.noi_dung[:77] + "..."
        self.GuiThongBao(nguoiDuocNhac, LOAI_NHAC_TEN,
                         f"{binhLuan.nguoi_gui} nhắc bạn trong {self._TenViec(congViec)}: {tomTat}", duAn, congViec)
        if congViec.nguoi_phu_trach not in nguoiDuocNhac:
            self.GuiThongBao([congViec.nguoi_phu_trach], LOAI_BINH_LUAN,
                             f"{binhLuan.nguoi_gui} bình luận trong {self._TenViec(congViec)}: {tomTat}", duAn, congViec)

    def SauKhiChuyenTrangThai(self, duAn, congViec, trangThaiMoi):
        if trangThaiMoi == "Kiểm tra":
            self.GuiThongBao(self.TimNguoiDuyet(duAn, congViec.nguoi_phu_trach), LOAI_CHO_DUYET,
                             f"{self._TenViec(congViec)} chuyển sang Kiểm tra, chờ duyệt hoàn thành", duAn, congViec)
        elif trangThaiMoi == "Hoàn thành":
            self.GuiThongBao([congViec.nguoi_phu_trach], LOAI_KET_QUA_DUYET,
                             f"{self._TenViec(congViec)} đã được chuyển sang Hoàn thành", duAn, congViec)

    def SauKhiDuyetCongViec(self, duAn, congViec, chapNhan):
        ketQua = "được duyệt" if chapNhan else "bị từ chối"
        self.GuiThongBao([congViec.nguoi_tao], LOAI_KET_QUA_DUYET,
                         f"Việc bạn tạo {self._TenViec(congViec)} {ketQua}", duAn, congViec)

    def SauKhiDuyetHoanThanh(self, duAn, congViec, chapNhan, lyDo=""):
        noiDung = (f"{self._TenViec(congViec)} được duyệt hoàn thành" if chapNhan
                   else f"{self._TenViec(congViec)} bị từ chối hoàn thành: {str(lyDo).strip()}")
        self.GuiThongBao([congViec.nguoi_phu_trach], LOAI_KET_QUA_DUYET, noiDung, duAn, congViec)

    def SauKhiGuiYeuCau(self, duAn, congViec, loaiYeuCau):
        self.GuiThongBao(self.TimNguoiDuyet(duAn, congViec.nguoi_phu_trach), LOAI_CHO_DUYET,
                         f"{congViec.nguoi_phu_trach} xin {loaiYeuCau} {self._TenViec(congViec)}", duAn, congViec)

    def SauKhiDuyetYeuCau(self, duAn, congViec, loaiYeuCau, nguoiYeuCau, chapNhan):
        ketQua = "được chấp nhận" if chapNhan else "bị từ chối"
        self.GuiThongBao([nguoiYeuCau], LOAI_KET_QUA_DUYET,
                         f"Yêu cầu {loaiYeuCau} {self._TenViec(congViec)} {ketQua}", duAn, congViec)

    def SauKhiDoiTrangThaiQuyTrinh(self, duAn, congViec, moTa):
        self.GuiThongBao([congViec.nguoi_phu_trach], LOAI_TRANG_THAI,
                         f"{self._TenViec(congViec)} {moTa}", duAn, congViec)

    def SauKhiGuiYeuCauSuaThongTin(self, nguoiGui):
        """Báo cho mọi Admin có yêu cầu sửa họ tên/email đang chờ duyệt."""
        admin = [nd.ten_dang_nhap for nd in self.boLuuTru.doc_danh_sach_thanh_vien() if nd.vai_tro == "quan_tri"]
        self.GuiThongBao(admin, LOAI_SUA_THONG_TIN,
                         f"{nguoiGui.ten_dang_nhap} xin sửa thông tin cá nhân, đang chờ duyệt "
                         "(menu Hệ thống → Yêu cầu sửa thông tin)")

    def SauKhiDuyetSuaThongTin(self, nguoiDung, chapNhan, lyDo=""):
        noiDung = ("Yêu cầu sửa thông tin của bạn đã được chấp nhận" if chapNhan
                   else f"Yêu cầu sửa thông tin của bạn bị từ chối: {str(lyDo).strip()}")
        self.GuiThongBao([nguoiDung.ten_dang_nhap], LOAI_KET_QUA_DUYET, noiDung)
