# Touch What Matters

**English**　·　[简体中文](README.zh-CN.md)

**Can a robot identify an object hidden between two layers of foam using touch alone?**

<a href="https://yujie-jia.github.io/touch-what-matters/" target="_blank" rel="noopener noreferrer">Website</a> · [Paper PDF](paper/Touch-What-Matters.pdf) · <a href="https://yujie-jia.github.io/touch-what-matters/#model-inputs" target="_blank" rel="noopener noreferrer">Try the viewer</a> · <a href="https://huggingface.co/datasets/jyj1007/touch-what-matters" target="_blank" rel="noopener noreferrer">Hugging Face</a> · [Code and protocol](benchmark/) · [BibTeX](paper/Touch-What-Matters.bib)

<a href="https://yujie-jia.github.io/touch-what-matters/#paper" target="_blank" rel="noopener noreferrer"><img src="paper/overview.png" alt="A robot presses through foam. Three recorded presses are shown in five views for identification among 14 candidates."></a>

**NanoGenerator Group 6** · <a href="https://yujie-jia.github.io/touch-what-matters/#paper" target="_blank" rel="noopener noreferrer">Touch What Matters: Evaluating Five Tactile Views for Object Recognition Through Foam</a> · Research manuscript, December 2026

The robot presses each object three times without deliberate repositioning. A camera inside the probe tracks 24 markers. The robot records force and travel. We keep these measurements fixed and change what a multimodal model sees. The camera and motion views each yielded 3/42 correct first choices, yet they disagreed on every paired trial.

<a href="https://yujie-jia.github.io/touch-what-matters/#film" target="_blank" rel="noopener noreferrer">Watch the film</a> · <a href="https://yujie-jia.github.io/touch-what-matters/#setup" target="_blank" rel="noopener noreferrer">Hardware &amp; Setup</a> · <a href="https://yujie-jia.github.io/touch-what-matters/#team" target="_blank" rel="noopener noreferrer">Meet the team</a> · <a href="https://github.com/yujie-jia/touch-what-matters" target="_blank" rel="noopener noreferrer">Website source</a>

## Experiments & Results

<a href="https://yujie-jia.github.io/touch-what-matters/#human-experiments" target="_blank" rel="noopener noreferrer">Human experiments</a> · <a href="https://yujie-jia.github.io/touch-what-matters/#human-results" target="_blank" rel="noopener noreferrer">Human results</a> · <a href="https://yujie-jia.github.io/touch-what-matters/#model-experiments" target="_blank" rel="noopener noreferrer">Model experiments</a> · <a href="https://yujie-jia.github.io/touch-what-matters/#results" target="_blank" rel="noopener noreferrer">Model results</a>

### 01　Human experiments

A participant explored the covered object with the palm or extended fingers for up to 10 seconds, then ranked three of the same 14 candidates.

<a href="https://yujie-jia.github.io/touch-what-matters/human/guide.pdf" target="_blank" rel="noopener noreferrer">Participant guide</a> · <a href="https://yujie-jia.github.io/touch-what-matters/human/test.pdf" target="_blank" rel="noopener noreferrer">Illustrated test</a>

### 02　Human experiment results

One participant identified **8/14** objects on the first choice and **10/14** within the first two or three choices. Correct first choices contributed 6.20 expected hits and second choices added 0.50, giving an expected accuracy of **6.70/14 (47.86%)**. The person controlled contact location and repetition. The model received a fixed recording. This comparison cannot estimate a general human–model gap.

### 03　Model experiments

Start with the <a href="https://yujie-jia.github.io/touch-what-matters/?object=N&view=R3#model-inputs" target="_blank" rel="noopener noreferrer">braised egg</a>. Pause at the start of the hold and switch views. Try the <a href="https://yujie-jia.github.io/touch-what-matters/?object=M&view=R5#model-inputs" target="_blank" rel="noopener noreferrer">pen</a> and <a href="https://yujie-jia.github.io/touch-what-matters/?object=H&view=R5#model-inputs" target="_blank" rel="noopener noreferrer">beef</a>. The viewer keeps the press and relative time when you change objects. **Model input** opens the exact JPEG attachments. Object photos and replay videos are for visitors only.

| View | Input for one three-press record | Images |
|---|---|---:|
| R1 Camera | One resting reference, then 80 frames per press in four sheets | 13 |
| R2 Hold field | One 6 × 4 field of median displacement vectors per hold | 3 |
| R3 Motion | Full horizontal and vertical displacement traces plus 80 fields per press | 15 |
| R4 Force and travel | Baseline-corrected force over time and travel, with a hold detail | 3 |
| R5 Fusion | The same R3 and R4 images interleaved by press | 18 |
| L0 Text control | Task and candidate list only | 0 |

All objects use the same time grid and color scales. Marker magnitude spans 0–10 px and signed components span ±10 px. The foam-only recording is a separate control and never enters the 14 choices. Force reflects the probe, foam, object and support together. Source group 08 was confirmed as F, wafer biscuits.

### 04　Model experiment results

We ran `gpt-6.3-astra` in **252 fresh sessions**. Each view has three shuffled blocks of 14 objects, reusing one physical placement per object. The first choice is the primary score. Top-2 and Top-3 come from the same ranking. One malformed R5 response counts as a miss.

| View | Top-1 | Top-2 | Top-3 | Expected accuracy |
|---|---:|---:|---:|---:|
| R1 Camera | 3/42 (7.14%) | 5/42 (11.90%) | 9/42 (21.43%) | 2.90/42 (6.90%) |
| R2 Hold field | 3/42 (7.14%) | 5/42 (11.90%) | 9/42 (21.43%) | 2.88/42 (6.86%) |
| R3 Motion | 3/42 (7.14%) | 8/42 (19.05%) | 10/42 (23.81%) | 3.47/42 (8.26%) |
| R4 Force and travel | 2/42 (4.76%) | 5/42 (11.90%) | 7/42 (16.67%) | 2.31/42 (5.50%) |
| R5 Fusion | 3/42 (7.14%) | 7/42 (16.67%) | 13/42 (30.95%) | 3.93/42 (9.36%) |
| L0 Text control | 3/42 (7.14%) | 4/42 (9.52%) | 9/42 (21.43%) | 3.00/42 (7.14%) |
| Uniform guess | 7.14% | 14.29% | 21.43% | 7.14% |

The model divides 100% among three candidates. **Expected accuracy** is the mean share assigned to the correct object across all 42 trials in a view. Unlisted objects and invalid responses contribute zero. <a href="https://yujie-jia.github.io/touch-what-matters/model/expected-accuracy.csv" target="_blank" rel="noopener noreferrer">Download human and model scores by rank (CSV)</a>

R3, the prespecified primary view, favored tissues in 35/42 trials. R1 favored the egg in 34/42. R5 had the highest Top-3 count, but excluding the egg left both R3 and R5 at 10/39. Results apply to these objects at these placements.

**Can the model read the plots?** In a separate check, the model correctly copied all 84 specified displacement values and estimated peak forces with a mean absolute error of 0.033 N. It picked the right object only 2 times in 28 sessions. These calls are excluded from the table. [Read Appendix C and inspect the responses](benchmark/diagnostics/).

## Reproduce the study

<a href="https://huggingface.co/datasets/jyj1007/touch-what-matters/resolve/main/review.zip" target="_blank" rel="noopener noreferrer">Offline viewer</a> · <a href="https://huggingface.co/datasets/jyj1007/touch-what-matters/resolve/main/agent-inputs.zip" target="_blank" rel="noopener noreferrer">Anonymous trials</a> · [Trial records](benchmark/results/) · <a href="https://huggingface.co/datasets/jyj1007/touch-what-matters/resolve/main/reproduce.zip" target="_blank" rel="noopener noreferrer">Scoring kit</a> · <a href="https://huggingface.co/datasets/jyj1007/touch-what-matters/tree/main/processed" target="_blank" rel="noopener noreferrer">Processed data</a> · <a href="https://huggingface.co/datasets/wzlllong/active-tactile-3cycles" target="_blank" rel="noopener noreferrer">Source recordings</a>

Extract the scoring kit and run these commands inside `scoring-kit` with Python 3.12. They rebuild and compare 16 tables using the saved replies. No model account is needed.

~~~sh
python -m pip install numpy==2.2.6
python pipeline/score.py --input results/responses.jsonl --out recomputed
python pipeline/alignment.py --results recomputed
python compare.py
~~~

For a new evaluation, follow the [benchmark guide](benchmark/README.md). Give each new session only one prompt and its ordered image attachments. Keep answer keys, previous predictions and the viewer out of the session.

## Citation

<a href="https://yujie-jia.github.io/touch-what-matters/#paper" target="_blank" rel="noopener noreferrer">Paper page</a> · [PDF](paper/Touch-What-Matters.pdf) · [BibTeX](paper/Touch-What-Matters.bib) · [Citation file](CITATION.cff)

<details>
<summary>Show BibTeX</summary>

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

## Linux capture and replay tools

The [software guide](software/README.md) covers the camera, robot streams, synchronized replay and timestamped annotations. The included [demo](software/data/SIM_DEMO/) uses synthetic data. All recognition trials use recorded measurements.

> **Hardware restriction.** The bundled motion scripts are restricted to verified free-space paths. Do not use them to press samples. There is no contact force cutoff. The software controls do not replace a physical emergency stop.

<details>
<summary>Installation, offline replay, annotations and known limitations</summary>

Use a Linux desktop with Python 3.10–3.13 and `venv`. The first installation needs internet access. From the repository root, open the simulated three-cycle recording without connecting hardware.

~~~sh
./setup.sh
./run.sh replay
~~~

![Simulated replay showing the camera, markers, motion and force](docs/images/replay.png)

Jump to the second bottom-arrival event at 8.0 s. The demo contains 422 frames, 1,505 robot samples and 21 events over 15.05 s. Pixel displacement is not a calibrated pressure measurement.

[Demo video](software/data/SIM_DEMO/dashboard.mp4) · [Configuration template](software/config.example.yaml) · [Legacy offline simulator](website/README.md)

| Action | Command |
|---|---|
| Simulate capture | `./run.sh` |
| Open the demo with notes | `./run.sh player software/data/SIM_DEMO` |
| Replay a session | `./run.sh replay "SESSION"` |
| Play an MP4 | `./run.sh player "VIDEO.mp4"` |
| Export a chart or video | `./run.sh chart "SESSION"` / `./run.sh video "SESSION"` |
| Export to a new CSV | `./run.sh markers software/data/SIM_DEMO markers_new.csv` |
| Run offline checks | `./run.sh validate` / `./run.sh test` |

### Trace a recording

![Player and time-linked notes](docs/images/player.png)

The required sample and notes fields are stored in `metadata.json` under `experiment.sample` and `experiment.notes`. Open a session folder, enter the author and note, optionally link the current video timestamp, and press **Ctrl+S**. Decisions and subsequent notes retain their history in `experiment_notes.json`. Opening just an MP4 gives playback only. Back up the entire folder.

Each local session in `software/data/` includes metadata and quality checks, `robot.csv`, `events.csv`, `camera_frames.csv`, `frames/` and `reference.png`. Use the CSV timestamps for precise alignment. The repository ships only the simulated session in this folder.

### Known limitations

The root motion script and its counterpart in `software/` differ in their dwell-speed checks. See [the dwell test](software/tests/test_dwell.py) and the [operator guide](software/README.md). Stopping the recorder or closing the launcher does not stop the arm. Offline tests do not establish hardware readiness.

</details>
