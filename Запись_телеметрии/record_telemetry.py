import csv
import time
from contextlib import closing
from datetime import datetime
from pathlib import Path


def record(sc, output):
    vessel = sc.active_vessel
    if vessel.name != "Ева-1 РИТЭГ":
        raise RuntimeError("Выберите аппарат Ева-1 РИТЭГ")
    writer = csv.writer(output)
    writer.writerow(["ut_s", "body", "altitude_m", "speed_m_s", "mass_kg", "thrust_n"])
    last_ut = None
    while sc.active_vessel == vessel:
        ut = sc.ut
        if last_ut is not None and ut < last_ut:
            raise RuntimeError("Игровое время вернулось назад")
        if ut != last_ut:
            orbit = vessel.orbit
            row = [ut, orbit.body.name, orbit.altitude, orbit.speed, vessel.mass, vessel.thrust]
            if sc.active_vessel != vessel:
                break
            writer.writerow(row)
            output.flush()
            last_ut = ut
        time.sleep(0.25)


def main():
    import krpc

    directory = Path(__file__).resolve().parents[1] / "Материалы_курсовой" / "Телеметрия"
    path = directory / datetime.now().strftime("eve-telemetry-%Y%m%d-%H%M%S.csv")
    with closing(krpc.connect(name="Eve telemetry")) as client:
        with path.open("x", encoding="utf-8", newline="") as output:
            print(path, flush=True)
            try:
                record(client.space_center, output)
            except KeyboardInterrupt:
                pass


if __name__ == "__main__":
    main()
