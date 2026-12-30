# Touch What Matters · A–N recognition

<a href="https://yujie-jia.github.io/touch-what-matters/#experiments" target="_blank" rel="noopener noreferrer">Interactive study</a> · <a href="https://huggingface.co/datasets/jyj1007/touch-what-matters" target="_blank" rel="noopener noreferrer">Data and image tasks</a> · <a href="https://github.com/yujie-jia/active-tactile" target="_blank" rel="noopener noreferrer">Project code</a> · [Results](results/)

**中文快速入口**　<a href="https://huggingface.co/datasets/jyj1007/touch-what-matters/resolve/main/review.zip" target="_blank" rel="noopener noreferrer">离线审阅包</a>解压后打开 `review/index.html`。先选物体，再切换 R1–R5。时间轴可以逐帧查看加载、保持、卸载过程。「模型实收图片」打开该配置的匿名图片。空压仅用于对照。样本 08 的采集文件夹沿用原名，正式标签按采集者核实的 F「威化饼干」计分。

**调用模型**　解压<a href="https://huggingface.co/datasets/jyj1007/touch-what-matters/resolve/main/agent-inputs.zip" target="_blank" rel="noopener noreferrer">匿名试题包</a>，每次只给一个独立会话一行的 `prompt` 和按 `images` 排序的附件。不要把整个文件夹、审阅页、答案、示例或上一题对话发给模型。评测脚本只读试题，评分脚本单独读取答案。重跑会消耗相应的模型额度。仅复核结果可直接执行下方评分命令，无需调用模型。

## Paper and diagnostic

[Manuscript PDF](../paper/Touch-What-Matters.pdf) · [BibTeX](../paper/Touch-What-Matters.bib) · [Post hoc reading check](diagnostics/)

NanoGenerator Group 6, *Touch What Matters: Evaluating Five Tactile Views for Object Recognition Through Foam*, 2026. The 28 directed measurement calls in Appendix C are kept separate from all 252 primary trials.

## Recompute the published tables

Run these commands from the directory containing this guide. The scorer needs Python 3.10 or later and NumPy. The reference environment used Python 3.12 and NumPy 2.2.6.

~~~sh
python -m pip install numpy==2.2.6
python pipeline/score.py --input results/responses.jsonl --out recomputed
python pipeline/alignment.py --results recomputed
~~~

The scorer checks the answer key against the [frozen manifest](protocol/freeze.json). The public responses preserve the model text, timings, input counts and retry metadata. Private session identifiers and provider logs stay local. An independent rerun can differ. Temperature and maximum output tokens were left at provider defaults.

| File | Unit |
|---|---|
| [summary](results/summary.csv) · [repeats](results/repeats.csv) | Hits, denominators, failures, weights and variation across blocks |
| [trials](results/trials.csv) · [responses](results/responses.jsonl) | Parsed decision and original output in the frozen order |
| [objects](results/objects.csv) · [confusions](results/confusion/) | Three first choices per object, plus matrices with truth in rows |
| [choice frequency](results/choice_frequency.csv) | Number of appearances at rank one and in the selected three |
| [paired differences](results/paired.csv) | Differences in percentage points and numbers of objects higher, equal and lower |
| [permutation](results/permutation.csv) | Exploratory label reassignment diagnostic conditional on the recorded predictions |
| [usage](results/usage.csv) | Runner-reported token counts include service overhead and the prompt. Image resolutions, annotation density and input costs vary. |
| [audit](results/audit.json) · [cycles](protocol/cycles.csv) | Session counts, retries, tools, capture and alignment checks |

## Send one trial to a fresh agent

Extract <a href="https://huggingface.co/datasets/jyj1007/touch-what-matters/resolve/main/agent-inputs.zip" target="_blank" rel="noopener noreferrer">agent-inputs.zip</a> to a separate directory named `rerun`. The archive has the manifest, 252 tasks, 476 distinct JPEGs, and the frozen runner. Only the runner needs access to the archive. The answer key is separate.

~~~sh
python pipeline/check_pack.py --root rerun
python rerun/pipeline/run.py --jobs 1 --limit 1
~~~

The recorded run used an authenticated Codex CLI with the model and effort in `protocol/freeze.json`, a new ephemeral process per trial and three simultaneous workers. A compatible CLI and model entitlement are required to re-execute this run. The following commands skip completed trials in `rerun/responses` and score only a complete set.

~~~sh
python rerun/pipeline/run.py --jobs 3
python pipeline/score.py --input rerun/responses --out rerun/scores
~~~

For a different provider, read `agent/trials.jsonl` one row at a time. Each row contains `trial_id`, `repeat`, `representation`, `prompt` and an ordered array of image paths relative to `agent/`. Supply only the prompt and the actual image bytes. Rename attachments to neutral ordinals. Start fresh with memory, tools, file browsing, web access and cross-trial state disabled. Record the requested model, actual execution settings and complete output. Use a separate run manifest for a new model. The published scorer checks the reference model and schedule.

## Task and controls

One prediction identifies one of the [14 candidates](protocol/vocabulary.csv). The system gives three distinct IDs in order with integer weights summing to 100. Ties and zeros are allowed. Only the first decides the primary score. A malformed answer, unreadable input or exhausted transport retry is a miss at every rank. The protocol allows two retries solely for transport failures with no answer. No answer is repaired or resubmitted.

Three shuffled blocks each contain 14 objects × 6 conditions. Within an object and block the candidate order is identical across views. All five sensor views use one placement and three presses. R3 Top-1 was selected before evaluation. L0 receives no sensor input. Uniform ranked guesses yield 1/14, 2/14 and 3/14 expected accuracy. A separately reported human pilot used physical touch under a different interaction protocol.

All comparison rows average over the three model runs for each object first. The leave-one-out range omits one of the 14 objects at a time. The label diagnostic uses 10,000 permutations from NumPy's default generator with seed 81817. Each draw applies one common reassignment to all repeats and conditions. The upper tail includes ties with a plus-one correction. A separate post-run check in [alignment.csv](results/alignment.csv) enumerates counts for all 14! label assignments by dynamic programming over subsets of used labels. These values explore a label-exchangeability assumption on this set. They provide no independent placements or additional model calls.

## Inspect or rebuild sensor data

Download the <a href="https://huggingface.co/datasets/jyj1007/touch-what-matters/tree/main/processed" target="_blank" rel="noopener noreferrer">15 processed archives</a> and unpack them together here. Each creates one folder under `samples/`. The `00_协议与质检` folder contains the source frame index, field samples, reference points and quality checks. Each R folder contains the high-resolution PNGs and relevant data. MP4s are for inspection. R2's extra hold movie is excluded from the experiment. The raw camera frame index points into the corresponding source recording. Use `python pipeline/signals.py` to derive the sensor diagnostics. The motion and force summaries use native measurements nearest to 80 common bin centers. Only the diagnostic uses a reduced force series. The R4 main plots retain the original window samples. The small hold inset is cropped to −0.5 to +1.5 s and 10–20 N. Four object presses have some samples outside this vertical inset range from bottom arrival to the return event. Both full plots cover −2 to 22 N.

For the sensor diagnostic, each object has three within-object press pairs and 39 same-index comparisons with the other 13 objects. Take the median per object in each set and then the median over 14 objects. Pointwise displacement error uses the squared Euclidean norm of the two-component difference. Force error uses squared newtons. Average over the relevant markers and time bins, then take the square root. These are descriptive checks on repeated signals. No class is inferred from a distance.

To rebuild from the <a href="https://huggingface.co/datasets/wzlllong/active-tactile-3cycles" target="_blank" rel="noopener noreferrer">source recordings</a>, copy only `pipeline/` and `protocol/original-v3.md` into an empty working directory named `TWM` immediately beside the 15 numbered source folders. Each source folder must contain a single `UR_*` recording. Keep the frozen distribution separate. Run inside the new `TWM` directory with ordinary Python, without optimization. The raw records require their own access permissions.

~~~sh
python -m pip install -r /path/to/benchmark/requirements.txt
python pipeline/track.py
python pipeline/batch.py 2 prepare sheets videos
python pipeline/preflight.py --qc
python pipeline/freeze.py
python pipeline/preflight.py
python pipeline/check_pack.py
~~~

The renderer defaults to Arial and Microsoft YaHei in the Windows Fonts directory. Alternative local font files may be set through `TWM_LATIN`, `TWM_LATIN_BOLD`, `TWM_CJK` and `TWM_CJK_BOLD`. Changed fonts or image encoders may change file hashes. Use the released image bytes to reproduce the inputs exactly. The quality gate requires all 45 cycles to pass for this five-view release. A new collection with unreliable force needs a new, uniformly force-free protocol. The processing code performs no hardware control.
