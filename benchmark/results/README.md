# A–N object recognition · 十四选一识别

[Experiment](https://yujie-jia.github.io/touch-what-matters/#experiments) · [Records](https://huggingface.co/datasets/jyj1007/touch-what-matters/tree/main/results) · [Recompute scores](https://huggingface.co/datasets/jyj1007/touch-what-matters/resolve/main/reproduce.zip) · [Project repository, access required](https://github.com/yujie-jia/active-tactile/tree/main/benchmark)

R3 put pocket tissues first in 35 of 42 trials. Its Top-1 score was 3/42 (7.14%), the uniform baseline. Fusion had the highest Top-3 score, 13/42 (30.95%), and 3/42 correct first choices.

主配置 R3 在 42 题中有 35 次首选纸巾，首选命中 3/42（7.14%），与均匀随机基准相同。R5 融合的 Top-3 最高，为 13/42（30.95%），首选也只命中 3 题。

| View · 输入 | Top-1 | Top-2 | Top-3 |
|---|---:|---:|---:|
| R1 原始图像 | 3/42 (7.14%) | 5/42 (11.90%) | 9/42 (21.43%) |
| R2 空间位移 | 3/42 (7.14%) | 5/42 (11.90%) | 9/42 (21.43%) |
| R3 时空位移 | 3/42 (7.14%) | 8/42 (19.05%) | 10/42 (23.81%) |
| R4 力与行程 | 2/42 (4.76%) | 5/42 (11.90%) | 7/42 (16.67%) |
| R5 融合 | 3/42 (7.14%) | 7/42 (16.67%) | 13/42 (30.95%) |
| L0 纯语言 | 3/42 (7.14%) | 4/42 (9.52%) | 9/42 (21.43%) |
| Uniform · 均匀随机 | 7.14% | 14.29% | 21.43% |


The model was gpt-6.3-astra with low reasoning effort. The run yielded 252 distinct sessions with a response. The runner used 0 transport retries and recorded 0 tool calls. All 252 scheduled trials count. Invalid, unreadable or missing results total 1. Uniform guessing is analytical. Each entry pools three randomized blocks over the same 14 objects.

## What the aggregate hides · 首选偏向

The camera view favored the egg (N, 34/42). Motion favored tissues (C, 35/42). Text alone favored the green block (J, 35/42). Each scored three first-choice hits, all on its favored object. In the five sensor conditions, only C, M and N ever received a correct first choice. R4 spread its predictions more widely but hit just C and M once each.

The three-hit difference in Top-3 between fusion and motion came from three additional egg hits, one additional snack-stick hit and one lost purple-block hit. Removing the egg leaves both at 10/39. These few examples do not establish a fusion advantage for new objects.

R5 trial 65cdf646ea8ac365f157 (A, block 3) contained a non-JSON numeric literal in its weight array. We preserved the text and counted a miss at all ranks. We neither repaired nor retried the answer. The other 251 outputs parsed, and there were no unreadable or failed transport calls.

原始相机图像下，模型 34 次首选卤蛋。时空位移下，模型 35 次首选纸巾。纯语言对照中，35 次首选绿色积木。这三组各自的 3 次首选命中全部来自其最常选的同一件物体。五种触觉配置合计只有纸巾、黑笔和卤蛋曾被首选答对。R5 相比 R3 的前三项净增 3 次命中，其中卤蛋增加 3 次、脆脆条增加 1 次、紫色积木减少 1 次。去掉卤蛋，两组均为 10/39。R5 第三轮 A 的一次作答因权重含非法 JSON 数字而计错，未修改或重试。

## Repeated predictions · 重复作答

| View | Top-1 in blocks 1, 2, 3 (each /14) | Distinct first choices | Most frequent first choice | Objects hit at least once | Unanimous first choices | Mean weights (%) | Mean gap (pp) |
|---|---|---:|---|---:|---:|---|---:|
| R1 | 1, 1, 1 | 4 | N × 34 | 1/14 | 7/14 | 47.17 / 31.02 / 21.81 | 16.14 |
| R2 | 1, 1, 1 | 3 | C × 37 | 1/14 | 12/14 | 44.90 / 32.05 / 23.05 | 12.86 |
| R3 | 1, 1, 1 | 6 | C × 35 | 1/14 | 10/14 | 45.76 / 32.10 / 22.14 | 13.67 |
| R4 | 0, 1, 1 | 6 | C × 16 | 2/14 | 1/14 | 44.07 / 33.43 / 22.50 | 10.64 |
| R5 | 1, 1, 1 | 4 | C × 34 | 2/14 | 8/14 | 45.39 / 32.83 / 21.78 | 12.56 |
| L0 | 1, 1, 1 | 4 | J × 35 | 1/14 | 9/14 | 34.00 / 33.00 / 33.00 | 1.00 |

Confidence weights are descriptive summaries among the three selected options on valid responses. A repeated wrong answer contributes to unanimity. No probability calibration over the 14 items is implied.

## Paired differences · 同一实物上的差值

Average the three correctness indicators for each object within each view, subtract the reference view, and average these 14 differences. The sensitivity range leaves out one object at a time. It is a descriptive range.

| View minus reference | Top-1 difference (pp) | Higher / equal / lower objects | Leave-one-out range (pp) |
|---|---:|---|---:|
| R3 − L0 | +0.00 | 1 / 12 / 1 | -7.69 to +7.69 |
| R3 − R1 | +0.00 | 1 / 12 / 1 | -7.69 to +7.69 |
| R3 − R2 | +0.00 | 0 / 14 / 0 | +0.00 to +0.00 |
| R4 − R3 | -2.38 | 1 / 12 / 1 | -5.13 to +2.56 |
| R5 − R3 | +0.00 | 1 / 12 / 1 | -2.56 to +2.56 |
| R5 − R4 | +2.38 | 2 / 11 / 1 | +0.00 to +5.13 |

## Recognition by instance · 各实物首选命中次数

Each entry gives hits across three sessions. The source label of F was corrected to wafer biscuits before any trials.

| ID | Object | R1 | R2 | R3 | R4 | R5 | L0 |
|---|---|---:|---:|---:|---:|---:|---:|
| A | Small light-blue 2-by-2 block · 浅蓝色小块积木 | 0 | 0 | 0 | 0 | 0 | 0 |
| B | Crispy snack sticks · 脆脆条 | 0 | 0 | 0 | 0 | 0 | 0 |
| C | Pocket tissues · 纸巾 | 0 | 3 | 3 | 1 | 2 | 0 |
| D | Large blue four-stud block · 蓝色四角大积木 | 0 | 0 | 0 | 0 | 0 | 0 |
| E | Mango milk lollipop · 芒果牛奶棒棒糖 | 0 | 0 | 0 | 0 | 0 | 0 |
| F | Wafer biscuits · 威化饼干 | 0 | 0 | 0 | 0 | 0 | 0 |
| G | Mixed nuts · 坚果 | 0 | 0 | 0 | 0 | 0 | 0 |
| H | Beef · 牛肉 | 0 | 0 | 0 | 0 | 0 | 0 |
| I | QQ gummy candy · QQ糖 | 0 | 0 | 0 | 0 | 0 | 0 |
| J | Green 2-by-4 block · 绿色两格积木 | 0 | 0 | 0 | 0 | 0 | 3 |
| K | Imitation cake · 仿制蛋糕 | 0 | 0 | 0 | 0 | 0 | 0 |
| L | Purple 2-by-6 block · 紫色三格积木 | 0 | 0 | 0 | 0 | 0 | 0 |
| M | Black pen · 黑笔 | 0 | 0 | 0 | 1 | 0 | 0 |
| N | Braised egg · 卤蛋 | 3 | 0 | 0 | 0 | 1 | 0 |

The exploratory label check holds predictions fixed and permutes the 14 object labels 10,000 times, reusing each assignment across all blocks and views. For R3, 7658 reassignments met or exceeded the observed Top-1 count. The plus-one upper-tail estimate is 0.7658 under label exchangeability. It tests alignment in these fixed responses. No new trials or placements are generated.

An additional exact check counts 66,381,638,400 of 87,178,291,200 possible label assignments meeting or exceeding the R3 count (0.7614). It uses the same fixed predictions and a subset recurrence, described in the code.

The recorded force and displacement signals are repeatable to different degrees. For 13/14 objects, typical within-object differences were smaller than across-object differences for both displacement measures. For force this held for 14/14. The egg was the displacement exception. See variation.csv and the signal analysis in the project guide. Physical distances do not supply semantic labels.

每件实物只有一个摆放位置。每组 42 次作答复用了同一组 14 份记录，不能视为 42 件独立物体。人手实验仅有一名受试者，首选 8/14，前两项和前三项均为 10/14。人的探索方式、按压次数与接触面积不同，结果单独列出。空压不参与识别。力与行程反映包含海绵和支撑在内的系统响应。
