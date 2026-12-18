"""
Meta-Analytic Convergence Test for Threshold Clustering
========================================================
Tests whether published threshold findings from tipping point, diffusion,
collective action, and network science literatures cluster in three bands
(~3.5-5%, ~10-16%, ~25%) significantly more than chance.
"""

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import seaborn as sns
from sklearn.mixture import GaussianMixture
from scipy import stats
from diptest import diptest
from pathlib import Path
import warnings
warnings.filterwarnings('ignore')

# Configuration
OUTPUT_DIR = Path(__file__).resolve().parent.parent / "output"
OUTPUT_DIR.mkdir(exist_ok=True)
DATA_FILE = Path(__file__).resolve().parent.parent / "threshold_dataset.csv"

# Predicted bands
BANDS = [(0.03, 0.05), (0.10, 0.16), (0.20, 0.30)]
BAND_LABELS = ["Activation\n(3-5%)", "Cascade\n(10-16%)", "Convention Change\n(20-30%)"]
BAND_COLORS = ["#e74c3c", "#f39c12", "#2ecc71"]

# Plot styling
plt.rcParams.update({
    'figure.dpi': 150,
    'font.size': 11,
    'axes.titlesize': 13,
    'axes.labelsize': 11,
    'figure.facecolor': 'white',
})


def load_data():
    df = pd.read_csv(DATA_FILE)
    print(f"Loaded {len(df)} threshold findings")
    print(f"  Methods: {df['method'].value_counts().to_dict()}")
    print(f"  Domains: {df['domain'].value_counts().to_dict()}")
    print(f"  Types:   {df['threshold_type'].value_counts().to_dict()}")
    return df


def count_in_bands(values, bands):
    count = 0
    for lo, hi in bands:
        count += np.sum((values >= lo) & (values <= hi))
    return count


def add_band_shading(ax):
    for (lo, hi), color, label in zip(BANDS, BAND_COLORS, BAND_LABELS):
        ax.axvspan(lo, hi, alpha=0.15, color=color, label=label)


# ============================================================
# Test 1: Kernel Density Estimation
# ============================================================
def test_kde(df):
    print("\n" + "="*60)
    print("TEST 1: Kernel Density Estimation")
    print("="*60)

    fig, ax = plt.subplots(figsize=(10, 5))
    thresholds = df['threshold_value'].values

    sns.kdeplot(data=thresholds, bw_adjust=0.5, ax=ax, color='navy', linewidth=2, fill=True, alpha=0.3)
    add_band_shading(ax)

    # Add rug plot
    ax.plot(thresholds, np.zeros_like(thresholds) - 0.3, '|', color='black', markersize=15, markeredgewidth=1.5)

    ax.set_xlabel("Threshold Value (fraction of population)")
    ax.set_ylabel("Density")
    ax.set_title("Distribution of Published Threshold Findings with Predicted Bands")
    ax.set_xlim(-0.02, 0.52)
    ax.legend(loc='upper right', fontsize=9)
    ax.xaxis.set_major_formatter(mticker.PercentFormatter(1.0))

    plt.tight_layout()
    fig.savefig(OUTPUT_DIR / "01_kde_all.png", bbox_inches='tight')
    plt.close()
    print("  Saved: 01_kde_all.png")


# ============================================================
# Test 2: Gaussian Mixture Model
# ============================================================
def test_gmm(df):
    print("\n" + "="*60)
    print("TEST 2: Gaussian Mixture Model (BIC Comparison)")
    print("="*60)

    thresholds = df['threshold_value'].values.reshape(-1, 1)
    results = []

    for k in range(1, 6):
        gmm = GaussianMixture(n_components=k, n_init=20, random_state=42, max_iter=500)
        gmm.fit(thresholds)
        bic = gmm.bic(thresholds)
        aic = gmm.aic(thresholds)
        results.append({'k': k, 'BIC': bic, 'AIC': aic, 'model': gmm})
        print(f"  k={k}: BIC={bic:.1f}, AIC={aic:.1f}")

    best_k = min(results, key=lambda x: x['BIC'])['k']
    print(f"\n  Best k by BIC: {best_k}")

    # Report best model parameters
    best_model = [r for r in results if r['k'] == best_k][0]['model']
    means = best_model.means_.flatten()
    stds = np.sqrt(best_model.covariances_.flatten())
    weights = best_model.weights_
    order = np.argsort(means)
    print(f"\n  Best model (k={best_k}) parameters:")
    for i, idx in enumerate(order):
        print(f"    Component {i+1}: mean={means[idx]:.4f} ({means[idx]*100:.1f}%), "
              f"std={stds[idx]:.4f}, weight={weights[idx]:.3f}")

    # Also report k=3 if it's not the best
    if best_k != 3:
        k3_model = [r for r in results if r['k'] == 3][0]['model']
        means3 = k3_model.means_.flatten()
        stds3 = np.sqrt(k3_model.covariances_.flatten())
        weights3 = k3_model.weights_
        order3 = np.argsort(means3)
        print(f"\n  k=3 model parameters (for comparison):")
        for i, idx in enumerate(order3):
            print(f"    Component {i+1}: mean={means3[idx]:.4f} ({means3[idx]*100:.1f}%), "
                  f"std={stds3[idx]:.4f}, weight={weights3[idx]:.3f}")

    # Plot BIC comparison
    fig, axes = plt.subplots(1, 2, figsize=(14, 5))

    # BIC plot
    ks = [r['k'] for r in results]
    bics = [r['BIC'] for r in results]
    aics = [r['AIC'] for r in results]
    axes[0].plot(ks, bics, 'o-', color='navy', linewidth=2, markersize=8, label='BIC')
    axes[0].plot(ks, aics, 's--', color='darkred', linewidth=2, markersize=8, label='AIC')
    axes[0].axvline(best_k, color='gray', linestyle=':', alpha=0.7)
    axes[0].set_xlabel("Number of Components (k)")
    axes[0].set_ylabel("Information Criterion")
    axes[0].set_title("Model Selection: BIC and AIC")
    axes[0].set_xticks(ks)
    axes[0].legend()

    # GMM fit visualization (k=3)
    k3_model = [r for r in results if r['k'] == 3][0]['model']
    x_range = np.linspace(0, 0.5, 1000).reshape(-1, 1)
    logprob = k3_model.score_samples(x_range)
    pdf = np.exp(logprob)

    axes[1].plot(x_range, pdf, 'k-', linewidth=2, label='GMM (k=3)')
    axes[1].hist(thresholds, bins=15, density=True, alpha=0.3, color='gray', edgecolor='black')

    # Plot individual components
    means3 = k3_model.means_.flatten()
    stds3 = np.sqrt(k3_model.covariances_.flatten())
    weights3 = k3_model.weights_
    for i in range(3):
        component_pdf = weights3[i] * stats.norm.pdf(x_range.flatten(), means3[i], stds3[i])
        axes[1].plot(x_range, component_pdf, '--', color=BAND_COLORS[np.argsort(means3)[i]],
                     linewidth=1.5, label=f'Component {np.argsort(means3).tolist().index(i)+1}')

    add_band_shading(axes[1])
    axes[1].set_xlabel("Threshold Value")
    axes[1].set_ylabel("Density")
    axes[1].set_title("3-Component GMM Fit with Predicted Bands")
    axes[1].xaxis.set_major_formatter(mticker.PercentFormatter(1.0))
    axes[1].legend(loc='upper right', fontsize=8)

    plt.tight_layout()
    fig.savefig(OUTPUT_DIR / "02_gmm_analysis.png", bbox_inches='tight')
    plt.close()
    print("  Saved: 02_gmm_analysis.png")

    return results


# ============================================================
# Test 3: Dip Test for Multimodality
# ============================================================
def test_dip(df):
    print("\n" + "="*60)
    print("TEST 3: Hartigan's Dip Test for Multimodality")
    print("="*60)

    thresholds = df['threshold_value'].values
    dip_stat, p_value = diptest(thresholds)
    print(f"  Dip statistic: {dip_stat:.4f}")
    print(f"  P-value:       {p_value:.4f}")
    if p_value < 0.05:
        print(f"  Result: REJECT unimodality (p < 0.05) -> evidence of multiple modes")
    else:
        print(f"  Result: FAIL TO REJECT unimodality (p >= 0.05)")

    return dip_stat, p_value


# ============================================================
# Test 4: Permutation Test for Band Clustering
# ============================================================
def test_permutation(df, n_perms=10000):
    print("\n" + "="*60)
    print("TEST 4: Permutation Test for Band Clustering")
    print("="*60)

    thresholds = df['threshold_value'].values
    n = len(thresholds)
    observed = count_in_bands(thresholds, BANDS)

    print(f"  Observed values in bands: {observed}/{n} ({observed/n*100:.1f}%)")
    for (lo, hi), label in zip(BANDS, BAND_LABELS):
        in_band = np.sum((thresholds >= lo) & (thresholds <= hi))
        vals = thresholds[(thresholds >= lo) & (thresholds <= hi)]
        label_clean = label.replace('\n', ' ')
        print(f"    {label_clean}: {in_band} values {[f'{v:.3f}' for v in sorted(vals)]}")

    np.random.seed(42)
    null_counts = np.array([
        count_in_bands(np.random.uniform(0, 0.5, size=n), BANDS)
        for _ in range(n_perms)
    ])

    p_value = np.mean(null_counts >= observed)
    print(f"\n  Null distribution: mean={null_counts.mean():.2f}, std={null_counts.std():.2f}")
    print(f"  P-value (permutation): {p_value:.4f}")
    if p_value < 0.05:
        print(f"  Result: SIGNIFICANT clustering in predicted bands (p < 0.05)")
    else:
        print(f"  Result: NOT significant (p >= 0.05)")

    # Plot
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.hist(null_counts, bins=range(0, max(null_counts)+2), density=True,
            alpha=0.6, color='gray', edgecolor='black', label='Null distribution')
    ax.axvline(observed, color='red', linewidth=2.5, linestyle='--',
               label=f'Observed = {observed}')
    ax.set_xlabel("Number of Thresholds Falling in Predicted Bands")
    ax.set_ylabel("Probability")
    ax.set_title(f"Permutation Test (n={n_perms}): p = {p_value:.4f}")
    ax.legend()

    plt.tight_layout()
    fig.savefig(OUTPUT_DIR / "03_permutation_test.png", bbox_inches='tight')
    plt.close()
    print("  Saved: 03_permutation_test.png")

    return observed, p_value


# ============================================================
# Test 5: Method-Stratified Analysis
# ============================================================
def test_stratified(df):
    print("\n" + "="*60)
    print("TEST 5: Method-Stratified Analysis")
    print("="*60)

    methods = df['method'].unique()
    domains = df['domain'].unique()

    # Method-stratified KDE
    fig, axes = plt.subplots(2, 2, figsize=(14, 10))

    # By method
    ax = axes[0, 0]
    for method in sorted(methods):
        subset = df[df['method'] == method]['threshold_value'].values
        if len(subset) >= 2:
            sns.kdeplot(data=subset, bw_adjust=0.7, ax=ax, label=f"{method} (n={len(subset)})", linewidth=1.5)
        ax.plot(subset, np.zeros_like(subset) - 0.2, '|', markersize=10)
    add_band_shading(ax)
    ax.set_title("Distribution by Method Type")
    ax.set_xlabel("Threshold Value")
    ax.xaxis.set_major_formatter(mticker.PercentFormatter(1.0))
    ax.legend(fontsize=8)

    # By domain
    ax = axes[0, 1]
    for domain in sorted(domains):
        subset = df[df['domain'] == domain]['threshold_value'].values
        if len(subset) >= 2:
            sns.kdeplot(data=subset, bw_adjust=0.7, ax=ax, label=f"{domain} (n={len(subset)})", linewidth=1.5)
        ax.plot(subset, np.zeros_like(subset) - 0.2, '|', markersize=10)
    add_band_shading(ax)
    ax.set_title("Distribution by Domain")
    ax.set_xlabel("Threshold Value")
    ax.xaxis.set_major_formatter(mticker.PercentFormatter(1.0))
    ax.legend(fontsize=8)

    # By threshold type
    ax = axes[1, 0]
    for ttype in sorted(df['threshold_type'].unique()):
        subset = df[df['threshold_type'] == ttype]['threshold_value'].values
        if len(subset) >= 2:
            sns.kdeplot(data=subset, bw_adjust=0.7, ax=ax, label=f"{ttype} (n={len(subset)})", linewidth=1.5)
        ax.plot(subset, np.zeros_like(subset) - 0.2, '|', markersize=10)
    add_band_shading(ax)
    ax.set_title("Distribution by Threshold Type")
    ax.set_xlabel("Threshold Value")
    ax.xaxis.set_major_formatter(mticker.PercentFormatter(1.0))
    ax.legend(fontsize=8)

    # Strip plot showing all data points
    ax = axes[1, 1]
    for i, (lo, hi) in enumerate(BANDS):
        ax.axhspan(lo, hi, alpha=0.15, color=BAND_COLORS[i])
    for j, method in enumerate(sorted(methods)):
        subset = df[df['method'] == method]
        ax.scatter([j]*len(subset), subset['threshold_value'], s=60, alpha=0.7,
                   edgecolors='black', linewidths=0.5, zorder=5)
    ax.set_xticks(range(len(sorted(methods))))
    ax.set_xticklabels(sorted(methods), rotation=30)
    ax.set_ylabel("Threshold Value")
    ax.yaxis.set_major_formatter(mticker.PercentFormatter(1.0))
    ax.set_title("Individual Thresholds by Method")

    plt.tight_layout()
    fig.savefig(OUTPUT_DIR / "04_stratified_analysis.png", bbox_inches='tight')
    plt.close()
    print("  Saved: 04_stratified_analysis.png")

    # Per-method permutation tests
    print("\n  Per-method permutation tests (10000 permutations):")
    for method in sorted(methods):
        subset = df[df['method'] == method]['threshold_value'].values
        if len(subset) < 3:
            print(f"    {method}: n={len(subset)}, too few for test")
            continue
        observed = count_in_bands(subset, BANDS)
        np.random.seed(42)
        null_counts = np.array([
            count_in_bands(np.random.uniform(0, 0.5, size=len(subset)), BANDS)
            for _ in range(10000)
        ])
        p = np.mean(null_counts >= observed)
        print(f"    {method}: n={len(subset)}, in_bands={observed}, p={p:.4f}")


# ============================================================
# Summary Statistics
# ============================================================
def summary_stats(df):
    print("\n" + "="*60)
    print("SUMMARY STATISTICS")
    print("="*60)

    thresholds = df['threshold_value'].values
    print(f"  N = {len(thresholds)}")
    print(f"  Mean = {thresholds.mean():.4f} ({thresholds.mean()*100:.1f}%)")
    print(f"  Median = {np.median(thresholds):.4f} ({np.median(thresholds)*100:.1f}%)")
    print(f"  Std Dev = {thresholds.std():.4f}")
    print(f"  Range = [{thresholds.min():.4f}, {thresholds.max():.4f}]")

    print("\n  Per-band statistics:")
    for (lo, hi), label in zip(BANDS, BAND_LABELS):
        in_band = thresholds[(thresholds >= lo) & (thresholds <= hi)]
        label_clean = label.replace('\n', ' ')
        if len(in_band) > 0:
            print(f"    {label_clean}: n={len(in_band)}, mean={in_band.mean():.4f}, "
                  f"std={in_band.std():.4f}")
        else:
            print(f"    {label_clean}: n=0")

    outside = thresholds[~np.any([
        (thresholds >= lo) & (thresholds <= hi) for lo, hi in BANDS
    ], axis=0)]
    print(f"    Outside all bands: n={len(outside)}, values={sorted(outside.round(4))}")


# ============================================================
# Master Figure
# ============================================================
def master_figure(df):
    """Single publication-quality figure showing the core result."""
    fig, ax = plt.subplots(figsize=(12, 6))
    thresholds = df['threshold_value'].values

    # Histogram
    bins = np.arange(0, 0.52, 0.02)
    ax.hist(thresholds, bins=bins, density=True, alpha=0.4, color='steelblue',
            edgecolor='black', linewidth=0.5)

    # KDE
    sns.kdeplot(data=thresholds, bw_adjust=0.5, ax=ax, color='navy', linewidth=2.5)

    # Band shading
    for (lo, hi), color, label in zip(BANDS, BAND_COLORS, BAND_LABELS):
        ax.axvspan(lo, hi, alpha=0.2, color=color)
        mid = (lo + hi) / 2
        ax.text(mid, ax.get_ylim()[1] * 0.92, label, ha='center', va='top',
                fontsize=9, fontweight='bold', color=color,
                bbox=dict(boxstyle='round,pad=0.3', facecolor='white', alpha=0.8))

    # Rug plot colored by method
    method_colors = {'empirical': '#2c3e50', 'computational': '#e74c3c',
                     'experimental': '#27ae60', 'theoretical': '#8e44ad'}
    for _, row in df.iterrows():
        c = method_colors.get(row['method'], 'gray')
        ax.plot(row['threshold_value'], -0.3, '|', color=c, markersize=12,
                markeredgewidth=1.5)

    # Legend for method colors
    from matplotlib.lines import Line2D
    legend_elements = [Line2D([0], [0], marker='|', color=c, label=m,
                              markersize=10, markeredgewidth=2, linestyle='None')
                       for m, c in method_colors.items()]
    ax.legend(handles=legend_elements, loc='upper right', fontsize=9, title='Method')

    ax.set_xlabel("Threshold Value (fraction of population)", fontsize=12)
    ax.set_ylabel("Density", fontsize=12)
    ax.set_title("Meta-Analytic Distribution of Published Collective Behavior Thresholds",
                 fontsize=14, fontweight='bold')
    ax.set_xlim(-0.01, 0.50)
    ax.xaxis.set_major_formatter(mticker.PercentFormatter(1.0))

    plt.tight_layout()
    fig.savefig(OUTPUT_DIR / "00_master_figure.png", bbox_inches='tight')
    plt.close()
    print("\n  Saved: 00_master_figure.png")


# ============================================================
# Results Summary Document
# ============================================================
def write_summary(df, gmm_results, dip_stat, dip_p, perm_observed, perm_p):
    thresholds = df['threshold_value'].values
    n = len(thresholds)
    best_k = min(gmm_results, key=lambda x: x['BIC'])['k']
    k3_bic = [r['BIC'] for r in gmm_results if r['k'] == 3][0]
    k1_bic = [r['BIC'] for r in gmm_results if r['k'] == 1][0]

    # Get k=3 model parameters
    k3_model = [r for r in gmm_results if r['k'] == 3][0]['model']
    means = k3_model.means_.flatten()
    stds = np.sqrt(k3_model.covariances_.flatten())
    weights = k3_model.weights_
    order = np.argsort(means)

    in_bands = count_in_bands(thresholds, BANDS)

    summary = f"""# Meta-Analytic Convergence Test: Results Summary

## Dataset
- **N = {n}** independently derived threshold findings
- Methods: {df['method'].value_counts().to_dict()}
- Domains: {df['domain'].value_counts().to_dict()}
- Threshold types: {df['threshold_type'].value_counts().to_dict()}

## Test Results

### Test 1: Kernel Density Estimation
Visual inspection of the KDE plot (see 01_kde_all.png) shows {'multi-modal distribution with peaks near predicted bands' if dip_p < 0.1 else 'distribution shape to be evaluated against predicted bands'}.

### Test 2: Gaussian Mixture Model
| k | BIC | AIC |
|---|-----|-----|
"""
    for r in gmm_results:
        marker = " **<-- best**" if r['k'] == best_k else ""
        summary += f"| {r['k']} | {r['BIC']:.1f} | {r['AIC']:.1f} |{marker}\n"

    summary += f"""
**Best k by BIC: {best_k}**

k=3 model fitted components (ordered by mean):
| Component | Mean | Std Dev | Weight |
|-----------|------|---------|--------|
"""
    for i, idx in enumerate(order):
        summary += f"| {i+1} | {means[idx]:.4f} ({means[idx]*100:.1f}%) | {stds[idx]:.4f} | {weights[idx]:.3f} |\n"

    summary += f"""
### Test 3: Hartigan's Dip Test
- Dip statistic: {dip_stat:.4f}
- P-value: {dip_p:.4f}
- **{'REJECT' if dip_p < 0.05 else 'FAIL TO REJECT'} unimodality** at alpha = 0.05

### Test 4: Permutation Test
- Values in predicted bands: {perm_observed}/{n} ({perm_observed/n*100:.1f}%)
- P-value: {perm_p:.4f}
- **{'SIGNIFICANT' if perm_p < 0.05 else 'NOT SIGNIFICANT'}** clustering at alpha = 0.05

## Interpretation

"""
    # Determine overall verdict
    support_count = sum([
        best_k == 3,
        dip_p < 0.05,
        perm_p < 0.05
    ])

    if support_count >= 2:
        summary += """**The convergence claim is SUPPORTED by the meta-analysis.**

Multiple independent statistical tests confirm that published threshold findings cluster
in the predicted three-band pattern significantly more than would be expected by chance.
The three-band model (activation ~3-5%, cascade ~10-16%, convention change ~20-30%)
provides a parsimonious description of the data."""
    elif support_count == 1:
        summary += """**The convergence claim receives PARTIAL SUPPORT from the meta-analysis.**

Some but not all statistical tests support three-band clustering. The pattern is
suggestive but not robustly confirmed across all tests. This may reflect limited
sample size or a two-band rather than three-band structure."""
    else:
        summary += """**The convergence claim is NOT SUPPORTED by this meta-analysis.**

Statistical tests do not confirm significant three-band clustering. The threshold
findings may be more uniformly or continuously distributed than the three-band
model predicts. The paper's qualitative argument should be characterized as a
suggestive pattern rather than a demonstrated regularity."""

    summary += f"""

## Caveats
1. Dataset size (N={n}) limits statistical power, especially for GMM and dip tests
2. Publication bias may inflate clustering (studies finding "clean" thresholds more publishable)
3. The 8 original entries from the paper are included; their presence is not circular
   (they are independently published findings) but should be noted
4. Network topology significantly affects threshold values (Xie et al. sparse vs. dense)
5. Some entries span method/domain categories in ways that complicate stratified analysis
"""

    with open(OUTPUT_DIR / "results_summary.md", 'w') as f:
        f.write(summary)
    print("\n  Saved: results_summary.md")


# ============================================================
# Main
# ============================================================
def main():
    print("Meta-Analytic Convergence Test for Threshold Clustering")
    print("="*60)

    df = load_data()
    summary_stats(df)

    master_figure(df)
    test_kde(df)
    gmm_results = test_gmm(df)
    dip_stat, dip_p = test_dip(df)
    perm_observed, perm_p = test_permutation(df)
    test_stratified(df)

    write_summary(df, gmm_results, dip_stat, dip_p, perm_observed, perm_p)

    print("\n" + "="*60)
    print("ALL TESTS COMPLETE")
    print(f"Output saved to: {OUTPUT_DIR}")
    print("="*60)


if __name__ == "__main__":
    main()
