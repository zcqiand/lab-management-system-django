"""M06.F06 技术要求域 views + service —— rails TechnicalRequirementService /
TechnicalRequirementFields 逐条镜像（平台级编目无租户列——2026-11-09 人裁
tech_req 归全局共享，nextjs R6-3 同语义：认证但不过滤；复合主键
object × parameter × standard）。

- list：4 过滤（object/parameter/standard/verificationStatus）；order
  (sort_order, object, parameter, standard)；裸数组（无分页信封）
- V020 + 0016（go 正典）：六变体列 conditions/brand/model/spec/grade/sieve
  NOT NULL DEFAULT ''（'' 哨兵=不限维度；0016 起 conditions 升第 4 PK 键入族）
  = 9 列复合 PK；三键 API=精确命中变体族 '' 行；create 六变体 nil 归一 ''
  （写 NULL 即 23502 → 500）
- create：三键任一缺失 400；**create=JPA merge**（go CreateTechReq 同款——
  merge 命中判定=三键+六变体全 '' 的族行；命中 → 覆盖非 PK 载荷含 createdAt，
  未命中 → 裸 insert 可落非 '' 变体行）；枚举缺省 valueType=numeric /
  comparison=≥ / judgmentMode=manual / verificationStatus=draft
  （`body[k] || default`）；NULLABLE 9 键直透；sortOrder 默认 0
- update：全字段跳 None（mapper `!= null` 镜像）；updated_at 恒刷
- delete miss→404；隔离：他人租户行 miss → 404 境外不可见
- DTO：NON_NULL 递归剔 None（clean_dto）
"""

from __future__ import annotations

from typing import Any

from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response

from authn.errors import BadRequestError, NotFoundError
from entities.models import InspectionTechnicalRequirements
from inspection.helpers import (
    now_iso,
    require_login_claims,
)
from receipts.service import clean_dto

ENUM_DEFAULTS = {
    "valueType": "numeric",
    "comparison": "≥",
    "judgmentMode": "manual",
    "verificationStatus": "draft",
}

# 无缺省、直透 body 的可空列（rails NULLABLE 键；conditions 已随 0016 出列进
# VARIANTS——PK 成员 nil 归一 '' 不可 NULL）
NULLABLE = (
    "minValue",
    "maxValue",
    "targetValue",
    "expression",
    "unit",
    "clause",
    "sourcePage",
    "sourceHash",
    "remark",
)

# V020+0016 变体列：NOT NULL DEFAULT ''（'' 哨兵=不限维度；conditions 第 4 键
# 在族）——create 归一 ''，三键读写/delete 全走 9 键族行（六变体全 ''）
VARIANTS = ("conditions", "brand", "model", "spec", "grade", "sieve")

# mapper applyUpdate 全字段跳 None（含三键外的全部可变列）
UPDATE_FIELDS = ENUM_DEFAULTS.keys() | NULLABLE | {"sortOrder"}


def _camel_to_attr(name: str) -> str:
    out = []
    for i, ch in enumerate(name):
        if ch.isupper() and i > 0:
            out.append("_")
        out.append(ch.lower())
    return "".join(out)


def _body(request: Request) -> dict[str, Any]:
    data = getattr(request, "data", None)
    return data if isinstance(data, dict) else {}


def _query(request: Request, name: str) -> str | None:
    value = request.GET.get(name)
    return value if value else None


def _dto(row: InspectionTechnicalRequirements) -> dict[str, Any]:
    result = clean_dto(
        {
            "inspectionObjectCode": row.inspection_object_code,
            "inspectionParameterCode": row.inspection_parameter_code,
            "judgmentStandardCode": row.judgment_standard_code,
            "conditions": row.conditions,
            "valueType": row.value_type,
            "minValue": row.min_value,
            "maxValue": row.max_value,
            "targetValue": row.target_value,
            "expression": row.expression,
            "unit": row.unit,
            "comparison": row.comparison,
            "judgmentMode": row.judgment_mode,
            "verificationStatus": row.verification_status,
            "clause": row.clause,
            "sourcePage": row.source_page,
            "sourceHash": row.source_hash,
            "brand": row.brand,
            "model": row.model,
            "grade": row.grade,
            "spec": row.spec,
            "sieve": row.sieve,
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


def _pk_key(object_code: str, parameter_code: str, standard_code: str) -> dict[str, str]:
    """9 键定位 dict：三键 + 六变体全 ''（三键 API=精确命中变体族 '' 行，
    V020+0016——go techReqVariantWhere 同款）。"""
    return {
        "inspection_object_code": object_code,
        "inspection_parameter_code": parameter_code,
        "judgment_standard_code": standard_code,
        **{f: "" for f in VARIANTS},
    }


def _found(
    object_code: str, parameter_code: str, standard_code: str
) -> InspectionTechnicalRequirements:
    row = InspectionTechnicalRequirements.objects.filter(
        **_pk_key(object_code, parameter_code, standard_code)
    ).first()
    if row is None:
        raise NotFoundError(
            f"TechnicalRequirement not found: {object_code}/{parameter_code}/{standard_code}"
        )
    return row


def list_items(
    object_code: str | None,
    parameter_code: str | None,
    standard_code: str | None,
    status: str | None,
) -> list[dict[str, Any]]:
    rows = list(
        InspectionTechnicalRequirements.objects.order_by(
            "sort_order",
            "inspection_object_code",
            "inspection_parameter_code",
            "judgment_standard_code",
            # V020：变体族稳定序（'' 空行排前，spring ThenBy 镜像）
            "brand",
            "model",
            "spec",
            "grade",
            "sieve",
        )
    )
    if object_code:
        rows = [r for r in rows if r.inspection_object_code == object_code]
    if parameter_code:
        rows = [r for r in rows if r.inspection_parameter_code == parameter_code]
    if standard_code:
        rows = [r for r in rows if r.judgment_standard_code == standard_code]
    if status:
        rows = [r for r in rows if r.verification_status == status]
    return [_dto(r) for r in rows]


def create(body: dict[str, Any]) -> dict[str, Any]:
    object_code = body.get("inspectionObjectCode")
    parameter_code = body.get("inspectionParameterCode")
    standard_code = body.get("judgmentStandardCode")
    if object_code is None or parameter_code is None or standard_code is None:
        raise BadRequestError(
            "inspectionObjectCode/inspectionParameterCode/judgmentStandardCode are required"
        )
    now = now_iso()
    values: dict[str, Any] = {}
    for field, default in ENUM_DEFAULTS.items():
        values[_camel_to_attr(field)] = body.get(field) or default  # `body[k] || default` 镜像
    for field in NULLABLE:
        values[_camel_to_attr(field)] = body.get(field)
    values["sort_order"] = body.get("sortOrder") or 0
    values["created_at"] = now
    values["updated_at"] = now
    # JPA merge 镜像（go CreateTechReq 同款）：merge 命中判定=三键+六变体全 ''
    # 的族行；命中 → 覆盖非 PK 载荷（含 createdAt）；未命中 → 裸 insert（body
    # 变体可落非 '' 行）。复合 PK 表禁 row.save()（Django legacy 多 primary_key
    # =True 只认首列作 Meta.pk，UPDATE WHERE 只按首列误伤兄弟行——T9 实锤），
    # 改走 queryset.update（WHERE 全 9 键族行）。merge 载荷不含 PK 成员（六变体
    # 族键不可经 create-merge 改写—— 族键写 NULL/移键即撞 9 列 PK）
    family = _pk_key(object_code, parameter_code, standard_code)
    variants = {_camel_to_attr(f): body.get(f) or "" for f in VARIANTS}
    if InspectionTechnicalRequirements.objects.filter(**family).exists():
        InspectionTechnicalRequirements.objects.filter(**family).update(**values)
    else:
        InspectionTechnicalRequirements.objects.create(**{**family, **variants}, **values)
    return _dto(InspectionTechnicalRequirements.objects.get(**family))


def update(
    object_code: str, parameter_code: str, standard_code: str, body: dict[str, Any]
) -> dict[str, Any]:
    key = _pk_key(object_code, parameter_code, standard_code)
    values = {
        _camel_to_attr(field): value
        for field in UPDATE_FIELDS
        if (value := body.get(field)) is not None
    }
    values["updated_at"] = now_iso()
    if not InspectionTechnicalRequirements.objects.filter(**key).update(**values):
        raise NotFoundError(
            f"TechnicalRequirement not found: {object_code}/{parameter_code}/{standard_code}"
        )
    return _dto(InspectionTechnicalRequirements.objects.get(**key))


def delete(object_code: str, parameter_code: str, standard_code: str) -> None:
    key = _pk_key(object_code, parameter_code, standard_code)
    if not InspectionTechnicalRequirements.objects.filter(**key).delete()[0]:
        raise NotFoundError(
            f"TechnicalRequirement not found: {object_code}/{parameter_code}/{standard_code}"
        )


# ---------------------------------------------------------------------------
# views
# ---------------------------------------------------------------------------


@api_view(["GET", "POST"])
@permission_classes([AllowAny])
def technical_requirements(request: Request) -> Response:
    require_login_claims(request)
    if request.method == "POST":
        return Response(create(_body(request)), status=200)
    items = list_items(
        _query(request, "inspectionObjectCode"),
        _query(request, "inspectionParameterCode"),
        _query(request, "judgmentStandardCode"),
        _query(request, "verificationStatus"),
    )
    return Response(items)


@api_view(["GET", "PUT", "DELETE"])
@permission_classes([AllowAny])
def technical_requirement_detail(
    request: Request,
    inspection_object_code: str,
    inspection_parameter_code: str,
    judgment_standard_code: str,
) -> Response:
    require_login_claims(request)
    if request.method == "GET":
        return Response(
            _dto(
                _found(
                    inspection_object_code,
                    inspection_parameter_code,
                    judgment_standard_code,
                )
            )
        )
    if request.method == "PUT":
        return Response(
            update(
                inspection_object_code,
                inspection_parameter_code,
                judgment_standard_code,
                _body(request),
            )
        )
    delete(inspection_object_code, inspection_parameter_code, judgment_standard_code)
    return Response(status=204)
