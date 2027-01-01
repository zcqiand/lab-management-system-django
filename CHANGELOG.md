# CHANGELOG

格式参照 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)。

## [Unreleased]

- **shared 5.147 分页 @doc 校准镜像（2027-01-01，shared 0888649）**：gen-shared regen
  生成物（op/model 描述注释面漂移，纯描述零线格式）；shared 侧通用 `Page<T>` 中性化 +
  切片域 8 op 语义落定见 shared CHANGELOG 正典条。

- fix(menus): **菜单五语映射补全——ja/tw/de/es 空菜单修复（2026-12-31，alice-ja 空菜单实付）**——saas 侧 2026-12-28 起 per-locale oauth client 六语齐全（`lab-management-tw/en/ja/de/es`），但本仓 B 案镜像只接了 en 腿：`app_code_for_locale` 只映射 en→`lab-management-en` 其余回 base，ja/tw/de/es 用户菜单全空（zh 幸存=base 键、en 幸存=en 腿，与「目前就中文和en可以」吻合）。修复三处（正典=lab-nextjs menu-snapshot.ts 逐字镜像，springboot 7fc4f72 同形状）：①`app_code_for_locale` 吃全标签——zh-tw/zh-tw- 前缀→`-tw`，en/ja/de/es 精确或 `-` 前缀→对应孪生键（大小写不敏感），其余→base；②`_cache_menus` 双键扩六键（base+`PER_LOCALE_APP_CODES`，saas 缺键如实存空树）；③`_menus_app_code_from` 删 `split("-")[0]` 截断——AL 头首段全标签透传（zh-TW 被截成 zh 则 tw 键永远选不中，第二处伤）。TDD：本仓 django 栈不在 phase_paths 映射（写测试不自动入红），走 `phase.py --to red` 工具正门手动入红后 gate L4 取真红（4 失败：映射双测+AL 头透传+六键落存，红证 2026-12-31T21:26:52+0800）→ `--to green` → 实现 → L4 88 passed + 全门 L0-L5 绿。新测 3 例（五语族映射+zh-TW 族、zh-TW/ja 头透传对照 zh 基线、六键落存 ja 可读余五键空树）。兄弟仓同步清单：已收官 springboot 7fc4f72 / aspnetcore 45936b5 / nextjs 81a5c06 / kotlin 50327c3 / go 21171f6 / laravel 05a98f8；余 rails/fastapi 待镜像。

- chore(scaffold-models regen): **entities 生成区回放 `*_i18n` 孪生列（2026-12-30，refdata-i18n ORM 镜像收账）**——shared 迁移孪生列落库后本仓生成区未随波 regen，test_schema_parity 逐列对账红（DB 多 `client_unit_i18n`/`name_i18n`/`remark_i18n` 等 12+ 列）。修法=DB-First 正门 `scripts/scaffold-models.py` regen（生成物禁手改，JSONField null=True 与库一致），零手写。gate L0-L5 全绿。兄弟仓同步清单：django 家族仓（saas-identity-platform-django 无 i18n 列不涉及）。

- chore(gen-shared): **参考数据五语孪生契约扩面 regen（2026-12-29，refdata-i18n ①数据孪生 Task 7）**——shared 契约 66 处 `*I18n?: Record<string,string>` 孪生出参（十域），gen-shared regen 生成区 contract/models/__init__.py +115（37 处 I18n），零意外 diff（只多 i18n）。兄弟仓同步清单：rails(c39ceb9)/fastapi(6a57a85)/go(28659ae) 同批；kotlin/android/harmonyos/swift/flutter/aspnetcore/springboot codegen 先行同批；TS 五前端同批。
- feat(auth): **菜单 i18n B 案镜像波（2026-12-29，正典=lab-nextjs Task 3 三件套，零新设计决策）**——快照存储改双树 Record<appCode, tree>（base `lab-management` + en 孪生 `lab-management-en`），新增 `app_code_for_locale`（en/en- 前缀大小写不敏感 → en 孪生键；其余含 null/空串/乱值 → base）与 Accept-Language 首主子标签解析（逗号切首段→分号截→trim→按 - 截主子标签→选键）；saas /me/menus 改无参全量拉整张 Record（`list_my_menus_map`），`list_my_menus` 改委托按键取子树；`_cache_menus` 双键落缓存（saas 缺键如实存空树 as-hit 返 200 []，不跨键 fallback）；快照键缺失=miss 503 MENUS_UNAVAILABLE（只发生在直塞缓存绕双键补空场景）。响应形状不变、默认无头=zh 全兼容。落改三主源 + 测试适配：`src/authn/caches.py`（LAB_APP_CODE/LAB_APP_CODE_EN/app_code_for_locale，_SnapshotCache 泛型基座不动——双树 map 即 Any value）/`src/authn/saas_client.py`（list_my_menus_map 逐键 _as_list 严格形）/`src/authn/service.py`（_menus_app_code_from helper + menus 选键 + _cache_menus 双键，_LAB_APP_CODE 上收 caches）；tests/test_auth.py 5 新测试（app_code_for_locale 8 断言 / en 头→en 树 / 真无头→base 树 / 直塞缓存 503 / saas 缺 en 键 200 []，django 测试客户端不合成头=真无头可达）+ FakeSaasMe.list_my_menus_map 替身（缺省 base+en 双键）。门 L0-L5 exit 0（84 测试）。**TDD 纪律注记：django 栈不在 phase_paths 映射——写测试未自动入红，走 `phase.py --to red` 工具正门手动入红后 gate L4 取证 --to green**（映射补录挂账人裁，angular 2026-12-06 同族先例）。兄弟仓同步清单：springboot/aspnetcore/rails/fastapi/laravel 同批已落（bf5cd6d/e2c12f2/1976364/34df056/f4b9a53），kotlin/go 待批，react/vue/angular 前端透传待批。
- ci(contract-baseline): 新增 contract-baseline job——本仓 vs lab-nextjs 基准一致性比对前置（REQ-2026-046 双闸之二，2026-12-15 人裁）——形状照 lab-laravel 正典（64e6822）机械换参：七服基座（saas IdP :5101 / lab-nextjs :5201 oracle / lab-rules :5214 真服 / 本仓 :5213），CT 全量 CONTRACT_TARGETS=nextjs,django；deploy.needs 扩双闸 [test, contract-baseline]；settings 十八键 job 级注入（DJANGO_* 三件 + JWT/LAB_SAAS/CORS 全集），runserver --noreload 直起（saas-django contract-baseline 正典同款起服形状），/health 冒烟宽松 grep（带空格 JSON，首航五指纹 2026-12-10）。
- fix(deploy): **JWT_ISSUER 对齐家族正典——2026-12-17 人裁 A 案落地（django 跟随家族正典）**——密钥单值收口波（v0.1.2-20261217）收官 live 对照实证：六签发方新签 token→rules `/api/inspection/specialties` 全 200（iss=lab-management-system），唯本仓 401，解 payload `iss=lab-management-django`——签名已验过、issuer 校验拒，bootstrap 分叉值从潜伏变真阻断。人裁定 A 案（改 shared 对齐家族 / 双 issuer 名单两候选中取 A）。落改六处：deploy 脚本 bootstrap printf + append_if_missing 缺省值改 `lab-management-system`；deploy 脚本新增 JWT_ISSUER 家族正典 reconcile 块（密钥 reconcile 同款形状——存量 VPS django.env 旧值 deploy 期强制改写，容器重建即生效，历史 token 失效用户重登一次，同值 no-op）；.env.example / .env.test 夹具同步；ci.yml 测试 job env + 冒烟容器 --env 两处同步。src/config 无改（issuer 纯 env 驱动 `_require_env`）。兄弟仓同步清单：六签发方 issuer 字面量本就正典（fastapi/kotlin/laravel/go/rails bootstrap 均直写 lab-management-system），本仓为唯一分叉点，无回放面。
- fix(deploy): **JWT_SIGNING_KEY 双源 reconcile——家族密钥单值收口波（2026-12-17，rules prod 401 事故扩散面收口）**——家族契约：JWT 签名密钥全家族单值，真源 = nextjs lab.env（openssl rand 生成仅存 VPS）。2026-12-17 rules 401 事故实证「各签发方独立随机密钥」是真故障模式（react 签发方 lab-springboot v0.1.60-20261217 / vue 签发方 lab-aspnetcore v0.2.43-20261217 已修，双链 live 验证 200）。本仓 deploy 脚本 django.env DATABASE_URL 校验后、vhost 渲染前新增 reconcile 块（rules v0.1.6 / springboot 同款形状）：每次 deploy 读 nextjs lab.env 真值与 django.env JWT_SIGNING_KEY 比对，不一致原位改写（容器随后重建即生效；改值后历史 token 全失效用户重登一次），行缺失则补行，同值 no-op 回显；nextjs lab.env 缺失 fail-fast 禁兜底（ADR-0019）。~~人裁候选随批挂账：本仓 bootstrap 值 JWT_ISSUER=lab-management-django 与家族正典分叉待人裁~~（已随上条 A 案收口）。同步清单：rails/fastapi/kotlin/laravel/go/django 六签发方同形状同批；print 验签方 LAB_JWT_SECRET 变体（4cc0eaf 已在库，随 v0.1.6-20261217 tag 首次随 deploy 生效）；rules/springboot/aspnetcore 已在前批在案。
- chore(gen-shared): M06/M04 drop 过滤接入（REQ-2026-044 批④ ADR-0062 SSOT 回归 shared，2026-12-14）——shared 6b5b6a4 全量 spec 复活 M06/M04 面，本仓 gen 源改经家族单一 filter（shared scripts/codegen/filter-openapi.py --drop-tags 8 tag）裁回批②摘面形状，gen 面零 diff 维持。gate L0-L5 全绿（79 测试）。兄弟仓同步：8 后端栈同形状同批，swift/android/harmonyos 不进过滤波。
- docs(tree): **树镜像 descope——M06 F01-F10 + M04 F06-F09 72 镜像行翻已废弃（REQ-2026-044 批② sibling 同步批，ADR-0061 人裁凭证，2026-12-14）**——确定性变换脚本产 candidate+patch 文摘（suite _work/descope-transform.py），模型只做转录式小步 Edit（每段提案→--approve→单次 Edit，禁整文件单发 Write），byte-equal 终验；本仓措辞：route 面摘除，前端直连 rules。
- feat(contract)!: **M06/M04 接口面摘除——检测能力/基础数据全域收敛 rules 仓**（REQ-2026-044 批②，ADR-0061 2026-12-13 人裁）：gen-shared regen 收缩（manifest 47 op）；摘面清单：src/inspection/ 7 个 view 模块（views/catalog_views/calculation_method_views/technical_requirement_views/report_name_views/param_interface_views/urls）+ 6 个域测试文件（calculation_methods/inspection_catalog/inspection_dictionary/param_interfaces/report_names/technical_requirements）退役，config/urls.py 摘 `api/` include（settings app registry 与 entities/models.py scaffold 镜像保留——DB 表仍在库，DB-First 禁手改）；inspection/helpers.py 保留（receipts/samples/summary B3 域消费 current_tenant_or_default/require_login_claims）。test_route_parity 切片摘 T3-T9/T4 块（47 op 对齐）。全门 L0-L5 exit 0。**镜像废弃提案 72 行 staged 待人 --approve**（design-function-map 8 处悬空引用随人批波同步）。兄弟仓同步清单：kotlin f3804d6 / laravel 4fd1d71 / go dead373 同批已落，fastapi 同批推进中。
- chore(shared): 同步契约镜像——四码表 tenantId 摘键 + models 中文 @doc 补齐（shared 8546aa6..4d42191 随批）
- fix(inspection): 字典/参数面正典收口对齐 lab-go（V018/R6-1/R6-2 + 2026-11-09 六裁定 +
  0013 摘列 + 0016 tr 9 列 PK，2026-12-10 切换器七栈同步批随批）——L4 21 红全数收口：
  - objects：inspectionSpecialtyCode 直挂列退役——DTO 改 junction pluck（首行升序，
    无挂链 → ""），list specialty 过滤走 junction，create 不落列仍必填校验；
    detail 无 GET 面（go 正典）
  - calculation-methods：create 撞三键 400 禁 merge（V018）+ testingStandardCode 必填
    400（R6-2）；GET/PUT 2 键路径=族内 testing_standard_code ASC 首行（R6-1）；
    DELETE 删 obj+param 整族族空才 404；reportNameCode/specimenCount 摘列；
    update 改 queryset.update 全 PK WHERE + 内存回填（禁 refresh_from_db——
    Meta.pk=首列 get(pk) 拉回全族 MultipleObjectsReturned）
  - param-interfaces：componentPath/isOfficial/sortOrder 摘列，DTO 增 version=1
    （服务端管理）+ config（ADR-0056 非 dict 400）；list order code asc；links 4 键
    契约（param+iface 定位 + reportName/inspectionStandard 可空作用域，
    pil_scope_unique）
  - tech-req：全局共享无租户面（2026-11-09 人裁）；0016 conditions 升第 4 PK 键入
    六变体族（9 列 PK）——三键 API=族行（六变体全 ''），merge 命中判定=族行
    （go CreateTechReq 同款），PUT 族键不可 patch
  - catalog 4 表：全局共享摘 tenantId（六裁定）
  - parameters：0013 摘列 rawName/canonicalName/methodText/aliases，DTO=
    code/name/unit/sourceType/sortOrder/timestamps
  - samples：**真缺陷修复**——create 校验 sampleCode 必填但漏写列（Django NOT NULL
    text 列静默填 ''），idx_samples_tenant_code 唯一索引上线后第二次 '' 插入撞唯一键
    实锤；create 补写 sample_code
  - scaffold-models.py 生成器：PK 子查询补 table_schema/table_name 关联（跨表同名列
    PK 泄漏修复）+ 无 PK 约束表逻辑 pk 回退（inspection_param_interface_links，
    RN-103 人批形状）+ numeric DecimalField 映射 + Now() db_default；
    test_schema_parity 无 PK 表跳 pk 断言、默认值断言对齐
- feat(deploy): **prod 进 deploy 链**（2026-12-10 切换器七栈同步批 lab-django 槽收口；
  人裁「全链进 deploy 链」）。CORS/health 面（FamilyCorsMiddleware + GET /health +
  四例 TDD）此前已收官，本批补 deploy 五件套：
  - Dockerfile（python:3.11-slim + gunicorn==23.0.0 显式装依赖 + PYTHONPATH=/app/src
    ——src/ 多顶层包 setuptools src-layout 收不进，禁 `pip install .`）；PyJWT /
    psycopg2-binary 显式入列（src/authn/jwt.py 真实消费 + django-stubs 插件真实
    import settings，此前靠全局 anaconda 掩盖——saas-django CI run 48453022714
    同族实锤前置修）
  - ci.yml（test job=ephemeral PG lab_p2_test + lab-shared 兄弟仓 migrate/seed
    真库链 + L1-L4 + 镜像冒烟含 /api/contracts CORS 预检探针；deploy job=kotlin
    同形 tag push）
  - deploy/lab-management-system-django.sh（django.env 十八键自举 + upsert 密钥类 +
    origin 级 CORS 无损追加）+ deploy/nginx-vps.conf.example。端口 X17=5213
    （host=container），`https://lab-django.xiangru.uk`
  - saas OAuth prod 值：LAB_SAAS_BASE_URL 指 saas-kotlin 全量 IdP（saas-django
    尚无 IdP 面——REQ-2026-028 仅 tenants 切片——同栈匹配暂不可用；IdP 面落位后翻回）
  - pyproject/Dockerfile 补 PyJWT==2.15.0 / psycopg2-binary / httpx / pydantic 主依赖
    声明（本地 anaconda 掩盖、CI fresh 环境即炸——saas-django run 48453022714 同族）；
    ci.yml 安装清单同批补 httpx/pydantic（run 48460282746 mypy import-not-found 实锤：
    pyproject/Dockerfile 补了、CI 显式 pip install 清单漏了=同一坑第三处 面）；
    冒烟探针 grep `'"status":"ok"'` → `'"status": *"ok"'`（django /health 回带空格
    JSON，紧凑形状永不命中=60s 超时假红，saas-django run 48460335460 同批实锤）；
  - 三修（tag run 48460984961 实付）：test_report_names junction 测试禁依赖库外残留
    行——OBJ-PG-T 父对象只在本地 lab_test 残留、CI 全新种子库没有 → junction create
    FK 违例被信封 IntegrityError→400 处理器折 400 假红（本地绿 CI 独红指纹）；
    测试改自备 specialty+object 父行（test_technical_requirements make_parents
    同款自足式）；
    .gitignore 补 .env.production；tag `v0.1.0-20261210` 首航。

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
