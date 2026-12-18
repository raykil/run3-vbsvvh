import os, sys, time
import matplotlib.pyplot as plt
from matplotlib.colors import to_rgba
import mplhep as hep
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from functions import *

REGIONS = ('D', 'B+D', 'C+D')

def loadCategorizerEvents(tag, region, signal, include=['*'], exclude=[]):
    """VBSVVH categorizer output, renamed to RDF parquet fields."""
    path    = os.path.expanduser(f"~/VBSVVH/results/{tag}")
    columns = ['weight', 'VBS_score', f'ABCD_score_{signal}', 'LHE_*']
    toRDF   = lambda e: ak.zip({f.replace('VBS_score', 'vbs_score').replace('ABCD_score', 'ABCDscore'): e[f] for f in e.fields})
    return {name: toRDF(e) for year in sorted(os.listdir(path)) for name, e in LoadEvents(f"{path}/{year}/{region}/nominal", include, exclude, columns).items()}

def computeGrid(events, signal, binEdges):
    """
    Grid = Cumulative nEvents that fall into [0, cut) in vbs & abcd cuts of a corresponding grid.
    """
    vbs_score = ak.to_numpy(events.vbs_score)
    abc_score = ak.to_numpy(events[f'ABCDscore_{signal}'])
    weights   = ak.to_numpy(events.weight)

    weightedGrid = np.zeros((len(binEdges),) * 2)
    rawcountGrid = np.zeros((len(binEdges),) * 2)
    weightedGrid[1:, 1:] = np.histogram2d(vbs_score, abc_score, bins=[binEdges, binEdges], weights=weights)[0].cumsum(0).cumsum(1)
    rawcountGrid[1:, 1:] = np.histogram2d(vbs_score, abc_score, bins=[binEdges, binEdges], weights=None   )[0].cumsum(0).cumsum(1)
    return weightedGrid, rawcountGrid

def countSidebandEvents(grid, rect, ux, uy): # u = upper. Indices of grid corresponding to SR cut (or the scanned split).
    x0, x1, y0, y1 = rect
    targetYield = lambda x0, x1, y0, y1: grid[x1, y1] - grid[x0, y1] - grid[x1, y0] + grid[x0, y0]
    A = targetYield(ux, x1, uy, y1)
    B = targetYield(ux, x1, y0, uy)
    C = targetYield(x0, ux, uy, y1)
    D = targetYield(x0, ux, y0, uy)
    return np.array([A, B, C, D])

def scan(wghGrid, rawGrid, binEdges, SRthld, step, minCount=10):
    N = len(binEdges)-1
    ux, uy = (round(cut/step) for cut in SRthld)
    LAYOUTS = {
        'D'  : ((0, ux, 0, uy), range(1, ux), range(1, uy)), 
        'B+D': ((0, N , 0, uy), [ux]        , range(1, uy)), 
        'C+D': ((0, ux, 0, N ), range(1, ux), [uy])
    }
    r_k = {}
    for region, (rect, u1s, u2s) in LAYOUTS.items():
        u1, u2 = (g.ravel() for g in np.meshgrid(u1s, u2s))
        goodStats  = countSidebandEvents(rawGrid, rect, u1, u2).min(axis=0) >= minCount
        A, B, C, D = countSidebandEvents(wghGrid, rect, u1, u2)[:, goodStats]
        r_k[region] = (A*D)/(B*C) - 1
    return r_k

def summary(args, BCD, r_k):
    B, C, D = BCD
    stats_dict = {}
    for region, r in r_k.items():
        stats_dict[region] = {
            'steps': len(r),
            'r_avg': float(np.mean(r)) if len(r) else np.nan,
            'r_std': float(np.std(r)) if len(r) else np.nan
        }
    summary_dict = {
        'tag'      : args.tag,
        'signal'   : args.signal,
        'kind'     : args.kind,
        'SRcutPair': list(args.SRcutPair),
        'step'     : args.step,
        'BCD'      : [B, C, D],
        'predA'    : B * C / D,
        'regions'  : stats_dict,
    }
    summary_dict['closure_syst'] = float(np.nanmax([abs(s['r_avg']) for s in summary_dict['regions'].values()])) # max |r_avg|
    return summary_dict

def saveJSON(summary_dict, path):
    import json
    with open(path, 'w') as f: json.dump(summary_dict, f, indent=4, default=float)
    print(f"\033[1;32mSaved {path.replace('/users/jkil/run3-vbsvvh/', '')}\033[0m")

def plotRHist(r_k, summary_dict, path):
    fig, ax = plt.subplots()
    for region, color in zip(REGIONS, ('tab:blue', 'tab:orange', 'tab:green')):
        s = summary_dict['regions'][region]
        legend_label = rf"{region} ($\bar{{r}}$ = {s['r_avg']:+.3f} $\pm$ {s['r_std']:.3f})"
        counts, _, _ = ax.hist(np.clip(r_k[region], -1.5, 3), bins=np.linspace(-1.5, 3, 46), histtype='stepfilled', lw=2, edgecolor=color, facecolor=to_rgba(color, 0.15), label=legend_label)
        ax.vlines(s['r_avg'], 0, counts.max(), color=color, ls='--', lw=2) # mean line
        # ax.fill_between([s['r_avg'] - s['r_std'], s['r_avg'] + s['r_std']], 0, counts.max(), color=color, alpha=0.1, lw=0) # std band
    ax.set(yscale='log', xlabel=rf"$r = (A' - \hat{{A}}')/\hat{{A}}'$ ({summary_dict['kind']})", ylabel='n Grid Points')
    ax.grid()
    ax.set_ylim(top=1e4)
    ax.set_xlim([-1.5,2.5])
    ax.legend(fontsize=18, markerfirst=False) # labels before handles -> right-aligned text
    fig.text(0.16, 0.79, f"{summary_dict['tag']}\n{summary_dict['signal']}", size='x-small', color='darkslategray')
    hep.cms.label('Preliminary', data=summary_dict['kind'] == 'data', ax=ax, rlabel='')
    fig.savefig(path, bbox_inches='tight', dpi=300)
    print(f"\033[1;32mSaved {path.replace('/users/jkil/run3-vbsvvh/', '')}\033[0m")

def plotRStat(summary_dict, path):
    kind  = summary_dict['kind']
    stats = [summary_dict['regions'][region] for region in REGIONS]
    fig, ax = plt.subplots(figsize=(10, 8))
    ax.errorbar(np.arange(3), [s['r_avg'] for s in stats], yerr=[s['r_std'] for s in stats], fmt='o', mfc='k' if kind == 'data' else 'w', color='k', capsize=4, label=f"{kind} sidebands")
    ax.axhline(0, color='k', lw=0.8)
    ax.margins(y=0.25) # headroom for the channel text
    ax.set(xticks=range(3), xticklabels=REGIONS, xlim=(-0.5, 2.5), xlabel='scanned region', ylabel='mean and sd of r over steps')
    ax.legend()
    fig.text(0.15, 0.81, f"{summary_dict['tag']}\n{summary_dict['signal']}", size='x-small', color='darkslategray')
    hep.cms.label('Preliminary', data=kind == 'data', ax=ax, rlabel='')
    fig.savefig(path, bbox_inches='tight', dpi=300)
    print(f"\033[1;32mSaved {path.replace('/users/jkil/run3-vbsvvh/', '')}\033[0m")

if __name__ == "__main__":
    parser = ArgumentParser(description='ABCD closure from data sidebands (HIG-24-003 method), with an MC cross-check.')
    parser.add_argument('-t', '--tag'   , default='run2_1FJ'     , choices=['run2_1FJ', 'run2_2FJ', 'run3_1FJ', 'run3_2FJ'])
    parser.add_argument('-s', '--signal', default='c2v1p0_c3_1p0', choices=['c2v1p0_c3_1p0', 'c2v1p0_c3_10p0', 'c2v1p5_c3_1p0'], help='ABCDNet benchmark model.')
    parser.add_argument('-k', '--kind'  , default='data'         , choices=['data', 'mc'], help='data: closure systematic; mc: cross-check (bkg only).')
    parser.add_argument('-c', '--SRcutPair', default=(0.83, 0.71), type=float, nargs=2, metavar=('VBS', 'ABCD'), help='Region A cuts: vbs_score >= VBS & ABCDscore >= ABCD.')
    parser.add_argument('--step'           , default=0.01        , type=float, help='Grid step in both scores; SR cuts must lie on it.')
    parser.add_argument('-r', '--region'   , default=None        , choices=['1FJ_WWH', '1FJ_VZH', '2FJ_VZH'], help='Use VBSVVH categorizer output of this region instead of RDF parquets.')
    args = parser.parse_args()

    # —————————— Load model & events ——————————————————————————————————————————————————
    scriptPath = os.path.dirname(os.path.abspath(__file__))
    run, nFJ   = args.tag.split('_')
    if args.region and args.region[:3] != nFJ: parser.error(f"{args.region} is not a {nFJ} region")
    columns    = ['weight', 'passes_2lep_nom', 'vbs_score', 'FJ?_Hbb', 'LHE_*', f'ABCDscore_{args.signal}']
    loadKwargs = {'include': ['*_Run20*']} if args.kind == 'data' else {'exclude': ['*_Run20*', 'VBS*H_*']}
    if args.region:
        events = loadCategorizerEvents(args.tag, args.region, args.signal, **loadKwargs)
    else:
        events = LoadEvents(f"{RDFparqPath}/{args.tag}", columns=columns, **loadKwargs)

    if args.kind=='mc': events = removeDYstitchOverlap(events)
    events = ak.concatenate(events.values())

    # —————————— Cutflow ——————————————————————————————————————————————————
    if not args.region: # categorizer output is already selected
        trainCut   = (events.weight > 0) & (events.vbs_score != -999) & events.passes_2lep_nom
        events     = events[trainCut]
        FJCut      = ((events.FJ1_Hbb >= 0.1) | ak.fill_none(events.FJ2_Hbb >= 0.1, False))
        events     = events[FJCut]
    vbsCut, abcCut = args.SRcutPair
    blindedCut = ~((events.vbs_score >= vbsCut) & (events[f'ABCDscore_{args.signal}'] >= abcCut))
    if args.kind == 'data': events = events[blindedCut]

    # —————————— Scan closures ——————————————————————————————————————————————————
    binEdges = np.linspace(0, 1, round(1/args.step)+1)
    weightedGrid, rawcountGrid = computeGrid(events, args.signal, binEdges)
    nBins = len(binEdges)-1
    ux = round(args.SRcutPair[0]/args.step)
    uy = round(args.SRcutPair[1]/args.step)
    A, B, C, D = countSidebandEvents(weightedGrid, (0, nBins, 0, nBins), ux, uy)
    r_k = scan(weightedGrid, rawcountGrid, binEdges, args.SRcutPair, args.step)
    summary_dict = summary(args, (B, C, D), r_k)

    # —————————— Saving and plotting ——————————————————————————————————————————————————
    plt.style.use(hep.style.CMS)
    outputPath = f"{scriptPath}/{time.strftime('%y%m%d')}_ABCDclosure/{run}_{args.region or nFJ}/{args.signal}_{args.kind}"
    os.makedirs(os.path.dirname(outputPath), exist_ok=True)
    saveJSON(summary_dict, f"{outputPath}.json")
    plotRHist(r_k, summary_dict, f"{outputPath}_rHist.png")
    plotRStat(summary_dict, f"{outputPath}_rStat.png")