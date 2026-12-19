"""Sonnet 5's bar: fixed-bandwidth sweep of loop-filter peak advance vs r=b/a.
Protocol in README.md (registered before numbers). Deterministic."""
import json
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from scipy.signal import find_peaks

fs, T, f0, tau, t0 = 48000, 0.4, 1000.0, 0.0005, 0.20
t = np.arange(int(fs*T))/fs
freqs = np.fft.rfftfreq(len(t), 1/fs)

def envelope(s):
    S = np.fft.rfft(s)
    h = np.zeros(len(freqs)); h[0] = 1; h[1:-1] = 2; h[-1] = 1
    return np.abs(np.fft.irfft(S*h, len(t)))

def run(r, sigma=0.025, mirror=False):
    x = np.exp(-(t-t0)**2/(2*sigma**2))*np.cos(2*np.pi*f0*(t-t0))
    if mirror:  # arms swapped: H=(r+exp(-i..))/(1+r), delay tau/(1-r)
        H = (r + np.exp(-2j*np.pi*freqs*tau))/(1+r)
    else:
        H = (1 + r*np.exp(-2j*np.pi*freqs*tau))/(1+r)
    y = np.fft.irfft(np.fft.rfft(x)*H, len(t))
    ex, ey = envelope(x), envelope(y)
    win = (t > 0.05) & (t < 0.35)
    tw = t[win]
    ipk_in = np.argmax(ex[win]); ipk_out = np.argmax(ey[win])
    adv_ms = (tw[ipk_in]-tw[ipk_out])*1000
    amp = ey[win].max()/ex[win].max()
    # shape correlation: align envelopes at peaks, compare +-3 sigma
    shift = ipk_out - ipk_in
    ey_al = np.roll(ey[win], -shift)
    m = np.abs(tw-tw[ipk_in]) < 3*sigma
    a_, b_ = ex[win][m]/ex[win][m].max(), ey_al[m]/ey_al[m].max()
    corr = float(np.corrcoef(a_, b_)[0, 1])
    # split: second local max of output envelope, separated > sigma/2
    # split detection on 2 ms-smoothed envelope (carrier ripple removed);
    # peak advance/amplitude stay on raw envelope to match original toy
    k = int(0.002*fs); ey_s = np.convolve(ey, np.ones(k)/k, 'same')
    pk, props = find_peaks(ey_s[win], height=0.05*ey_s[win].max(),
                           prominence=0.10*ey_s[win].max(),
                           distance=int(0.5*sigma*fs))
    heights = sorted(props['peak_heights'], reverse=True)
    second = float(heights[1]/heights[0]) if len(heights) > 1 else 0.0
    # FWHM ratio
    def fwhm(e):
        above = np.where(e[win] > 0.5*e[win].max())[0]
        return (tw[above[-1]]-tw[above[0]])*1000 if len(above) > 1 else float('nan')
    analytic = (tau/(1-r)*1000) if mirror else (r*tau/(1-r)*1000 if r < 1 else np.inf)
    return dict(r=r, sigma_ms=sigma*1000, mirror=mirror,
                advance_ms=float(adv_ms), advance_sigma=float(adv_ms/(sigma*1000)),
                analytic_ms=float(analytic),
                ratio=float(adv_ms/analytic) if analytic else None,
                amplitude_pct=float(amp*100), shape_corr=corr,
                second_peak_ratio=second, fwhm_ratio=float(fwhm(ey)/fwhm(ex)),
                energy_ratio=float((y**2).sum()/(x**2).sum()))

# controls first
controls = {
    'reproduce_r0.9': run(0.9),
    'r0': run(0.0),
    'mirror_r0.9': run(0.9, mirror=True),
    'wide_sigma100_r0.97': run(0.97, sigma=0.100),
    'wide_sigma100_r0.99': run(0.99, sigma=0.100),
    'wide_sigma100_r0.999': run(0.999, sigma=0.100),
}
for k, v in controls.items():
    print(k, {kk: (round(vv, 4) if isinstance(vv, float) else vv) for kk, vv in v.items()})

rs = [0, .5, .7, .8, .85, .9, .93, .95, .97, .98, .99, .995, .999]
sweep = [run(r) for r in rs]
print(f"\n{'r':>6} {'adv_ms':>8} {'adv/sig':>8} {'analytic':>9} {'ratio':>6} {'amp%':>7} {'corr':>7} {'2ndpk':>6} {'fwhm':>6}")
for s in sweep:
    print(f"{s['r']:6.3f} {s['advance_ms']:8.3f} {s['advance_sigma']:8.3f} "
          f"{s['analytic_ms']:9.2f} {s['ratio'] if s['ratio'] is None else round(s['ratio'],3)!s:>6} "
          f"{s['amplitude_pct']:7.3f} {s['shape_corr']:7.4f} {s['second_peak_ratio']:6.3f} {s['fwhm_ratio']:6.3f}")

json.dump(dict(controls=controls, sweep=sweep),
          open('/home/hatch/workspace/toys/superluminal-sound/sonnet-bar/results.json', 'w'), indent=2)

# plot
plt.style.use('dark_background')
fig, axes = plt.subplots(1, 3, figsize=(15, 4.6))
fig.patch.set_facecolor('#0a0e14')
rr = [s['r'] for s in sweep[1:]]
for ax in axes: ax.set_facecolor('#0a0e14')
axes[0].plot(rr, [s['analytic_ms'] for s in sweep[1:]], '--', color='#3d5a73', label='analytic rτ/(1−r)')
axes[0].plot(rr, [s['advance_ms'] for s in sweep[1:]], 'o-', color='#e8b34b', label='measured peak')
axes[0].set_yscale('log'); axes[0].set_xlabel('r = b/a'); axes[0].set_ylabel('advance (ms)')
axes[0].set_title('Fixed σ=25 ms: advance vs analytic', color='#e8e3d3'); axes[0].legend(fontsize=8, framealpha=.3)
axes[1].plot(rr, [s['advance_sigma'] for s in sweep[1:]], 'o-', color='#7fd4c1')
axes[1].axhline(1, color='#3d5a73', ls=':')
axes[1].set_xlabel('r = b/a'); axes[1].set_ylabel('advance (pulse widths σ)')
axes[1].set_title('Advance in pulse widths', color='#e8e3d3')
axes[2].plot(rr, [s['shape_corr'] for s in sweep[1:]], 'o-', color='#7fd4c1', label='shape corr')
axes[2].plot(rr, [s['second_peak_ratio'] for s in sweep[1:]], 'o-', color='#e8b34b', label='2nd peak ratio')
axes[2].plot(rr, [s['amplitude_pct']/100 for s in sweep[1:]], 'o-', color='#c17f7f', label='amplitude frac')
axes[2].set_xlabel('r = b/a'); axes[2].set_title('Distortion / residue size', color='#e8e3d3')
axes[2].legend(fontsize=8, framealpha=.3); axes[2].set_ylim(-0.05, 1.05)
plt.tight_layout()
plt.savefig('/home/hatch/workspace/toys/superluminal-sound/sonnet-bar/sonnet_bar.png',
            dpi=150, facecolor=fig.get_facecolor())
print('saved results.json + sonnet_bar.png')
