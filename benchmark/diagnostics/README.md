# Can the model read the R5 measurements?

<a href="https://yujie-jia.github.io/touch-what-matters/paper/Touch-What-Matters.pdf#page=11" target="_blank" rel="noopener noreferrer">Paper, Appendix C</a> · <a href="https://yujie-jia.github.io/touch-what-matters/#model-inputs" target="_blank" rel="noopener noreferrer">Explore the images</a> · [Main scores](../results/) · <a href="https://huggingface.co/datasets/jyj1007/touch-what-matters/resolve/main/agent-inputs.zip" target="_blank" rel="noopener noreferrer">Download the frozen images</a>

This exploratory analysis followed the 252 main trials. It reuses the 14 first-block R5 packets. The 28 additional responses are kept separate from the main scores.

For each object, two fresh sessions saw the same 18 files with the same names in the same order. The [new prompt](prompt.txt) identified the panels to inspect, requested two measurements for each press, and asked for one A–N answer. One condition kept the original lettering. The other changed the letter for every name, independently for each object. There were no transport retries or tool calls. Analysis reverses the mapping before comparing names.

| Result | Original letters | Reassigned letters |
|---|---:|---:|
| Force peaks within 0.50 N | 42/42 | 42/42 |
| Selected displacements matching both printed decimal places | 42/42 | 42/42 |
| Correct object identifications | 2/14 | 0/14 |
| Tissues / imitation cake / egg chosen | 7 / 5 / 2 | 8 / 3 / 3 |

The two sessions selected the same name for six objects and the same letter for none. Both sets of choices were confined to three names. With the original letters, the model read first-press peaks near 11 N for the pen and 21.7 N for the beef and chose tissues for both. The prompt, evidence request and response structure changed together relative to the original evaluation. A successful directed readout is insufficient to infer how much of the original packet was used.

## Check the numbers

Run `python score_readout.py` in this directory with Python 3.12 to rebuild [per-reading errors](measurements.csv), [one decision per session](identification.csv) and [the summary](summary.json). This default command needs only the standard library and runs offline. It never calls the model.

| File | Meaning |
|---|---|
| [protocol/freeze.json](protocol/freeze.json) · [session-checks.json](session-checks.json) | Local plan recorded before the additional calls and counts after the run. The plan was not externally preregistered. |
| [agent/trials.jsonl](agent/trials.jsonl) · [keys.json](keys.json) | Exact prompts and ordered paths. The key maps the original A–N order to the displayed IDs. Keep all keys and response files away from any model session. |
| [readout.jsonl](readout.jsonl) · [original-block1.csv](original-block1.csv) | Anonymized model replies and the original first-block R5 decisions |
| [readout-key.csv](readout-key.csv) | Full-window peak and displacement magnitude at row 6, column 4, first map of field page 3, about +0.33 s |
| [display.csv](display.csv) · [patterns.csv](patterns.csv) | Separate checks on projected movement, force and color retrieval, and frequent words in the original evidence sentences |

To locate an image, extract `agent-inputs.zip` into the benchmark root. Resolve the attachment paths from this directory's `agent/` subfolder. Each call receives its prompt and image bytes under neutral numbered filenames. The [main packet](../) contains no diagnostic answers. The preparation and execution scripts are included for audit. Running a model again would use provider quota and may yield different responses.

The diagnostic plan used a displacement tolerance of 0.10 px. All 84 readings also matched the printed magnitude exactly. The 84 force estimates had a mean absolute error of 0.033 N and a maximum of 0.139 N. Two responses share every physical press. Neither the 84 readings nor the 28 selections are independent physical replicates.

## 中文解读

模型按照明确的页码和坐标能够读出数值，但 28 次作答只选过纸巾、仿制蛋糕和卤蛋。三次按压来自相同摆放，两种字母映射还共用同一份图片。该检查支持把“读出指定数据”和“识别物体”分开评估。它无法证明原提示下读完了每张图，也无法估计换字母或改变提示词的独立效果。
