"""Hợp đồng sự kiện đồng bộ Kanban, độc lập với chat và giao diện.

Chỉ máy chủ tạo sự kiện sau khi lệnh đã được kiểm quyền và lưu thành công.
Client nhận sự kiện để tải lại dữ liệu từ máy chủ; không ghi JSON cục bộ.
"""

import json
import re
from dataclasses import dataclass


PHIEN_BAN_GIAO_THUC = 1
LOAI_TAI_NGUYEN = frozenset({"du_an", "cong_viec", "thanh_vien", "thong_bao"})
LOAI_THAY_DOI = frozenset({"tao", "cap_nhat", "xoa", "khoi_phuc"})
_MA_HOP_LE = re.compile(r"[A-Za-z0-9_-]{1,64}")
KICH_THUOC_TOI_DA = 16 * 1024


@dataclass(frozen=True)
class SuKienDongBo:
    """Thông báo thay đổi tối thiểu; không mang mật khẩu hay dữ liệu nghiệp vụ đầy đủ."""

    ma_su_kien: str
    ma_du_an: str
    tai_nguyen: str
    thay_doi: str
    ma_doi_tuong: str
    phien_ban: int
    so_thu_tu: int

    def __post_init__(self):
        if not isinstance(self.ma_su_kien, str) or not _MA_HOP_LE.fullmatch(self.ma_su_kien):
            raise ValueError("Mã sự kiện không hợp lệ")
        if not isinstance(self.ma_du_an, str) or not _MA_HOP_LE.fullmatch(self.ma_du_an):
            raise ValueError("Mã dự án không hợp lệ")
        if (not isinstance(self.tai_nguyen, str) or self.tai_nguyen not in LOAI_TAI_NGUYEN
                or not isinstance(self.thay_doi, str) or self.thay_doi not in LOAI_THAY_DOI):
            raise ValueError("Loại tài nguyên hoặc thay đổi không hợp lệ")
        if not isinstance(self.ma_doi_tuong, str) or not _MA_HOP_LE.fullmatch(self.ma_doi_tuong):
            raise ValueError("Mã đối tượng không hợp lệ")
        if type(self.phien_ban) is not int or self.phien_ban != PHIEN_BAN_GIAO_THUC:
            raise ValueError("Phiên bản giao thức không tương thích")
        if type(self.so_thu_tu) is not int or self.so_thu_tu < 1:
            raise ValueError("Số thứ tự sự kiện không hợp lệ")

    def to_dict(self):
        return {
            "loai": "du_lieu_thay_doi",
            "phien_ban": self.phien_ban,
            "ma_su_kien": self.ma_su_kien,
            "ma_du_an": self.ma_du_an,
            "tai_nguyen": self.tai_nguyen,
            "thay_doi": self.thay_doi,
            "ma_doi_tuong": self.ma_doi_tuong,
            "so_thu_tu": self.so_thu_tu,
        }

    def dong_goi(self):
        return json.dumps(self.to_dict(), ensure_ascii=False, separators=(",", ":"))

    @classmethod
    def giai_ma(cls, du_lieu):
        if isinstance(du_lieu, bytes):
            if len(du_lieu) > KICH_THUOC_TOI_DA:
                raise ValueError("Sự kiện quá lớn")
            du_lieu = du_lieu.decode("utf-8")
        if not isinstance(du_lieu, str) or len(du_lieu.encode("utf-8")) > KICH_THUOC_TOI_DA:
            raise ValueError("Sự kiện quá lớn hoặc sai định dạng")
        try:
            tin = json.loads(du_lieu)
        except (ValueError, TypeError) as loi:
            raise ValueError("Sự kiện không phải JSON hợp lệ") from loi
        if not isinstance(tin, dict) or set(tin) != {
            "loai", "phien_ban", "ma_su_kien", "ma_du_an", "tai_nguyen",
            "thay_doi", "ma_doi_tuong", "so_thu_tu",
        } or tin["loai"] != "du_lieu_thay_doi":
            raise ValueError("Cấu trúc sự kiện không hợp lệ")
        return cls(
            ma_su_kien=tin["ma_su_kien"], ma_du_an=tin["ma_du_an"],
            tai_nguyen=tin["tai_nguyen"], thay_doi=tin["thay_doi"],
            ma_doi_tuong=tin["ma_doi_tuong"], phien_ban=tin["phien_ban"],
            so_thu_tu=tin["so_thu_tu"],
        )
