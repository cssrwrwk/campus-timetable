# 校园课表

学校学生专用的 Android 课表与校园生活助手。

- 包名：`cn.edu.cczu.timetable`
- 最低版本：Android 8.0（API 26）
- 下载与更新：<https://cczu.skylandtrace.cn/app/>
- 仅提供 Android 版，不包含 iOS 工程。

## 主要功能

- **教务课表导入**：在应用内打开学校 SSO / WebVPN / 教务 IP 页面，登录后点「识别当前页」。只在本机解析当前页面的课表 HTML，不上传账号密码，也不保留登录态。
- **W/X 教室识别**：课表中的 `W…`、`X…` 字段会被识别为教室；可在两校区离线地图中按楼栋匹配。
- **本地课表**：周课表、今日课表、上下课倒计时、课程编辑、调课/停课、备注、周数切换、学期存档。
- **保留的校园功能**：待办与附件、好友课表、学期回顾、桌面组件（课表/待办/倒计时/天气/猫咪等）、猫咪小屋、备份与恢复、快递取件码、校园搜索。
- **天气与校历**：天气固定使用常州坐标和 Open-Meteo；校历由服务器自动抓取教务处官网、OCR 分析后生成，应用启动和手动刷新时自动同步。
- **两校区地图**：科教城校区使用学校公开的校园规划图，西太湖校区使用校区管委会校园平面图；离线内置，不使用未授权的第三方在线地图瓦片。
- **已移除**：宿舍电量查询及电量组件、空教室查询、外卖柜查询、旧版自动登录同步、验证码识别、使用统计上报、iOS 专属更新和工程。

## 首次导入课表

1. 打开「设置 → 课程表 → 导入教务课表」。
2. 选择学校 SSO、WebVPN、教务 IP 或从文件导入 HTML。
3. 在校内页面登录，进入课表页面，点底部「识别当前页」。
4. 核对课程、教室和 W/X 房间号，选择第 1 教学周周一后保存。
5. 若周次显示不准确，在「设置 → 课程表」调整「第 1 教学周周一」。

解析器兼容常见的课程列表表格和以星期为列、节次为行的课表网格，能处理 `1-16周`、`1-8,10-16`、单双周、合并单元格以及 `W…`/`X…` 教室字段。详细规则和测试见 `lib/data/cczu_schedule_parser.dart` 与 `test/cczu_import_parser_test.dart`。

## 服务端（轻量静态托管）

本项目只使用自己的轻量服务器，不使用 newclass 作者的服务器，也不运行数据库、登录代理或用量统计后端。服务器每天自动抓取教务处官网校历，通过 Tesseract OCR 分析上课、报到、考试周与假期，再把结果生成到 `calendar.json`。

- 首页：<https://cczu.skylandtrace.cn/>
- 更新清单：<https://cczu.skylandtrace.cn/app/version.json>
- 安装包：<https://cczu.skylandtrace.cn/app/changda.apk>
- 校历数据：<https://cczu.skylandtrace.cn/app/calendar.json>

更新包使用 SHA-256、包名、版本号和签名校验。服务器端对外提供上述静态文件、首页图标和版权页；自动校历任务只写 `calendar.json`。

本地发布包位于 `dist/`：`changda.apk`、`version.json`、`calendar.json`、`index.html`、`license.html` 和 `icon.png`，与线上文件一致。

## 构建

环境：Flutter 3.50.1、JDK 21、Android SDK 36（另需平台 35 与 build-tools 35）、NDK 28.2.13676358、CMake 3.22.1。Gradle wrapper 使用 9.5.0。

```bash
flutter pub get
flutter test
flutter analyze lib
flutter build apk --release --no-pub
```

Android 签名配置在 `android/app/key.properties`，密钥为 `android/app/cczu-release.jks`（两者均未纳入版本控制）。没有该文件时，release 构建会回退到 debug 签名；正式发布请保留同一签名密钥，否则后续更新无法覆盖安装。

Android 构建还需要本机 `android/local.properties` 指向 Flutter SDK 与 Android SDK（同样未纳入版本控制）。

## 源码仓库与 GitHub

- 本仓库可直接上传到 GitHub。源码包不包含 `build/`、`.dart_tool/`、`dist/`、本机 `local.properties`、发布用 APK、签名密钥和签名密码。
- 官网源文件在 `website/`；校历自动抓取源文件在 `tools/calendar_scraper.py`。
- 发布签名示例在 `android/app/key.properties.example`。复制为 `android/app/key.properties`，再放入自己的 `.jks` 文件后即可签发 release 包；没有该文件时 release 构建会回退到 debug 签名。
- APK 较大（约 30 MB），建议作为 GitHub Release 资产单独上传，不要把二进制放进源码仓库。

## 数据与隐私

- 课表、编辑记录、待办、备注、猫咪和设置只保存在本机。
- 导入时只在本机读取所打开的学校页面 HTML；不上传账号、密码、Cookie 或完整页面；退出导入页后清理 WebView 登录 Cookie。
- 天气请求会向 Open-Meteo 发送固定坐标；拼多多、淘宝、京东取件码是打开对应应用的快捷入口，应用不新增账号体系。
- 校历和版本检查会访问 `cczu.skylandtrace.cn`；服务器日志只记录常规访问日志。
- 不接入任何第三方用量统计服务。

## 地图与合规说明

两校区地图使用学校公开的校园规划图（科教城校区）和西太湖校区管委会校园平面图（西太湖校区），只用于本校校园内的离线楼宇查找。它们不是测绘地图，也不包含行政区划、国界、军事设施或敏感坐标；请以学校现场标识为准。应用不使用 Google Maps、海外 OSM 瓦片、Mapbox 或其他未授权的在线地图服务。

## 许可与致谢

- 界面与本地功能基于 MIT 许可的 [newclass](https://github.com/adnogpu/newclass) 改造，保留相应版权与许可声明。
- 课表导入思路参考 [cczu-courseweek](https://github.com/datouyyyyy/cczu-courseweek)，但本项目未复制其 GPL 源代码，导入页面、解析器和原生桥接为重新实现。
- 天气数据：[Open-Meteo](https://open-meteo.com/)（CC BY 4.0）。
- 校历来源：[学校教务处](https://jwc.cczu.edu.cn/1447/list.htm)，由 `tools/calendar_scraper.py` 自动抓取和分析。
- 地图来源：学校公开校园规划图与西太湖校区管委会校园平面图。

本项目是学生个人项目，与学校官方无隶属关系。
