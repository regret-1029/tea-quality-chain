# tea-quality-chain · 茶叶全链路质检系统

[English](#english) | [中文](#中文)

---

## 中文

**镜头茶叶产业链质量检测** — 一个基于相机/机器视觉的茶叶全链路质量检测系统，覆盖从茶园到包装溯源的五个环节：

| # | 阶段 | 检查内容 |
|---|---|---|
| 1 | 种植监测 cultivation | 茶园冠层健康：绿度、均匀度、病斑 |
| 2 | 采摘分级 harvest | 鲜叶等级：嫩度、黄叶比例、均匀度 |
| 3 | 加工 processing | 干茶品质：焦糊、霉变、干燥均匀度 |
| 4 | 包装 packaging | 包装完整：填充、污渍破损、标签可读性 |
| 5 | 溯源 traceability | 批次记录完整性 + 账本哈希链校验 |

GitHub 上现有的茶叶视觉项目大多是单点工具（分级、病害、茶粉检测），本项目是**全链路**的：同一批次走完五个环节，每一步的结果写入**只追加账本（append-only JSONL + SHA-256 哈希链）**，可校验、可防篡改，最后输出 JSON + Markdown 质检报告。

### 诚实说明（请先读）

- **本项目是规则式（rule-based）可解释评分，没有训练好的机器学习模型，也不声称任何真实世界准确率。** 所有分数都是公开的图像特征加权组合，阈值见 [`docs/thresholds.md`](docs/thresholds.md)。
- 阈值是基于茶叶常识设定的**初始值**，必须用真实标注样本标定后才能用于生产。`docs/thresholds.md` 说明了每个阈值的依据和标定方法。
- 自带演示图片是程序生成的合成图，仅用于验证流程跑通，**不代表真实茶叶样本**。

### 安装

```bash
python -m pip install -e .        # 仅需 Python 3.11+；Pillow 可选
# 或直接用源码目录运行，无需安装：
python -m tea_chain --help
```

Pillow 只用于读取 JPG/PNG；不装 Pillow 也能用 PPM 图片跑完整流程（核心评分只依赖像素数组）。

### 使用

```bash
# 1. 演示：生成合成样张并跑完 5 个环节
python -m tea_chain demo

# 2. 检查单张图片的单个环节
python -m tea_chain inspect --image demo_samples/harvest.png --stage harvest

# 3. 批量检查一个目录（文件名如 cultivation.png / harvest.png / ...）
python -m tea_chain batch --dir demo_samples --out out \
    --batch-id YN-2026-1207-01 --origin "云南 · 普洱" \
    --cultivar "大叶种" --harvest-date 2026-12-07

# 4. 校验账本是否被篡改
python -m tea_chain verify-ledger out/ledger.jsonl
```

### 评分等级

| 等级 | 分数 | 含义 |
|---|---|---|
| A | ≥ 85 | 优秀，通过 |
| B | ≥ 70 | 良好，通过 |
| C | ≥ 55 | 合格，通过（有备注） |
| Reject | < 55 | 不合格，**不得进入下一环节** |

批次总评取**最差环节**的等级——链条的强度取决于最弱的一环。

### 项目结构

```
tea_chain/
  models.py    批次、环节结果、等级（A/B/C/Reject）
  image.py     图片读取（Pillow 可选 / PPM 内置）+ 颜色特征提取
  stages.py    五个环节的评分规则与阈值
  ledger.py    只追加 JSONL 账本 + SHA-256 哈希链 + 校验
  report.py    JSON / Markdown 报告渲染
  demo.py      确定性合成样张生成器（固定种子）
  cli.py       命令行入口
tests/         unittest 测试（模型、特征、环节、账本、CLI、确定性）
docs/thresholds.md   全部阈值及依据
```

### 测试

```bash
python -m unittest discover -s tests -v
```

### 标定

拿到真实样本后，按 `docs/thresholds.md` 末尾的标定流程调整 `tea_chain/stages.py` 和 `tea_chain/image.py` 中的阈值，并补充测试用例。不要只改数字不改文档。

---

## English

**Camera-based tea industry-chain quality inspection** — a rule-based, explainable system covering five stages from field to shelf: cultivation monitoring, harvest grading, processing, packaging, and traceability. Each batch's stage results are written to an append-only JSONL ledger chained with SHA-256 hashes (tamper-evident), and a JSON + Markdown report is produced.

### Honest notes

- This is **rule-based scoring, not a trained ML model**, and it makes **no real-world accuracy claims**. Every score is a documented weighted combination of image features; see [`docs/thresholds.md`](docs/thresholds.md).
- Thresholds are starting values based on general tea knowledge and **must be calibrated with real labelled samples** before production use.
- The built-in demo images are synthetic (program-generated) and only prove the pipeline runs end to end.

### Install

```bash
python -m pip install -e .   # Python 3.11+; Pillow optional
python -m tea_chain --help
```

Pillow is only needed to read JPG/PNG. Without it, PPM images work end to end (core grading works on plain pixel arrays).

### Usage

```bash
python -m tea_chain demo                                   # synthetic full-chain demo
python -m tea_chain inspect --image demo_samples/harvest.png --stage harvest
python -m tea_chain batch --dir demo_samples --out out --batch-id YN-2026-1207-01
python -m tea_chain verify-ledger out/ledger.jsonl
```

### Grades

A ≥ 85, B ≥ 70, C ≥ 55 (pass with notes), Reject < 55 (batch must not proceed). The batch's overall grade is its **worst stage grade**.

### Tests

```bash
python -m unittest discover -s tests -v
```

### License

MIT — see [LICENSE](LICENSE).
