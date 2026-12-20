# 校园课表服务器部署

## 线上地址

- 首页：<https://cczu.skylandtrace.cn/>
- APK：<https://cczu.skylandtrace.cn/app/changda.apk>
- 版本清单：<https://cczu.skylandtrace.cn/app/version.json>
- 校历：<https://cczu.skylandtrace.cn/app/calendar.json>

服务器：`47.250.14.221`（马来西亚节点），托管静态文件，并运行一个每日一次的轻量校历抓取/OCR 任务；不运行业务后台、数据库、登录代理或统计服务。

官网源文件在仓库 `website/`，部署时把 `website/index.html` 和 `website/license.html` 放到站点根目录；首页读取的 `app/version.json`、`app/calendar.json` 与 `app/icon.png` 由发布流程生成。

## 文件

服务器 root：`/www/wwwroot/cczu.skylandtrace.cn/`

```text
index.html
license.html
app/changda.apk
app/version.json
app/calendar.json
app/icon.png
```

Nginx 站点：`/www/server/panel/vhost/nginx/cczu.skylandtrace.cn.conf`

证书：

```text
/www/server/panel/vhost/cert/cczu.skylandtrace.cn/fullchain.pem
/www/server/panel/vhost/cert/cczu.skylandtrace.cn/privkey.pem
```

证书由 acme.sh 签发并自动续期；root crontab 中保留 `acme.sh --cron` 定时任务。

## 更新 APK

1. 修改 `pubspec.yaml` 的 `version`（必须递增 build number）。
2. 构建：

   ```bash
   flutter build apk --release --no-pub
   ```

3. 生成 `version.json`（含 APK 大小和 SHA-256）并上传 APK、`version.json`。
4. 保持 `android/app/cczu-release.jks` 和 `android/app/key.properties` 签名配置不变，否则旧版本无法覆盖安装。
5. 用 HTTPS 访问 `app/version.json` 和 APK 验证大小、哈希与下载。

服务器对外只提供静态资源，APK 约 30 MB；日常仅需备份这 6 个文件。

## 自动抓取教务处校历

服务器脚本：`/opt/cczu-calendar/scrape_calendar.py`，源文件在仓库 `tools/calendar_scraper.py`。脚本读取 <https://jwc.cczu.edu.cn/1447/list.htm>，下载教务文章中的图片/PDF，用 Tesseract（`chi_sim+eng`）识别上课、报到、考试周与假期，生成 `/www/wwwroot/cczu.skylandtrace.cn/app/calendar.json`。失败时保留旧的可用校历。

依赖：`tesseract-ocr`、`tesseract-ocr-chi-sim`、`poppler-utils`、`python3-pil`、`requests`。root crontab 中每天 04:20 运行一次：

```cron
20 4 * * * /usr/bin/python3 /opt/cczu-calendar/scrape_calendar.py >> /opt/cczu-calendar/cron.log 2>&1
```

日志：`/opt/cczu-calendar/scrape.log`，OCR 缓存：`/opt/cczu-calendar/cache/`。
