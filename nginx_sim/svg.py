"""A minimal SVG writer for the charts."""
from xml.sax.saxutils import escape

FONT = "Helvetica Neue, Helvetica, Arial, sans-serif"


class Svg:
    def __init__(self, w, h, theme):
        self.w, self.h, self.t, self.items = w, h, theme, []

    def add(self, s):
        self.items.append(s)

    def text(self, x, y, s, size=13, color=None, anchor="start", weight="normal"):
        self.add(f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{color or self.t["ink"]}" '
                 f'text-anchor="{anchor}" font-weight="{weight}">{escape(str(s))}</text>')

    def line(self, x1, y1, x2, y2, color, width=1.0):
        self.add(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{color}" '
                 f'stroke-width="{width}" stroke-linecap="round"/>')

    def polyline(self, pts, color, width=2.0):
        d = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        self.add(f'<polyline points="{d}" fill="none" stroke="{color}" stroke-width="{width}" '
                 f'stroke-linejoin="round" stroke-linecap="round"/>')

    def dot(self, x, y, color, r=4.5, hollow=False):
        fill = self.t["surface"] if hollow else color
        self.add(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r + 2:.1f}" fill="{self.t["surface"]}"/>')
        self.add(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" fill="{fill}" stroke="{color}" '
                 f'stroke-width="{2 if hollow else 0}"/>')

    def hbar(self, x0, x1, y, h, color, radius=4.0):
        """Horizontal bar from the baseline x0 to the data end x1: rounded at x1 only."""
        if abs(x1 - x0) < 0.5:
            return
        r = min(radius, abs(x1 - x0), h / 2)
        s = 1 if x1 > x0 else -1
        xe = x1 - s * r
        sweep = 1 if s > 0 else 0
        d = (f"M{x0:.1f},{y:.1f} L{xe:.1f},{y:.1f} A{r},{r} 0 0 {sweep} {x1:.1f},{y + r:.1f} "
             f"L{x1:.1f},{y + h - r:.1f} A{r},{r} 0 0 {sweep} {xe:.1f},{y + h:.1f} L{x0:.1f},{y + h:.1f} Z")
        self.add(f'<path d="{d}" fill="{color}"/>')

    def header(self, title, subtitle, left=24):
        self.text(left, 30, title, size=17, weight="bold")
        y = 52
        for line in subtitle if isinstance(subtitle, (list, tuple)) else [subtitle]:
            self.text(left, y, line, size=12.5, color=self.t["ink2"])
            y += 18
        return y

    def legend(self, x, y, entries, kind="dot"):
        """entries: (label, colour). Returns the y below the legend."""
        for label, color in entries:
            if kind == "line":
                self.line(x, y - 4, x + 16, y - 4, color, 2.5)
                tx = x + 22
            else:
                self.dot(x + 5, y - 4, color, r=4.5)
                tx = x + 16
            self.text(tx, y, label, size=12.5, color=self.t["ink2"])
            x = tx + 7.2 * len(label) + 22
        return y + 14

    def svg(self):
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
                f'viewBox="0 0 {self.w} {self.h}" font-family="{FONT}">'
                f'<rect width="{self.w}" height="{self.h}" rx="8" fill="{self.t["surface"]}"/>'
                + "".join(self.items) + "</svg>")
