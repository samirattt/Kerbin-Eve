import math  # Для расчёта тестовой скорости
from types import SimpleNamespace as Record  # Создаём простые объекты с полями вместо соединения с игрой
import unittest  # Подключаем автоматические проверки

from main_support import Autopilot, encounter, tangential_impulse  # Берём автопилот, поиск встречи и формулу импульса
from main import phase_angle, within_target  # Берём вычисление фазы и проверку рабочей орбиты


class AutopilotTests(unittest.TestCase):  # Группируем тесты, выполняемые без запуска игры
    def test_capture_is_retrograde_and_matches_report(self):  # Проверяем направление и величину захвата
        mu, radius = 8.1717302e12, 850_000  # Задаём GM Евы и расстояние 850 км от центра в метрах
        hyperbolic_speed = math.sqrt(845.02**2 + 2 * mu / radius)  # По энергии гиперболы находим скорость перед включением двигателя
        self.assertAlmostEqual(tangential_impulse(mu, radius, hyperbolic_speed, radius),  # Считаем импульс для одинаковых конечных радиусов, то есть круговой орбиты
                               -1365.0, places=2)  # Ожидаем минус 1365 м/с до сотых. Минус означает торможение

    def test_find_eve_in_patched_conics(self):  # Проверяем поиск Евы в цепочке прогнозов
        eve = Record(body="Eve", next_orbit=None)  # Создаём последний участок около Евы без продолжения
        sun = Record(body="Sun", next_orbit=eve)  # Создаём предшествующий участок вокруг звезды со ссылкой на Еву
        self.assertIs(encounter(sun, "Eve"), eve)  # Ожидаем возврата именно созданного объекта Евы
        self.assertIsNone(encounter(sun, "Duna"))  # Для отсутствующей Дюны ожидаем None

    def test_phase_is_negative_for_trailing_eve(self):  # Проверяем знак фазы для отстающей планеты
        sun = Record(non_rotating_reference_frame="frame")  # Имитируем общую систему координат
        kerbin = Record(orbit=Record(body=sun), position=lambda _: (2, 0, 0),  # Задаём тестовое положение Кербина на оси X
                        velocity=lambda _: (0.1, 0, 3))  # Добавляем радиальную и касательную части скорости
        eve = Record(position=lambda _: (1, 0, -1))  # Задаём положение Евы позади направления на Кербин
        self.assertAlmostEqual(phase_angle(kerbin, eve), -45)  # Ожидаем угол −45 градусов для этой искусственной геометрии

    def test_target_requires_both_apsides_and_bound_orbit(self):  # Проверяем ограничения на крайние высоты и эксцентриситет
        orbit = Record(eccentricity=0.003, periapsis_altitude=147_288,  # Задаём малый эксцентриситет и перицентр 147,288 км
                       apoapsis_altitude=151_591)  # Указываем апоцентр 151,591 км в метрах
        self.assertTrue(within_target(orbit))  # Такая орбита должна пройти проверку
        orbit.apoapsis_altitude = 155_001  # Поднимаем апоцентр на метр выше предела
        self.assertFalse(within_target(orbit))  # Проверка должна вернуть ложь
        orbit.apoapsis_altitude = 151_591  # Возвращаем допустимый апоцентр
        orbit.eccentricity = 1  # Задаём границу разомкнутой траектории в тестовом объекте
        self.assertFalse(within_target(orbit))  # Даже с подходящими высотами e=1 должен привести к отказу

    def test_capture_node_uses_live_periapsis_speed(self):  # Проверяем построение узла по скорости, полученной от объекта орбиты
        eve = Record(gravitational_parameter=8.1717302e12)  # Имитируем Еву с её гравитационным параметром
        orbit = Record(body=eve, periapsis=850_000, time_to_periapsis=500,  # Задаём радиус перицентра и 500 секунд до него
                       speed_at_radius=lambda _: 4465.61)  # Имитируем ответ игры о скорости 4465,61 м/с
        created = []  # Готовим список для параметров созданных узлов
        control = Record(add_node=lambda ut, **kw: created.append((ut, kw)) or "node")  # Подставляем функцию, которая запоминает аргументы и возвращает метку узла
        pilot = Autopilot.__new__(Autopilot)  # Создаём объект без обычной инициализации и подключения к игре
        pilot.sc = Record(ut=1000)  # Устанавливаем условное игровое время 1000 секунд
        pilot.vessel = Record(orbit=orbit, control=control)  # Подключаем к макету аппарата орбиту и управление
        pilot.burn = lambda phase, node, limit: self.assertEqual((phase, node, limit), ("capture", "node", 1800))  # Заменяем запуск двигателя проверкой названия этапа, узла и предела Δv
        pilot.apsis_burn("capture", True, None, 1800)  # Планируем захват в перицентре до круговой скорости с лимитом 1800 м/с
        self.assertEqual(created[0][0], 1500)  # Ожидаем узел в момент 1000 + 500 секунд
        self.assertAlmostEqual(created[0][1]["prograde"], -1365, places=2)  # Проверяем, что проекция импульса вдоль движения равна −1365 м/с до сотых
