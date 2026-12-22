"""Миссия Кербин — Ева для kRPC с сервисом MechJeb."""
import argparse
from contextlib import closing
import math
from pathlib import Path

from main_support import Autopilot, encounter
from transfer import calculate

TARGET = 150_000
TOLERANCE = 5_000
PARKING = 100_000


def phase_angle(kerbin, eve):
    frame = kerbin.orbit.body.non_rotating_reference_frame
    r = kerbin.position(frame)
    v = kerbin.velocity(frame)
    target = eve.position(frame)
    axis = tuple(x / math.sqrt(sum(c*c for c in r)) for x in r)
    radial = sum(a*b for a, b in zip(axis, v))
    tangent = tuple(b - radial*a for a, b in zip(axis, v))
    speed = math.sqrt(sum(x*x for x in tangent))
    return math.degrees(math.atan2(sum(a*b for a, b in zip(tangent, target))/speed,
                                   sum(a*b for a, b in zip(axis, target))))


def within_target(orbit):
    return (orbit.eccentricity < 1 and
            TARGET - TOLERANCE <= orbit.periapsis_altitude <= TARGET + TOLERANCE and
            TARGET - TOLERANCE <= orbit.apoapsis_altitude <= TARGET + TOLERANCE)


def one_node(operation):
    nodes = operation.make_nodes()
    if len(nodes) != 1:
        raise RuntimeError("Планировщик должен вернуть один манёвр")
    return nodes[0]


def transfer(pilot, kerbin, eve, model):
    craft, sc, planner = pilot.vessel, pilot.sc, pilot.planner
    orbit = craft.orbit
    if orbit.body == kerbin:
        if orbit.eccentricity >= 1:
            pilot.warp_to_next_body(kerbin.orbit.body)
        else:
            if not all(abs(h - PARKING) <= 10_000 for h in
                       (orbit.periapsis_altitude, orbit.apoapsis_altitude)):
                raise RuntimeError("Для отлёта нужна парковочная орбита около 100 км")
            op = planner.operation_interplanetary_transfer
            op.wait_for_phase_angle = True
            node = one_node(op)
            print(f"До узла отлёта KSP: {node.time_to / 21600:.2f} игровых суток.")
            if node.orbit.next_orbit is None or node.orbit.next_orbit.body != kerbin.orbit.body:
                raise RuntimeError("Узел отлёта не приводит к выходу из сферы Кербина")
            pilot.burn("departure", node, 1.5 * model["Отлёт от Кербина, м/с"])
            pilot.warp_to_next_body(kerbin.orbit.body)
    if craft.orbit.body == kerbin.orbit.body:
        sc.target_body = eve
        arrival = encounter(craft.orbit, eve)
        if arrival is None or abs(arrival.periapsis_altitude - TARGET) > TOLERANCE:
            op = planner.operation_course_correction
            op.final_periapsis_altitude = TARGET
            node = one_node(op)
            arrival = encounter(node.orbit, eve)
            if arrival is None or abs(arrival.periapsis_altitude - TARGET) > 25_000:
                raise RuntimeError("Пробная коррекция не даёт подходящего сближения с Евой")
            pilot.burn("course_correction", node, 650)
        pilot.warp_to_next_body(eve)


def trim(pilot, eve):
    radius = eve.equatorial_radius + TARGET
    atmosphere = eve.atmosphere_depth
    for _ in range(3):
        orbit = pilot.vessel.orbit
        if orbit.body != eve or orbit.eccentricity >= 1 or orbit.periapsis_altitude <= atmosphere:
            raise RuntimeError("Для доводки нужна замкнутая орбита вне атмосферы Евы")
        if within_target(orbit):
            return
        # При круговой орбите выше цели торможение в апоцентре опустит перицентр.
        use_periapsis = orbit.periapsis_altitude <= TARGET + TOLERANCE
        if abs(orbit.periapsis_altitude - TARGET) > TOLERANCE and abs(orbit.apoapsis_altitude - TARGET) <= TOLERANCE:
            use_periapsis = False
        eta = orbit.time_to_periapsis if use_periapsis else orbit.time_to_apoapsis
        if eta < 90:
            pilot.warp_to(pilot.sc.ut + eta + 10)
        pilot.apsis_burn("trim", use_periapsis, radius, 150)
    if not within_target(pilot.vessel.orbit):
        raise RuntimeError("После доводки орбита вне допуска")


def fly(pilot, model, stage_on_pad, release_stages, verify_orbits):
    sc, craft = pilot.sc, pilot.vessel
    kerbin, eve = sc.bodies["Kerbin"], sc.bodies["Eve"]
    if craft.control.nodes:
        raise RuntimeError("Для автоматического планирования список манёвров должен быть пуст")
    if pilot.ascent.enabled or pilot.planner.executing_node:
        raise RuntimeError("На аппарате уже выполняется операция MechJeb")
    if craft.situation in (sc.VesselSituation.pre_launch, sc.VesselSituation.landed):
        if craft.orbit.body != kerbin or craft.control.current_stage != stage_on_pad:
            raise RuntimeError("Проверьте Кербин и индекс стартовой ступени")
        pilot.launch(PARKING)
    sc.target_body = eve
    if craft.orbit.body == kerbin and craft.orbit.eccentricity < 1:
        angle = phase_angle(kerbin, eve)
        live = calculate(PARKING/1000, TARGET/1000, angle)
        print(f"Текущий фазовый угол: {angle:.2f}°. "
              f"До идеального окна: {live['До ближайшего окна, игровых суток']:.2f} игровых суток.")
        craft.control.antennas = True
    transfer(pilot, kerbin, eve, model)
    if craft.orbit.body != eve:
        raise RuntimeError("Аппарат находится вне сферы Евы")
    if craft.orbit.eccentricity >= 1:
        if abs(craft.orbit.periapsis_altitude - TARGET) > 1000:
            if craft.orbit.time_to_periapsis < 300:
                raise RuntimeError("Недостаточно времени для подъёма или снижения перицентра")
            op = pilot.planner.operation_periapsis
            op.new_periapsis = TARGET
            selector = op.time_selector
            selector.time_reference = pilot.mj.TimeReference.x_from_now
            selector.lead_time = 120
            pilot.burn("eve_periapsis", one_node(op), 180)
        if abs(craft.orbit.periapsis_altitude - TARGET) > TOLERANCE:
            raise RuntimeError("Перицентр ещё не достиг допуска")
        pilot.apsis_burn("capture", True, None, 1.6 * model["Торможение у Евы, м/с"])
    trim(pilot, eve)
    for stage in release_stages:
        if craft.control.current_stage != stage or craft.thrust > 1:
            raise RuntimeError(f"Для отделения ожидалась ступень {stage} без тяги")
        craft.control.activate_next_stage()
        pilot.wait("separation", lambda: craft.control.current_stage < stage, 20)
    if release_stages:
        trim(pilot, eve)
    period = craft.orbit.period
    if not math.isfinite(period) or period <= 0:
        raise RuntimeError("Период рабочей орбиты не определён")
    start = sc.ut
    for step in (0.25, 0.50, 0.75, 1.0):
        pilot.warp_to(start + period * verify_orbits * step)
        pilot.sample("verification")
        if craft.orbit.body != eve or not within_target(craft.orbit):
            raise RuntimeError("Орбита вышла за пределы допуска")
    print(f"Орбита Евы — {craft.orbit.periapsis_altitude/1000:.3f}–"
          f"{craft.orbit.apoapsis_altitude/1000:.3f} км. Витков проверки: {verify_orbits:g}.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true", help="Управлять активным аппаратом KSP")
    parser.add_argument("--address", default="127.0.0.1")
    parser.add_argument("--vessel", default="Ева-1 РИТЭГ")
    parser.add_argument("--pad-stage", type=int, default=12)
    parser.add_argument("--release-stages", type=int, nargs=2, metavar=("TRANSFER", "PAYLOAD"))
    parser.add_argument("--verify-orbits", type=int, choices=(1, 2), default=2)
    parser.add_argument("--log", type=Path, default=Path("eve-telemetry.csv"))
    args = parser.parse_args()
    model = calculate(PARKING / 1000, TARGET / 1000)
    for label, value in model.items():
        print(f"{label}: {value:.2f}")
    if not args.execute:
        return
    import krpc
    with closing(krpc.connect(name="Kerbin-Eve", address=args.address)) as client:
        if client.space_center.active_vessel.name != args.vessel:
            parser.exit(1, f"Ожидался активный аппарат «{args.vessel}».\n")
        with args.log.open("x", newline="", encoding="utf-8") as output:
            pilot = Autopilot(client, output)
            fly(pilot, model, args.pad_stage, args.release_stages or (), args.verify_orbits)


if __name__ == "__main__":
    main()
