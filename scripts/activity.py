"""Genera assets/activity.svg: contribuciones por semana del último año.

Lee el calendario de contribuciones con la API GraphQL de GitHub.
Necesita GITHUB_TOKEN y GH_USER en el entorno. Solo usa la librería estándar.
"""
import json
import os
import urllib.request
from datetime import date

USER = os.environ.get("GH_USER", "Felipe8-dev")
TOKEN = os.environ["GITHUB_TOKEN"]
OUT = os.environ.get("OUT", "assets/activity.svg")

QUERY = """query($login:String!){user(login:$login){contributionsCollection{
  contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}}}}"""

req = urllib.request.Request(
    "https://api.github.com/graphql",
    data=json.dumps({"query": QUERY, "variables": {"login": USER}}).encode(),
    headers={"Authorization": f"bearer {TOKEN}", "Content-Type": "application/json"},
)
cal = json.load(urllib.request.urlopen(req))["data"]["user"]["contributionsCollection"]["contributionCalendar"]

weeks = [sum(d["contributionCount"] for d in w["contributionDays"]) for w in cal["weeks"]]
days = [d for w in cal["weeks"] for d in w["contributionDays"]]
total = cal["totalContributions"]
best_week = max(weeks) if weeks else 0
active_days = sum(1 for d in days if d["contributionCount"] > 0)

# racha actual (días seguidos con actividad hasta hoy o ayer)
streak = 0
for d in reversed(days):
    if d["contributionCount"] > 0:
        streak += 1
    elif streak == 0 and d["date"] == date.today().isoformat():
        continue  # hoy todavía sin actividad: no rompe la racha
    else:
        break

W, H = 1200, 360
PAD_L, PAD_R, TOP, BOTTOM = 60, 40, 130, 310
cw, ch = W - PAD_L - PAD_R, BOTTOM - TOP
n = len(weeks)
mx = max(best_week, 1)
step = cw / max(n - 1, 1)
pts = [(PAD_L + i * step, BOTTOM - (v / mx) * ch) for i, v in enumerate(weeks)]


def smooth(points):
    """Curva suave (Catmull-Rom a Bézier)."""
    if len(points) < 2:
        return ""
    d = f"M{points[0][0]:.1f},{points[0][1]:.1f}"
    for i in range(len(points) - 1):
        p0 = points[max(i - 1, 0)]
        p1, p2 = points[i], points[i + 1]
        p3 = points[min(i + 2, len(points) - 1)]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        c1y, c2y = min(c1[1], BOTTOM), min(c2[1], BOTTOM)
        d += f" C{c1[0]:.1f},{c1y:.1f} {c2[0]:.1f},{c2y:.1f} {p2[0]:.1f},{p2[1]:.1f}"
    return d


line = smooth(pts)
area = f"{line} L{pts[-1][0]:.1f},{BOTTOM} L{pts[0][0]:.1f},{BOTTOM} Z"

MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
labels, last_m = [], None
for i, w in enumerate(cal["weeks"]):
    m = int(w["contributionDays"][0]["date"][5:7])
    if m != last_m and i > 0:
        labels.append(f'<text class="ax" x="{PAD_L + i * step:.1f}" y="{BOTTOM + 26}">{MESES[m - 1]}</text>')
    last_m = m

grid = "".join(
    f'<line x1="{PAD_L}" x2="{W - PAD_R}" y1="{TOP + ch * k / 4:.1f}" y2="{TOP + ch * k / 4:.1f}" class="gl"/>'
    for k in range(4)
)

stats = [("Contribuciones", total), ("Mejor semana", best_week), ("Días activos", active_days), ("Racha actual", f"{streak} d")]
stat_svg = "".join(
    f'<g transform="translate({60 + i * 200},0)"><text class="sv" y="78">{v}</text><text class="sl" y="102">{k}</text></g>'
    for i, (k, v) in enumerate(stats)
)

svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
<defs>
  <linearGradient id="st" x1="0" x2="1"><stop offset="0" stop-color="#7c3aed"/><stop offset=".5" stop-color="#06b6d4"/><stop offset="1" stop-color="#22c55e"/></linearGradient>
  <linearGradient id="fl" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#06b6d4" stop-opacity=".35"/><stop offset="1" stop-color="#06b6d4" stop-opacity="0"/></linearGradient>
  <style>
    text{{font-family:'Segoe UI',Ubuntu,'Helvetica Neue',Arial,sans-serif}}
    .h{{font-size:18px;font-weight:700;fill:#f8fafc}} .s{{font-size:13px;fill:#64748b}}
    .sv{{font-size:30px;font-weight:800;fill:#f8fafc}} .sl{{font-size:13px;fill:#94a3b8}}
    .ax{{font-size:12px;fill:#64748b}} .gl{{stroke:#fff;stroke-opacity:.06}}
    .ln{{stroke-dasharray:3000;stroke-dashoffset:3000;animation:d 2.5s ease-out forwards}}
    .ar{{opacity:0;animation:f 1.2s ease-out 1s forwards}}
    @keyframes d{{to{{stroke-dashoffset:0}}}} @keyframes f{{to{{opacity:1}}}}
  </style>
</defs>
<rect width="{W}" height="{H}" rx="20" fill="#0b0f19"/>
<text class="h" x="{W - PAD_R}" y="40" text-anchor="end">Actividad · últimas 52 semanas</text>
<text class="s" x="{W - PAD_R}" y="60" text-anchor="end">actualizado {date.today().isoformat()}</text>
{stat_svg}
{grid}
<path class="ar" d="{area}" fill="url(#fl)"/>
<path class="ln" d="{line}" fill="none" stroke="url(#st)" stroke-width="3" stroke-linecap="round"/>
{''.join(labels)}
</svg>
"""

os.makedirs(os.path.dirname(OUT), exist_ok=True)
with open(OUT, "w", encoding="utf-8") as f:
    f.write(svg)
print(f"{OUT}: {total} contribuciones, {n} semanas, mejor semana {best_week}, racha {streak}")
