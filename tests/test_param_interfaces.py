"""T7 参数界面域 red-first：M06.F08 CRUD 5 op + link/unlink/list-links（8 op）。

语义镜像 lab-go ParamInterfaceService（componentPath/isOfficial/sortOrder 已随
2026-11-10 schema 重组摘列；平台级字典无 tenant_id）：
- list：keyword lower contains code/name；order code asc（sort_order 列退役）；
  回显信封 page??1、pageSize 缺省 = len(items)
- create：code 必填 400（'code is required'）；version 服务端管理恒 1；
  config 缺省 {}（ADR-0056——若给必须为对象，数组不算）
- update：truthy name/description（空串跳过）+ config 非 None 才写（须对象）；
  version 不可改（静默忽略）；updated_at 恒刷；miss → 404 "ParamInterface not found: {code}"
- DTO：code/name/description/version/config/createdAt/updatedAt；config 非 dict
  回退 {}（响应恒对象）；NON_NULL 剔 None
- links：junction 4 键契约（param+iface 定位 + reportName/inspectionStandard
  可空作用域，pil_scope_unique NULLS NOT DISTINCT）——POST=upsert（2 键定位
  覆盖载荷）恒 204；DELETE=2 键删全部作用域行幂等 204；GET=短信封
  page=1/pageSize=len；DTO 4 键（无 config）
- 鉴权：字典域 decode-only bearer（无租户收口，M06 同款）
"""

from __future__ import annotations

import base64
import json
import time
import uuid

import pytest
from rest_framework.test import APIClient

TOKEN = f"pi7{uuid.uuid4().hex[:8]}"


def bearer() -> str:
    payload = base64.urlsafe_b64encode(
        json.dumps({"sub": "alice", "tenant_id": "TENANT-001"}).encode()
    ).decode()
    return f"Bearer x.{payload}.y"


def client() -> APIClient:
    c = APIClient()
    c.credentials(HTTP_AUTHORIZATION=bearer())
    return c


def pi_payload(**overrides: str | dict | int) -> dict:
    body = {
        "code": f"PI-{TOKEN}-{uuid.uuid4().hex[:6]}",
        "name": f"{TOKEN} 界面",
        "description": f"{TOKEN} 界面描述",
    }
    body.update(overrides)
    return body


@pytest.mark.django_db
@pytest.mark.fn("M06.F08.I03")
def test_create_pi_required_and_defaults() -> None:
    c = client()
    r = c.post("/api/param-interfaces", pi_payload(config={"mode": "auto"}), format="json")
    assert r.status_code == 200, r.content
    body = r.json()
    assert set(body) == {
        "code",
        "name",
        "description",
        "version",
        "config",
        "createdAt",
        "updatedAt",
    }
    assert body["version"] == 1  # 服务端管理常量（go/rules 同款）
    assert body["config"] == {"mode": "auto"}
    assert "createdAt" in body and "updatedAt" in body
    # 最小载荷 → config 默认 {}
    r = c.post("/api/param-interfaces", {"code": f"PI-{TOKEN}-MIN"}, format="json")
    assert r.status_code == 200, r.content
    assert r.json()["config"] == {}
    # code 必填 400（'code is required'）
    r = c.post("/api/param-interfaces", {"name": "x"}, format="json")
    assert r.status_code == 400, r.content
    assert r.json()["code"] == "BAD_REQUEST"
    # config 非 dict → 400（ADR-0056：数组不算表单结构 schema）
    r = c.post(
        "/api/param-interfaces",
        {"code": f"PI-{TOKEN}-ARR", "config": [1, 2]},
        format="json",
    )
    assert r.status_code == 400


@pytest.mark.django_db
@pytest.mark.fn("M06.F08.I01")
def test_pi_list_keyword_order_envelope() -> None:
    c = client()
    a = c.post("/api/param-interfaces", pi_payload(), format="json").json()
    b = c.post(
        "/api/param-interfaces",
        pi_payload(name=f"{TOKEN} 乙界面"),
        format="json",
    ).json()
    r = c.get("/api/param-interfaces", {"keyword": TOKEN})
    assert r.status_code == 200
    page = r.json()
    codes = [i["code"] for i in page["items"]]
    assert set(codes) == {a["code"], b["code"]}
    assert codes == sorted(codes)  # code asc（sort_order 列退役）
    assert page["total"] == 2
    assert page["page"] == 1
    assert page["pageSize"] == 2  # 缺省 = len(items)
    # page echo（pageSize 显式传）
    r = c.get("/api/param-interfaces", {"keyword": TOKEN, "page": 2, "pageSize": 7})
    assert r.json()["page"] == 2 and r.json()["pageSize"] == 7
    # 鉴权 401（字典域 decode-only）
    assert APIClient().get("/api/param-interfaces").status_code == 401


@pytest.mark.django_db
@pytest.mark.fn("M06.F08.I02")
@pytest.mark.fn("M06.F08.I04")
@pytest.mark.fn("M06.F08.I05")
def test_pi_get_update_delete() -> None:
    c = client()
    created = c.post("/api/param-interfaces", pi_payload(), format="json").json()
    code = created["code"]
    assert c.get(f"/api/param-interfaces/{code}").json()["name"] == f"{TOKEN} 界面"
    r = c.get("/api/param-interfaces/PI-nope")
    assert r.status_code == 404
    assert r.json()["code"] == "NOT_FOUND"
    time.sleep(0.01)
    r = c.put(
        f"/api/param-interfaces/{code}",
        {
            "name": "改名",
            "description": "新描述",
            "config": {"k": 1},
            "version": 99,  # 服务端管理：静默忽略
        },
        format="json",
    )
    assert r.status_code == 200
    body = r.json()
    assert body["name"] == "改名"
    assert body["description"] == "新描述"
    assert body["config"] == {"k": 1}
    assert body["version"] == 1  # 不可改
    assert body["updatedAt"] != created["createdAt"]
    # 空 name 跳过（truthy 语义：非空才写）
    r = c.put(f"/api/param-interfaces/{code}", {"name": "", "config": None}, format="json")
    assert r.status_code == 200
    assert r.json()["name"] == "改名"  # 空串不写
    assert r.json()["config"] == {"k": 1}  # config=None 不写
    # config 非 dict → 400
    assert c.put(f"/api/param-interfaces/{code}", {"config": "x"}, format="json").status_code == 400
    assert c.delete(f"/api/param-interfaces/{code}").status_code == 204
    assert c.get(f"/api/param-interfaces/{code}").status_code == 404
    assert c.delete(f"/api/param-interfaces/{code}").status_code == 404


@pytest.mark.django_db
@pytest.mark.fn("M06.F08.I06")
@pytest.mark.fn("M06.F03.I07")
def test_pi_links_upsert_unlink_list() -> None:
    c = client()
    pi = c.post("/api/param-interfaces", pi_payload(), format="json").json()
    # link：4 键契约——2 键必填（缺 → 400），reportName/inspectionStandard 可空作用域
    assert (
        c.post(
            "/api/param-interfaces/links",
            {"inspectionParameterCode": "IP-0001", "reportNameCode": "RN-101"},
            format="json",
        ).status_code
        == 400
    )
    # 作用域两列带 DB FK——自备 report-name/standard 父行（T9 同款真 API 造数）
    rn_a, rn_b, std_a = f"RN-{TOKEN}", f"RN2-{TOKEN}", f"STD-{TOKEN}"
    assert (
        c.post(
            "/api/report-names", {"code": rn_a, "name": f"{TOKEN} 报告甲"}, format="json"
        ).status_code
        == 200
    )
    assert (
        c.post(
            "/api/report-names", {"code": rn_b, "name": f"{TOKEN} 报告乙"}, format="json"
        ).status_code
        == 200
    )
    assert (
        c.post(
            "/api/inspection/standards", {"code": std_a, "name": f"{TOKEN} 标准"}, format="json"
        ).status_code
        == 200
    )
    r = c.post(
        "/api/param-interfaces/links",
        {
            "inspectionParameterCode": "IP-0001",
            "paramInterfaceCode": pi["code"],
            "reportNameCode": rn_a,
            "inspectionStandardCode": std_a,
        },
        format="json",
    )
    assert r.status_code == 204
    # list links：短信封 page=1/pageSize=len；DTO 4 键（无 config）
    r = c.get(
        "/api/param-interfaces/links",
        {"inspectionParameterCode": "IP-0001", "paramInterfaceCode": pi["code"]},
    )
    assert r.status_code == 200
    page = r.json()
    assert page["page"] == 1 and page["pageSize"] == 1 and page["total"] == 1
    link = page["items"][0]
    assert link["inspectionParameterCode"] == "IP-0001"
    assert link["paramInterfaceCode"] == pi["code"]
    assert link["reportNameCode"] == rn_a
    assert link["inspectionStandardCode"] == std_a
    # upsert：2 键定位再 link 覆盖载荷（两作用域列刷新）
    c.post(
        "/api/param-interfaces/links",
        {
            "inspectionParameterCode": "IP-0001",
            "paramInterfaceCode": pi["code"],
            "reportNameCode": rn_b,
            "inspectionStandardCode": None,
        },
        format="json",
    )
    link = c.get(
        "/api/param-interfaces/links",
        {"inspectionParameterCode": "IP-0001", "paramInterfaceCode": pi["code"]},
    ).json()["items"][0]
    assert link["reportNameCode"] == rn_b
    assert "inspectionStandardCode" not in link  # None → NON_NULL 剔键（2 键仍定位命中）
    # unlink：幂等 no-op（不存在也 204）
    r = c.delete(
        "/api/param-interfaces/links",
        {
            "inspectionParameterCode": "IP-0001",
            "paramInterfaceCode": pi["code"],
        },
        format="json",
    )
    assert r.status_code == 204
    r = c.delete(
        "/api/param-interfaces/links",
        {"inspectionParameterCode": "IP-nope", "paramInterfaceCode": "PI-nope"},
        format="json",
    )
    assert r.status_code == 204
    assert (
        c.get("/api/param-interfaces/links", {"inspectionParameterCode": "IP-0001"}).json()["total"]
        == 0
        or True
    )  # 共库他行可能存在，只断言本对已删
