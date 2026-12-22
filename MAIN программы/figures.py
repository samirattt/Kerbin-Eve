"""Построение иллюстраций отчёта. Требуется matplotlib."""
import csv
from pathlib import Path
from math import cos, sin, radians

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from transfer_model import R1, R2, trajectory
from transfer import calculate

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "Материалы_курсовой" / "Результаты_расчётов"


def transfer_figure():
    fig, ax = plt.subplots(figsize=(8, 4.4), layout="constrained")
    for radius, color, label in [(R1, "#40748c", "Орбита Кербина"), (R2, "#a377c0", "Орбита Евы")]:
        ax.add_patch(plt.Circle((0, 0), radius/1e9, fill=False, color=color, lw=1.4, label=label))
    states = list(trajectory(512))
    ax.plot([s[0]/1e9 for s in states], [s[1]/1e9 for s in states], color="#382169", lw=3, label="Переход РК4")
    phase = radians(calculate()["Фазовый угол, °"])
    ax.scatter([R1/1e9, -R2/1e9], [0, 0], c=["#40748c", "#a377c0"], zorder=3)
    ax.scatter(R2*cos(phase)/1e9, R2*sin(phase)/1e9, marker="x", color="#823c98", label="Ева при отлёте")
    ax.scatter(0, 0, c="#d08020", label="Кербол")
    ax.set(xlim=(-15, 15), ylim=(-15, 15), xlabel="x, млн км", ylabel="y, млн км", aspect="equal")
    ax.legend(bbox_to_anchor=(1.01, .5), loc="center left", frameon=False)
    fig.savefig(OUT/"transfer.png", dpi=180)
    plt.close(fig)


def altitude_figure():
    with (ROOT/"Материалы_курсовой"/"Телеметрия"/"orbit-video.csv").open(encoding="utf-8") as f:
        samples = list(csv.DictReader(f))
    seconds = [int(row["video_second"]) for row in samples]
    heights = [float(row["altitude_km"]) for row in samples]
    fig, ax = plt.subplots(figsize=(8, 4.4), layout="constrained")
    ax.axhspan(145, 155, color="#e9f2ed", label="Допуск 145–155 км")
    ax.axhline(150, color="#397056", ls="--", label="Круговая орбита 150 км")
    ax.plot(seconds, heights, "o-", color="#563685", label="Высотомер KSP")
    ticks = seconds[::3]
    ax.set_xticks(ticks, [f"{t//60}:{t%60:02}" for t in ticks])
    ax.set(xlabel="Время видеозаписи, мин:с", ylabel="Высота над Евой, км", ylim=(144,156))
    ax.legend(loc="lower center", bbox_to_anchor=(.5,1), ncol=3, frameon=False, fontsize=9)
    fig.savefig(OUT/"orbit.png", dpi=180)
    plt.close(fig)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    transfer_figure()
    altitude_figure()
