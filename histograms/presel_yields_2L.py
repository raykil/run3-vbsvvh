#!/usr/bin/env python3
"""Preselection yields of the 2L OS OF 1FJ and 2L OS SF 2FJ channels (AN summary table), from VBSVVH categorizer parquets.
261009 update: This actually prints the yield after the full cutflow!!! -> And actually this number is okay.. for now at least.
"""
import argparse, ast, re, sys
from pathlib import Path
import numpy as np
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from functions import chooseOverlaps
from PlotterTools import LUMI

# LUMI = {"run2": 19.52 + 16.81 + 41.48 + 59.83, "run3": 109.95 + 110.84}
CHANNELS = {  # name: (results suffix, categorizer region, extra cut)
    "OS OF 1FJ": ("1FJ", "signal_wwh", lambda d: d.LeadingLep_flavor != d.SubLeadingLep_flavor),
    "OS SF 2FJ": ("2FJ", "signal_wzh_zzh_2FJ", lambda d: d.LeadingLep_flavor == d.SubLeadingLep_flavor),
}
SIGNALS = ["c2v1p0_c3_1p0", "c2v1p5_c3_1p0", "c2v1p0_c3_10p0"]
GROUPS = [  # first match wins
    ("sig", r"^VBS(WWH|WZH|ZZH)_"),
    ("data", r"_Run20\d\d"),
    ("VVV", r"^(WWW|WWZ|WZZ|ZZZ)"),
    ("ttX", r"^(TTW|TTZ|ttW|ttZ|TTLL|TTLNu|TTH|ttH)"),
    ("ttbar", r"^TT(To|to)"),
    ("single-t", r"^(ST_|TW|TbarW|TBbar|TbarB|TZQB|tZq)"),
    ("DY", r"^DY"),
    ("VV", r"^(WW|WZ|ZZ|GluGlu(To|to)Contin|SSWW|VBS-SSWW)"),
    ("Higgs", r"^(ZH|WplusH|WminusH|GluGluZH|ggZH|GluGluH|VHTo|VBFWH|HZJ|HWJ)"),
    ("V+jets", r"^(WJets|WtoLNu|Wto2Q|ZJets|Zto2Q|EWK)"),
    ("QCD", r"^QCD"),
]


def group_of(sample):
    return next(g for g, pattern in GROUPS if re.search(pattern, sample))


def load_short_to_full(path):
    tree = ast.parse(Path(path).read_text())
    node = next(n for n in tree.body if isinstance(n, ast.Assign) and n.targets[0].id == "SHORT_TO_FULL")
    return ast.literal_eval(node.value)


def yields(results, run, suffix, region, cut, rejected):
    """Returns {key: [sumw, sumw2]} with keys = background groups, 'data', and signal points."""
    out = {}
    for sample_dir in sorted(Path(results, f"{run}_{suffix}").glob(f"*/nominal/*")):
        if sample_dir.name in rejected:
            continue
        d = pd.read_parquet(sample_dir / f"{region}.parq", columns=["weight", "LeadingLep_flavor", "SubLeadingLep_flavor"])
        w = d.weight[cut(d)].to_numpy()
        group = group_of(sample_dir.name)
        key = next(s for s in SIGNALS if s in sample_dir.name) if group == "sig" else group
        out.setdefault(key, np.zeros(2))[:] += [w.sum(), (w**2).sum()] if group != "data" else [len(w), len(w)]
    return out


def main(args):
    rejected = {short for short, full in load_short_to_full(args.name_map).items() if full in chooseOverlaps()}
    for channel, (suffix, region, cut) in CHANNELS.items():
        res = {run: yields(args.results, run, suffix, region, cut, rejected) for run in LUMI}
        print(f"\n===== 2L {channel} ({region}) =====")
        summary = {}
        for run, y in res.items():
            bkg = {k: v for k, v in y.items() if k not in SIGNALS and k != "data"}
            bkg_tot = np.sum(list(bkg.values()), axis=0)
            summary[run] = (y[SIGNALS[0]][0], bkg_tot[0], y["data"][0])
            print(f"--- {run} ({LUMI[run]:.2f} fb^-1)")
            for s in SIGNALS:
                print(f"  sig {s:<15}: {y[s][0]:.4f} +- {np.sqrt(y[s][1]):.4f}")
            print(f"  bkg total          : {bkg_tot[0]:.1f} +- {np.sqrt(bkg_tot[1]):.1f}")
            print(f"  data               : {y['data'][0]:.0f}")
            print(f"  bkg/data           : {bkg_tot[0] / y['data'][0]:.3f}")
            for g, (sw, _) in sorted(bkg.items(), key=lambda kv: -kv[1][0]):
                print(f"    {g:<10}: {sw:12.1f} ({100 * sw / bkg_tot[0]:.1f}%)")
        lumi_scale = LUMI["run2"] / LUMI["run3"]
        ratios = [r3 / r2 * lumi_scale for r2, r3 in zip(summary["run2"], summary["run3"])]
        print("--- scaled run3/run2 (sig, bkg, data): " + ", ".join(f"{r:.2f}" for r in ratios))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", default="/users/jkil/VBSVVH/results", help="VBSVVH categorizer output dir")
    parser.add_argument("--name-map", default="/users/jkil/VBSVVH/rename_to_old_names.py", help="file defining SHORT_TO_FULL")
    main(parser.parse_args())
