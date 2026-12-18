# 视觉方向与取舍

这 20 个候选混合了历史设计运动、信息布局方法、材料效果和特定媒介。它们用来探索同一工作流可有多少种组织方式。表中最后一栏是本次为科学工具设计的检查问题。参考只用于理解规律，样例中不使用参考站点的截图、标志、代码或画作。

| 方向 | 调研入口 | 设计时追问 |
| --- | --- | --- |
| 扁平化 | [daisyUI 的二维风格对照](https://trends.daisyui.com/trend/trend/flat-design/trend/glassmorphism/) | 去掉容器后，能否凭位置和字阶找到操作？ |
| 瑞士国际主义 | [瑞士国家图书馆的国际风格资料](https://www.nb.admin.ch/en/the-international-style-1950-1970) | 不等宽分栏能否共享清楚的左起线和基线？ |
| 便当盒网格 | [Lineage 的 Bento 结构图例](https://lineage.alphausstudio.com/style/bento/) | 最大模块是否给了最需要比较的数据？ |
| Material | [Material 3 色彩角色](https://m3.material.io/styles/color/the-color-system/key-colors-tones) | 导航、当前对象和主操作能否通过成对的容器色和文字色区分？ |
| 毛玻璃 | [Microsoft Acrylic 的层次与使用场景](https://learn.microsoft.com/en-us/windows/uwp/design/style/acrylic) | 能看出同一轮廓在玻璃内外的差别吗？读数是否稳定？ |
| 新拟态 | [Qt 的新拟态界面示例](https://www.qt.io/hubfs/Resource%20Center%20migration/top-10-ui-design-trends-and-techniques-that-will-make-your-products-stand-out.pdf#page=3) | 阴影和实际按下状态是否吻合？ |
| 低多边形 | [Curio 的折面构造](https://designbycurio.com/learn/low-poly-faceted-2013) | 相邻三角面能否组成有明暗方向的整体剪影？ |
| 赛博霓虹 | [Anticode 的暗场用光分析](https://anticode.dev/designs/synthwave-web-design) | 最亮的光源是否来自需要关注的信号？ |
| 实体仪表拟物 | [Figma 对拟物界面的介绍](https://www.figma.com/resource-library/what-is-skeuomorphism/) | 读数窗、按键和灯是否与实际功能一致？ |
| 像素图形 | [Adobe 像素网格与图形轮廓](https://www.adobe.com/uk/products/firefly/discover/pixel-art.html) | 能否保留点阵辨识度，同时让中文和科学数据按原精度绘制？ |
| 工程蓝图 | [美国国家公园管理局的蓝图与蓝晒资料](https://www.nps.gov/subjects/museums/upload/19-09_508.pdf) | 图幅、图签、标尺是否承载真实内容？ |
| 字符终端 | [哥伦比亚大学的 IBM 3270 终端资料](https://www.cc.columbia.edu/cu/computinghistory/3270.html) | 字符列、反显和快捷键能否支撑操作？ |
| 新粗野主义 | [Kraftbase 的新粗野主义案例](https://www.kraftbase.com/blog/neubrutalism-web-design) | 粗边和硬投影有没有明确的优先级？ |
| 包豪斯 | [MoMA 馆藏 Herbert Bayer 讲座海报](https://www.moma.org/collection/works/5101/) | 几何元素能否参与分组或表达真实比例？ |
| 风格派 | [MoMA 的 De Stijl 馆藏索引](https://www.moma.org/collection/terms/de-stijl) | 贯通轴线和非均分色块能否在窗口变化后保留？ |
| 装饰艺术 | [V&A 的 Art Deco 导读](https://www.vam.ac.uk/articles/an-introduction-to-art-deco/) | 去掉金色后还能否通过轴线与阶梯认出构图？ |
| 新艺术 | [V&A 的 Art Nouveau 导读](https://www.vam.ac.uk/articles/art-nouveau-an-international-style) | 流动边饰能否引向任务，同时远离图表？ |
| 编辑排版 | [Figma 的屏幕网格研究](https://www.figma.com/blog/grid-systems-for-screen-design/) | 正文、图注和边注能否自然地引导阅读？ |
| 孟菲斯 | [Design Museum 的 Ettore Sottsass 档案](https://designmuseum.org/designers/ettore-sottsass) | 错位、图案和不规则形体有没有保持可控的节奏？ |
| 孔版套印 | [Emily Carr University 的专色与叠印色样](https://palette.ecuad.ca/comdtech/risograph/colour-reference-charts/) | 两墨相交处是否可见第三色，文字和坐标是否套准？ |

## 共同尺度

色轮和图像取色分别参考 [Adobe Color 色轮](https://color.adobe.com/cn/create/color-wheel) 与[调色板工具](https://color.adobe.com/)。高斯模糊、5×5 分区与色块面积统计是此次工具的实现选择。检查颜色时参考 [W3C 文字对比解释](https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html) 与 [非文本对比解释](https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast)。图表另参考 [Carbon 数据色板](https://charts.carbondesignsystem.com/palettes) 和 [Apple 图表设计](https://developer.apple.com/design/human-interface-guidelines/charts)。

截图评价关注任务可读性、风格辨识度和窗口适应性。单个会话只能提供一个样本，不能据此判断行业分布、总体成功率或某一风格的普适性。
