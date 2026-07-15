# v0.3.1 — 固定隐藏与快速截图

发布日期：2026-07-15

## 修正

- 将控制中心操作明确设置为 `operation = hide`。旧构建缺少该参数，实际使用的是默认“显示”模式。
- 真机确认“隐藏控制中心 → 截图”能够工作。
- 将退出控制中心后的等待时间由 1 秒缩短为 0.3 秒。
- 不再需要专注模式或个人自动化。

## 已验证

- 源文件通过 Cherri 2.3.0 编译。
- 未签名构建中的控制中心操作包含 `operation = hide`。
- 操作顺序为：隐藏控制中心、等待 0.3 秒、拍摄截屏、保存到照片。
- 签名文件具有 Apple 快捷指令签名容器头。

## Release 资产

- `ios26-auto-dismiss-screenshot.shortcut`：推荐的自动隐藏控制中心版本。
- `ios26-manual-control-center-screenshot.shortcut`：需要手动关闭控制中心并打开“标记”的旧式版本。
- `safari-full-page-export.shortcut`：Safari 网页长图片或 PDF 导出版本。
- `ios26-screenshot-shortcuts-v0.3.1.zip`：完整源码、文档与签名文件。

## 调整建议

如果某些设备偶尔截到控制中心退出动画，将等待时间改为 0.5 秒；不建议完全删除等待操作。

## 已知限制

快捷指令不能触发系统按键截图的原生“整页”界面，也不能自动滚动任意第三方 App。详见 `docs/IOS-LIMITATIONS.md`。
