# CHANGELOG

格式参照 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)。

## [Unreleased]
- fix(tech-req): tech_req 摘除租户面——平台级编目无租户列（账 11 追补，2026-11-18 CT live
  实锤驱动：go POST 500 SQLSTATE 42703 `column tenant_id does not exist`）——2026-11-09
  人裁 tech_req 与全部 inspection_* 目录表归全局共享（shared schema.ts:44 R6-3），DB 无
  tenant_id 列，HEAD 写面仍 V012 tenant-scoped。本仓镜像：entities models 摘 tenant_id
  列（挂注释指明人裁）；views/service 全链摘 tenant 参数与 `tenant_id=tenant` 过滤、
  `_dto` 摘 tenantId（nextjs 同款）；views 改 `require_login_claims(request)` 保认证。
  失败集 stash 对照逐行全等 40 条（预存漂移族，零新增红）。
- fix(tech-req): tech_req PK 扩维收链（账 11，V020 shared 0010_red_surge 镜像）——四处镜像：
  ① entities models 变体列 brand/model/spec/grade/sieve `null=True` → 必填 `db_default=''`
  + `primary_key=True`（PK 3→8 列；managed=False 仅镜像 DB 真形）；② 写面 create 五变体
  nil 归一 ''（'' 哨兵=不限维度，写 NULL 即 23502 → 500），merge 键随 body 变体
  （同 3 键不同 brand=不同行，fastapi session.get 8 元组同裁定）；③ 三键 API
  （GET/PUT/DELETE）=精确命中变体族 '' 行（`_pk_key` 8 键 dict，spring IdClass 同裁定）；
  ④ list order_by 追加变体族稳定序。**验证推迟**：tech_req 4 测试被预存漂移族阻断
  （`inspection_objects.inspection_specialty_code` 42703——DB 已撤该列，make_parents
  对象 create 500 在上游），本批前后失败集逐行全等 40 条（stash 对照证零新增红）；
  写面行为验证随漂移族修复批收口（挂账）。
- chore(rename): 系统显示名统一（suite 全家族批）——「实验室管理系统」→「建筑工程实验室管理系统」；「身份平台」名称位（标题/品牌/包描述/UI 标签）→「SaaS 多租户多应用身份平台」，行文短称保留。同批兄弟仓同节奏提交。
