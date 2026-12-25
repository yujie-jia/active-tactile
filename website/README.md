# Active Tactile · 项目网站

[访问私有站点](https://active-tactile.zhilongwan666.chatgpt.site) · [信号回放](https://active-tactile.zhilongwan666.chatgpt.site/#replay) · [返回实验台](../README.md)

![网页首屏](../docs/images/website.jpg)

## 本地浏览

下载仓库并解压，保持 `website/` 内的文件相对位置不变。双击 `index.html` 即可查看，也可以在仓库根目录运行以下命令，然后访问 [本地预览](http://127.0.0.1:4763/)。

```bash
python3 -m http.server 4763 --directory website --bind 127.0.0.1
```

网页无需构建或连接设备。照片、字体、视频和回放数据均随网页提供。GitHub 链接与在线站点需要联网，两者的访问权限彼此独立。

## 查看三循环

- 选取轮次可到达该轮最低点停留的中间时刻。拖动时间轴或点击曲线对照 Z 轴力和末端位移。
- 点击「热力图」或「点阵」切换视图。悬停、轻触标记点，或聚焦图像后按方向键查看单点位移。
- 热力图在 4 列 × 6 行标记点之间做双线性插值，单位为像素。首页和页尾的点阵动画仅作装饰。
- 演示视频与数据下载均来自 [SIM_DEMO](../software/data/SIM_DEMO/)，与照片中的实物样品无一一对应关系。样品页介绍观察方法，不给出实测结论。

## 文件

| 文件 | 内容 |
| --- | --- |
| `index.html`、`style.css` | 中文内容、桌面与移动布局 |
| `app.js` | 视频、时间轴、图表、样品热点 |
| `surface.js` | 支持减少动态效果的点阵动画 |
| `assets/signals.js` | 422 帧标记点位移、1,505 条机器人读数、21 个事件，按主机相对时间对齐 |
| `assets/SIM_DEMO.zip` | 机器人、标记点和事件 CSV 及单位说明 |
| `assets/simulation.mp4` | 模拟指标视频 |
| `assets/*.webp` | 实验装置与样品实拍图 |
| `assets/*.woff2` | 本地字体，附 [Inter](assets/inter-license.txt) 和 [Instrument Serif](assets/instrumentserif-license.txt) 授权文本 |

仓库保存静态网站源文件。提交到 GitHub 不会自动更新在线站点。
