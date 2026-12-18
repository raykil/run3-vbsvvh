#!/usr/bin/env python3
"""Cutflow yields of the 2L OS OF 1FJ and 2L OS SF 2FJ channels, from the cutflow histograms in the VBSVVH categorizer out.pkl files.
Prints the rows of the cutflow tables in the "Event selection" subsections of AN-26-009:
    2losof1fj:tab:cutflow_run2, 2losof1fj:tab:cutflow_run3 in sections/channel_2LEP_OSOF_1FJ.tex
    2lossf2fj:tab:cutflow_run2, 2lossf2fj:tab:cutflow_run3 in sections/channel_2LEP_OSSF_2FJ.tex
Samples are grouped and overlap-removed as in presel_yields_2L.py, so the last rows match tab:channel_yld_summary.
Ex) python cutflow.py --nfj 1FJ --run run2
"""
import argparse, pickle, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from functions import chooseOverlaps
from presel_yields_2L import CHANNELS, SIGNALS, group_of, load_short_to_full, yields

CHANNEL = {"1FJ": "OS OF 1FJ", "2FJ": "OS SF 2FJ"}
KEYS = [*SIGNALS, "bkg", "data"]
ROWS = {  # one per categorizer region cut, preceded by the preselection (cut index 0)
    "1FJ": [
        "Preselection", 
        "Two leptons", 
        "Opposite charge", 
        r"$\Delta R(\ell_1,\ell_2) > 0.5$",
        r"e$\mu$, or same flavor off the \PZ peak", 
        "One AK8 jet (nominal)", 
        "One AK8 jet away from the leptons",
        "b-jet veto", 
        r"$\geq 2$ AK4 jets"
    ],
    "2FJ": [
        "Preselection", 
        "Two leptons", 
        "Opposite charge", 
        "Same flavor", 
        r"$\Delta R(\ell_1,\ell_2) > 0.5$",
        r"$81 \leq m_{\ell\ell} \leq 101\GeV$", 
        "Two AK8 jets (nominal)", 
        "Two AK8 jets away from the leptons",
        "b-jet veto", 
        r"$\geq 2$ AK4 jets"
    ],
}


def cut_yields(cutflow, region):
    if region not in list(cutflow.axes["region"]):  # dataset with no preselected events
        return np.zeros(cutflow.axes["cut"].size)
    return cutflow[{"region": region}].project("h_pt", "cut").values(flow=True).sum(axis=0)[1:-1]  # h_pt overflow holds events without an H candidate


def cutflow_yields(results, run, suffix, region, rejected):
    total = dict.fromkeys(KEYS, 0.)
    for out_pkl in sorted(Path(results, f"{run}_{suffix}").glob("*/out.pkl")):
        for sample, shifts in pickle.loads(out_pkl.read_bytes()).items():
            if sample in rejected:
                continue
            group = group_of(sample)
            key = next(s for s in SIGNALS if s in sample) if group == "sig" else "data" if group == "data" else "bkg"
            total[key] = total[key] + cut_yields(shifts["nominal"]["cutflow"], region)
    return total


def fmt(key, value):
    if key in SIGNALS:
        return f"{value:#.3g}"
    if key == "bkg":
        return f"{value:,.1f}".replace(",", r"\,")
    return f"{int(round(value)):,}".replace(",", r"\,")


def main(args):
    suffix, region, flavor_cut = CHANNELS[CHANNEL[args.nfj]]
    rejected = {short for short, full in load_short_to_full(args.name_map).items() if full in chooseOverlaps()}
    total = cutflow_yields(args.results, args.run, suffix, region, rejected)
    for i, name in enumerate(ROWS[args.nfj]):
        print(f"{name} & " + " & ".join(fmt(k, total[k][i]) for k in KEYS) + r" \\")

    if args.nfj == "1FJ":  # e mu part of the final selection, read from the region skims as in presel_yields_2L.py
        emu = yields(args.results, args.run, suffix, region, flavor_cut, rejected)
        emu["bkg"] = sum(v for k, v in emu.items() if k not in [*SIGNALS, "data"])
        print(r"OF requirement & " + " & ".join(fmt(k, emu[k][0]) for k in KEYS) + r" \\")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--nfj", required=True, choices=["1FJ", "2FJ"], help="1FJ: 2L OS OF 1FJ (signal_wwh), 2FJ: 2L OS SF 2FJ (signal_wzh_zzh_2FJ)")
    parser.add_argument("--run", required=True, choices=["run2", "run3"])
    parser.add_argument("--results", default="/users/jkil/VBSVVH/results", help="VBSVVH categorizer output dir")
    parser.add_argument("--name-map", default="/users/jkil/VBSVVH/rename_to_old_names.py", help="file defining SHORT_TO_FULL")
    main(parser.parse_args())
