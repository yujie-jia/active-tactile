# Active Tactile

[Overview](https://active-tactile.zhilongwan666.chatgpt.site/#overview) · [Signal replay](https://active-tactile.zhilongwan666.chatgpt.site/#replay) · [Dataset on Hugging Face](https://huggingface.co/datasets/wzlllong/active-tactile-3cycles) · [Project README](../README.md)

![Active Tactile cover](../docs/images/website.jpg)

## View the site

Open `index.html` directly after downloading the repository. Keep all files in this directory together. To run a local preview, use the following command from the repository root and open [localhost](http://127.0.0.1:4763/).

```bash
python3 -m http.server 4763 --directory website --bind 127.0.0.1
```

The site runs without a build step, a camera, or a robot connection. The website, GitHub repository, and Hugging Face dataset each require separate access. The Hugging Face link opens the experimental dataset. The Simulation Data button downloads the local simulated example. Pushing to GitHub does not update the hosted copy automatically.

## Explore the signals

- Select a cycle to jump to the midpoint of its one-second hold. Drag the timeline or click a plot to compare force and tool motion.
- Switch between **Heatmap** and **Dots**. Hover over a marker, tap it, or focus the grid and use the arrow keys to inspect its displacement.
- The heatmap uses bilinear interpolation between 24 marker readings in pixels. The cover animation is illustrative.
- The example uses [SIM_DEMO](../software/data/SIM_DEMO/). The photographed specimens are independent of the simulation. Their descriptions suggest observations for future experiments.

## Source files

| File | Purpose |
| --- | --- |
| `index.html`, `style.css` | English research page and responsive layout |
| `app.js` | Video playback, signal plots, and specimen selection |
| `surface.js` | Interactive cover animation with reduced-motion support |
| `assets/signals.js` | 422 marker frames, 1,505 robot readings, and 21 events on a common timeline |
| `assets/SIM_DEMO.zip` | Robot, marker, and event CSV files with English labels and unit definitions |
| `assets/simulation.mp4` | English dashboard rendered from the three simulated cycles |
| `assets/rig.webp`, `assets/specimens.webp` | Lab photographs |
| `assets/replay.webp` | Video poster from the second hold |
| `assets/*.woff2` | Locally hosted [Inter](assets/inter-license.txt), [Instrument Serif](assets/instrumentserif-license.txt), and [Newsreader](assets/newsreader-license.txt) fonts |
