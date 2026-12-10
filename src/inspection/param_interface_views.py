"""M06.F08 参数界面域 views + service —— lab-go ParamInterfaceService 逐条镜像
（componentPath/isOfficial/sortOrder 已随 2026-11-10 schema 重组摘列；平台级
字典，无 tenant_id；junction 复用 T3 helpers）。

- list：keyword lower contains code/name；order code asc（sort_order 列退役）；
  回显信封 page??1、pageSize 缺省 = len(items)
- create：code 必填 400；version 服务端管理恒 1；config 缺省 {}（ADR-0056
  表单结构 schema——若给必须为对象）
- update：PATCH truthy name/description（非空才写）+ config 非 None 才写；
  version 服务端管理不可改；updated_at 恒刷；miss→404
- DTO：code/name/description/version/config/createdAt/updatedAt；config 非 dict
  回退 {}（响应恒对象）；NON_NULL 剔 None
- links：junction 4 键契约（parameter/paramInterface 必填 + reportName/
  inspectionStandard 可空作用域，pil_scope_unique NULLS NOT DISTINCT）——
  POST=upsert（2 键 param+iface 定位、载荷写两作用域列）恒 204；DELETE=2 键
  删全部作用域行幂等 204；GET=2 过滤 + 短信封 page=1/pageSize=len
"""

from __future__ import annotations

from typing import Any

from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response

from authn.errors import BadRequestError, NotFoundError
from entities.models import InspectionParamInterfaceLinks, InspectionParamInterfaces
from inspection.helpers import (
    now_iso,
    require_login_claims,
    require_non_blank,
    unlink_junction,
    upsert_junction,
)
from receipts.service import clean_dto


def _body(request: Request) -> dict[str, Any]:
    data = getattr(request, "data", None)
    return data if isinstance(data, dict) else {}


def _query(request: Request, name: str) -> str | None:
    value = request.GET.get(name)
    return value if value else None


def _int_param(request: Request, name: str, default: int) -> int:
    raw = request.GET.get(name)
    if raw is None:
        return default
    try:
        return int(raw)
    except ValueError:
        raise BadRequestError("invalid integer value") from None


# ---------------------------------------------------------------------------
# service
# ---------------------------------------------------------------------------


def _found(code: str) -> InspectionParamInterfaces:
    row = InspectionParamInterfaces.objects.filter(code=code).first()
    if row is None:
        raise NotFoundError(f"ParamInterface not found: {code}")
    return row


def _dto(row: InspectionParamInterfaces) -> dict[str, Any]:
    result = clean_dto(
        {
            "code": row.code,
            "name": row.name,
            "description": row.description,
            "version": row.version,
            "config": row.config if isinstance(row.config, dict) else {},
            "createdAt": row.created_at,
            "updatedAt": row.updated_at,
        }
    )
    assert isinstance(result, dict)
    return result


def list_items(keyword: str | None) -> list[dict[str, Any]]:
    rows = list(InspectionParamInterfaces.objects.all().order_by("code"))
    if keyword:
        needle = keyword.lower()
        rows = [
            r for r in rows if needle in (r.code or "").lower() or needle in (r.name or "").lower()
        ]
    return [_dto(r) for r in rows]


def create(body: dict[str, Any]) -> dict[str, Any]:
    code = body.get("code")
    if code is None or not str(code).strip():
        raise BadRequestError("code is required")
    config = body.get("config")
    # ADR-0056：config 若给必须为对象（数组不算——表单结构 schema）
    if config is not None and not isinstance(config, dict):
        raise BadRequestError("config 必须为对象（表单结构 schema）")
    now = now_iso()
    row = InspectionParamInterfaces.objects.create(
        code=code,
        name=body.get("name") or None,
        description=body.get("description") or None,
        version=1,  # 服务端管理常量 1（go/rules 同款）
        config=config if config is not None else {},
        created_at=now,
        updated_at=now,
    )
    return _dto(row)


def update(code: str, body: dict[str, Any]) -> dict[str, Any]:
    row = _found(code)
    if body.get("name") is not None and str(body["name"]) != "":
        row.name = body["name"]
    if body.get("description") is not None and str(body["description"]) != "":
        row.description = body["description"]
    if body.get("config") is not None:
        # ADR-0056：config 非 None 才写且必须为对象
        if not isinstance(body["config"], dict):
            raise BadRequestError("config 必须为对象（表单结构 schema）")
        row.config = body["config"]
    # version 服务端管理不可改（body.version 静默忽略）
    row.updated_at = now_iso()
    row.save()
    return _dto(row)


def delete(code: str) -> None:
    _found(code).delete()


# ---------------------------------------------------------------------------
# views
# ---------------------------------------------------------------------------


@api_view(["GET", "POST"])
@permission_classes([AllowAny])
def param_interfaces(request: Request) -> Response:
    require_login_claims(request)
    if request.method == "POST":
        return Response(create(_body(request)), status=200)
    items = list_items(_query(request, "keyword"))
    return Response(
        {
            "items": items,
            "page": _int_param(request, "page", 1),
            "pageSize": _int_param(request, "pageSize", len(items)),
            "total": len(items),
        }
    )


@api_view(["GET", "PUT", "DELETE"])
@permission_classes([AllowAny])
def param_interface_detail(request: Request, code: str) -> Response:
    require_login_claims(request)
    if request.method == "GET":
        return Response(_dto(_found(code)))
    if request.method == "PUT":
        return Response(update(code, _body(request)))
    delete(code)
    return Response(status=204)


@api_view(["POST", "DELETE", "GET"])
@permission_classes([AllowAny])
def param_interface_links(request: Request) -> Response:
    require_login_claims(request)
    if request.method == "POST":
        body = _body(request)
        require_non_blank(
            **{
                "inspectionParameterCode": body.get("inspectionParameterCode"),
                "paramInterfaceCode": body.get("paramInterfaceCode"),
            }
        )
        # 4 键契约：2 键定位（param+iface），reportName/inspectionStandard 可空作用域
        upsert_junction(
            InspectionParamInterfaceLinks,
            key_values={
                "inspection_parameter_code": body["inspectionParameterCode"],
                "param_interface_code": body["paramInterfaceCode"],
            },
            payload_values={
                "report_name_code": body.get("reportNameCode"),
                "inspection_standard_code": body.get("inspectionStandardCode"),
            },
        )
        return Response(status=204)
    if request.method == "DELETE":
        body = _body(request)
        unlink_junction(
            InspectionParamInterfaceLinks,
            key_values={
                "inspection_parameter_code": body.get("inspectionParameterCode"),
                "param_interface_code": body.get("paramInterfaceCode"),
            },
        )
        return Response(status=204)
    rows = list(InspectionParamInterfaceLinks.objects.all().order_by("updated_at"))
    p_code = _query(request, "inspectionParameterCode")
    i_code = _query(request, "paramInterfaceCode")
    if p_code:
        rows = [r for r in rows if r.inspection_parameter_code == p_code]
    if i_code:
        rows = [r for r in rows if r.param_interface_code == i_code]
    items = [
        clean_dto(
            {
                "inspectionParameterCode": r.inspection_parameter_code,
                "paramInterfaceCode": r.param_interface_code,
                "reportNameCode": r.report_name_code,
                "inspectionStandardCode": r.inspection_standard_code,
            }
        )
        for r in rows
    ]
    return Response({"items": items, "page": 1, "pageSize": len(items), "total": len(items)})
