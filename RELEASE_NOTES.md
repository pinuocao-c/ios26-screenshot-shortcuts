# v0.3.2 — 中文名称改为“截图”

发布日期：2026-07-15

## 变更

- 推荐快捷指令安装后的中文名称由“自动关闭控制中心截图”简化为“截图”。
- 保持固定 `operation = hide`、0.3 秒延时和自动保存逻辑不变。
- 同步更新安装说明、构建说明、CI 检查和校验值。

## 已验证

- 源文件通过 Cherri 2.3.0 编译。
- 工作流名称为“截图”。
- 控制中心操作包含 `operation = hide`。
- 等待参数为 0.3 秒。
- 签名文件具有 Apple 快捷指令签名容器头。

## Release 资产

- `screenshot.shortcut`：推荐版本；安装后显示为“截图”。
- `ios26-manual-control-center-screenshot.shortcut`：需要手动关闭控制中心并打开“标记”的旧式版本。
- `safari-full-page-export.shortcut`：Safari 网页长图片或 PDF 导出版本。
- `ios26-screenshot-shortcuts-v0.3.2.zip`：完整源码、文档与签名文件。

## 已知限制

快捷指令不能触发系统按键截图的原生“整页”界面，也不能自动滚动任意第三方 App。详见 `docs/IOS-LIMITATIONS.md`。
