# TCG Console

本机订单工作台。双击 start.cmd 打开 http://127.0.0.1:8010 ，保留启动窗口。关闭服务前先等任务结束。首次安装需 Node.js 22、npm、uv 和网络。首次启动会安装 Python 3.12 环境并构建前端。

默认读取同级 jh-cratcher 和 gjp-updater，可在 config.json 改目录。前者需要已配置的微信、登录状态和小程序快捷方式，后者需要正常的 config.json 和商品资料。控制台仅读取现有凭据，不需要在界面输入 Token。项目就绪表示文件存在，联网状态以任务日志为准。

## 日常操作

1. 点击采集今日订单，运行 jh-cratcher 的 scripts/run-order-export.mjs。采集器可能重新打开集换社。沿用北京时间昨日 14:05（含）至今日 14:05（不含），提前运行只包含执行时已有的订单。快照保存在采集仓库的 outputs/orders/daily。也可以选择已有日报或全量文件。
2. 一键出库默认先选模式。模拟会用真实商品查询，忽略订单状态限制，包括取消订单，生成内存中的模拟单据。SKU 冲突、金额不符和已有提交记录仍会拦截。
3. 在系统设置填写管家婆仓库和客户全名，然后选择正式预览。核对所有单据后确认提交。操作范围为当前快照全体，搜索和状态筛选只影响表格。正式执行沿用 gjp_updater.outbound 的待发货和退款检查。提交前复查商品与预览，未重新读取集换社实时订单状态，请使用新采集的快照。单据是否已审核和实际扣库须在管家婆确认。
4. 任务中断或报错时先检查运行日志和 gjp-updater/outputs/order-receipts 下的记录。已提交的单据不会回滚。待核对记录需人工确认，不自动重试。

设置写入 config.local.json，任务日志在 local/history.jsonl，页面显示最近 500 条。预览保存在服务内存中，下次任务或重启后失效。启动器不执行 Git 推送，订单文件沿用采集仓库的 Git 设置。

## 开发

- npm ci 后运行 npm run build 更新 dist。
- uv venv --python 3.12 后运行 uv pip install -r requirements.txt。
- 在项目目录运行 .venv\Scripts\python.exe -m unittest 和 .venv\Scripts\python.exe server.py。

## 发售日历

打开 http://127.0.0.1:8010/#calendar 。仅使用 collection-config.json 中已启用且 packs 非空的品类。新游戏需要在 releases.py 登记官网和解析规则。按品类、语言独立筛选，点商品的「查看官方来源」核对。编号仅在来源可识别时显示。

每日首次打开同步，也可手动刷新。独立缓存 local/official-releases.json。网络或解析失败时显示上次官网记录。只读公开商品目录及公告，无需微信。未公布日期的条目不展示。仅公布月份时列在月历下方。分页官网优先覆盖新品，历史数据不保证完整。

- 数码宝贝 [简中](https://www.digimoncard.cn/shopinfo) 以官网列表月份为准，[日文](https://digimoncard.com/products/) 只取発売日。
- 高达 [简中](https://gundam-gcg.cn/productslist) / [日文](https://www.gundam-gcg.com/jp/products/list.php)。
- 游戏王 [简中](https://www.yugioh-card-cn.com/commodity) 只收明确标注简体中文的商品，可能漏收未标语言的产品。[日文](https://www.yugioh-card.com/japan/products/) 取商品发售字段。
- 航海王 [简中](https://www.onepiece-cardgame.cn/products) / [日文](https://www.onepiece-cardgame.com/products/)。
- 符文战场 [简中路线图](https://playriftbound.com/zh-cn/news/announcements/august-2026-roadmap/) 以“发售”标注为计划日期，另读化神争锋及辉耀群星公告。扫描中文新闻首页同格式路线图。其他格式、图片公告和社交媒体不自动覆盖。

[查看发售日历适配待办](TODO.md)
