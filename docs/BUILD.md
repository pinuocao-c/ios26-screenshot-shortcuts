# 构建与签名

源文件使用 [Cherri](https://github.com/electrikmilk/cherri) 描述，便于代码审查、版本管理和复现。

## 推荐：在 macOS 上构建

1. 安装 Cherri。
2. 在仓库根目录执行：

   ```sh
   mkdir -p dist
   cherri src/control-center-screenshot.cherri -o dist/控制中心截图.shortcut
   cherri src/control-center-auto-dismiss-screenshot.cherri -o dist/截图.shortcut
   cherri src/safari-full-page.cherri -o dist/Safari网页长截图.shortcut
   cherri src/control-center-long-screenshot-background-fast.cherri \
     -o dist/长截图文字容错版3段.shortcut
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

## Windows/Linux 构建与远程签名

Cherri 可以生成未签名属性列表；iOS 不能直接安装未签名文件。先执行：

```sh
cherri src/control-center-long-screenshot-background-fast.cherri --skip-sign
pip install -r tools/requirements-signing.txt
python tools/sign-via-playground.py \
  src/长截图文字容错版3段_unsigned.shortcut \
  dist/long-screenshot.shortcut \
  --name 长截图文字容错版3段

# 宽范围精确测试候选
cherri src/control-center-long-screenshot-pyramid-exact.cherri --skip-sign
python tools/audit-shortcut.py src/长截图精确快版3段_unsigned.shortcut
python tools/sign-via-playground.py \
  src/长截图精确快版3段_unsigned.shortcut \
  dist/long-screenshot-pyramid-exact-test.shortcut \
  --name 长截图精确快版3段
python tools/audit-shortcut.py \
  src/长截图精确快版3段_unsigned.shortcut \
  --signed dist/long-screenshot-pyramid-exact-test.shortcut
```

脚本调用 Cherri Playground 网页所使用的签名接口，并检查返回文件具有 Apple AEA 容器头。签名服务会接收快捷指令结构；运行快捷指令时不会再连接该服务。对于正式或隐私敏感项目，优先使用自己的 Mac 或 Apple 设备完成签名。

## 在 iPhone 上重新制作和导出

如果不使用 Cherri，也可以根据 `src/` 中的操作顺序在“快捷指令”App 内手动创建。完成后打开快捷指令的共享菜单，依次选择“选项”→“文件”→“任何人”，然后导出文件。

## 发布前检查

- 在控制中心运行普通截图，确认 2 秒内可关闭控制中心。
- 分别验证“标记后保存”和取消标记。
- 在短网页、长网页和图片密集网页上验证 Safari 版本。
- 验证无输入运行 Safari 版本时会显示说明。
- 检查两个快捷指令的隐私权限与动作列表。
- 从控制中心运行“截图”，验证“隐藏控制中心”操作会先收起控制中心。
- 在“设置”列表和连续文字页分别测试三屏长截图，检查两处接缝；三震后再离开原页面。
- 解析未签名 plist，确认控制流闭合、无未知操作、无“每次询问”占位。
- 使用四类页面素材，在 8%–74% 范围内按 1% 步长执行连续位移回归。
- 计算发布文件的 SHA-256，并把校验值写入 Release 说明。
