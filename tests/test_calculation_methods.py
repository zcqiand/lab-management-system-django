"""T9 计算方法域 red-first：复合三键 CRUD 5 op（M06.F05.I01-I05）。

语义镜像 lab-go CalculationMethodService（V018/R6-1/R6-2 正典；平台级字典
无 tenant_id，复合主键 object × parameter × testing_standard × conditions）：
- list：三过滤（objectCode/parameterCode/standardCode）+ order
  (testing_standard_code, sort_order, object, parameter)（V018）；**裸数组**
  （无分页信封）
- create：双键任一缺失 400（'inspectionObjectCode and inspectionParameterCode
  are required'）；testingStandardCode 必填 400（R6-2 fail-fast）；撞三键
  400 禁 merge（V018——旧 JPA merge 语义已随变体族退役）；缺省
  algorithmType=manual / sortOrder=0
- GET/PUT：契约 2 键路径 = 族内按 testing_standard_code ASC 取首行（R6-1）；
  PUT PATCH 作用于首行，PK 列不可 patch，truthy/strict 双判定（truthy=值
  真值才写，strict=非 None 即写——sortOrder 可写 0）
- DELETE：删该 obj+param 整族，族空才 404（V018）
- reportNameCode/specimenCount 已随 2026-11-10 schema 重组摘列退役
- FK：双键+standard 列带 DB FK —— 测试自备父行（T3 同款真 API 造数 + 唯一 token）
"""

from __future__ import annotations

import base64
import json
import time
import uuid

import pytest
from rest_framework.test import APIClient

TOKEN = f"cm9{uuid.uuid4().hex[:8]}"


def bearer() -> str:
    payload = base64.urlsafe_b64encode(
        json.dumps({"sub": "alice", "tenant_id": "TENANT-001"}).encode()
    ).decode()
    return f"Bearer x.{payload}.y"


def client() -> APIClient:
    c = APIClient()
    c.credentials(HTTP_AUTHORIZATION=bearer())
    return c


def make_parents() -> tuple[str, str, str]:
    """自备 object/parameter/standard 父行（FK 列；reportNameCode 已摘列不再需要）。"""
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
            {"code": param, "name": f"{TOKEN} 参数"},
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


def cm_payload(obj: str, param: str, std: str, **overrides: object) -> dict:
    body = {
        "inspectionObjectCode": obj,
        "inspectionParameterCode": param,
        "testingStandardCode": std,
        "formula": "R = F/A",
    }
    body.update(overrides)
    return body


@pytest.mark.django_db
@pytest.mark.fn("M06.F05.I03")
def test_cm_create_required_dup_400_defaults() -> None:
    obj, param, std = make_parents()
    c = client()
    # testingStandardCode 必填 400（R6-2 fail-fast：库列 NN+PK+FK）
    r = c.post(
        "/api/calculation-methods",
        {"inspectionObjectCode": obj, "inspectionParameterCode": param},
        format="json",
    )
    assert r.status_code == 400, r.content
    assert "testingStandardCode 必填" in r.json()["message"]
    r = c.post("/api/calculation-methods", cm_payload(obj, param, std), format="json")
    assert r.status_code == 200, r.content
    body = r.json()
    assert body["inspectionObjectCode"] == obj
    assert body["testingStandardCode"] == std
    assert body["algorithmType"] == "manual"  # 缺省
    assert body["sortOrder"] == 0
    assert "specimenCount" not in body  # 2026-11-10 摘列退役
    assert "reportNameCode" not in body
    assert "conditions" not in body  # NULL → NON_NULL 剔键
    # 撞三键 400 禁 merge（V018）
    r = c.post(
        "/api/calculation-methods",
        cm_payload(obj, param, std, algorithmType="formula"),
        format="json",
    )
    assert r.status_code == 400, r.content
    assert "计算方法已存在" in r.json()["message"]
    # 同 obj+param 不同 standard → 族内第二行（200）
    std_b = f"GB-{TOKEN}-B"
    assert (
        c.post(
            "/api/inspection/standards", {"code": std_b, "name": "乙"}, format="json"
        ).status_code
        == 200
    )
    assert (
        c.post("/api/calculation-methods", cm_payload(obj, param, std_b), format="json").status_code
        == 200
    )
    # 双键任一缺失 400
    assert c.post("/api/calculation-methods", {}, format="json").status_code == 400
    assert (
        c.post("/api/calculation-methods", {"inspectionObjectCode": obj}, format="json").status_code
        == 400
    )


@pytest.mark.django_db
@pytest.mark.fn("M06.F05.I01")
def test_cm_list_triple_filter_order_bare_array() -> None:
    (
        obj,
        param,
        std,
    ) = make_parents()
    param_y = f"IP-{TOKEN}-Y"
    obj_b = f"OBJ-{TOKEN}-B"
    std_b, std_c = f"GB-{TOKEN}-B", f"GB-{TOKEN}-C"
    spc = f"SP-{TOKEN}"  # make_parents 造的同 token 专项
    c = client()
    assert (
        c.post(
            "/api/inspection/parameters",
            {"code": param_y, "name": "乙"},
            format="json",
        ).status_code
        == 200
    )
    assert (
        c.post(
            "/api/inspection/objects",
            {
                "code": obj_b,
                "inspectionSpecialtyCode": spc,
                "sourceProjectNo": "PJ-T9B",
                "sourceProjectName": f"{TOKEN} 乙工程项目",
                "name": "乙项目",
            },
            format="json",
        ).status_code
        == 200
    )
    assert (
        c.post(
            "/api/inspection/standards", {"code": std_b, "name": "乙标"}, format="json"
        ).status_code
        == 200
    )
    assert (
        c.post(
            "/api/inspection/standards", {"code": std_c, "name": "丙标"}, format="json"
        ).status_code
        == 200
    )
    assert (
        c.post(
            "/api/calculation-methods", cm_payload(obj, param, std_b, sortOrder=5), format="json"
        ).status_code
        == 200
    )
    assert (
        c.post(
            "/api/calculation-methods",
            cm_payload(obj, param_y, std_b, sortOrder=1),
            format="json",
        ).status_code
        == 200
    )
    assert (
        c.post("/api/calculation-methods", cm_payload(obj, param, std_c), format="json").status_code
        == 200
    )
    assert (
        c.post(
            "/api/calculation-methods", cm_payload(obj_b, param, std_b), format="json"
        ).status_code
        == 200
    )
    r = c.get("/api/calculation-methods", {"inspectionObjectCode": obj})
    assert r.status_code == 200
    items = r.json()
    assert isinstance(items, list)  # 裸数组，无分页信封
    # V018 order：(testing_standard_code, sort_order, object, parameter)
    assert [(i["testingStandardCode"], i["inspectionParameterCode"]) for i in items] == [
        (std_b, param_y),  # std_b 组 sort_order=1 在 5 前
        (std_b, param),
        (std_c, param),
    ]
    r = c.get(
        "/api/calculation-methods",
        {"inspectionObjectCode": obj, "inspectionParameterCode": param},
    )
    assert [i["testingStandardCode"] for i in r.json()] == [std_b, std_c]
    r = c.get(
        "/api/calculation-methods",
        {"inspectionObjectCode": obj, "testingStandardCode": std_c},
    )
    assert [i["inspectionParameterCode"] for i in r.json()] == [param]
    assert APIClient().get("/api/calculation-methods").status_code == 401


@pytest.mark.django_db
@pytest.mark.fn("M06.F05.I02")
@pytest.mark.fn("M06.F05.I04")
@pytest.mark.fn("M06.F05.I05")
def test_cm_get_update_truthy_strict_delete_family() -> None:
    obj, param, std = make_parents()
    std_b = f"GB-{TOKEN}-B"  # "GB-X" < "GB-X-B" → 族内首行恒 std
    c = client()
    assert (
        c.post(
            "/api/inspection/standards", {"code": std_b, "name": "乙标"}, format="json"
        ).status_code
        == 200
    )
    created = c.post("/api/calculation-methods", cm_payload(obj, param, std), format="json").json()
    assert (
        c.post(
            "/api/calculation-methods",
            cm_payload(obj, param, std_b, remark="second"),
            format="json",
        ).status_code
        == 200
    )
    path = f"/api/calculation-methods/{obj}/{param}"
    # R6-1：2 键 GET = 族内 testing_standard_code ASC 首行
    assert c.get(path).json()["testingStandardCode"] == std
    assert c.get(f"{path}-nope").status_code == 404
    time.sleep(0.01)
    # strict（非 None 即写）：sortOrder 可写 0；truthy（真值才写）：algorithmType "" 跳过
    r = c.put(
        path,
        {"sortOrder": 0, "algorithmType": "", "formula": "R = F×A", "roundingRule": "四舍五入"},
        format="json",
    )
    assert r.status_code == 200
    body = r.json()
    assert body["testingStandardCode"] == std  # PK 列不可 patch（作用于首行）
    assert body["sortOrder"] == 0
    assert body["algorithmType"] == "manual"  # truthy 空串跳过
    assert body["formula"] == "R = F×A"
    assert body["roundingRule"] == "四舍五入"
    assert body["updatedAt"] != created["createdAt"]
    # V018：DELETE 删 obj+param 整族，族空才 404
    assert c.delete(path).status_code == 204
    assert c.get(path).status_code == 404
    assert c.delete(path).status_code == 404
    r = c.get("/api/calculation-methods", {"inspectionObjectCode": obj})
    assert r.json() == []
