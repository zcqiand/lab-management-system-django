"""T9 技术要求域 red-first：复合三键 CRUD 5 op（M06.F06.I01-I05）。

语义镜像 rails TechnicalRequirementService / TechnicalRequirementFields
（lab-springboot 镜像；2026-11-09 人裁 tech_req 归全局共享无租户列，
V020 变体列 brand/model/spec/grade/sieve '' 哨兵进 9 列 PK，三键 API=
精确命中变体族 '' 行）：
- list：4 过滤（object/parameter/standard/verificationStatus），全局无租户收口；
  order (sort_order, object, parameter, standard)；**裸数组**（无分页信封）
- create：三键任一缺失 400（'inspectionObjectCode/inspectionParameterCode/
  judgmentStandardCode are required'）；**create=JPA merge**（同 8 键覆盖
  整行含 createdAt）；枚举缺省 valueType=numeric / comparison=≥ /
  judgmentMode=manual / verificationStatus=draft（`body[k] || default`）；
  NULLABLE 10 键直透；sortOrder 默认 0
- update：全字段跳 None；updated_at 恒刷；delete miss→404
- 全局共享：任意认证 token 同行可见（无租户隔离面）
- DTO：NON_NULL 递归剔 None 键
- FK：三键列全带 DB FK —— 测试自备父字典行（T3 同款真 API 造数 + 唯一 token）
"""

from __future__ import annotations

import base64
import json
import time
import uuid

import pytest
from rest_framework.test import APIClient

TOKEN = f"tr9{uuid.uuid4().hex[:8]}"


def bearer(tenant: str = "TENANT-001") -> str:
    payload = base64.urlsafe_b64encode(
        json.dumps({"sub": "alice", "tenant_id": tenant}).encode()
    ).decode()
    return f"Bearer x.{payload}.y"


def client(tenant: str = "TENANT-001") -> APIClient:
    c = APIClient()
    c.credentials(HTTP_AUTHORIZATION=bearer(tenant))
    return c


def make_parents() -> tuple[str, str, str]:
    """自备 object/parameter/standard 父行（三键列全带 DB FK）。"""
    c = client()
    obj, param, std = f"OBJ-{TOKEN}", f"IP-{TOKEN}", f"GB-{TOKEN}"
    spc = f"SP-{TOKEN}"
    assert (
        c.post(
            "/api/inspection/specialties",
            {"code": spc, "officialNo": "OF-T9", "name": f"{TOKEN} 专项"},
            format="json",
        ).status_code
        == 200
    )
    assert (
        c.post(
            "/api/inspection/objects",
            {
                "code": obj,
                "inspectionSpecialtyCode": spc,
                "sourceProjectNo": "PJ-T9",
                "sourceProjectName": f"{TOKEN} 工程项目",
                "name": f"{TOKEN} 项目",
            },
            format="json",
        ).status_code
        == 200
    )
    assert (
        c.post(
            "/api/inspection/parameters",
            {"code": param, "name": f"{TOKEN} 参数", "rawName": "raw", "canonicalName": "canon"},
            format="json",
        ).status_code
        == 200
    )
    assert (
        c.post(
            "/api/inspection/standards", {"code": std, "name": f"{TOKEN} 标准"}, format="json"
        ).status_code
        == 200
    )
    return obj, param, std


def tr_payload(obj: str, param: str, std: str, **overrides: object) -> dict:
    # conditions 不进默认载荷：0016 起入 PK 变体族，缺省=族行（''）才可经三键 API 命中
    body = {
        "inspectionObjectCode": obj,
        "inspectionParameterCode": param,
        "judgmentStandardCode": std,
        "targetValue": "25.0",
        "unit": "MPa",
    }
    body.update(overrides)
    return body


@pytest.mark.django_db
@pytest.mark.fn("M06.F06.I03")
def test_tr_create_required_defaults_merge() -> None:
    obj, param, std = make_parents()
    c = client()
    r = c.post("/api/technical-requirements", tr_payload(obj, param, std), format="json")
    assert r.status_code == 200, r.content
    body = r.json()
    assert body["inspectionObjectCode"] == obj
    assert "tenantId" not in body  # 2026-11-09 人裁：tech_req 全局共享无租户列
    assert body["valueType"] == "numeric"  # 枚举缺省
    assert body["comparison"] == "≥"
    assert body["judgmentMode"] == "manual"
    assert body["verificationStatus"] == "draft"
    assert body["sortOrder"] == 0
    assert body["targetValue"] == "25.0"
    assert body["conditions"] == ""  # 0016：PK 第 4 键 nil 归一 ''（族行）
    assert "minValue" not in body  # NULLABLE 直透 None → NON_NULL 剔键
    first_created = body["createdAt"]
    # merge：同三键命中族行（六变体全 ''）→ 覆盖非 PK 载荷（enum/nullable 刷新）
    time.sleep(0.01)
    r = c.post(
        "/api/technical-requirements",
        tr_payload(
            obj,
            param,
            std,
            valueType="string",
            verificationStatus="reviewed",
            conditions=None,
            targetValue=None,
            unit=None,
        ),
        format="json",
    )
    assert r.status_code == 200
    body2 = r.json()
    assert body2["valueType"] == "string"
    assert body2["verificationStatus"] == "reviewed"
    assert body2["conditions"] == ""  # 族键归一 '' 不动
    assert "targetValue" not in body2  # merge 覆盖 None → 键缺席
    assert body2["createdAt"] != first_created  # merge 恒刷 createdAt
    # 三键任一缺失 400
    assert c.post("/api/technical-requirements", {}, format="json").status_code == 400
    assert (
        c.post(
            "/api/technical-requirements",
            {"inspectionObjectCode": obj},
            format="json",
        ).status_code
        == 400
    )


@pytest.mark.django_db
@pytest.mark.fn("M06.F06.I01")
def test_tr_list_filters_order_bare_array() -> None:
    obj, param, std = make_parents()
    std_b, std_c = f"GB-{TOKEN}-B", f"GB-{TOKEN}-C"
    c = client()
    assert (
        c.post(
            "/api/inspection/standards", {"code": std_b, "name": "乙"}, format="json"
        ).status_code
        == 200
    )
    assert (
        c.post(
            "/api/inspection/standards", {"code": std_c, "name": "丙"}, format="json"
        ).status_code
        == 200
    )
    assert (
        c.post(
            "/api/technical-requirements",
            tr_payload(obj, param, std, sortOrder=5),
            format="json",
        ).status_code
        == 200
    )
    assert (
        c.post(
            "/api/technical-requirements",
            tr_payload(obj, param, std_b, sortOrder=1),
            format="json",
        ).status_code
        == 200
    )
    assert (
        c.post(
            "/api/technical-requirements",
            tr_payload(obj, param, std_c, verificationStatus="reviewed"),
            format="json",
        ).status_code
        == 200
    )
    r = c.get("/api/technical-requirements", {"inspectionObjectCode": obj})
    assert r.status_code == 200
    items = r.json()
    assert isinstance(items, list)  # 裸数组，无分页信封
    assert [i["judgmentStandardCode"] for i in items] == [std_c, std_b, std]  # sort_order, std
    r = c.get(
        "/api/technical-requirements",
        {"inspectionObjectCode": obj, "judgmentStandardCode": std_b},
    )
    assert [i["judgmentStandardCode"] for i in r.json()] == [std_b]
    r = c.get("/api/technical-requirements", {"inspectionParameterCode": param})
    assert len(r.json()) == 3
    r = c.get(
        "/api/technical-requirements",
        {"inspectionObjectCode": obj, "verificationStatus": "reviewed"},
    )
    assert [i["judgmentStandardCode"] for i in r.json()] == [std_c]
    assert APIClient().get("/api/technical-requirements").status_code == 401


@pytest.mark.django_db
@pytest.mark.fn("M06.F06.I02")
@pytest.mark.fn("M06.F06.I04")
@pytest.mark.fn("M06.F06.I05")
def test_tr_get_update_delete_tenant_isolation() -> None:
    obj, param, std = make_parents()
    c = client()
    created = c.post(
        "/api/technical-requirements", tr_payload(obj, param, std), format="json"
    ).json()
    path = f"/api/technical-requirements/{obj}/{param}/{std}"
    assert c.get(path).json()["targetValue"] == "25.0"
    assert c.get(f"{path}-nope").status_code == 404  # 不存在组合 → 404
    time.sleep(0.01)
    r = c.put(path, {"verificationStatus": "verified", "targetValue": "26.5"}, format="json")
    assert r.status_code == 200
    body = r.json()
    assert body["verificationStatus"] == "verified"
    assert body["targetValue"] == "26.5"
    assert body["conditions"] == ""  # 族键不可经 PUT patch（0016 PK 成员）
    assert body["updatedAt"] != created["createdAt"]
    # 全局共享：他人 token 同行可见（无租户隔离面，2026-11-09 人裁）
    assert client("TENANT-002").get(path).json()["targetValue"] == "26.5"
    assert c.delete(path).status_code == 204
    assert c.get(path).status_code == 404
    assert c.delete(path).status_code == 404


@pytest.mark.django_db
@pytest.mark.fn("M06.F06.I03")
def test_tr_create_bad_fk_400_constraint_violation() -> None:
    """Final review I-1 修复红测试：FK 引用不存在 → 400 constraint violation
    （rails application_controller InvalidForeignKey rescue 全局镜像；
    修复前 IntegrityError 落 DRF 默认 handler → 500 INTERNAL_ERROR）。"""
    obj, param, _std = make_parents()
    c = client()
    r = c.post(
        "/api/technical-requirements",
        tr_payload(obj, param, "NO-SUCH-STD"),
        format="json",
    )
    assert r.status_code == 400, r.content
    body = r.json()
    assert body["code"] == "BAD_REQUEST"
    assert "constraint violation" in body["message"]
