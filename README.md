# 图书管理系统

Spring Boot 3.5.7、Vue 3.5.13 和 MySQL 8。前端随 JAR 提供，浏览器与 API 同源。演示首页为 http://127.0.0.1:18080/ 。

## 在 Windows 上打开项目

**日常使用先打开网页。** 在运行本项目的电脑上打开 Edge 或 Chrome，在地址栏输入 `http://127.0.0.1:18080/` 并按回车。看到“馆藏与流通”登录页，直接按下面第 3 步登录。若浏览器提示“无法访问此网站”，从第 1 步开始。

1. **打开项目目录和命令窗口。** 在文件资源管理器中打开 `D:\homework\DB Pro`。如果拿到的是提交包，先完整解压，再进入能看到 `pom.xml`、`README.md` 和 `scripts` 的那一层文件夹。单击文件资源管理器的地址栏，输入 `powershell` 并按回车。下面的命令都在这个窗口执行。

2. **启动系统。** 如果是首次在新电脑运行，先对照下文“从空环境启动”确认工具已安装。执行以下命令检查运行包。

   ~~~powershell
   Test-Path -LiteralPath '.\target\library-1.0.jar'
   ~~~

   显示 `True` 即可启动。显示 `False` 时先运行 `python -B scripts/local.py build`，看到 `BUILD SUCCESS` 后再启动。

   ~~~powershell
   python -B scripts/local.py start
   ~~~

   命令执行完且没有报错后，在浏览器打开或刷新 `http://127.0.0.1:18080/`。启动脚本会在后台运行项目使用的 MySQL 和网页服务。**首次解压并使用新数据库时**，再执行一次以下命令，生成演示读者和借阅记录。

   ~~~powershell
   python -B scripts/client.py
   ~~~

3. **登录并确认打开成功。** 演示环境直接输入账号 `admin` 和密码 `123456`。读者密码可在项目目录的 PowerShell 中查看。

   ~~~powershell
   Get-Content -LiteralPath '.local/credentials.json' | ConvertFrom-Json | Select-Object demo
   ~~~

   |想做什么|登录账号|登录密码|登录后可查看|
   |---|---|---|---|
   |管理图书、审批借阅、办理归还| `admin` | `123456` |管理工作台、读者档案、借阅与归还|
   |体验读者借书| `reader1` 或 `reader2` | `demo` |读者中心、馆藏册、本人借阅记录|

### 用 IntelliJ IDEA 打开源码

1. 在 IDEA 欢迎页选择 **打开（Open）**。如果已经打开了其他项目，从 **文件（File）→ 打开（Open）** 进入。
2. 选择包含 `pom.xml` 的项目根目录，例如 `D:\homework\DB Pro`。若出现 Maven 项目加载提示，选择加载，并等待依赖同步。
3. 展开 `src/main/java/course` 查看 Spring Boot 后端，展开 `src/main/resources/static` 查看 Vue 页面。要从 IDEA 启动系统，在底部 **终端（Terminal）** 中打开 PowerShell，按上文第 2 步执行；若网页已经打开，直接使用即可。
4. 修改源码后，按下文“停止或重启”关闭旧实例，依次运行 `python -B scripts/local.py build` 和 `python -B scripts/local.py start`，然后刷新浏览器。

### 打不开时怎么查

|现象|处理方法|
|---|---|
|提示找不到 `scripts/local.py`|在 PowerShell 中执行 `Get-Location`，确认当前目录内有 `pom.xml` 和 `scripts`。本机可用 `Set-Location -LiteralPath 'D:\homework\DB Pro'` 切换目录。|
|启动报错，网页无法访问|在同一窗口执行 `Get-Content .local/app.log -Tail 30` 查看应用日志。如果提示数据库启动失败，查看 `Get-Content .local/mysql.log -Tail 30`。|
|提示 18080 端口已被占用|先打开项目网址。如果能看到“馆藏与流通”登录页，直接登录；若打开的是其他应用，先核实占用端口的程序。|
|管理员能登录，但新解压的项目没有演示读者|在服务已启动时执行 `python -B scripts/client.py`，再使用当前项目生成的 `demo` 密码登录。|

## 界面主题

登录页和工作台右上角均可点击「主题」，选择「跟随系统」「浅色」或「深色」。初次打开自动采用电脑主题，系统主题变化后页面即时更新。手动选择只保存在当前浏览器的本项目站点，刷新或退出登录后仍然有效。选择「跟随系统」可取消手动覆盖。

工作台切换模块时，旧内容先淡出，新内容轻微上移并淡入，侧栏和主题按钮保持原位。搜索、筛选和分页均原位更新。模块通过 Vue 页签状态切换，路径保持在首页。开启系统「减少动态效果」后，模块直接切换。

## 本机登录与演示

`python -B scripts/local.py start` 显式启用 `demo` 配置。旧版本升级时先停止服务并使用新版 JAR，保留原 `.local` 目录。脚本仅在原凭证与管理员散列匹配时迁移旧密码，成功后更新本地凭证文件。读者及数据库密码独立随机生成。非演示环境使用独立数据库和至少 10 位的 `ADMIN_PASSWORD`，禁止复用固定密码演示库。详见[演示环境测试用例](reports/演示环境测试用例.md)。

|角色|账号|本机密码位置|
|---|---|---|
|管理员|admin|固定为 `123456`，仅限演示|
|读者|reader1、reader2|`.local/credentials.json` 的 demo 字段|

在 PowerShell 中用以下命令仅查看演示登录信息。数据库凭证保存在同一私有目录，提交课程作业时选择源码、报告和测试证据。

~~~powershell
Get-Content .local/credentials.json | ConvertFrom-Json | Select-Object demo
~~~

reader1 的初始数据包含待审单、在借单和逾期两天产生的 1.00 元未缴款。可先打开“罚款管理”，查看单号、天数及原金额。用管理员身份更正金额并登记缴纳，再切回读者账号查结果。在“馆藏册”选择在馆册可发起新的申请。管理员在“借阅与归还”页审批、驳回、按单或扫描条码归还。

## 从空环境启动

本次实测 Windows 11、Oracle JDK 25.0.2（编译目标 Java 17）、Node.js 24.15.0、MySQL Community 8.0.46、Python 3、Maven 3.9 和 Microsoft Edge。需要 java、npm.cmd、python 可从 PATH 启动。脚本优先使用 MVN 环境变量或 PATH 上的 Maven，也支持自动查找本机 IntelliJ IDEA 附带的 Maven。MYSQL_BIN 可指定 MySQL 8 的 bin 目录。首次构建需要能访问 npm 和 Maven Central。

~~~powershell
python -B scripts/local.py build
python -B scripts/local.py start
python -B scripts/client.py
~~~

build 安装锁定的 npm 依赖，将 Vue 浏览器包复制到静态资源目录，再生成 target/library-1.0.jar。start 在 .local/mysql-data 初始化独立 InnoDB 实例，绑定 127.0.0.1:13316，创建 library_course、数据库应用账号和随机数据库凭证；随后启动 JAR，执行 schema.sql 并建立首个管理员。client.py 在演示分类表为空时录入虚构业务数据。数据库和账号跨重启保留。浏览器访问首页即可，无需单独运行 Node 开发服务器。运行日志在 .local/app.log 与 .local/mysql.log。

**停止或重启。** 执行以下命令停止本项目应用和独立 MySQL，再用 start 启动。改动 Java、Vue 或 SQL 后，先停止应用，再运行 build 和 start。

~~~powershell
$libraryProcess = Get-CimInstance Win32_Process -Filter "ProcessId = $(Get-Content .local/app.pid)"
if ($libraryProcess.Name -eq 'java.exe' -and $libraryProcess.CommandLine -like "*$(Get-Location)\target\library-1.0.jar*") { Stop-Process -Id $libraryProcess.ProcessId }
$env:MYSQL_PWD = (Get-Content .local/credentials.json | ConvertFrom-Json).root
& 'C:/Program Files/MySQL/MySQL Server 8.0/bin/mysqladmin.exe' --no-defaults -h127.0.0.1 -P13316 -uroot shutdown
Remove-Item Env:MYSQL_PWD
~~~

## 验收与复跑

~~~powershell
python -B scripts/accept.py
~~~

每轮在 .local/verification-* 新建测试库，使用 13317 和 18081 端口。脚本经真实 HTTP 接口和 MySQL 检查数据，再由 Playwright 调用本机 Edge 完成界面流程。测试结束关闭本轮实例，在 reports/acceptance.json 写入逐组实测结果、SQL 执行计划和耗时，读者界面截图位于 reports/*.png。测试库留作复核；演示服务可在验收期间继续使用。Maven package 只用于编译打包，业务验收以 accept.py 的退出状态和结果文件为准。

## 接口与源码定位

|入口|用途|
|---|---|
|POST /api/login、/api/logout，GET /api/me|JSON 登录凭证、退出和当前会话身份，服务器发放 HttpOnly、SameSite=Strict 的会话 Cookie|
|GET /api/list/{kind}|kind 可取 readers、categories、books、copies、loans、fines、changes。所有列表先筛选、再按数字编号升序分页。通用参数为 q、page，状态和日期筛选沿用各模块现有接口|
|GET /api/stats|返回当前可见范围的在借数、逾期数及未缴总金额|
|POST /api/do/{op}|JSON 字段由静态资源 desk.js 中的 ops 表定义。新增返回业务 ID。操作包括读者、分类、书目及册维护、apply、approve、reject、return、fine-edit、fine-pay|
|src/main/java/course/Api.java|接口、参数化 SQL、权限检查、并发与结算事务|
|src/main/resources/schema.sql|八张表、约束及索引|
|src/main/resources/static/|七模块界面、表单字段、分页及筛选|
|scripts/client.py、accept.py、browser.cjs|演示初始化、数据库与 HTTP 测试、真实浏览器验收|
|reports/|课程报告、数据字典、测试数据及答辩演示证据|

账户仅可访问角色和身份允许的数据。冲突返回 409，非法输入返回 400，未登录为 401，越权为 403，记录不存在为 404。系统按上海自然日结算，默认额度 5 册、借期 30 天、逾期每天每册 0.50 元。演示收款使用线下登记。
