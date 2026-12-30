# Touch What Matters

[English](README.md)　·　**简体中文**

**物体藏在两层海绵之间，机器人只凭触觉能认出它吗？**

<a href="https://yujie-jia.github.io/touch-what-matters/" target="_blank" rel="noopener noreferrer">项目网站</a> · [论文 PDF](paper/Touch-What-Matters.pdf) · <a href="https://yujie-jia.github.io/touch-what-matters/#model-inputs" target="_blank" rel="noopener noreferrer">交互审阅</a> · <a href="https://huggingface.co/datasets/jyj1007/touch-what-matters" target="_blank" rel="noopener noreferrer">数据集</a> · [代码与协议](benchmark/) · [引用论文](paper/Touch-What-Matters.bib)

<a href="https://yujie-jia.github.io/touch-what-matters/#paper" target="_blank" rel="noopener noreferrer"><img src="paper/overview.png" alt="机器人隔着海绵按压三次，将同一组记录呈现为五种输入，从 14 件候选物中识别一件。"></a>

**NanoGenerator Group 6** · <a href="https://yujie-jia.github.io/touch-what-matters/#paper" target="_blank" rel="noopener noreferrer">Touch What Matters: Evaluating Five Tactile Views for Object Recognition Through Foam</a> · 研究稿，2026 年 12 月

机器人在同一位置隔着海绵连续按压三次，探头内相机跟踪 24 个标记点，机械臂记录力和行程。每种配置使用相同的实测记录，只改变模型看到的内容。原始图像和时空位移两组各答对 3/42 题，但 42 对首选答案没有一次相同。

<a href="https://yujie-jia.github.io/touch-what-matters/#film" target="_blank" rel="noopener noreferrer">实验短片</a> · <a href="https://yujie-jia.github.io/touch-what-matters/#setup" target="_blank" rel="noopener noreferrer">硬件与实验装置</a> · <a href="https://yujie-jia.github.io/touch-what-matters/#team" target="_blank" rel="noopener noreferrer">项目团队</a> · <a href="https://github.com/yujie-jia/touch-what-matters" target="_blank" rel="noopener noreferrer">网站源码</a>

## 实验与结果

<a href="https://yujie-jia.github.io/touch-what-matters/#human-experiments" target="_blank" rel="noopener noreferrer">人工实验</a> · <a href="https://yujie-jia.github.io/touch-what-matters/#human-results" target="_blank" rel="noopener noreferrer">人工实验结果</a> · <a href="https://yujie-jia.github.io/touch-what-matters/#model-experiments" target="_blank" rel="noopener noreferrer">模型实验</a> · <a href="https://yujie-jia.github.io/touch-what-matters/#results" target="_blank" rel="noopener noreferrer">模型实验结果</a>

### 01　人工实验

受试者用手掌或伸直的手指在海绵上探索，最多 10 秒。抬手后从 A–N 的 14 件候选物中填写三个可能的答案并排序。

<a href="https://yujie-jia.github.io/touch-what-matters/human/guide.pdf" target="_blank" rel="noopener noreferrer">受试者说明</a> · <a href="https://yujie-jia.github.io/touch-what-matters/human/test.pdf" target="_blank" rel="noopener noreferrer">图示试卷</a>

### 02　人工实验结果

一名受试者首选命中 **8/14**，前两项和前三项均为 **10/14**。正确物体排第一时贡献 6.20 个期望命中，排第二时贡献 0.50 个。期望正确率为 **6.70/14（47.86%）**。人手可主动改变接触位置和按压次数，模型读取固定记录。该结果不足以估计一般性的人机差距。

### 03　模型实验

打开<a href="https://yujie-jia.github.io/touch-what-matters/?object=N&view=R3#model-inputs" target="_blank" rel="noopener noreferrer">卤蛋的时空位移</a>，暂停在保持起点，切换配置，再对照<a href="https://yujie-jia.github.io/touch-what-matters/?object=M&view=R5#model-inputs" target="_blank" rel="noopener noreferrer">黑笔</a>和<a href="https://yujie-jia.github.io/touch-what-matters/?object=H&view=R5#model-inputs" target="_blank" rel="noopener noreferrer">牛肉</a>。同页切换实物会保留按压轮次和相对时刻。点击**模型实收图片**查看实际提交的 JPEG。实物照片和回放视频只供访客审阅。

| 配置 | 每题的三次按压如何呈现 | 图片数 |
|---|---|---:|
| R1 原始触觉图像 | 静止参考图，每轮 80 帧，分成 4 页 | 13 |
| R2 空间位移 | 每轮一张 6 × 4 标记点保持期中位位移场 | 3 |
| R3 时空位移 | 每轮逐帧显示水平和竖直分量，另给 80 张位移场拼图 | 15 |
| R4 力与行程 | 基线校正后的力时序、力与行程曲线、保持期局部图 | 3 |
| R5 融合 | 按轮次组合 R3 和 R4 的相同图片 | 18 |
| L0 文字对照 | 仅提供任务和候选名单 | 0 |

各物体共用同一套采样和绘图规则。位移模长为 0–10 px，分量为 ±10 px。空压仅用作系统对照，不参与识别。力读数反映探头、上下海绵、物体和支撑的共同响应，不能直接推断材料刚度。组 08 已核实为 F 威化饼干。

### 04　模型实验结果

使用 `gpt-6.3-astra` 运行 **252 个独立会话**。每种配置有 3 轮，每轮重新打乱 14 件物体的题目顺序，各轮复用同一份物理记录。十四选一首选决定主成绩。Top-2 和 Top-3 由同一次排序得出。R5 有一条格式错误按规则计错。

| 配置 | Top-1 | Top-2 | Top-3 | 期望正确率 |
|---|---:|---:|---:|---:|
| R1 原始触觉图像 | 3/42 (7.14%) | 5/42 (11.90%) | 9/42 (21.43%) | 2.90/42 (6.90%) |
| R2 空间位移 | 3/42 (7.14%) | 5/42 (11.90%) | 9/42 (21.43%) | 2.88/42 (6.86%) |
| R3 时空位移 | 3/42 (7.14%) | 8/42 (19.05%) | 10/42 (23.81%) | 3.47/42 (8.26%) |
| R4 力与行程 | 2/42 (4.76%) | 5/42 (11.90%) | 7/42 (16.67%) | 2.31/42 (5.50%) |
| R5 融合 | 3/42 (7.14%) | 7/42 (16.67%) | 13/42 (30.95%) | 3.93/42 (9.36%) |
| L0 文字对照 | 3/42 (7.14%) | 4/42 (9.52%) | 9/42 (21.43%) | 3.00/42 (7.14%) |
| 均匀随机 | 7.14% | 14.29% | 21.43% | 7.14% |

每题将 100% 分给三个候选项。**期望正确率**是正确物体所得权重在全部试题中的平均值。未选中或作答无效计 0%，各配置均保留 42 题。 <a href="https://yujie-jia.github.io/touch-what-matters/model/expected-accuracy.csv" target="_blank" rel="noopener noreferrer">下载按位次拆分的人工与模型得分 CSV</a>

主配置 R3 有 35/42 次首选纸巾，R1 有 34/42 次首选卤蛋。R5 的 Top-3 最高。去掉卤蛋后 R3 与 R5 均为 10/39。结果仅适用于这组物体及其当前摆放。

**模型能读懂图吗？** 单独增加的 28 次诊断中，模型读对了全部 84 个指定位移，力峰值平均绝对误差为 0.033 N，却只选对 2 次物体。这些会话不计入上表。[查看论文附录 C 的提示词与作答](benchmark/diagnostics/)。

## 复现实验

<a href="https://huggingface.co/datasets/jyj1007/touch-what-matters/resolve/main/review.zip" target="_blank" rel="noopener noreferrer">离线审阅包</a> · <a href="https://huggingface.co/datasets/jyj1007/touch-what-matters/resolve/main/agent-inputs.zip" target="_blank" rel="noopener noreferrer">匿名试题包</a> · [逐题结果](benchmark/results/) · <a href="https://huggingface.co/datasets/jyj1007/touch-what-matters/resolve/main/reproduce.zip" target="_blank" rel="noopener noreferrer">复算包</a> · <a href="https://huggingface.co/datasets/jyj1007/touch-what-matters/tree/main/processed" target="_blank" rel="noopener noreferrer">处理后数据</a> · <a href="https://huggingface.co/datasets/wzlllong/active-tactile-3cycles" target="_blank" rel="noopener noreferrer">原始采集</a>

解压复算包，进入 `scoring-kit` 目录，使用 Python 3.12 执行以下命令。脚本从已保存的作答生成并核对 16 张计分表，无需模型账号。

~~~sh
python -m pip install numpy==2.2.6
python pipeline/score.py --input results/responses.jsonl --out recomputed
python pipeline/alignment.py --results recomputed
python compare.py
~~~

重新调用模型请按[测评指南](benchmark/README.md)操作。每题新开会话，只发送当题提示和按顺序排列的匿名附件，隔离答案、历史作答和审阅页。

## 论文引用

<a href="https://yujie-jia.github.io/touch-what-matters/#paper" target="_blank" rel="noopener noreferrer">论文页面</a> · [PDF](paper/Touch-What-Matters.pdf) · [BibTeX](paper/Touch-What-Matters.bib) · [引用文件](CITATION.cff)

<details>
<summary>展开 BibTeX</summary>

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

## Linux 采集与回放软件

[软件手册](software/README.md)涵盖相机、机器人读数、同步回放和视频时间标注。随软件提供的[示例](software/data/SIM_DEMO/)使用模拟数据。识别测评使用真实按压记录。

> **设备限制**　联动脚本仅限已核验的悬空路径，禁止用于实际按压。程序没有接触力截止，软件控制不能替代实体急停。

<details>
<summary>安装、离线回放、标注与已知限制</summary>

在 Linux 桌面上使用 Python 3.10–3.13 和 `venv`。首次安装需要联网。在仓库根目录执行以下命令，无需连接设备即可回放模拟的三次按压。

~~~sh
./setup.sh
./run.sh replay
~~~

![模拟回放中的原始图像、标记点、位移和力](docs/images/replay.png)

跳到 8.0 秒的第二次到达下端事件。15.05 秒的示例包含 422 帧图像、1,505 条机器人读数和 21 个事件。像素位移未经压力标定。

[模拟视频](software/data/SIM_DEMO/dashboard.mp4) · [配置模板](software/config.example.yaml) · [旧版离线模拟器](website/README.md)

| 操作 | 命令 |
|---|---|
| 模拟采集 | `./run.sh` |
| 打开示例与记录说明 | `./run.sh player software/data/SIM_DEMO` |
| 回放实验目录 | `./run.sh replay "SESSION"` |
| 播放单个 MP4 | `./run.sh player "VIDEO.mp4"` |
| 导出图表或视频 | `./run.sh chart "SESSION"` / `./run.sh video "SESSION"` |
| 导出到新 CSV | `./run.sh markers software/data/SIM_DEMO markers_new.csv` |
| 离线验证 | `./run.sh validate` / `./run.sh test` |

### 追溯实验

![播放器与关联时间的实验记录](docs/images/player.png)

必填的实验物品和实验说明保存在 `metadata.json` 的 `experiment.sample` 和 `experiment.notes`。打开实验目录，填写记录人和说明，可选择关联当前视频时间，按 **Ctrl+S**。后补记录和人工判断历史保存在 `experiment_notes.json`。单独打开 MP4 只能播放，备份时应复制完整目录。

本地 `software/data/` 下的每个实验目录包含元数据和质检文件、`robot.csv`、`events.csv`、`camera_frames.csv`、`frames/` 和 `reference.png`。精确同步请查 CSV 时间戳。仓库在该目录中只提供模拟示例。

### 已知限制

根目录和 `software/` 的脚本在停留速度检查上存在差异。详见[停留检查测试](software/tests/test_dwell.py)与[操作手册](software/README.md)。关闭启动器或停止记录不会停止机械臂。离线验证无法确认硬件运动条件。

</details>
