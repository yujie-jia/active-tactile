# Touch What Matters

**Can a robot identify an object hidden between two layers of foam using touch alone?**

<a href="https://yujie-jia.github.io/touch-what-matters/" target="_blank" rel="noopener noreferrer">Interactive study</a> · [Paper PDF](paper/Touch-What-Matters.pdf) · <a href="https://huggingface.co/datasets/jyj1007/touch-what-matters" target="_blank" rel="noopener noreferrer">Dataset</a> · <a href="https://yujie-jia.github.io/touch-what-matters/#model-inputs" target="_blank" rel="noopener noreferrer">Model inputs</a> · <a href="https://yujie-jia.github.io/touch-what-matters/#results" target="_blank" rel="noopener noreferrer">Results</a> · [Reproduction guide](benchmark/) · [BibTeX](paper/Touch-What-Matters.bib)

[![A robot pressing through foam, three measured press cycles, the 14 candidates and five input views](paper/overview.png)](https://yujie-jia.github.io/touch-what-matters/#paper)

**NanoGenerator Group 6** · <a href="https://yujie-jia.github.io/touch-what-matters/#paper" target="_blank" rel="noopener noreferrer">Touch What Matters: Evaluating Five Tactile Views for Object Recognition Through Foam</a> · Research manuscript, December 2026

A robot presses each hidden object three times at a single placement. We ask one multimodal model to identify it from 14 names. The recording stays fixed while the input changes. The camera and displacement views each yielded 3/42 correct first choices, yet their predictions differed on all 42 paired trials.

## 从一次真实按压开始

<a href="https://yujie-jia.github.io/touch-what-matters/#film" target="_blank" rel="noopener noreferrer">观看实验短片</a> · <a href="https://yujie-jia.github.io/touch-what-matters/#setup" target="_blank" rel="noopener noreferrer">了解实验装置</a> · <a href="https://yujie-jia.github.io/touch-what-matters/#model-experiments" target="_blank" rel="noopener noreferrer">模型实验</a> · <a href="https://yujie-jia.github.io/touch-what-matters/#human-experiments" target="_blank" rel="noopener noreferrer">人工实验</a> · <a href="https://yujie-jia.github.io/touch-what-matters/#team" target="_blank" rel="noopener noreferrer">团队</a>

机器人隔着海绵下压、保持、抬起。探头内相机记录 24 个标记点的运动，机械臂记录法向力和下压行程。对同一件实物，我们把同一组三次按压展示给模型，观察输入方式怎样影响它从 A–N 中选出的答案。另有仅含海绵的空压记录，用于检查系统响应。

1. 打开<a href="https://yujie-jia.github.io/touch-what-matters/?object=N&view=R3#model-inputs" target="_blank" rel="noopener noreferrer">卤蛋的时空位移</a>，暂停在保持起点，比较三次按压。
2. 切换到<a href="https://yujie-jia.github.io/touch-what-matters/?object=H&view=R5#model-inputs" target="_blank" rel="noopener noreferrer">牛肉</a>或<a href="https://yujie-jia.github.io/touch-what-matters/?object=M&view=R5#model-inputs" target="_blank" rel="noopener noreferrer">黑笔</a>，拖动时间轴，观察位移与力的变化。在同一页面切换实物能保留按压轮次和相对时间。
3. 点击「模型实收图片」查看当题提交的匿名 JPEG。实物照片和回放视频只供审阅。也可以下载<a href="https://huggingface.co/datasets/jyj1007/touch-what-matters/resolve/main/review.zip" target="_blank" rel="noopener noreferrer">离线审阅包</a>。

## 五种观测条件

| 配置 | 每题如何呈现相同的三次按压 | 图片数 |
|---|---|---:|
| R1 原始触觉图像 | 静止参考图，每次按压 80 个采样时刻，分成 4 页 | 13 |
| R2 空间位移 | 每轮一张 6×4 标记点保持期中位位移场 | 3 |
| **R3 时空位移** | 水平和竖直分量逐帧时序，每轮另有 80 张位移场拼成 4 页 | 15 |
| R4 力与行程 | 校正后的法向力时序、力与行程曲线、保持期局部图 | 3 |
| R5 融合 | 按轮次组合 R3 和 R4 的相同图片 | 18 |
| L0 文字对照 | 同一候选名单和作答要求，不提供触觉信息 | 0 |

分量色标固定为 ±10 px，位移模长为 0–10 px。各物体共用采样与绘图规则。力和行程反映探头、上下海绵、实物和支撑的共同响应，不能直接推断材料刚度。采集组 08 的正式标签经采集者核实为 F 威化饼干。

## 十四选一识别结果

使用 `gpt-6.3-astra`，每题启动全新会话。14 件物体 × 6 种条件 × 3 轮共 252 题。每组 42 题来自相同的 14 份三次按压记录。首选决定识别结果。Top-2 和 Top-3 是同一次回答的辅助统计。

| View · 输入 | Top-1 | Top-2 | Top-3 |
|---|---:|---:|---:|
| R1 原始图像 | 3/42 (7.14%) | 5/42 (11.90%) | 9/42 (21.43%) |
| R2 空间位移 | 3/42 (7.14%) | 5/42 (11.90%) | 9/42 (21.43%) |
| R3 时空位移 | 3/42 (7.14%) | 8/42 (19.05%) | 10/42 (23.81%) |
| R4 力与行程 | 2/42 (4.76%) | 5/42 (11.90%) | 7/42 (16.67%) |
| R5 融合 | 3/42 (7.14%) | 7/42 (16.67%) | 13/42 (30.95%) |
| L0 纯语言 | 3/42 (7.14%) | 4/42 (9.52%) | 9/42 (21.43%) |
| Uniform · 均匀随机 | 7.14% | 14.29% | 21.43% |

主配置 R3 的 42 次首选中有 35 次是纸巾，R1 有 34 次是卤蛋。两组分别命中 3 次。R5 前三项多命中 3 次，去掉卤蛋后 R3 和 R5 同为 10/39。每件物体只有一个摆放位置，本次结果不能说明新实例上的识别表现。网站另列<a href="https://yujie-jia.github.io/touch-what-matters/#human-experiments" target="_blank" rel="noopener noreferrer">一名参与者的手触记录</a>，人的探索方式与模型不同。

**附录 C 的补充诊断**　另外 28 次会话要求模型先报告指定的位移和力峰值，再选择一个物体。模型读对 84 个指定位移，峰值力平均绝对误差为 0.033 N，却只有 2 次选对物体。这些数据不计入上表。[查看提示、逐题读数和字母重排](benchmark/diagnostics/)

## 复核与引用

| 目标 | 文件与操作 |
|---|---|
| 浏览逐题作答和各物体表现 | [结果解读](benchmark/results/) · [原始回答](benchmark/results/responses.jsonl) · [混淆矩阵](benchmark/results/confusion/) |
| 从已公开的回答重算 | 下载<a href="https://huggingface.co/datasets/jyj1007/touch-what-matters/resolve/main/reproduce.zip" target="_blank" rel="noopener noreferrer">复算包</a>，在 `scoring-kit` 下执行下列命令，无需访问模型 |
| 调用新模型 | <a href="https://huggingface.co/datasets/jyj1007/touch-what-matters/resolve/main/agent-inputs.zip" target="_blank" rel="noopener noreferrer">独立试题包</a> · [运行步骤](benchmark/README.md) · [固定协议](benchmark/protocol/freeze.json) |
| 检查原始信号 | <a href="https://huggingface.co/datasets/jyj1007/touch-what-matters/tree/main/processed" target="_blank" rel="noopener noreferrer">处理后数据</a> · <a href="https://huggingface.co/datasets/wzlllong/active-tactile-3cycles" target="_blank" rel="noopener noreferrer">采集来源</a> · [质检表](benchmark/protocol/cycles.csv) |
| 查看网站实现 | <a href="https://github.com/yujie-jia/touch-what-matters" target="_blank" rel="noopener noreferrer">项目网站源码</a> |

~~~sh
python -m pip install numpy==2.2.6
python pipeline/score.py --input results/responses.jsonl --out recomputed
python pipeline/alignment.py --results recomputed
python compare.py
~~~

<details>
<summary>引用论文 · Cite this paper</summary>

~~~bibtex
@misc{nanogenerator2026touch,
  author = {{NanoGenerator Group 6}},
  title = {{Touch What Matters}: Evaluating Five Tactile Views for Object Recognition Through Foam},
  year = {2026},
  howpublished = {Research manuscript},
  url = {https://yujie-jia.github.io/touch-what-matters/paper/Touch-What-Matters.pdf}
}
~~~

</details>

## 采集与回放软件 · Linux

下方保留了设备软件、模拟记录和离线验证步骤。模型测评使用实测数据，软件示例使用模拟轨迹。连接真实设备前请先阅读[操作手册](software/README.md)和运动限制。

> **联动仅限已在现场核验的悬空路径，禁止用于样品按压。** 当前程序没有接触力截止。界面 STOP 不能替代实体急停。

<details>
<summary>展开软件安装、回放、记录格式与设备限制</summary>


软件把触觉相机的 24 个标记点、UR 机械臂的六维力与力矩、工具中心点（TCP）位移和事件对齐到一条时间轴。下图来自随软件提供的模拟记录。上面的识别评测使用真实压测数据。

[操作手册](software/README.md) · [模拟视频](software/data/SIM_DEMO/dashboard.mp4) · [配置模板](software/config.example.yaml) · [旧版离线模拟器](website/README.md) · [原始采集数据](https://huggingface.co/datasets/wzlllong/active-tactile-3cycles)

![模拟记录中第二次按压的原图、标记点、位移热图、力与行程](docs/images/replay.png)

将模拟回放拖到 8.0 秒，第二次按压正在最低点停留。热图显示最大位移约 3 px，曲线中 Fz 约 5 N，TCP 相对 Z 位移约 −3 mm。像素位移未经压力标定，末端行程包含空行程。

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

默认在 `software/data/` 下为每次实验创建独立目录。软件数据目录只附带模拟示例。完整的真实采集记录与本机配置未纳入软件数据目录。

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

</details>
