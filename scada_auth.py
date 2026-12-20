"""
Module Xác thực (Authentication), Phân quyền (RBAC) và Nhật ký vận hành (Audit Log)
cho hệ thống SCADA BESS.
- Sử dụng PBKDF2-HMAC-SHA256 để băm mật khẩu (không lưu mật khẩu trần).
- 2 vai trò:
    * admin  : Toàn quyền xem, đóng/cắt hòa lưới, đóng/cắt pin, chỉnh thông số, chạy kịch bản QA, Reset Trip.
    * viewer : Chỉ xem giám sát thời gian thực và tải CSV, không được tác động điều khiển.
"""

import csv
import hashlib
import hmac
import os
from datetime import datetime
import pandas as pd

AUDIT_LOG_FILENAME = "scada_audit_log.csv"
_HASH_ITERATIONS = 100_000


def _hash_password(password: str, salt: str) -> str:
    dk = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        _HASH_ITERATIONS,
    )
    return dk.hex()


# Bảng tài khoản lưu dưới dạng (salt, password_hash, role, display_name)
_USERS_DB = {
    "admin": {
        "salt": "bess_scada_admin_salt_2026",
        "password_hash": _hash_password("admin123", "bess_scada_admin_salt_2026"),
        "role": "admin",
        "display_name": "Kỹ sư Vận hành (Admin)",
    },
    "viewer": {
        "salt": "bess_scada_viewer_salt_2026",
        "password_hash": _hash_password("viewer123", "bess_scada_viewer_salt_2026"),
        "role": "viewer",
        "display_name": "Người dùng Giám sát (Viewer)",
    },
}


def authenticate(username: str, password: str):
    """
    Kiểm tra đăng nhập an toàn (constant-time comparison).
    Trả về dict thông tin tài khoản nếu hợp lệ, ngược lại trả về None.
    """
    uname = (username or "").strip().lower()
    user_rec = _USERS_DB.get(uname)
    if not user_rec:
        return None

    candidate_hash = _hash_password(password or "", user_rec["salt"])
    if hmac.compare_digest(candidate_hash, user_rec["password_hash"]):
        return {
            "username": uname,
            "role": user_rec["role"],
            "display_name": user_rec["display_name"],
        }
    return None


def is_admin(role: str) -> bool:
    return role == "admin"


def log_audit_event(
    username: str,
    role: str,
    action: str,
    details: str = "",
    filepath: str = AUDIT_LOG_FILENAME,
):
    """Ghi nhận mọi thao tác điều khiển/đăng nhập vào file nhật ký kiểm toán SCADA."""
    file_exists = os.path.exists(filepath)
    with open(filepath, mode="a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if not file_exists:
            writer.writerow(["Timestamp", "Username", "Role", "Action", "Details"])
        writer.writerow([
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            username,
            role,
            action,
            details,
        ])


def read_audit_log(limit: int = 100, filepath: str = AUDIT_LOG_FILENAME) -> pd.DataFrame:
    """Đọc các bản ghi nhật ký vận hành mới nhất."""
    if not os.path.exists(filepath):
        return pd.DataFrame(columns=["Timestamp", "Username", "Role", "Action", "Details"])
    df = pd.read_csv(filepath, encoding="utf-8")
    return df.tail(limit).iloc[::-1].reset_index(drop=True)
