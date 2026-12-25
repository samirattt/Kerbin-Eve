"""Автоматические манёвры только в симуляторе Kerbal Space Program."""  # Назначение модуля управления в KSP
import csv  # Запись журнала в CSV
import math  # Корни и проверка чисел
import time  # Реальные часы и паузы между проверками


def tangential_impulse(mu, radius, current_speed, other_apsis_radius):  # Вычисляем изменение скорости вдоль движения в крайней точке орбиты
    """Знаковый импульс в апсиде по vis-viva, формулы (4), (6) отчёта."""  # Знак результата различает разгон и торможение
    axis = (radius + other_apsis_radius) / 2  # Полусумма радиусов текущей и желаемой противоположной точек даёт новую полуось
    return math.sqrt(mu * (2 / radius - 1 / axis)) - current_speed  # Из требуемой скорости по vis-viva вычитаем текущую. Минус означает торможение


def encounter(orbit, body):  # Ищем в прогнозе игры участок у заданного тела
    """Поиск тела в цепочке прогнозируемых конических участков KSP."""  # Описание поиска по последовательным участкам траектории
    for _ in range(8):  # Проверяем максимум восемь участков, включая текущий
        if orbit.body == body:  # Сравниваем центральное тело с искомым
            return orbit  # Возвращаем подходящий участок, чтобы узнать параметры сближения
        orbit = orbit.next_orbit  # Переходим к следующему прогнозируемому участку
        if orbit is None:  # Проверяем, закончился ли прогноз
            break  # Выходим из цикла, если больше нет участков
    return None  # None означает, что встреча в просмотренной части не найдена


class Autopilot:  # Объединяем управление полётом и запись журнала в один класс
    def __init__(self, client, output):  # При создании автопилота передаём соединение и открытый файл
        self.sc = client.space_center  # Сохраняем доступ к игровому времени и объектам KSP
        self.vessel = self.sc.active_vessel  # Запоминаем выбранный аппарат
        self.mj = client.mech_jeb  # Получаем службу MechJeb через kRPC
        if not self.mj.available or not self.mj.ready:  # Проверяем доступность и готовность модуля
            raise RuntimeError("MechJeb не готов для активного аппарата")  # Прерываем подготовку, если модуль не готов
        self.planner = self.mj.maneuver_planner  # Сохраняем планировщик манёвров
        self.ascent = self.mj.ascent_guidance  # Сохраняем модуль автоматического подъёма
        self.log = csv.writer(output)  # Создаём средство записи таблицы
        self.log.writerow(["phase", "ut_s", "body", "altitude_m", "periapsis_m",  # Начинаем заголовок с этапа, времени, тела, высоты и перицентра
                           "apoapsis_m", "speed_m_s", "mass_kg", "thrust_n", "node_dv_m_s"])  # Добавляем апоцентр, скорость, массу, тягу и плановую Δv
        self.output = output  # Оставляем ссылку на файл для принудительной записи буфера

    def sample(self, phase, node_dv=""):  # Записываем одно измерение с названием этапа и необязательной Δv узла
        if self.sc.active_vessel != self.vessel:  # Проверяем, остался ли выбран тот же аппарат
            raise RuntimeError("Сменился активный аппарат")  # Прерываем работу при переключении аппарата
        orbit = self.vessel.orbit  # Читаем текущую орбиту
        self.log.writerow([phase, self.sc.ut, orbit.body.name, orbit.altitude,  # Начинаем строку журнала с этапа и текущих данных игры
                           orbit.periapsis_altitude, orbit.apoapsis_altitude,  # Добавляем обе крайние высоты над поверхностью в метрах
                           orbit.speed, self.vessel.mass, self.vessel.thrust, node_dv])  # Дописываем скорость, массу, тягу и величину запланированного манёвра
        self.output.flush()  # Сбрасываем буфер Python в файл после каждого измерения

    def wait(self, phase, finished, timeout):  # Ожидаем выполнения условия finished, ограничивая время ожидания
        deadline = time.monotonic() + timeout  # Определяем срок по монотонным часам компьютера, независимо от ускорения KSP
        while time.monotonic() < deadline:  # Повторяем проверки до истечения срока
            self.sample(phase)  # Записываем состояние аппарата во время ожидания
            if finished():  # Вызываем переданную функцию проверки завершения
                return  # Выходим из ожидания при успехе
            time.sleep(0.25)  # Делаем паузу в четверть реальной секунды
        raise RuntimeError(f"Истекло время ожидания этапа {phase}")  # Сообщаем, какой этап не завершился вовремя

    def launch(self, parking_height):  # Готовим автоматический старт на заданную парковочную высоту
        self.ascent.desired_orbit_altitude = parking_height  # Указываем MechJeb целевую высоту в метрах
        self.ascent.desired_inclination = 0  # Задаём нулевое наклонение к экватору
        self.ascent.settings.autostage = True  # Разрешаем автоматическое переключение ступеней
        self.ascent.settings.skip_circularization = False  # Оставляем включённым формирование круговой орбиты после подъёма
        self.ascent.settings.auto_deploy_antennas = True  # Разрешаем автоматическое раскрытие антенн
        self.ascent.settings.autodeploy_solar_panels = True  # Разрешаем автоматическое раскрытие солнечных панелей
        self.ascent.enabled = True  # Включаем управление подъёмом
        try:  # Защищаем этап старта блоком с обязательным завершением
            self.vessel.control.activate_next_stage()  # Активируем следующую ступень ракеты
            self.wait("ascent", lambda: not self.ascent.enabled, 1200)  # До 1200 реальных секунд ждём отключения модуля подъёма
        finally:  # Выполняем следующие действия и при штатном выходе, и при ошибке
            self.ascent.enabled = False  # Отключаем управление подъёмом
            self.vessel.control.throttle = 0  # Устанавливаем газ на ноль

    def burn(self, phase, node, max_dv):  # Исполняем узел манёвра с заданным пределом Δv
        dv = node.delta_v  # Читаем величину изменения скорости из узла в м/с
        if not math.isfinite(dv) or not 0 < dv <= max_dv or node.time_to <= 10:  # Проверяем число, предел импульса и запас более 10 секунд до узла
            raise RuntimeError(f"Узел {phase} вышел за пределы времени или Δv: {dv:.2f} м/с")  # Отклоняем узел и указываем величину Δv
        self.sample(f"{phase}_planned", dv)  # Записываем план до начала исполнения
        print(f"{phase} — узел {dv:.2f} м/с", flush=True)  # Сразу выводим этап и Δv с двумя знаками после запятой
        self.planner.autowarp = True  # Разрешаем MechJeb ускорять время до манёвра
        self.planner.execute_next_node()  # Поручаем MechJeb выполнить следующий узел в очереди
        try:  # Начинаем наблюдение за выполнением
            self.wait(phase, lambda: not self.planner.executing_node, 1200)  # Ждём окончания исполнения до 1200 реальных секунд
            if self.vessel.control.nodes:  # Проверяем, остались ли узлы в очереди
                raise RuntimeError(f"Узел {phase} остался в списке после исполнения")  # Сообщаем о неожиданно непустой очереди
        finally:  # Завершаем управление даже при ошибке ожидания
            if self.planner.executing_node:  # Уточняем, продолжает ли работать исполнитель
                self.planner.abort_node_execution()  # Прерываем ещё активное исполнение
            self.vessel.control.throttle = 0  # Сбрасываем газ после манёвра

    def warp_to(self, ut):  # Перематываем игру к абсолютному моменту UT
        if not math.isfinite(ut) or ut <= self.sc.ut:  # Отклоняем недопустимое число или момент, который уже наступил
            raise RuntimeError("Время перемотки недоступно или уже прошло")  # Сообщаем, почему перемотка невозможна
        self.sc.warp_to(ut)  # Запрашиваем ускорение до указанной игровой секунды
        if self.sc.ut < ut - 1:  # Проверяем, не остановилась ли игра раньше цели более чем на секунду
            raise RuntimeError("Перемотка остановилась до заданного времени")  # Прерываем сценарий при преждевременной остановке

    def warp_to_next_body(self, expected):  # Переходим в область притяжения ожидаемого тела
        orbit = self.vessel.orbit  # Берём текущий участок траектории
        next_patch = orbit.next_orbit  # Получаем прогноз после смены сферы влияния
        if next_patch is None or next_patch.body != expected:  # Требуем наличие прогноза и правильное следующее тело
            raise RuntimeError(f"KSP не прогнозирует вход в сферу {expected.name}")  # Указываем, для какого тела нет нужного перехода
        self.warp_to(self.sc.ut + orbit.time_to_soi_change + 5)  # Перематываем на пять игровых секунд за расчётную границу сферы
        self.wait("soi", lambda: self.vessel.orbit.body == expected, 60)  # До минуты ждём подтверждения фактической смены центрального тела

    def apsis_burn(self, phase, at_periapsis, target_other_radius, max_dv):  # Готовим касательный манёвр в перицентре или апоцентре
        orbit = self.vessel.orbit  # Обновляем орбиту перед вычислением узла
        eta = orbit.time_to_periapsis if at_periapsis else orbit.time_to_apoapsis  # Выбираем оставшееся время до нижней либо верхней точки
        if not math.isfinite(eta) or eta < 60:  # Требуем конечное время и хотя бы минуту до манёвра
            raise RuntimeError(f"До апсиды недостаточно времени для {phase}")  # Останавливаем подготовку, если времени мало
        radius = orbit.periapsis if at_periapsis else orbit.apoapsis  # Выбираем расстояние до центра планеты в точке включения
        ut = self.sc.ut + eta  # Прибавляем время ожидания к текущему UT для создания узла
        speed = orbit.speed_at_radius(radius)  # Узнаём прогноз скорости у выбранного радиуса
        dv = tangential_impulse(orbit.body.gravitational_parameter, radius, speed,  # Передаём в расчёт GM планеты, радиус и прогнозируемую скорость
                                target_other_radius or radius)  # Если другой радиус не задан, берём тот же, чтобы получить круговую орбиту
        self.burn(phase, self.vessel.control.add_node(ut, prograde=dv), max_dv)  # Создаём узел вдоль скорости со знаком Δv и передаём его исполнителю с лимитом
