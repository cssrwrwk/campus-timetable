# 官网源文件

- `index.html`：首页，部署到站点根目录。
- `license.html`：版权协议页，部署到站点根目录。

首页会从 `/app/version.json` 读取版本和文件大小，从 `/app/icon.png` 读取图标；这些文件由发布流程生成，不放在本目录中。完整部署方式见仓库根目录的 `DEPLOYMENT.md`。
