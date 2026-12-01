
import re

import psycopg
from psycopg.errors import UniqueViolation, ForeignKeyViolation

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request
)
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field, field_validator

from main import (
    admin_only,
    check_csrf,
    connect_db,
    password_hasher,
    templates,
    write_audit
)


router = APIRouter()


# ==========================================
# DU LIEU DAU VAO
# ==========================================

class CreateViewerInput(BaseModel):
    username: str = Field(
        min_length=4,
        max_length=30
    )

    password: str = Field(
        min_length=12,
        max_length=128
    )

    @field_validator("username")
    @classmethod
    def validate_username(cls, value):
        value = value.strip().lower()

        if not re.fullmatch(
            r"[a-z][a-z0-9_.-]{3,29}",
            value
        ):
            raise ValueError(
                "Ten tai khoan phai co 4-30 ky tu, "
                "bat dau bang chu cai."
            )

        return value


class ViewerStatusInput(BaseModel):
    is_active: bool


# ==========================================
# TRANG CAP TAI KHOAN VIEWER
# ==========================================

@router.get(
    "/viewers",
    response_class=HTMLResponse
)
def viewer_page(
    request: Request,
    user=Depends(admin_only)
):
    response = templates.TemplateResponse(
        request=request,
        name="viewers.html"
    )

    response.headers["Cache-Control"] = (
        "no-store, private, max-age=0"
    )

    return response


# ==========================================
# DANH SACH VIEWER
# ==========================================

@router.get("/api/viewers")
def get_viewers(
    user=Depends(admin_only)
):
    try:
        with connect_db() as conn:
            with conn.cursor() as cursor:
                cursor.execute("""
                    SELECT username, is_active
                    FROM public.app_users
                    WHERE role = 'viewer'
                    ORDER BY username
                """)

                rows = cursor.fetchall()

    except psycopg.Error:
        raise HTTPException(
            status_code=503,
            detail="Khong tai duoc danh sach Viewer."
        ) from None

    return {
        "total": len(rows),
        "accounts": [
            {
                "username": row[0],
                "role": "viewer",
                "is_active": row[1]
            }
            for row in rows
        ]
    }


# ==========================================
# TAO TAI KHOAN VIEWER
# ==========================================

@router.post(
    "/api/viewers",
    status_code=201
)
def create_viewer(
    data: CreateViewerInput,
    request: Request,
    user=Depends(admin_only)
):
    check_csrf(request)

    password_hash = password_hasher.hash(
        data.password
    )

    try:
        with connect_db() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO public.app_users (
                        username,
                        password_hash,
                        role,
                        is_active
                    )
                    VALUES (%s, %s, 'viewer', TRUE)
                    """,
                    (
                        data.username,
                        password_hash
                    )
                )

                write_audit(
                    cursor,
                    user["username"],
                    user["role"],
                    "VIEWER_CREATE",
                    "SUCCESS",
                    record_id=data.username,
                    reason_code="VIEWER_CREATED"
                )

        return {
            "message": "Da tao tai khoan Viewer.",
            "username": data.username,
            "role": "viewer",
            "is_active": True
        }

    except UniqueViolation:
        raise HTTPException(
            status_code=409,
            detail="Ten tai khoan da ton tai."
        ) from None

    except psycopg.Error:
        raise HTTPException(
            status_code=503,
            detail="Khong the tao tai khoan Viewer."
        ) from None


# ==========================================
# KHOA / MO KHOA VIEWER
# ==========================================

@router.patch(
    "/api/viewers/{username}/status"
)
def change_viewer_status(
    username: str,
    data: ViewerStatusInput,
    request: Request,
    user=Depends(admin_only)
):
    check_csrf(request)

    try:
        with connect_db() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    UPDATE public.app_users
                    SET is_active = %s
                    WHERE username = %s
                      AND role = 'viewer'
                    RETURNING username, is_active
                    """,
                    (
                        data.is_active,
                        username
                    )
                )

                result = cursor.fetchone()

                if result is None:
                    raise HTTPException(
                        status_code=404,
                        detail="Khong tim thay tai khoan Viewer."
                    )

                action = (
                    "VIEWER_ENABLE"
                    if data.is_active
                    else "VIEWER_DISABLE"
                )

                write_audit(
                    cursor,
                    user["username"],
                    user["role"],
                    action,
                    "SUCCESS",
                    record_id=username,
                    reason_code=(
                        "VIEWER_ENABLED"
                        if data.is_active
                        else "VIEWER_DISABLED"
                    )
                )

        return {
            "message": (
                "Da mo khoa tai khoan."
                if data.is_active
                else "Da khoa tai khoan."
            ),
            "username": username,
            "is_active": data.is_active
        }

    except psycopg.Error:
        raise HTTPException(
            status_code=503,
            detail="Khong cap nhat duoc tai khoan."
        ) from None


# ==========================================
# XOA TAI KHOAN VIEWER
# ==========================================

@router.delete(
    "/api/viewers/{username}"
)
def delete_viewer(
    username: str,
    request: Request,
    user=Depends(admin_only)
):
    check_csrf(request)

    try:
        with connect_db() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    DELETE FROM public.app_users
                    WHERE username = %s
                      AND role = 'viewer'
                    RETURNING username
                    """,
                    (username,)
                )

                result = cursor.fetchone()

                if result is None:
                    raise HTTPException(
                        status_code=404,
                        detail="Khong tim thay tai khoan Viewer."
                    )

                write_audit(
                    cursor,
                    user["username"],
                    user["role"],
                    "VIEWER_DELETE",
                    "SUCCESS",
                    record_id=username,
                    reason_code="VIEWER_DELETED"
                )

        return {
            "message": "Da xoa tai khoan Viewer.",
            "username": username
        }

    except ForeignKeyViolation:
        raise HTTPException(
            status_code=409,
            detail=(
                "Tai khoan co du lieu lien quan, "
                "khong the xoa truc tiep."
            )
        ) from None

    except psycopg.Error:
        raise HTTPException(
            status_code=503,
            detail="Khong the xoa tai khoan Viewer."
        ) from None
