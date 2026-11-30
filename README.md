# 终端俄罗斯方块

在 Windows 10 或 11 的 Windows Terminal、PowerShell 或命令提示符运行。需要 Python 3.10 或以上，游戏和测试均只用标准库。

解压后在 `week10_tetris` 文件夹打开终端，确认窗口至少有 40 列、28 行，然后运行：

```powershell
py tetris.py
```

如果系统使用的是 `python` 命令，运行 `python tetris.py`。

| 按键 | 操作 |
| --- | --- |
| A / D | 左移 / 右移一格 |
| W | 顺时针旋转 |
| S | 下降一格 |
| Q | 退出 |

按键无需回车。`[]` 是活动方块，`##` 是固定方块。方块每 0.5 秒自动下降，满一行加 100 分。窗口缩小时游戏暂停，放大后继续原局。

运行 `py -B -m unittest -v` 可以检查规则和界面尺寸。需求与验收条件见 [spec.md](spec.md)，两阶段计划、测试截图及录屏见 [process.md](process.md)。
