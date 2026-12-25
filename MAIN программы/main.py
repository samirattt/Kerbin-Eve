"""Миссия Кербин — Ева для kRPC с сервисом MechJeb."""  # Описание основного сценария миссии
import argparse  # Обрабатывает параметры запуска
from contextlib import closing  # Позволяет закрыть соединение при выходе из with
import math  # Даёт тригонометрию, корни и проверку чисел
from pathlib import Path  # Работает с путями к файлам

from main_support import Autopilot, encounter  # Подключаем класс управления и поиск сближения
from transfer import calculate  # Подключаем аналитический расчёт перелёта

TARGET = 150_000  # Целевая высота над Евой 150 км в метрах
TOLERANCE = 5_000  # Допустимое отклонение 5 км в обе стороны
PARKING = 100_000  # Начальная парковочная высота над Кербином 100 км


def phase_angle(kerbin, eve):  # Вычисляем текущий угол от Кербина к Еве по данным игры
    frame = kerbin.orbit.body.non_rotating_reference_frame  # Выбираем общую невращающуюся систему отсчёта Кербола
    r = kerbin.position(frame)  # Читаем вектор положения Кербина
    v = kerbin.velocity(frame)  # Читаем вектор скорости Кербина
    target = eve.position(frame)  # Получаем положение Евы в тех же координатах
    axis = tuple(x / math.sqrt(sum(c*c for c in r)) for x in r)  # Делим каждую координату на длину вектора и получаем единичное направление к Кербину
    radial = sum(a*b for a, b in zip(axis, v))  # Скалярное произведение даёт составляющую скорости вдоль радиуса
    tangent = tuple(b - radial*a for a, b in zip(axis, v))  # Вычитаем радиальную часть, оставляя движение по касательной
    speed = math.sqrt(sum(x*x for x in tangent))  # Вычисляем длину касательной составляющей скорости
    return math.degrees(math.atan2(sum(a*b for a, b in zip(tangent, target))/speed,  # Первая координата для atan2 — проекция Евы на направление движения. Итог переводим в градусы
                                   sum(a*b for a, b in zip(axis, target))))  # Вторая проекция идёт вдоль радиуса. Вместе они определяют угол с правильным знаком


def within_target(orbit):  # Проверяем форму орбиты и заданный коридор высот
    return (orbit.eccentricity < 1 and  # Требуем замкнутую орбиту с эксцентриситетом меньше единицы
            TARGET - TOLERANCE <= orbit.periapsis_altitude <= TARGET + TOLERANCE and  # Проверяем нижнюю точку в пределах от 145 до 155 км включительно
            TARGET - TOLERANCE <= orbit.apoapsis_altitude <= TARGET + TOLERANCE)  # Тот же критерий для верхней точки. Все три условия должны выполняться вместе


def one_node(operation):  # Получаем ровно один узел из операции MechJeb
    nodes = operation.make_nodes()  # Просим планировщик построить узлы
    if len(nodes) != 1:  # Сравниваем их число с единицей
        raise RuntimeError("Планировщик должен вернуть один манёвр")  # Останавливаем сценарий при отсутствии узла или нескольких узлах
    return nodes[0]  # Извлекаем первый и единственный узел по индексу 0


def transfer(pilot, kerbin, eve, model):  # Организуем уход от Кербина и перелёт к Еве
    craft, sc, planner = pilot.vessel, pilot.sc, pilot.planner  # Даём короткие имена аппарату, службе игры и планировщику
    orbit = craft.orbit  # Получаем текущую орбиту
    if orbit.body == kerbin:  # Проверяем, находится ли аппарат в сфере Кербина
        if orbit.eccentricity >= 1:  # При e не меньше единицы траектория уже разомкнута
            pilot.warp_to_next_body(kerbin.orbit.body)  # Переходим к участку вокруг Кербола по прогнозу игры
        else:  # Для замкнутой орбиты ещё нужен манёвр ухода
            if not all(abs(h - PARKING) <= 10_000 for h in  # Требуем для каждой из двух высот отклонение не более 10 км от парковочной
                       (orbit.periapsis_altitude, orbit.apoapsis_altitude)):  # Подставляем в проверку перицентр и апоцентр
                raise RuntimeError("Для отлёта нужна парковочная орбита около 100 км")  # Прерываем отлёт при неподходящей парковочной орбите
            op = planner.operation_interplanetary_transfer  # Выбираем межпланетный планировщик MechJeb
            op.wait_for_phase_angle = True  # Просим учитывать фазовый угол при выборе времени отлёта
            node = one_node(op)  # Строим один узел ухода
            print(f"До узла отлёта KSP: {node.time_to / 21600:.2f} игровых суток.")  # Делим время до узла на 21 600 секунд для вывода в игровых сутках
            if node.orbit.next_orbit is None or node.orbit.next_orbit.body != kerbin.orbit.body:  # Проверяем, что после узла прогнозируется переход к Керболу
                raise RuntimeError("Узел отлёта не приводит к выходу из сферы Кербина")  # Отклоняем узел, если выход из сферы Кербина не подтверждён
            pilot.burn("departure", node, 1.5 * model["Отлёт от Кербина, м/с"])  # Исполняем уход с предельной Δv в 1,5 раза выше теории. Это ограничение, а не команда увеличить тягу
            pilot.warp_to_next_body(kerbin.orbit.body)  # Переходим через границу сферы Кербина
    if craft.orbit.body == kerbin.orbit.body:  # Проверяем, что аппарат теперь движется вокруг Кербола
        sc.target_body = eve  # Назначаем Еву целью игры
        arrival = encounter(craft.orbit, eve)  # Ищем встречу с Евой на текущей траектории
        if arrival is None or abs(arrival.periapsis_altitude - TARGET) > TOLERANCE:  # Если встречи нет или высота сближения отклоняется более чем на 5 км, планируем поправку
            op = planner.operation_course_correction  # Выбираем операцию коррекции курса
            op.final_periapsis_altitude = TARGET  # Просим добиться перицентра на высоте 150 км
            node = one_node(op)  # Получаем один узел поправки
            arrival = encounter(node.orbit, eve)  # Смотрим прогноз после предложенного манёвра до включения двигателя
            if arrival is None or abs(arrival.periapsis_altitude - TARGET) > 25_000:  # Для предварительного сближения допускаем отклонение до 25 км, позже будет уточнение
                raise RuntimeError("Пробная коррекция не даёт подходящего сближения с Евой")  # Прерываем перелёт при неудовлетворительном прогнозе
            pilot.burn("course_correction", node, 650)  # Выполняем коррекцию с пределом 650 м/с
        pilot.warp_to_next_body(eve)  # Переходим в сферу влияния Евы


def trim(pilot, eve):  # Уточняем уже замкнутую орбиту у Евы
    radius = eve.equatorial_radius + TARGET  # Складываем радиус Евы и целевую высоту для расчёта расстояния от центра
    atmosphere = eve.atmosphere_depth  # Узнаём верхнюю границу атмосферы из KSP
    for _ in range(3):  # Делаем максимум три попытки коррекции
        orbit = pilot.vessel.orbit  # Заново получаем параметры после каждого манёвра
        if orbit.body != eve or orbit.eccentricity >= 1 or orbit.periapsis_altitude <= atmosphere:  # Проверяем центральное тело, замкнутость и отсутствие входа в атмосферу
            raise RuntimeError("Для доводки нужна замкнутая орбита вне атмосферы Евы")  # Останавливаем доводку при неподходящих начальных условиях
        if within_target(orbit):  # Проверяем, достигнут ли требуемый диапазон
            return  # Возвращаемся без лишнего расхода топлива
        # При круговой орбите выше цели торможение в апоцентре опустит перицентр.  # Пример выбора точки включения двигателя для снижения противоположной точки
        use_periapsis = orbit.periapsis_altitude <= TARGET + TOLERANCE  # Предварительно выбираем перицентр, если он не выше 155 км
        if abs(orbit.periapsis_altitude - TARGET) > TOLERANCE and abs(orbit.apoapsis_altitude - TARGET) <= TOLERANCE:  # Если перицентр вне допуска, а апоцентр внутри, нужно изменить перицентр
            use_periapsis = False  # Выбираем включение в апоцентре
        eta = orbit.time_to_periapsis if use_periapsis else orbit.time_to_apoapsis  # Узнаём, сколько осталось до выбранной точки
        if eta < 90:  # Проверяем, осталось ли менее 90 секунд
            pilot.warp_to(pilot.sc.ut + eta + 10)  # Пропускаем слишком близкую точку на 10 секунд, чтобы дождаться следующего прохода
        pilot.apsis_burn("trim", use_periapsis, radius, 150)  # Меняем противоположный радиус до целевого с пределом 150 м/с
    if not within_target(pilot.vessel.orbit):  # После трёх попыток снова проверяем орбиту
        raise RuntimeError("После доводки орбита вне допуска")  # Сообщаем, что достичь допуска не удалось


def fly(pilot, model, stage_on_pad, release_stages, verify_orbits):  # Объединяем старт, перелёт, захват, отделение и проверку
    sc, craft = pilot.sc, pilot.vessel  # Получаем доступ к игре и выбранному аппарату
    kerbin, eve = sc.bodies["Kerbin"], sc.bodies["Eve"]  # Находим обе планеты по внутренним названиям KSP
    if craft.control.nodes:  # Ищем оставленные ранее узлы манёвров
        raise RuntimeError("Для автоматического планирования список манёвров должен быть пуст")  # Требуем пустую очередь, чтобы не выполнить чужой узел
    if pilot.ascent.enabled or pilot.planner.executing_node:  # Уточняем, не выполняет ли MechJeb подъём или манёвр
        raise RuntimeError("На аппарате уже выполняется операция MechJeb")  # Исключаем конфликт одновременных команд
    if craft.situation in (sc.VesselSituation.pre_launch, sc.VesselSituation.landed):  # Проверяем, стоит ли аппарат на старте или на поверхности
        if craft.orbit.body != kerbin or craft.control.current_stage != stage_on_pad:  # Сверяем планету и индекс ступени перед запуском
            raise RuntimeError("Проверьте Кербин и индекс стартовой ступени")  # Прерываем старт при несовпадении
        pilot.launch(PARKING)  # Запускаем подъём на парковочную орбиту 100 км
    sc.target_body = eve  # Назначаем Еву целью
    if craft.orbit.body == kerbin and craft.orbit.eccentricity < 1:  # Для замкнутой орбиты Кербина оцениваем ожидание окна
        angle = phase_angle(kerbin, eve)  # Измеряем фактический фазовый угол в игре
        live = calculate(PARKING/1000, TARGET/1000, angle)  # Передаём высоты в километрах и текущую фазу в аналитическую модель
        print(f"Текущий фазовый угол: {angle:.2f}°. "  # Начинаем сообщение со значения угла в градусах
              f"До идеального окна: {live['До ближайшего окна, игровых суток']:.2f} игровых суток.")  # Дописываем теоретическое время до окна, сам узел планирует MechJeb
        craft.control.antennas = True  # Включаем антенны аппарата
    transfer(pilot, kerbin, eve, model)  # Запускаем перелёт или продолжаем с доступного участка
    if craft.orbit.body != eve:  # Проверяем, удалось ли попасть в сферу Евы
        raise RuntimeError("Аппарат находится вне сферы Евы")  # При другом центральном теле захват выполнять нельзя
    if craft.orbit.eccentricity >= 1:  # Если траектория разомкнута, готовим захват
        if abs(craft.orbit.periapsis_altitude - TARGET) > 1000:  # При отклонении перицентра более чем на 1 км сначала уточняем высоту
            if craft.orbit.time_to_periapsis < 300:  # Проверяем наличие пяти минут для подготовки поправки
                raise RuntimeError("Недостаточно времени для подъёма или снижения перицентра")  # Прерываем коррекцию при нехватке времени
            op = pilot.planner.operation_periapsis  # Выбираем в MechJeb изменение перицентра
            op.new_periapsis = TARGET  # Назначаем целевую высоту 150 км
            selector = op.time_selector  # Получаем настройки момента манёвра
            selector.time_reference = pilot.mj.TimeReference.x_from_now  # Задаём отсчёт от текущего игрового времени
            selector.lead_time = 120  # Планируем узел через 120 игровых секунд
            pilot.burn("eve_periapsis", one_node(op), 180)  # Исполняем поправку с пределом 180 м/с
        if abs(craft.orbit.periapsis_altitude - TARGET) > TOLERANCE:  # Проверяем допуск ±5 км перед торможением
            raise RuntimeError("Перицентр ещё не достиг допуска")  # Отказываемся от захвата при неподходящей высоте
        pilot.apsis_burn("capture", True, None, 1.6 * model["Торможение у Евы, м/с"])  # Тормозим в перицентре до круговой скорости. Лимит равен 1,6 расчётной Δv
    trim(pilot, eve)  # Уточняем орбиту перед отделением
    for stage in release_stages:  # По очереди перебираем указанные пользователем ступени отделения
        if craft.control.current_stage != stage or craft.thrust > 1:  # Требуем ожидаемый индекс ступени и тягу не более 1 Н
            raise RuntimeError(f"Для отделения ожидалась ступень {stage} без тяги")  # Сообщаем о несоответствии перед отделением
        craft.control.activate_next_stage()  # Активируем следующую игровую ступень
        pilot.wait("separation", lambda: craft.control.current_stage < stage, 20)  # До 20 секунд ждём уменьшения индекса ступени
    if release_stages:  # Проверяем, запрашивалось ли отделение
        trim(pilot, eve)  # Повторно проверяем и при необходимости корректируем орбиту после отделения
    period = craft.orbit.period  # Читаем длительность витка в игровых секундах
    if not math.isfinite(period) or period <= 0:  # Требуем положительное конечное значение периода
        raise RuntimeError("Период рабочей орбиты не определён")  # Останавливаем проверку при некорректном периоде
    start = sc.ut  # Запоминаем начало наблюдения в игровом времени
    for step in (0.25, 0.50, 0.75, 1.0):  # Выбираем четыре доли всего интервала наблюдения. Отдельный регистратор пишет чаще
        pilot.warp_to(start + period * verify_orbits * step)  # Переходим к очередной доле заданного числа витков
        pilot.sample("verification")  # Записываем контрольный замер в журнал автопилота
        if craft.orbit.body != eve or not within_target(craft.orbit):  # Проверяем центральное тело и обе крайние высоты с учётом замкнутости
            raise RuntimeError("Орбита вышла за пределы допуска")  # Прерываем проверку при нарушении условий
    print(f"Орбита Евы — {craft.orbit.periapsis_altitude/1000:.3f}–"  # Начинаем итоговый вывод с высоты перицентра в км до тысячных
          f"{craft.orbit.apoapsis_altitude/1000:.3f} км. Витков проверки: {verify_orbits:g}.")  # Добавляем апоцентр и запрошенное число витков


def main():  # Объявляем точку входа программы
    parser = argparse.ArgumentParser(description=__doc__)  # Создаём обработчик командной строки с описанием модуля
    parser.add_argument("--execute", action="store_true", help="Управлять активным аппаратом KSP")  # Флаг --execute разрешает управление игрой. По умолчанию он выключен
    parser.add_argument("--address", default="127.0.0.1")  # Задаём адрес kRPC, по умолчанию на этом компьютере
    parser.add_argument("--vessel", default="Ева-1 РИТЭГ")  # Указываем ожидаемое имя аппарата для защиты от ошибочного выбора
    parser.add_argument("--pad-stage", type=int, default=12)  # Задаём индекс стартовой ступени, по умолчанию 12
    parser.add_argument("--release-stages", type=int, nargs=2, metavar=("TRANSFER", "PAYLOAD"))  # Принимаем два номера ступеней отделения. Без параметра отделение пропускается
    parser.add_argument("--verify-orbits", type=int, choices=(1, 2), default=2)  # Разрешаем один или два проверочных витка, по умолчанию два
    parser.add_argument("--log", type=Path, default=Path("eve-telemetry.csv"))  # Задаём путь для нового журнала автопилота
    args = parser.parse_args()  # Читаем выбранные параметры запуска
    model = calculate(PARKING / 1000, TARGET / 1000)  # Рассчитываем модель, переводя высоты из метров в километры
    for label, value in model.items():  # Перебираем названия и результаты расчёта
        print(f"{label}: {value:.2f}")  # Печатаем каждое значение с двумя знаками после запятой
    if not args.execute:  # Проверяем, отсутствует ли разрешающий флаг
        return  # Заканчиваем после расчётов без подключения к игре
    import krpc  # Загружаем библиотеку связи только для управления
    with closing(krpc.connect(name="Kerbin-Eve", address=args.address)) as client:  # Открываем сеанс kRPC и обеспечиваем его закрытие
        if client.space_center.active_vessel.name != args.vessel:  # Сверяем имя активного аппарата с ожидаемым
            parser.exit(1, f"Ожидался активный аппарат «{args.vessel}».\n")  # Выходим с кодом ошибки 1 при несовпадении
        with args.log.open("x", newline="", encoding="utf-8") as output:  # Создаём новый журнал в UTF-8. Режим x не затирает старый файл
            pilot = Autopilot(client, output)  # Создаём автопилот с доступом к игре и журналу
            fly(pilot, model, args.pad_stage, args.release_stages or (), args.verify_orbits)  # Запускаем сценарий с выбранными параметрами. Пустой кортеж означает пропуск отделения


if __name__ == "__main__":  # Проверяем, что программа запущена напрямую
    main()  # Вызываем основную процедуру
