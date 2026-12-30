"""Metryki sprintów: liczy burndown i velocity z zadania-sprintow.csv i rysuje wykresy SVG.

Uruchomienie z katalogu głównego: python docs/scrum/metrics/wykresy.py (bez dodatkowych pakietów).
Nowy sprint: dopisz jego daty do SPRINTY, a karty do CSV. Karta przeniesiona ma wiersz w każdym sprincie.
"""
import csv
from datetime import date, timedelta
from pathlib import Path

FOLDER = Path(__file__).resolve().parent
SPRINTY = {1: (date(2026, 11, 23), date(2026, 12, 6)), 2: (date(2026, 12, 7), date(2026, 12, 20))}
ATRAMENT, SZARY, SIATKA, NIEBIESKI, POMARANCZOWY = "#191919", "#666666", "#e7e7e7", "#257de0", "#f47230"
W, H, LEWY, PRAWY, GORA, DOL = 760, 380, 56, 28, 84, 48


def wczytaj():
    with (FOLDER / "zadania-sprintow.csv").open(encoding="utf-8", newline="") as plik:
        return [{**w, "sprint": int(w["sprint"]), "sp": int(w["sp"]),
                 "ukonczono": date.fromisoformat(w["ukonczono"]) if w["ukonczono"] else None}
                for w in csv.DictReader(plik)]


def wynik(zadania, nr):
    """Zwraca (zaplanowane SP, ukończone SP w terminie sprintu, [(dzień, pozostałe SP na koniec dnia)])."""
    start, koniec = SPRINTY[nr]
    karty = [z for z in zadania if z["sprint"] == nr]
    plan = sum(z["sp"] for z in karty)
    dni = [start + timedelta(days=i) for i in range((koniec - start).days + 1)]
    zostalo = [(d, plan - sum(z["sp"] for z in karty if z["ukonczono"] and z["ukonczono"] <= d)) for d in dni]
    return plan, plan - zostalo[-1][1], zostalo


def tekst(x, y, t, kolor=SZARY, rozmiar=13, kotwica="start", waga=400):
    return (f'<text x="{x:.1f}" y="{y:.1f}" fill="{kolor}" font-size="{rozmiar}" font-weight="{waga}" '
            f'text-anchor="{kotwica}">{t}</text>')


def zapisz(nazwa, tytul, elementy):
    (FOLDER / nazwa).write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" aria-label="{tytul}" '
        f'font-family="system-ui, -apple-system, Segoe UI, sans-serif">\n<rect width="{W}" height="{H}" fill="#ffffff"/>\n'
        + tekst(LEWY, 30, tytul, ATRAMENT, 17, waga=600) + "\n" + "\n".join(elementy) + "\n</svg>\n",
        encoding="utf-8", newline="\n")


def os_y(maks):
    y = lambda v: H - DOL - v * (H - GORA - DOL) / maks
    linie = []
    for v in range(0, maks + 1, 10):
        linie += [f'<line x1="{LEWY}" x2="{W - PRAWY}" y1="{y(v):.1f}" y2="{y(v):.1f}" '
                  f'stroke="{"#c2c2c2" if v == 0 else SIATKA}"/>', tekst(LEWY - 10, y(v) + 4, v, kotwica="end")]
    return y, linie


def burndown(nr, plan, zrobione, zostalo):
    y, el = os_y(50)
    # x: 0 = początek sprintu (cały plan), potem koniec każdego dnia
    x = lambda i: LEWY + i * (W - LEWY - PRAWY - 30) / len(zostalo)
    punkty = [(x(0), y(plan))]
    for i, (_, v) in enumerate(zostalo, 1):
        punkty += [(x(i), punkty[-1][1]), (x(i), y(v))]
    el.append(f'<line x1="{x(0):.1f}" y1="{y(plan):.1f}" x2="{x(len(zostalo)):.1f}" y2="{y(0):.1f}" '
              f'stroke="{SZARY}" stroke-width="1.5" stroke-dasharray="6 4"/>')
    el.append(f'<polyline points="{" ".join(f"{a:.1f},{b:.1f}" for a, b in punkty)}" fill="none" '
              f'stroke="{NIEBIESKI}" stroke-width="2" stroke-linejoin="round"/>')
    a, b = punkty[-1]
    el += [f'<circle cx="{a:.1f}" cy="{b:.1f}" r="5" fill="{NIEBIESKI}" stroke="#ffffff" stroke-width="2"/>',
           tekst(a + 10, b + 5, zostalo[-1][1], ATRAMENT, 14, waga=600),
           tekst(LEWY, 50, f"Pozostałe SP na koniec dnia. Plan {plan}, ukończone w terminie {zrobione}.")]
    el += [tekst(x(i), H - DOL + 20, d.strftime("%d.%m"), kotwica="middle")
           for i, (d, _) in enumerate(zostalo, 1) if i % 2]
    el += [f'<line x1="{LEWY}" x2="{LEWY + 20}" y1="68" y2="68" stroke="{NIEBIESKI}" stroke-width="2"/>',
           tekst(LEWY + 27, 72, "rzeczywiste"),
           f'<line x1="{LEWY + 125}" x2="{LEWY + 145}" y1="68" y2="68" stroke="{SZARY}" stroke-width="1.5" stroke-dasharray="6 4"/>',
           tekst(LEWY + 152, 72, "tempo idealne")]
    zapisz(f"burndown-sprint-{nr}.svg", f"Burndown – Sprint {nr}", el)


def velocity(wyniki):
    y, el = os_y(50)
    pas = (W - LEWY - PRAWY) / len(wyniki)
    for i, (nr, (plan, zrobione, _)) in enumerate(wyniki.items()):
        srodek = LEWY + pas * (i + 0.5)
        for x, v, kolor in ((srodek - 25, plan, NIEBIESKI), (srodek + 1, zrobione, POMARANCZOWY)):
            el += [f'<path d="M{x:.1f},{y(0):.1f} V{y(v) + 4:.1f} q0,-4 4,-4 h16 q4,0 4,4 V{y(0):.1f} Z" fill="{kolor}"/>',
                   tekst(x + 12, y(v) - 7, v, ATRAMENT, 14, "middle", 600)]
        el.append(tekst(srodek, H - DOL + 20, f"Sprint {nr}", kotwica="middle"))
    el += [tekst(LEWY, 50, "Story points zaplanowane i ukończone w terminie sprintu"),
           f'<rect x="{LEWY}" y="62" width="12" height="12" rx="2" fill="{NIEBIESKI}"/>', tekst(LEWY + 18, 72, "zaplanowane"),
           f'<rect x="{LEWY + 125}" y="62" width="12" height="12" rx="2" fill="{POMARANCZOWY}"/>', tekst(LEWY + 143, 72, "ukończone")]
    zapisz("velocity.svg", "Velocity", el)


if __name__ == "__main__":
    zadania = wczytaj()
    wyniki = {nr: wynik(zadania, nr) for nr in SPRINTY}
    with (FOLDER / "burndown.csv").open("w", encoding="utf-8", newline="") as plik:
        w = csv.writer(plik, lineterminator="\n")
        w.writerow(["sprint", "dzien", "pozostale_sp"])
        w.writerows((nr, d, v) for nr, (_, _, zostalo) in wyniki.items() for d, v in zostalo)
    for nr, (plan, zrobione, zostalo) in wyniki.items():
        burndown(nr, plan, zrobione, zostalo)
        print(f"Sprint {nr}: plan {plan}, ukończone {zrobione} ({zrobione / plan:.0%}), pozostało {zostalo[-1][1]}")
    velocity(wyniki)
