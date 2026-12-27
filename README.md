# ParaFormer: A Hybrid Graph Neural Network and Transformer Approach for Pre-Routing Parasitic RC Prediction

Official implementation of the paper

> Jongho Yoon, Jakang Lee, Donggyu Kim, Junseok Hur, and Seokhyeong Kang,
> "ParaFormer: A Hybrid Graph Neural Network and Transformer Approach for Pre-Routing Parasitic RC Prediction,"
> *30th Asia and South Pacific Design Automation Conference (ASP-DAC)*, 2025.
> [https://doi.org/10.1145/3658617.3697599](https://doi.org/10.1145/3658617.3697599)

ParaFormer predicts the parasitic RC of every net of a placed design before routing, and writes it as a
SPEF file for timing and power analysis. The trained models of the paper
are in `predict/pretrained/`. The synthesized netlists, the P&R results and the dataset are not included.

## Setup

```bash
conda env create -f environment.yml
conda activate paraformer
python tests/test_pipeline.py     # smoke test, no EDA tool needed
```

## Usage

`<P&R results>/<design>/<option>/` holds the placed (`placement.enc`) and routed (`route.enc`) Innovus
databases of a design.

```bash
# 0. P&R of the synthesized netlists (Cadence Innovus, ASAP7)
cd pnr
python main.py --syn_dir <synthesized netlists> --pdk_dir <ASAP7 files> --pnr_dir <P&R results>

# 1. Extract the features and labels (Cadence Innovus)
cd ../extract
python main.py --pnr_dir <P&R results> --out_dir <extracted data>

# 2. Build the graphs
cd ../predict
python load_data.py -p <extracted data>

# 3. Train
python main.py --gradnorm      # ParaFormer with GradNorm (Ours-G)
python main.py                 # ParaFormer (Ours)
python main.py -m hgnn         # HGNN baseline
python main.py -m gnn          # GNN baseline

# 4. Predict the RC of each net
python test.py -c checkpoint/paraformer_grad/run_0/best.pth -s result/paraformer_grad
python test.py -c pretrained/paraformer_grad.pth -s result/paper_grad     # trained model of the paper
python test.py -m hgnn -c pretrained/hgnn.pth -s result/paper_hgnn
python ml.py -s result/ml      # ML baseline (XGBoost), training and prediction

# 5. Write the predicted RC as SPEF files
cd ../spef
python get_spef_predict.py --data_dir <extracted data> --pred_dir ../predict/result/paraformer_grad

# 6. Timing and power analysis (Synopsys PrimeTime)
cd ../sta
python main.py --data_dir <extracted data> --lib_dir <libraries> --steps route paraformer_grad

# 7. Compare with the post-route analysis
cd ../compare
python compare_results.py --data_dir <extracted data> --prediction paraformer_grad
```

## GradNorm

Eq. (5) of the paper is printed incorrectly. The weight of the loss of task `i` used in the experiments of
the paper, and by `--gradnorm`, is

```
as printed:  w_i(t+1) = w_i(t) * (|G_i| / mean_j |G_j|) ** gamma
correct:     w_i      = (mean_j |G_j| / |G_i|) ** gamma,   gamma = 1.5
```

The task with the larger gradient norm `|G_i|` gets the smaller weight, and the previous weight is not
multiplied in: the weight of a step depends only on the gradients of that step.

## Results

Average over the four test designs with the models in `predict/pretrained/`, one training run per model, and `ml.py`
for ML. Table 4 is measured on new layouts, so its values differ from the printed ones.

| Model | Table 2 R (R2) | Table 2 C (R2) | Table 4 wire delay (R2) | Table 4 cell delay (R2) | Table 4 power (MAPE, %) |
|---|---|---|---|---|---|
| ML | 0.860 | 0.888 | 0.848 | 0.887 | 4.39 |
| GNN | 0.973 | 0.908 | 0.837 | 0.903 | 4.10 |
| HGNN | 0.972 | 0.935 | 0.906 | 0.927 | 3.33 |
| ParaFormer | 0.990 | 0.963 | 0.917 | 0.942 | 3.13 |
| ParaFormer + GradNorm | 0.979 | 0.992 | 0.976 | 0.989 | 0.87 |

> **Note:** The dataset has 16 P&R results per design (the paper states 20).
> RC is predicted for the nets between cells. Nets connected to a top-level port are not included.

## Citation

```bibtex
@inproceedings{yoon2025paraformer,
  title     = {ParaFormer: A Hybrid Graph Neural Network and Transformer Approach for Pre-Routing Parasitic RC Prediction},
  author    = {Yoon, Jongho and Lee, Jakang and Kim, Donggyu and Hur, Junseok and Kang, Seokhyeong},
  booktitle = {Proceedings of the 30th Asia and South Pacific Design Automation Conference (ASP-DAC)},
  year      = {2025},
  doi       = {10.1145/3658617.3697599}
}
```

## Acknowledgement

`predict/nodeformer.py` is adapted from [NodeFormer](https://github.com/qitianwu/NodeFormer).

## License

MIT License (`LICENSE`). The scripts that carry a Cadence or Synopsys header are subject to the terms in that header.
