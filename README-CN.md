# Zhenhai 的运动记录

网站：https://lzhzlw.github.io/running_page/

本仓库只保存前端和经过隐私处理的展示数据。原始 GPX、数据库、Garmin 凭据、
隐私区域设置和同步程序位于独立私有仓库 `lzhzlw/running_page-data`。
私有仓库每天北京时间约 08:00 同步，再把经过校验的 `src/static/activities.json`
发送到此处，自动触发网站更新。

公开路线首尾沿路径各隐藏至少 250 米，也隐藏原始起终点附近的区域。
短路线可能完全隐藏，原始数据保留在私有仓库，重复同步不会反复裁剪。
网站展示跑步、骑行、步行、徒步、皮划艇和 Track Me。

禁止向此仓库提交原始轨迹、数据库、令牌和详细地址。CI 与发布流程会检查。
网站及裁剪后的展示数据仍可公开下载；此次迁移不包含访客认证。

开发使用 Node.js 24 和 package.json 中固定的 pnpm 版本：
`pnpm install --frozen-lockfile`，然后 `pnpm dev` 或 `pnpm build`。
推送至 master 会自动发布到 GitHub Pages。

基于 [yihong0618/running_page](https://github.com/yihong0618/running_page)，
保留原项目许可，使用 MapLibre 地图和多运动类型 Dashboard。
