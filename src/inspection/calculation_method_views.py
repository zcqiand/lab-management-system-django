"""M06.F05 计算方法域 views + service —— lab-go CalculationMethodService 逐条
镜像（V018/R6-1/R6-2 正典；平台级字典无 tenant_id，变体族复合主键
object × parameter × testing_standard_code × conditions）。

- list：三过滤（objectCode/parameterCode/standardCode）+ order
  (testing_standard_code, sort_order, object, parameter)（V018）；裸数组
  （无分页信封）
- create：双键任一缺失 400；testingStandardCode 必填 400（R6-2 fail-fast：
  库列 NN+PK+FK）；撞三键 400 禁 merge（V018——旧 JPA merge 语义已随
  specimen_count/report_name_code 摘列 + 变体族三键退役）；缺省
  algorithmType=manual / sortOrder=0
- GET/PUT：契约 2 键路径 = 族内按 testing_standard_code ASC 取首行（R6-1）；
  PUT PATCH 作用于首行，PK 列不可 patch，truthy/strict 双判定（truthy=值真值
  才写，strict=非 None 即写——sortOrder 可写 0）；updated_at 恒刷
- DELETE：删该 obj+param 整族，族空才 404（V018）
- reportNameCode/specimenCount 已随 2026-11-10 schema 重组摘列退役
"""

from __future__ import annotations

from typing import Any

from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response

from authn.errors import BadRequestError, NotFoundError
from entities.models import InspectionCalculationMethods
from inspection.helpers import now_iso, require_login_claims
from receipts.service import clean_dto

# 镜像 go UpdateCalcMethod 的字段判定：
# truthy —— 值真值才写（字符串列）；strict —— 非 None 即写（数值列，可写 0）
UPDATE_FIELDS: dict[str, tuple[str, str]] = {
    "algorithmType": ("algorithm_type", "truthy"),
    "sortOrder": ("sort_order", "strict"),
    "formula": ("formula", "truthy"),
    "conditions": ("conditions", "truthy"),
    "roundingRule": ("rounding_rule", "truthy"),
    "remark": ("remark", "truthy"),
}


def _body(request: Request) -> dict[str, Any]:
    data = getattr(request, "data", None)
    return data if isinstance(data, dict) else {}


def _query(request: Request, name: str) -> str | None:
    value = request.GET.get(name)
    return value if value else None


def _dto(row: InspectionCalculationMethods) -> dict[str, Any]:
    result = clean_dto(
        {
            "inspectionObjectCode": row.inspection_object_code,
            "inspectionParameterCode": row.inspection_parameter_code,
            "testingStandardCode": row.testing_standard_code,
            "algorithmType": row.algorithm_type,
            "formula": row.formula,
            "conditions": row.conditions,
            "roundingRule": row.rounding_rule,
            "remark": row.remark,
            "sortOrder": row.sort_order,
            "createdAt": row.created_at,
            "updatedAt": row.updated_at,
        }
    )
    assert isinstance(result, dict)
    return result


# ---------------------------------------------------------------------------
# service
# ---------------------------------------------------------------------------


def _first_row(object_code: str, parameter_code: str) -> InspectionCalculationMethods:
    """契约 2 键路径：族内 testing_standard_code ASC 首行（族空 → 404，R6-1）。"""
    row = (
        InspectionCalculationMethods.objects.filter(
            inspection_object_code=object_code, inspection_parameter_code=parameter_code
        )
        .order_by("testing_standard_code")
        .first()
    )
    if row is None:
        raise NotFoundError(f"CalculationMethod not found: {object_code}/{parameter_code}")
    return row


def list_items(
    object_code: str | None, parameter_code: str | None, standard_code: str | None
) -> list[dict[str, Any]]:
    rows = list(
        InspectionCalculationMethods.objects.all().order_by(
            "testing_standard_code",
            "sort_order",
            "inspection_object_code",
            "inspection_parameter_code",
        )
    )
    if object_code:
        rows = [r for r in rows if r.inspection_object_code == object_code]
    if parameter_code:
        rows = [r for r in rows if r.inspection_parameter_code == parameter_code]
    if standard_code:
        rows = [r for r in rows if r.testing_standard_code == standard_code]
    return [_dto(r) for r in rows]


def create(body: dict[str, Any]) -> dict[str, Any]:
    object_code = body.get("inspectionObjectCode")
    parameter_code = body.get("inspectionParameterCode")
    if object_code is None or parameter_code is None:
        raise BadRequestError("inspectionObjectCode and inspectionParameterCode are required")
    standard_code = body.get("testingStandardCode")
    if not standard_code or not str(standard_code).strip():
        # R6-2：库列 NN+PK+FK 三重约束，缺 standard 无法落库——400 指名（fail-fast）
        raise BadRequestError("testingStandardCode 必填（库列非空且为主键成员）")
    if InspectionCalculationMethods.objects.filter(
        inspection_object_code=object_code,
        inspection_parameter_code=parameter_code,
        testing_standard_code=standard_code,
    ).exists():
        raise BadRequestError("计算方法已存在（object+parameter+standard）")
    now = now_iso()
    row = InspectionCalculationMethods.objects.create(
        inspection_object_code=object_code,
        inspection_parameter_code=parameter_code,
        testing_standard_code=standard_code,
        algorithm_type=body.get("algorithmType") or "manual",
        formula=body.get("formula"),
        conditions=body.get("conditions"),
        rounding_rule=body.get("roundingRule"),
        remark=body.get("remark"),
        sort_order=int(body["sortOrder"]) if body.get("sortOrder") is not None else 0,
        created_at=now,
        updated_at=now,
    )
    return _dto(row)


def update(object_code: str, parameter_code: str, body: dict[str, Any]) -> dict[str, Any]:
    row = _first_row(object_code, parameter_code)
    values: dict[str, Any] = {}
    for json_key, (column, mode) in UPDATE_FIELDS.items():
        value = body.get(json_key)
        # truthy——值真值才写（字符串列）；strict——非 None 即写（数值列可写 0）
        if (mode == "truthy" and value) or (mode == "strict" and value is not None):
            values[column] = value
    now = now_iso()
    # 复合 PK 表禁 row.save()（Django legacy 多 primary_key=True 只认首列作
    # Meta.pk，UPDATE WHERE 只按首列误伤兄弟行——T9 实锤），改走 queryset.update
    # （WHERE 全 PK 成员）；禁 refresh_from_db（Meta.pk=首列 → get(pk) 拉回全族
    # → MultipleObjectsReturned）——内存回填后走 _dto
    InspectionCalculationMethods.objects.filter(
        inspection_object_code=row.inspection_object_code,
        inspection_parameter_code=row.inspection_parameter_code,
        testing_standard_code=row.testing_standard_code,
        conditions=row.conditions,
    ).update(**values, updated_at=now)
    for column, val in values.items():
        setattr(row, column, val)
    row.updated_at = now
    return _dto(row)


def delete(object_code: str, parameter_code: str) -> None:
    key = {"inspection_object_code": object_code, "inspection_parameter_code": parameter_code}
    if not InspectionCalculationMethods.objects.filter(**key).delete()[0]:
        raise NotFoundError(f"CalculationMethod not found: {object_code}/{parameter_code}")


# ---------------------------------------------------------------------------
# views
# ---------------------------------------------------------------------------


@api_view(["GET", "POST"])
@permission_classes([AllowAny])
def calculation_methods(request: Request) -> Response:
    require_login_claims(request)
    if request.method == "POST":
        return Response(create(_body(request)), status=200)
    items = list_items(
        _query(request, "inspectionObjectCode"),
        _query(request, "inspectionParameterCode"),
        _query(request, "testingStandardCode"),
    )
    return Response(items)


@api_view(["GET", "PUT", "DELETE"])
@permission_classes([AllowAny])
def calculation_method_detail(
    request: Request, inspection_object_code: str, inspection_parameter_code: str
) -> Response:
    require_login_claims(request)
    if request.method == "GET":
        return Response(_dto(_first_row(inspection_object_code, inspection_parameter_code)))
    if request.method == "PUT":
        return Response(update(inspection_object_code, inspection_parameter_code, _body(request)))
    delete(inspection_object_code, inspection_parameter_code)
    return Response(status=204)
