"""基础数据码表 16 端点 views —— rails app/services/catalog/catalog_service.rb 镜像
（lab-go CatalogService REQ-2026-004 Task 6 同源；Final review C-1 裁定保留）。

4 表（models=M04.F06 型号 / specs=F07 规格 / grades=F08 等级 / brands=F09 牌号）
同构，family 表驱动合并（fastapi _Family 同款）：

- **平台级全局共享**：2026-11-09 shared 六裁定摘 tenant_id 列（原 tenant 唯一
  索引自相矛盾、跨租户撞码互劫持）——list/create/update/delete 均不涉租户；
  契约 required tenantId 摘列后恒缺（渲染层 nil 键丢弃口径，go 同款）
- create = 裸 create（rails create! 同款）：撞全局 code PK → IntegrityError
  → 全局 handler 400 "constraint violation"（不 merge）；返回 200
- update = PATCH（None 跳过）+ updatedAt 刷新；delete 命中 204 / miss 404
- list 回显域分页：items 全量、page??1、pageSize??len、total=len，ORDER BY
  sort_order,code；keyword lower contains code/name + objectCode 等值过滤
- DTO 出口 NON_NULL：None 键缺席

鉴权：decode-only bearer（字典/码表域无租户收口——tenant_id claim 不参与数据面）。
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response

from authn.errors import BadRequestError
from entities.models import InspectionBrands, InspectionGrades, InspectionModels, InspectionSpecs
from inspection.helpers import get_or_404, keyword_hit, now_iso, require_login_claims


def _body(request: Request) -> dict[str, Any]:
    data = getattr(request, "data", None)
    return data if isinstance(data, dict) else {}


def _clean(d: dict[str, Any]) -> dict[str, Any]:
    """NON_NULL 出口镜像：None 键缺席（pydantic exclude_none 语义）。"""
    return {k: v for k, v in d.items() if v is not None}


def _int(value: Any) -> int | None:
    if value is None or isinstance(value, int):
        return value
    try:
        return int(str(value).strip())
    except ValueError:
        raise BadRequestError("invalid integer value") from None


def _query_int(request: Request, name: str) -> int | None:
    raw = request.GET.get(name)
    return None if raw is None else _int(raw)


def _dto(row: Any) -> dict[str, Any]:
    return _clean(
        {
            "code": row.code,
            "inspectionObjectCode": row.inspection_object_code,
            "name": row.name,
            "remark": row.remark,
            "sortOrder": row.sort_order,
            "createdAt": row.created_at,
            "updatedAt": row.updated_at,
        }
    )


@dataclass(frozen=True)
class _Family:
    """一个码表家族 = 实体 + 404 文案标签（springboot NSEE "Brand not found" 镜像）。"""

    entity: type[Any]
    label: str


_FAMILIES: dict[str, _Family] = {
    "brands": _Family(InspectionBrands, "Brand"),
    "grades": _Family(InspectionGrades, "Grade"),
    "models": _Family(InspectionModels, "Model"),
    "specs": _Family(InspectionSpecs, "Spec"),
}


def _list(fam: _Family, request: Request) -> Response:
    """全局共享（无 tenant 过滤）：objectCode/keyword 非空才过滤，ORDER BY
    sort_order,code；Page 包裹 page??1 / pageSize??len / total=len，
    items 恒全量（回显域，5.127③ 定稿表）。"""
    rows = sorted(fam.entity.objects.all(), key=lambda r: (r.sort_order, r.code))
    object_code = request.GET.get("inspectionObjectCode")
    if object_code:
        rows = [r for r in rows if r.inspection_object_code == object_code]
    keyword = request.GET.get("keyword")
    if keyword:
        rows = [r for r in rows if keyword_hit(keyword, r.code, r.name)]
    page = _query_int(request, "page")
    page_size = _query_int(request, "pageSize")
    items = [_dto(r) for r in rows]
    return Response(
        {
            "items": items,
            "page": page if page is not None else 1,
            "pageSize": page_size if page_size is not None else len(items),
            "total": len(items),
        }
    )


def _create(fam: _Family, request: Request) -> Response:
    """裸 create（rails create! 镜像）：撞全局 code PK IntegrityError →
    全局 handler 400 "constraint violation"（Final review C-1：不 merge）。"""
    body = _body(request)
    if not body.get("code") or not body.get("name"):
        raise BadRequestError("code and name are required")
    now = now_iso()
    sort_order = _int(body.get("sortOrder"))
    row = fam.entity.objects.create(
        code=body["code"],
        inspection_object_code=body.get("inspectionObjectCode"),
        name=body["name"],
        remark=body.get("remark"),
        sort_order=sort_order if sort_order is not None else 0,
        created_at=now,
        updated_at=now,
    )
    return Response(_dto(row), status=200)


def _update(fam: _Family, request: Request, code: str) -> Response:
    """applyUpdate 镜像：PATCH（None 跳过）+ updatedAt=now。"""
    row = get_or_404(fam.entity, code)
    body = _body(request)
    if body.get("inspectionObjectCode") is not None:
        row.inspection_object_code = body["inspectionObjectCode"]
    if body.get("name") is not None:
        row.name = body["name"]
    if body.get("remark") is not None:
        row.remark = body["remark"]
    sort_order = _int(body.get("sortOrder"))
    if sort_order is not None:
        row.sort_order = sort_order
    row.updated_at = now_iso()
    row.save()
    return Response(_dto(row), status=200)


def _delete(fam: _Family, code: str) -> Response:
    """Service delete 镜像：miss → 404；命中删除（204 由 view 收口）。"""
    get_or_404(fam.entity, code).delete()
    return Response(status=204)


def _make_dispatchers(name: str, fam: _Family) -> tuple[Callable[..., Any], Callable[..., Any]]:
    """一对 path 级 dispatcher（collection GET/POST + detail PUT/DELETE），
    DRF @api_view 405 语义保留：声明外方法仍 405。
    __name__ 先赋再装饰（django-stubs 把 @api_view 视作 AsView，装饰后无 __name__）。"""

    def collection(request: Request) -> Response:
        require_login_claims(request)
        if request.method == "POST":
            return _create(fam, request)
        return _list(fam, request)

    def detail(request: Request, code: str) -> Response:
        require_login_claims(request)
        if request.method == "DELETE":
            return _delete(fam, code)
        return _update(fam, request, code)

    collection.__name__ = f"catalog_{name}"
    detail.__name__ = f"catalog_{name}_detail"

    return (
        api_view(["GET", "POST"])(permission_classes([AllowAny])(collection)),
        api_view(["PUT", "DELETE"])(permission_classes([AllowAny])(detail)),
    )


catalog_brands, catalog_brand_detail = _make_dispatchers("brands", _FAMILIES["brands"])
catalog_grades, catalog_grade_detail = _make_dispatchers("grades", _FAMILIES["grades"])
catalog_models, catalog_model_detail = _make_dispatchers("models", _FAMILIES["models"])
catalog_specs, catalog_spec_detail = _make_dispatchers("specs", _FAMILIES["specs"])
