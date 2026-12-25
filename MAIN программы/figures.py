"""Построение иллюстраций отчёта. Требуется matplotlib."""  # Назначение файла и необходимая библиотека
import csv  # Читаем таблицы измерений
from pathlib import Path  # Составляем пути к данным и рисункам
from math import cos, sin, radians  # Переводим угол в радианы и вычисляем координаты через синус и косинус

import matplotlib  # Загружаем библиотеку графиков
matplotlib.use("Agg")  # Выбираем режим сохранения рисунков без окна на экране
import matplotlib.pyplot as plt  # Даём инструментам рисования короткое имя plt

from transfer_model import R1, R2, trajectory  # Берём радиусы планетных орбит и численную траекторию
from transfer import calculate  # Берём расчёт начального фазового угла

ROOT = Path(__file__).resolve().parents[1]  # Поднимаемся от файла на два уровня до корня проекта
OUT = ROOT / "Материалы_курсовой" / "Результаты_расчётов"  # Указываем папку готовых рисунков


def transfer_figure():  # Объявляем построение схемы перелёта
    fig, ax = plt.subplots(figsize=(8, 4.4), layout="constrained")  # Создаём рисунок и оси размером 8 на 4,4 дюйма с автоматическими отступами
    for radius, color, label in [(R1, "#40748c", "Орбита Кербина"), (R2, "#a377c0", "Орбита Евы")]:  # Перебираем две орбиты, задавая каждой радиус, цвет и подпись
        ax.add_patch(plt.Circle((0, 0), radius/1e9, fill=False, color=color, lw=1.4, label=label))  # Рисуем окружности вокруг Кербола, переводя метры в миллионы километров
    states = list(trajectory(512))  # Сохраняем 513 состояний для 512 шагов РК4
    ax.plot([s[0]/1e9 for s in states], [s[1]/1e9 for s in states], color="#382169", lw=3, label="Переход РК4")  # Рисуем линию по координатам X и Y с тем же масштабом
    phase = radians(calculate()["Фазовый угол, °"])  # Переводим фазу из градусов в радианы для тригонометрии
    ax.scatter([R1/1e9, -R2/1e9], [0, 0], c=["#40748c", "#a377c0"], zorder=3)  # Отмечаем старт справа и встречу слева на оси X
    ax.scatter(R2*cos(phase)/1e9, R2*sin(phase)/1e9, marker="x", color="#823c98", label="Ева при отлёте")  # Крестиком показываем Еву при отлёте по формулам x=r cos φ и y=r sin φ
    ax.scatter(0, 0, c="#d08020", label="Кербол")  # Отмечаем Кербол в начале координат
    ax.set(xlim=(-15, 15), ylim=(-15, 15), xlabel="x, млн км", ylabel="y, млн км", aspect="equal")  # Задаём подписи и одинаковый масштаб осей, чтобы окружности не искажались
    ax.legend(bbox_to_anchor=(1.01, .5), loc="center left", frameon=False)  # Выносим легенду вправо от схемы
    fig.savefig(OUT/"transfer.png", dpi=180)  # Сохраняем схему PNG с разрешением 180 точек на дюйм
    plt.close(fig)  # Освобождаем память рисунка


def altitude_figure():  # Объявляем график высоты по кадрам первого полёта
    with (ROOT/"Материалы_курсовой"/"Телеметрия"/"orbit-video.csv").open(encoding="utf-8") as f:  # Открываем таблицу показаний высотомера до конца блока with
        samples = list(csv.DictReader(f))  # Считываем строки как словари с именами столбцов
    seconds = [int(row["video_second"]) for row in samples]  # Получаем секунды от начала видео, в этом файле время не обнуляется
    heights = [float(row["altitude_km"]) for row in samples]  # Переводим текст показаний в числа с дробной частью, уже в км
    fig, ax = plt.subplots(figsize=(8, 4.4), layout="constrained")  # Создаём отдельный рисунок и оси
    ax.axhspan(145, 155, color="#e9f2ed", label="Допуск 145–155 км")  # Закрашиваем область допустимых высот
    ax.axhline(150, color="#397056", ls="--", label="Круговая орбита 150 км")  # Проводим пунктир на целевой высоте 150 км
    ax.plot(seconds, heights, "o-", color="#563685", label="Высотомер KSP")  # Ставим точки измерений и соединяем их линией
    ticks = seconds[::3]  # Выбираем каждую третью отметку для удобства чтения
    ax.set_xticks(ticks, [f"{t//60}:{t%60:02}" for t in ticks])  # Целое деление даёт минуты, остаток — секунды с ведущим нулём
    ax.set(xlabel="Время видеозаписи, мин:с", ylabel="Высота над Евой, км", ylim=(144,156))  # Подписываем оси и показываем диапазон высот от 144 до 156 км
    ax.legend(loc="lower center", bbox_to_anchor=(.5,1), ncol=3, frameon=False, fontsize=9)  # Размещаем три подписи над графиком в один ряд
    fig.savefig(OUT/"orbit.png", dpi=180)  # Записываем график высоты в orbit.png
    plt.close(fig)  # Закрываем рисунок после сохранения


if __name__ == "__main__":  # Выполняем построение только при прямом запуске
    OUT.mkdir(exist_ok=True)  # Создаём папку результатов, если её ещё нет
    transfer_figure()  # Рисуем переход между орбитами
    altitude_figure()  # Рисуем график по видео первого полёта
