# Xbb tagger scale factors, Run 2 and Run 3

Scale factors (SF) of the GloParT Xbb tagger (XbbVsQCD discriminant) for jets with
m_SD in [40, 250] GeV, measured with the mu-tagged method, for all data-taking periods of
Run 2 (2016 PreVFP/PostVFP, 2017, 2018) and Run 3 (2022 preEE/postEE, 2023 preBPix/postBPix, 2024, 2025).

- Working points for scale factor derivation: 0.5, 0.6, 0.7, 0.8, 0.9, 0.99.
- Up / down variations: `SF + sigma_tot` and `SF - sigma_tot`, as measured with the mu-tagged method.
- pT bins (GeV, AK8 jet pT):
  - Run 2: [250, 300], [300, 400], [400, 450], [450, inf]
  - 2022 to 2025: [250, 300], [300, 350], [350, 425], [425, inf]

## correctionlib files

Files are named `Xbb_SF_<year>.json`, with `<year>` the RDF year string, so they can be loaded
by concatenation on the `year` column (as `Wqq_SF_<year>.json`):

| file | provider era |
|---|---|
| `Xbb_SF_2016preVFP.json` | 2016_PreVFP |
| `Xbb_SF_2016postVFP.json` | 2016_PostVFP |
| `Xbb_SF_2017.json` | 2017 |
| `Xbb_SF_2018.json` | 2018 |
| `Xbb_SF_2022Re-recoBCD.json` | 2022_preEE (2022 C+D) |
| `Xbb_SF_2022Re-recoE+PromptFG.json` | 2022_postEE (2022 E+F+G) |
| `Xbb_SF_2023PromptC.json` | 2023_preBPix (2023 C) |
| `Xbb_SF_2023PromptD.json` | 2023_postBPix (2023 D) |
| `Xbb_SF_2024Prompt.json` | 2024 |
| `Xbb_SF_2025.json` | 2025 |

They are written by `make_xbb_sf_jsons.py` from the files as delivered by the provider (PR #138,
commit 837327abd: `Xbb_SF_<era>.json` and `Xbb_effMC_correctionlib.json`, with the provider's era
names). Each file holds two corrections:

- `Xbb_SF` (`WP`, `pt`, `systematic`): the scale factor, described below.
- `Xbb_eff_MC` (`WP`, `pt`): the candle MC efficiency of true b jets to pass the WP, for the fail
  SF `(1 - SF*eff)/(1 - eff)`. Same structure as `Xbb_SF` without the `systematic` level: `WP` is a
  real number, piecewise linear between the measured WPs. No uncertainty.

`Xbb_effMC_correctionlib.json` is the efficiency as derived (correction `Xbb_effMC`, inputs `era`,
`WP`, `pt`), kept as the record, with the era keys renamed to the RDF year strings. There `WP` is one
of the strings `"0.50"` ... `"0.99"`; the framework reads `Xbb_eff_MC` from the per-era files instead.

With new files from the provider: `python3 make_xbb_sf_jsons.py --provider <folder with them>`.

### How to evaluate scale factor and variation

Example python code

```python
import numpy as np
import correctionlib

cset = correctionlib.CorrectionSet.from_file("Xbb_SF_2017.json")
corr = cset["Xbb_SF"]

corr.evaluate(0.7, 350.0, "nom")                         
corr.evaluate(0.7, 350.0, "up")                          
corr.evaluate(0.7, 350.0, "down")                        
corr.evaluate(0.7, np.array([260., 350., 500.]), "nom")  
```

- Inputs are `WP`, `pt` (GeV) and `systematic` (`nom`, `up`, `down`). `WP` and `pt` must be floats,
integers are rejected.
- Structure: binning on WP, then binning on pT, then the `systematic` category, then a formula
  `[0]+[1]*x` with `x = WP`: the straight line between the SF or up/down variation at the two neighbouring measured WPs.
- A WP outside [0.5, 0.99] raises an error.
- pT outside the bins is clamped: below 250 GeV the first bin is used, above the last bin edge
  (13000 GeV) the last bin is used.
- High pT: the provider's last pT bin (from 450 GeV in Run 2, 425 GeV in Run 3) is open-ended, and its
  SF and uncertainty are used as delivered for all higher pT, as the provider recommends. Unlike Wqq
  (whose measurement ends at 800 GeV), there is no extra high-pT bin and no inflated uncertainty.
- Only true b jets from H->bb get the SF (`FatJet_genMatch` 5 in RDF); Z->bb jets do not, as agreed
  with the provider.

## Values contained in files

### Run 2

**2016 PreVFP**

| pT bin [GeV] | WP 0.5 | WP 0.6 | WP 0.7 | WP 0.8 | WP 0.9 | WP 0.99 |
|---|---|---|---|---|---|---|
| [250, 300] | 1.005 ± 0.052 | 0.995 ± 0.071 | 0.994 ± 0.065 | 0.970 ± 0.070 | 0.945 ± 0.112 | 0.903 ± 0.150 |
| [300, 400] | 0.971 ± 0.033 | 0.973 ± 0.036 | 0.968 ± 0.036 | 0.971 ± 0.041 | 0.968 ± 0.054 | 0.950 ± 0.058 |
| [400, 450] | 0.988 ± 0.047 | 0.985 ± 0.043 | 0.985 ± 0.043 | 0.982 ± 0.049 | 0.968 ± 0.053 | 0.937 ± 0.080 |
| [450, inf] | 0.995 ± 0.024 | 0.998 ± 0.027 | 0.999 ± 0.028 | 0.982 ± 0.031 | 0.970 ± 0.048 | 0.952 ± 0.083 |

**2016 PostVFP**

| pT bin [GeV] | WP 0.5 | WP 0.6 | WP 0.7 | WP 0.8 | WP 0.9 | WP 0.99 |
|---|---|---|---|---|---|---|
| [250, 300] | 0.971 ± 0.046 | 0.961 ± 0.048 | 0.964 ± 0.039 | 0.983 ± 0.042 | 0.985 ± 0.063 | 0.976 ± 0.082 |
| [300, 400] | 0.963 ± 0.037 | 0.957 ± 0.039 | 0.956 ± 0.045 | 0.960 ± 0.050 | 0.952 ± 0.057 | 0.954 ± 0.070 |
| [400, 450] | 0.978 ± 0.028 | 0.977 ± 0.030 | 0.977 ± 0.035 | 0.971 ± 0.051 | 0.958 ± 0.046 | 0.954 ± 0.061 |
| [450, inf] | 0.961 ± 0.042 | 0.966 ± 0.040 | 0.964 ± 0.043 | 0.961 ± 0.046 | 0.941 ± 0.062 | 0.900 ± 0.115 |

**2017**

| pT bin [GeV] | WP 0.5 | WP 0.6 | WP 0.7 | WP 0.8 | WP 0.9 | WP 0.99 |
|---|---|---|---|---|---|---|
| [250, 300] | 1.044 ± 0.038 | 1.036 ± 0.040 | 1.030 ± 0.076 | 1.020 ± 0.096 | 0.994 ± 0.071 | 0.999 ± 0.093 |
| [300, 400] | 0.975 ± 0.038 | 0.972 ± 0.040 | 0.970 ± 0.043 | 0.967 ± 0.044 | 0.962 ± 0.046 | 0.952 ± 0.056 |
| [400, 450] | 1.007 ± 0.026 | 1.003 ± 0.029 | 1.004 ± 0.035 | 1.004 ± 0.037 | 1.006 ± 0.041 | 0.973 ± 0.045 |
| [450, inf] | 1.005 ± 0.022 | 1.006 ± 0.023 | 1.010 ± 0.024 | 1.010 ± 0.029 | 1.006 ± 0.046 | 0.990 ± 0.081 |

**2018**

| pT bin [GeV] | WP 0.5 | WP 0.6 | WP 0.7 | WP 0.8 | WP 0.9 | WP 0.99 |
|---|---|---|---|---|---|---|
| [250, 300] | 1.074 ± 0.064 | 1.070 ± 0.066 | 1.073 ± 0.074 | 1.077 ± 0.076 | 1.077 ± 0.083 | 1.076 ± 0.100 |
| [300, 400] | 0.975 ± 0.044 | 0.976 ± 0.044 | 0.978 ± 0.053 | 0.974 ± 0.058 | 0.970 ± 0.060 | 0.957 ± 0.066 |
| [400, 450] | 0.976 ± 0.029 | 0.976 ± 0.030 | 0.976 ± 0.034 | 0.973 ± 0.039 | 0.968 ± 0.052 | 0.944 ± 0.060 |
| [450, inf] | 0.987 ± 0.022 | 0.992 ± 0.022 | 0.998 ± 0.021 | 0.994 ± 0.024 | 0.990 ± 0.033 | 0.966 ± 0.050 |

### 2022 and 2023

**2022 preEE**

| pT bin [GeV] | WP 0.5 | WP 0.6 | WP 0.7 | WP 0.8 | WP 0.9 | WP 0.99 |
|---|---|---|---|---|---|---|
| [250, 300] | 0.964 ± 0.039 | 0.961 ± 0.043 | 0.959 ± 0.049 | 0.960 ± 0.056 | 0.947 ± 0.062 | 0.948 ± 0.062 |
| [300, 350] | 1.013 ± 0.030 | 1.014 ± 0.025 | 1.009 ± 0.025 | 1.004 ± 0.027 | 0.995 ± 0.032 | 0.985 ± 0.043 |
| [350, 425] | 1.005 ± 0.031 | 1.005 ± 0.034 | 1.006 ± 0.037 | 1.005 ± 0.042 | 0.993 ± 0.047 | 0.972 ± 0.059 |
| [425, inf] | 1.012 ± 0.021 | 1.018 ± 0.023 | 1.022 ± 0.024 | 1.014 ± 0.029 | 1.008 ± 0.044 | 0.981 ± 0.076 |

**2022 postEE**

| pT bin [GeV] | WP 0.5 | WP 0.6 | WP 0.7 | WP 0.8 | WP 0.9 | WP 0.99 |
|---|---|---|---|---|---|---|
| [250, 300] | 1.013 ± 0.031 | 1.018 ± 0.031 | 1.015 ± 0.032 | 1.012 ± 0.034 | 1.011 ± 0.045 | 1.012 ± 0.070 |
| [300, 350] | 1.011 ± 0.043 | 1.011 ± 0.043 | 1.018 ± 0.047 | 1.017 ± 0.053 | 1.017 ± 0.062 | 1.017 ± 0.062 |
| [350, 425] | 1.031 ± 0.036 | 1.038 ± 0.040 | 1.044 ± 0.045 | 1.048 ± 0.051 | 1.050 ± 0.069 | 1.053 ± 0.077 |
| [425, inf] | 1.030 ± 0.043 | 1.042 ± 0.048 | 1.052 ± 0.054 | 1.058 ± 0.063 | 1.049 ± 0.068 | 1.060 ± 0.093 |

**2023 preBPix**

| pT bin [GeV] | WP 0.5 | WP 0.6 | WP 0.7 | WP 0.8 | WP 0.9 | WP 0.99 |
|---|---|---|---|---|---|---|
| [250, 300] | 0.977 ± 0.028 | 0.976 ± 0.026 | 0.972 ± 0.029 | 0.969 ± 0.036 | 0.961 ± 0.048 | 0.963 ± 0.059 |
| [300, 350] | 0.967 ± 0.061 | 0.968 ± 0.053 | 0.974 ± 0.029 | 0.963 ± 0.032 | 0.962 ± 0.041 | 0.969 ± 0.046 |
| [350, 425] | 0.977 ± 0.034 | 0.977 ± 0.024 | 0.974 ± 0.023 | 0.972 ± 0.029 | 0.969 ± 0.033 | 0.976 ± 0.046 |
| [425, inf] | 0.982 ± 0.023 | 0.986 ± 0.019 | 0.988 ± 0.020 | 0.985 ± 0.022 | 0.982 ± 0.034 | 0.988 ± 0.081 |

**2023 postBPix**

| pT bin [GeV] | WP 0.5 | WP 0.6 | WP 0.7 | WP 0.8 | WP 0.9 | WP 0.99 |
|---|---|---|---|---|---|---|
| [250, 300] | 0.997 ± 0.045 | 0.993 ± 0.042 | 0.987 ± 0.047 | 0.982 ± 0.044 | 0.978 ± 0.047 | 0.956 ± 0.066 |
| [300, 350] | 0.989 ± 0.031 | 0.991 ± 0.031 | 0.988 ± 0.033 | 0.979 ± 0.040 | 0.978 ± 0.056 | 0.970 ± 0.059 |
| [350, 425] | 0.975 ± 0.061 | 0.975 ± 0.058 | 0.968 ± 0.060 | 0.955 ± 0.058 | 0.950 ± 0.062 | 0.924 ± 0.099 |
| [425, inf] | 0.990 ± 0.036 | 0.990 ± 0.035 | 0.991 ± 0.031 | 0.982 ± 0.034 | 0.974 ± 0.045 | 0.947 ± 0.084 |

### 2024 and 2025

**2024**

| pT bin [GeV] | WP 0.5 | WP 0.6 | WP 0.7 | WP 0.8 | WP 0.9 | WP 0.99 |
|---|---|---|---|---|---|---|
| [250, 300] | 0.985 ± 0.041 | 0.992 ± 0.025 | 1.005 ± 0.028 | 1.000 ± 0.038 | 0.991 ± 0.047 | 0.985 ± 0.042 |
| [300, 350] | 0.995 ± 0.020 | 0.995 ± 0.016 | 1.011 ± 0.021 | 1.001 ± 0.028 | 0.976 ± 0.057 | 0.982 ± 0.050 |
| [350, 425] | 0.985 ± 0.022 | 0.993 ± 0.021 | 1.019 ± 0.031 | 1.020 ± 0.040 | 1.004 ± 0.051 | 1.014 ± 0.063 |
| [425, inf] | 0.992 ± 0.025 | 1.000 ± 0.024 | 1.029 ± 0.052 | 1.029 ± 0.057 | 1.003 ± 0.041 | 1.001 ± 0.045 |

**2025**

| pT bin [GeV] | WP 0.5 | WP 0.6 | WP 0.7 | WP 0.8 | WP 0.9 | WP 0.99 |
|---|---|---|---|---|---|---|
| [250, 300] | 1.021 ± 0.063 | 1.021 ± 0.050 | 1.011 ± 0.043 | 1.001 ± 0.046 | 0.996 ± 0.046 | 0.977 ± 0.052 |
| [300, 350] | 1.021 ± 0.043 | 1.017 ± 0.042 | 1.010 ± 0.044 | 0.991 ± 0.054 | 0.972 ± 0.070 | 0.944 ± 0.074 |
| [350, 425] | 1.006 ± 0.044 | 1.005 ± 0.040 | 1.000 ± 0.047 | 0.994 ± 0.056 | 0.978 ± 0.063 | 0.958 ± 0.089 |
| [425, inf] | 1.004 ± 0.049 | 1.014 ± 0.047 | 1.017 ± 0.045 | 1.012 ± 0.051 | 0.996 ± 0.061 | 0.967 ± 0.084 |


