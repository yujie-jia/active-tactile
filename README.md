![Active Tactile · 三循环模拟数据的 Fz 曲线](docs/images/signal.svg)

# 触觉实验台 · Linux

把触觉相机的 **24 个标记点**、UR 机械臂的 **六维力与力矩**、**工具中心点（TCP）位移**和实验事件放在同一条时间轴上。拖动回放进度条，就能对照每一帧的局部形变和机械臂读数。

[项目网站](https://active-tactile.zhilongwan666.chatgpt.site) · [Hugging Face 三循环数据集（私有）](https://huggingface.co/datasets/wzlllong/active-tactile-3cycles) · [网站源码](website/) · [操作手册](software/README.md) · [模拟视频](software/data/SIM_DEMO/dashboard.mp4) · [三循环对照图](software/data/SIM_DEMO/实验数据对照.png) · [配置模板](software/config.example.yaml)

![第二轮模拟停留时的触觉原图、标记点位移、热力图和力与位移曲线](docs/images/replay.png)

**读图示例**　将回放拖到 **8.0 秒**，第二轮正处在最低点。左侧热图显示标记点的最大位移约为 **3 px**，右侧曲线显示 Fz 约为 **5 N**，TCP 相对 Z 位移约为 **−3 mm**。三者分别描述图像、力和运动。像素位移未经压力标定，TCP 位移也不能直接当作样品压入深度。

## 交互演示

[![Active Tactile 网站首页，点击访问私有站点](docs/images/website.jpg)](https://active-tactile.zhilongwan666.chatgpt.site)

[在线回放](https://active-tactile.zhilongwan666.chatgpt.site/#replay) 可切换热力图与点阵，查看每个标记点的位移。站点和 GitHub 仓库分别管理访问权限。离线浏览时，下载并解压仓库，双击 [website/index.html](website/index.html) 即可运行，无需安装采集软件。详见[网站说明](website/README.md)。

## 第一次运行

在 Linux 桌面上进入项目根目录，使用 Python 3.10–3.13 和 `venv`。首次安装需要联网。以下命令打开随附的模拟记录，无需连接相机或机械臂。

```bash
./setup.sh
./run.sh replay
```

点击 **播放**，或从事件列表选择 **第 2 轮 → 到达下端**，观察一秒停留和随后的返回。[SIM_DEMO](software/data/SIM_DEMO) 包含 15.05 秒模拟数据，共 1,505 条机器人读数、422 帧图像和 21 个事件。

<details>
<summary>Ubuntu 22.04 系统依赖与启动排查</summary>

```bash
sudo apt install python3-venv fontconfig fonts-noto-cjk libgl1 libegl1 libxkbcommon-x11-0 \
  libxcb-cursor0 libxcb-icccm4 libxcb-keysyms1 libxcb-image0 libxcb-render-util0 libxcb-xinerama0
chmod +x setup.sh run.sh launch-desktop.sh
./setup.sh
```

- 指定解释器时，用 `PYTHON=/完整路径/python bash setup.sh` 创建项目内的独立环境。
- 如遇 Wayland 显示问题，可尝试 `QT_QPA_PLATFORM=xcb ./run.sh replay`。
- 启动器日志位于 `software/logs/launcher.log`。没有图形桌面时可运行 `./run.sh validate`。

</details>

## 桌面入口

运行 `python3 install_desktop.py` 可安装 **触觉实验台** 和 **实验播放器** 两个快捷方式。移动项目后重新执行一次。也可以直接运行 `./run.sh launcher`。

![触觉实验台启动器，分为离线体验和真实设备两个区域](docs/images/launcher.png)

| 想做什么 | 在项目根目录执行 |
| --- | --- |
| 模拟采集，自动取得静止参考 | `./run.sh` |
| 回放三循环示例 | `./run.sh replay` |
| 打开示例视频和说明面板 | `./run.sh player software/data/SIM_DEMO` |
| 打开其他记录 | `./run.sh replay "实验目录"` |
| 播放单独的 MP4 | `./run.sh player "视频路径.mp4"` |

## 从视频追溯实验

![实验播放器，右侧显示采集时的说明、人工判断和带时间定位的补充记录](docs/images/player.png)

1. **采集前**填写必填的「实验物品」和「实验说明」。物品支持自由输入和中文常用词，说明支持多行。两项写入 `metadata.json` 的 `experiment.sample` 和 `experiment.notes`。
2. **实验结束后**可选「需要」或「不需要」，也可以暂时留空。每次改选都会保留历史，两种判断都保留原始数据。
3. **复核时**用「打开实验」选择包含 `metadata.json` 的目录。在右侧填写记录人和说明，勾选「关联当前视频时间」，按 **Ctrl+S** 保存。点击历史记录中的时间链接可跳回对应画面。单独打开 MP4 只能播放。
4. **备份时**点击「所在目录」，复制整个实验目录。后补说明和人工判断单独写入 `experiment_notes.json`。视频时间从该视频起点计算，精确对齐请查原始 CSV。

### 记录文件

默认在 `software/data/` 下为每次实验创建独立目录。仓库只附带模拟示例，本机设备配置、真实实验、人工记录和运行日志均已排除。

| 文件 | 用途 |
| --- | --- |
| `metadata.json`、`qc.json` | 实验信息、配置、写入状态和采集质量 |
| `robot.csv`、`events.csv` | 机器人读数、轮次、阶段和事件时间 |
| `camera_frames.csv`、`frames/`、`reference.png` | 相机时间戳、触觉帧和静止参考图 |
| `dashboard.mp4`、`实验数据对照.png` | 导出的指标视频与对照图 |
| `experiment_notes.json` | 后补说明、视频定位与人工判断历史 |

使用 `./run.sh chart` 或 `./run.sh video` 加实验目录导出图表或视频。导出标记点数据时请指定新的 CSV 文件名，工具会拒绝覆盖已有文件。

```bash
./run.sh markers software/data/SIM_DEMO markers_new.csv
```

## 真实设备与运动限制

> **联动仅限已在现场核验的悬空路径，禁止用于样品按压。** 当前程序没有接触力截止。界面 STOP 不能替代实体急停，关闭启动器或点击「仅停止记录」都不会停止机械臂。

安装脚本仅在 `software/config.yaml` 缺失时从[模板](software/config.example.yaml)创建本机副本。模板中的设备地址留空。用 `./run.sh cameras` 核对 V4L2 节点和设备名，按[操作手册](software/README.md)设置控制柜地址、相机标识和标记点网格。

- `./run.sh app` 打开手动连接界面。`./run.sh live` 尝试连接真实设备并取静止参考。
- `./run.sh cycles` 尝试连接设备，静止 2 秒取参考，等待人工确认。当前默认值为基座 Z 轴下移 75 mm、速度 10 mm/s、最低点停留 1 秒、共三轮。示例回放使用独立的模拟轨迹。
- 根目录的独立脚本和 `software/` 下的联动脚本存在差异。后者在最低点停留期间缺少 TCP 静止速度检查。两份脚本均保留原有运动逻辑。

## 离线验证

| 命令 | 检查范围 |
| --- | --- |
| `./run.sh validate` | 模拟采集、写盘、回放、事件跳转与逐帧解码 |
| `./run.sh test` | 无硬件自动化测试 |

当前已知失败项为 [`test_motion_stops_dwell`](software/tests/test_dwell.py)，覆盖上文提到的停留速度检查。离线验证不覆盖真实机械臂运动。
