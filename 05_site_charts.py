"""Draw the two charts for the website's case study page, from the result tables.

    python 05_site_charts.py                 # writes site_charts/hour.svg and tier.svg
    python 05_site_charts.py --page PATH     # also swaps them into the page in place

PATH is the case study page in the website repository,
projects/ercot-check/index.html. The page marks each chart with
<!-- chart:hour --> ... <!-- /chart:hour --> and <!-- chart:tier --> ... <!-- /chart:tier -->.
The charts take their colours and fonts from the site's stylesheet.

Only the charts are updated. The numbers in the page's text are written by
hand, so the script prints the headline figures to check them against.
Run it after 03_test_p80.py and 04_test_ratings.py.
"""
from __future__ import annotations

import argparse
import csv
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
R = ROOT / "results"
cov = list(csv.DictReader(open(R / "p80_coverage.csv")))
tier = list(csv.DictReader(open(R / "ratings_by_tier.csv")))
skill = list(csv.DictReader(open(R / "ratings_skill.csv")))


def hour_svg():
    W, L, Rr = 600, 52, 588
    def X(h): return L + (h-0.5)/24*(Rr-L)
    out = ['<svg class="ec" viewBox="0 0 600 470" role="img" aria-label="Share of hours the 80% estimate held, by hour of day. Wind sits between 78% and 88% in every hour. Solar sits at 94% to 100% from 7am onward, and at 60% in the first daylight hour.">']
    panels = [('wind', 'Wind: held in 84% of hours', 20), ('solar', 'Solar: held in 98% of daylight hours', 250)]
    for src, title, top in panels:
        lo, hi, h = 40, 100, 170
        Y = lambda v: top + 30 + (hi - v)/(hi-lo)*h
        out.append(f'<text x="{L}" y="{top+14}" class="ttl">{title}</text>')
        for v in (40, 60, 80, 100):
            cls = 'ref' if v == 80 else 'grid'
            out.append(f'<line x1="{L}" x2="{Rr}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" class="{cls}"/>')
            out.append(f'<text x="{L-8}" y="{Y(v)+4:.1f}" text-anchor="end" class="tk">{v}%</text>')
        if src == 'solar':  # the wind points sit on the line, so the label goes where there is room
            out.append(f'<text x="{Rr}" y="{Y(80)-6:.1f}" text-anchor="end" class="reflab">promised: 80%</text>')
        rows = [r for r in cov if r['source']==src and r['slice']=='hour_ending']
        pts = []
        for r in rows:
            hh = int(r['value']); x = X(hh)
            a, b, c = (float(r[k])*100 for k in ('hit_rate','ci_low','ci_high'))
            out.append(f'<line x1="{x:.1f}" x2="{x:.1f}" y1="{Y(b):.1f}" y2="{Y(c):.1f}" class="ci {src}"/>')
            pts.append((x, Y(a), a, hh))
        out.append('<polyline class="ln {}" points="{}"/>'.format(src, ' '.join(f'{x:.1f},{y:.1f}' for x,y,_,_ in pts)))
        for x,y,a,hh in pts:
            out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" class="pt {src}"/>')
        if src == 'solar':
            x,y,a,hh = pts[0]
            out.append(f'<text x="{x+12:.1f}" y="{y+5:.1f}" class="hand hand-note">first daylight hour: {a:.0f}%</text>')
    for h in range(1, 25, 1):
        if h % 3 == 0:
            lab = {3:'3am',6:'6am',9:'9am',12:'noon',15:'3pm',18:'6pm',21:'9pm',24:'midnight'}[h]
            # Each point is an hour ending at h, drawn mid-hour; a clock label
            # belongs on the boundary, where that hour ends.
            out.append(f'<text x="{L + h/24*(Rr-L):.1f}" y="462" text-anchor="{'end' if h == 24 else 'middle'}" class="tk">{lab}</text>')
    out.append('</svg>')
    return '\n'.join(out)

def tier_svg():
    out = ['<svg class="ec" viewBox="0 0 600 400" role="img" aria-label="Average worst on-peak miss as a share of the forecast, by risk rating. Solar: 3.3% on Low days, 5.8% Medium, 10.5% High. Wind: 12.4%, 13.6% and 12.3%, flat. A simple rule that rates low-forecast days High is shown alongside.">']
    lo, hi = 0, 24
    top, h = 40, 270
    Y = lambda v: top + (hi - v)/(hi-lo)*h
    panels = [('solar', 'Solar', 52, 300), ('wind', 'Wind', 330, 578)]
    for v in (0, 5, 10, 15, 20):
        out.append(f'<line x1="52" x2="578" y1="{Y(v):.1f}" y2="{Y(v):.1f}" class="grid"/>')
        out.append(f'<text x="44" y="{Y(v)+4:.1f}" text-anchor="end" class="tk">{v}%</text>')
    for src, name, x0, x1 in panels:
        get = lambda rater, t: next(r for r in tier if r['source']==src and r['period']=='On peak' and r['measure']=='pct' and r['rater']==rater and r['tier']==t)
        out.append(f'<text x="{x0+8}" y="20" class="ttl">{name}</text>')
        for i, t in enumerate(('Low','Medium','High')):
            cx = x0 + (i+0.5)*(x1-x0)/3
            for dx, rater, cls in ((-12, 'ERCOT', 'er'), (12, 'Forecast size', 'sr')):
                r = get(rater, t)
                m, a, b = float(r['mean_miss']), float(r['ci_low']), float(r['ci_high'])
                out.append(f'<line x1="{cx+dx:.1f}" x2="{cx+dx:.1f}" y1="{Y(a):.1f}" y2="{Y(b):.1f}" class="ci {cls}"/>')
                out.append(f'<circle cx="{cx+dx:.1f}" cy="{Y(m):.1f}" r="7" class="pt {cls}"/>')
                if rater == 'ERCOT':
                    out.append(f'<text x="{cx+dx:.1f}" y="{Y(b)-8:.1f}" text-anchor="middle" class="val">{m:.1f}%</text>')
            out.append(f'<text x="{cx:.1f}" y="{top+h+24}" text-anchor="middle" class="tk b">{t}</text>')
            out.append(f'<text x="{cx:.1f}" y="{top+h+44}" text-anchor="middle" class="tk">{get("ERCOT", t)["days"]} days</text>')
    out.append('<circle cx="60" cy="384" r="6" class="pt er"/><text x="72" y="389" class="tk">ERCOT&#8217;s rating</text>')
    out.append('<circle cx="210" cy="384" r="6" class="pt sr"/><text x="222" y="389" class="tk">simple rule: low forecast = High</text>')
    out.append('</svg>')
    return '\n'.join(out)


def headline():
    """The figures the page's text quotes, to check by eye after a re-run."""
    pct = lambda v: f"{float(v) * 100:.1f}%"
    w = next(r for r in cov if r["source"] == "wind" and r["slice"] == "overall")
    s = next(r for r in cov if r["source"] == "solar" and r["slice"] == "overall")
    print(f"Wind P80 held:  {pct(w['hit_rate'])} ({pct(w['ci_low'])} to {pct(w['ci_high'])}), {w['hours']} hours")
    lo, hi = sorted(float(s[k]) for k in ("hit_rate", "hit_rate_hsl", "hit_rate_gen"))[::2]
    print(f"Solar P80 held: {lo * 100:.1f}% to {hi * 100:.1f}% across the three measures, {s['hours']} hours")
    for src in ("solar", "wind"):
        for m in ("pct", "mw"):
            k = next(r for r in skill if r["source"] == src and r["period"] == "On peak" and r["measure"] == m)
            tiers = [next(r for r in tier if r["source"] == src and r["period"] == "On peak" and r["measure"] == m
                          and r["rater"] == "ERCOT" and r["tier"] == t) for t in ("Low", "Medium", "High")]
            means = " / ".join(f"{float(t['mean_miss']):,.1f}" for t in tiers)
            print(f"{src:5} {m:3}  {k['days']} days  Low/Med/High {means}  score {float(k['ercot_score']):.2f} "
                  f"({float(k['ercot_ci_low']):.2f} to {float(k['ercot_ci_high']):.2f})  "
                  f"earlier miss {float(k['earlier_miss_score']):.2f}  forecast size {float(k['forecast_size_score']):.2f}")


def swap(page: Path, name: str, svg: str) -> None:
    text = page.read_text(encoding="utf-8")
    pat = re.compile(rf"(<!-- chart:{name} -->).*?(<!-- /chart:{name} -->)", re.S)
    if not pat.search(text):
        raise SystemExit(f"{page}: no <!-- chart:{name} --> markers found")
    page.write_text(pat.sub(lambda m: m.group(1) + "\n" + svg + "\n" + m.group(2), text), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--page", type=Path, help="the website's projects/ercot-check/index.html, updated in place")
    args = ap.parse_args()
    out = ROOT / "site_charts"
    out.mkdir(exist_ok=True)
    charts = {"hour": hour_svg(), "tier": tier_svg()}
    for name, svg in charts.items():
        (out / f"{name}.svg").write_text(svg, encoding="utf-8")
        if args.page:
            swap(args.page, name, svg)
    print(f"Charts written to {out}" + (f" and swapped into {args.page}" if args.page else ""))
    print()
    headline()


if __name__ == "__main__":
    main()
