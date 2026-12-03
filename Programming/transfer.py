"""Расчёт перехода Гомана Кербин — Ева для стандартной системы KSP 1."""

import argparse
import math


def calculate(parking_km=100, target_km=150, phase_now_deg=None):
    """Углы измеряются от Кербина к Еве по направлению движения планет."""
    if not (math.isfinite(parking_km) and 70 < parking_km < 83559):
        raise ValueError("Парковочная орбита должна быть выше атмосферы и внутри сферы влияния Кербина.")
    if not (math.isfinite(target_km) and 90 < target_km < 84409):
        raise ValueError("Целевая орбита должна быть выше атмосферы и внутри сферы влияния Евы.")

    sun_mu = 1.1723328e18
    kerbin_distance = 13599840256
    eve_distance = 9832684544
    transfer_axis = (kerbin_distance + eve_distance) / 2
    flight_time = math.pi * math.sqrt(transfer_axis**3 / sun_mu)
    eve_rate = math.sqrt(sun_mu / eve_distance**3)
    kerbin_rate = math.sqrt(sun_mu / kerbin_distance**3)
    phase = math.pi - eve_rate * flight_time

    def burn(distance, planet_mu, orbit_radius):
        transfer_speed = math.sqrt(sun_mu * (2 / distance - 1 / transfer_axis))
        excess_speed = transfer_speed - math.sqrt(sun_mu / distance)
        circular_speed = math.sqrt(planet_mu / orbit_radius)
        return math.sqrt(excess_speed**2 + 2 * circular_speed**2) - circular_speed

    departure = burn(kerbin_distance, 3.5316e12, 600000 + parking_km * 1000)
    capture = burn(eve_distance, 8.1717302e12, 700000 + target_km * 1000)
    result = {
        "Фазовый угол, °": math.degrees(phase),
        "Длительность перелёта, игровых суток": flight_time / 21600,
        "Повтор окна, игровых суток": math.tau / (eve_rate - kerbin_rate) / 21600,
        "Отлёт от Кербина, м/с": departure,
        "Торможение у Евы, м/с": capture,
        "Сумма двух манёвров, м/с": departure + capture,
    }
    if phase_now_deg is not None:
        if not math.isfinite(phase_now_deg):
            raise ValueError("Введите конечное значение текущего угла.")
        angle_to_window = (phase - math.radians(phase_now_deg)) % math.tau
        result["До ближайшего окна, игровых суток"] = angle_to_window / (eve_rate - kerbin_rate) / 21600
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--parking-km", type=float, default=100)
    parser.add_argument("--target-km", type=float, default=150)
    parser.add_argument("--phase-now-deg", type=float, help="Текущий угол от Кербина к Еве")
    try:
        for label, value in calculate(**vars(parser.parse_args())).items():
            print(f"{label}: {value:.2f}")
    except ValueError as error:
        parser.error(str(error))
