# 构建与签名

源文件使用 [Cherri](https://github.com/electrikmilk/cherri) 描述，便于代码审查、版本管理和复现。

## 推荐：在 macOS 上构建

1. 安装 Cherri。
2. 在仓库根目录执行：

   ```sh
   mkdir -p dist
   cherri src/control-center-screenshot.cherri -o dist/控制中心截图.shortcut
   cherri src/control-center-auto-dismiss-screenshot.cherri -o dist/自动关闭控制中心截图.shortcut
   cherri src/safari-full-page.cherri -o dist/Safari网页长截图.shortcut
   ```

3. 如果生成文件尚未以“任何人”模式签名，使用 macOS 自带命令：

   ```sh
   shortcuts sign --mode anyone \
     --input dist/控制中心截图.shortcut \
     --output dist/控制中心截图-signed.shortcut

   shortcuts sign --mode anyone \
     --input dist/Safari网页长截图.shortcut \
     --output dist/Safari网页长截图-signed.shortcut
   ```

4. 在 iOS 26.5.2 真机上安装并测试，再把签名文件附加到 GitHub Release。

签名时 Apple 会收到快捷指令副本并进行验证。不要直接修改已经签名的文件；修改源代码后请重新构建和签名。

## Windows/Linux 临时构建

Cherri 可以生成未签名属性列表；iOS 不能直接安装未签名文件。若确实要使用远程签名，可以执行：

```sh
cherri src/control-center-screenshot.cherri --hubsign --share=anyone
cherri src/control-center-auto-dismiss-screenshot.cherri --hubsign --share=anyone
cherri src/safari-full-page.cherri --hubsign --share=anyone
```

HubSign 会接收快捷指令结构并把签名结果返回。对于正式或隐私敏感项目，优先使用自己的 Mac 或 Apple 设备完成签名。本项目附带的 2026-07-15 构建使用 HubSign 生成；快捷指令运行时不会调用该服务。

## 在 iPhone 上重新制作和导出

如果不使用 Cherri，也可以根据 `src/` 中的操作顺序在“快捷指令”App 内手动创建。完成后打开快捷指令的共享菜单，依次选择“选项”→“文件”→“任何人”，然后导出文件。

## 发布前检查

- 在控制中心运行普通截图，确认 2 秒内可关闭控制中心。
- 分别验证“标记后保存”和取消标记。
- 在短网页、长网页和图片密集网页上验证 Safari 版本。
- 验证无输入运行 Safari 版本时会显示说明。
- 检查两个快捷指令的隐私权限与动作列表。
- 从控制中心运行“自动关闭控制中心截图”，验证“显示控制中心”操作会先隐藏控制中心。
- 计算发布文件的 SHA-256，并把校验值写入 Release 说明。
