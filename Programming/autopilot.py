"""Автоматические манёвры только в симуляторе Kerbal Space Program."""
import csv
import math
import time


def tangential_impulse(mu, radius, current_speed, other_apsis_radius):
    """Знаковый импульс в апсиде по vis-viva, формулы (4), (6) отчёта."""
    axis = (radius + other_apsis_radius) / 2
    return math.sqrt(mu * (2 / radius - 1 / axis)) - current_speed


def encounter(orbit, body):
    """Поиск тела в цепочке прогнозируемых конических участков KSP."""
    for _ in range(8):
        if orbit.body == body:
            return orbit
        orbit = orbit.next_orbit
        if orbit is None:
            break
    return None


class Autopilot:
    def __init__(self, client, output):
        self.sc = client.space_center
        self.vessel = self.sc.active_vessel
        self.mj = client.mech_jeb
        if not self.mj.available or not self.mj.ready:
            raise RuntimeError("MechJeb не готов для активного аппарата")
        self.planner = self.mj.maneuver_planner
        self.ascent = self.mj.ascent_guidance
        self.log = csv.writer(output)
        self.log.writerow(["phase", "ut_s", "body", "altitude_m", "periapsis_m",
                           "apoapsis_m", "speed_m_s", "mass_kg", "thrust_n", "node_dv_m_s"])
        self.output = output

    def sample(self, phase, node_dv=""):
        if self.sc.active_vessel != self.vessel:
            raise RuntimeError("Сменился активный аппарат")
        orbit = self.vessel.orbit
        self.log.writerow([phase, self.sc.ut, orbit.body.name, orbit.altitude,
                           orbit.periapsis_altitude, orbit.apoapsis_altitude,
                           orbit.speed, self.vessel.mass, self.vessel.thrust, node_dv])
        self.output.flush()

    def wait(self, phase, finished, timeout):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            self.sample(phase)
            if finished():
                return
            time.sleep(0.25)
        raise RuntimeError(f"Истекло время ожидания этапа {phase}")

    def launch(self, parking_height):
        self.ascent.desired_orbit_altitude = parking_height
        self.ascent.desired_inclination = 0
        self.ascent.settings.autostage = True
        self.ascent.settings.skip_circularization = False
        self.ascent.settings.auto_deploy_antennas = True
        self.ascent.settings.autodeploy_solar_panels = True
        self.ascent.enabled = True
        try:
            self.vessel.control.activate_next_stage()
            self.wait("ascent", lambda: not self.ascent.enabled, 1200)
        finally:
            self.ascent.enabled = False
            self.vessel.control.throttle = 0

    def burn(self, phase, node, max_dv):
        dv = node.delta_v
        if not math.isfinite(dv) or not 0 < dv <= max_dv or node.time_to <= 10:
            raise RuntimeError(f"Узел {phase} вышел за пределы времени или Δv: {dv:.2f} м/с")
        self.sample(f"{phase}_planned", dv)
        print(f"{phase} — узел {dv:.2f} м/с", flush=True)
        self.planner.autowarp = True
        self.planner.execute_next_node()
        try:
            self.wait(phase, lambda: not self.planner.executing_node, 1200)
            if self.vessel.control.nodes:
                raise RuntimeError(f"Узел {phase} остался в списке после исполнения")
        finally:
            if self.planner.executing_node:
                self.planner.abort_node_execution()
            self.vessel.control.throttle = 0

    def warp_to(self, ut):
        if not math.isfinite(ut) or ut <= self.sc.ut:
            raise RuntimeError("Время перемотки недоступно или уже прошло")
        self.sc.warp_to(ut)
        if self.sc.ut < ut - 1:
            raise RuntimeError("Перемотка остановилась до заданного времени")

    def warp_to_next_body(self, expected):
        orbit = self.vessel.orbit
        next_patch = orbit.next_orbit
        if next_patch is None or next_patch.body != expected:
            raise RuntimeError(f"KSP не прогнозирует вход в сферу {expected.name}")
        self.warp_to(self.sc.ut + orbit.time_to_soi_change + 5)
        self.wait("soi", lambda: self.vessel.orbit.body == expected, 60)

    def apsis_burn(self, phase, at_periapsis, target_other_radius, max_dv):
        orbit = self.vessel.orbit
        eta = orbit.time_to_periapsis if at_periapsis else orbit.time_to_apoapsis
        if not math.isfinite(eta) or eta < 60:
            raise RuntimeError(f"До апсиды недостаточно времени для {phase}")
        radius = orbit.periapsis if at_periapsis else orbit.apoapsis
        ut = self.sc.ut + eta
        speed = orbit.speed_at_radius(radius)
        dv = tangential_impulse(orbit.body.gravitational_parameter, radius, speed,
                                target_other_radius or radius)
        self.burn(phase, self.vessel.control.add_node(ut, prograde=dv), max_dv)
