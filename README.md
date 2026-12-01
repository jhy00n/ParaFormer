# ParaFormer: A Hybrid Graph Neural Network and Transformer Approach for Pre-Routing Parasitic RC Prediction

Official implementation of the paper

> Jongho Yoon, Jakang Lee, Donggyu Kim, Junseok Hur, and Seokhyeong Kang,
> "ParaFormer: A Hybrid Graph Neural Network and Transformer Approach for Pre-Routing Parasitic RC Prediction,"
> *30th Asia and South Pacific Design Automation Conference (ASP-DAC)*, 2025.
> [https://doi.org/10.1145/3658617.3697599](https://doi.org/10.1145/3658617.3697599)

ParaFormer predicts the parasitic RC of every net of a placed design before routing, and writes it as a
SPEF file for timing and power analysis. The P&R flow, the P&R results and the trained models are not
included.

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
# 1. Extract the features and labels (Cadence Innovus)
cd extract
python main.py --pnr_dir <P&R results> --out_dir <extracted data>

# 2. Build the graphs
cd ../predict
python load_data.py -p <extracted data>

# 3. Train
python main.py --gradnorm      # ParaFormer with GradNorm (Ours-G)
python main.py                 # ParaFormer (Ours)

# 4. Predict the RC of each net
python test.py -c checkpoint/paraformer_grad/run_0/best.pth -s result/paraformer_grad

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

MIT License (`LICENSE`).
