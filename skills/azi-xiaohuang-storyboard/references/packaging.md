# 离线图文分镜包

用 Python 3 和 Pillow 运行。稿件数据只准备一次，脚本从时长累加时间轴，并从同一份数据生成 HTML、JPG 长图和 ZIP。

```powershell
python "D:/Codex/home/skills/azi-xiaohuang-storyboard/scripts/package_storyboard.py" "D:/CodexProjects/项目/ep02.json" "D:/CodexProjects/项目/交付" --font "C:/Windows/Fonts/msyh.ttc"
```

输入 JSON 使用 UTF-8。相对路径从 JSON 文件所在目录解析。只放用户授权用于本次交付的图片，正式角色图以项目基准和用户最新提供的版本核对。

```json
{
  "title": "星雾之夜",
  "episode": "E01",
  "slug": "星雾之夜_E01",
  "shots": [
    {
      "title": "小黄回头",
      "seconds": 4,
      "lens": "中近景 · 坡下侧后方",
      "action": "听见长 Luxi 后，小黄停下，向坡顶转头。",
      "continuity": "承接上镜从坡顶朝右下方的呼喊，小黄在本镜看向左上。",
      "sound": "尾音跨切，小黄轻轻 Boi 一声。",
      "status": "构图预览",
      "image": "素材/小黄回头.png"
    }
  ],
  "references": [
    {"title": "第二版双熊角色卡", "image": "素材/双熊角色卡.png"}
  ]
}
```

- `shots` 的顺序是剪辑顺序，`seconds` 为正数，可用半秒。图片是约 9:16 的交付画面，`status` 用原图、构图预览、新绘候选、定稿或待绘。待绘镜省略 `image`，长图与 HTML 均会保留占位和说明。
- HTML 含嵌入式预览与逐图 JPG 下载。长图适合直接发到聊天。ZIP 收入独立 HTML、总览 JPG、单镜原分辨率图片及指定参考原图。尺寸检查针对单镜，角色参考可为任意尺寸。
- 生成的文件已存在时请选新的 `slug` 或交付目录。脚本不覆盖旧版。角色图和指定场景原图按字节放入 ZIP。
- `--font` 可省略。Windows 优先用微软雅黑。其他系统给出支持中文的字体路径，以免长图标题缺字。
- 复核 HTML 的离线显示、实际下载、长图文字可读性和 ZIP 内容。脚本不调用图像生成工具。
