import csv  # Для записи строк таблицы CSV
import time  # Для пауз между опросами игры
from contextlib import closing  # Закрывает соединение даже при ошибке
from datetime import datetime  # Даёт дату и время компьютера для имени файла
from pathlib import Path  # Собирает путь к таблице


def record(sc, output):  # Начинаем запись из службы KSP sc в открытый файл output
    vessel = sc.active_vessel  # Запоминаем аппарат, за которым следим
    if vessel.name != "Ева-1 РИТЭГ":  # Сравниваем его имя с названием спутника
        raise RuntimeError("Выберите аппарат Ева-1 РИТЭГ")  # Останавливаем запись при неверном выборе
    writer = csv.writer(output)  # Создаём объект записи CSV
    writer.writerow(["ut_s", "body", "altitude_m", "speed_m_s", "mass_kg", "thrust_n"])  # Заголовки столбцов по порядку — игровое время, тело, высота, скорость, масса и тяга
    last_ut = None  # Первой отметки времени ещё нет
    while sc.active_vessel == vessel:  # Повторяем опрос, пока игрок управляет тем же аппаратом
        ut = sc.ut  # Читаем игровое время в секундах
        if last_ut is not None and ut < last_ut:  # Проверяем, не вернулось ли время назад, например после загрузки сохранения
            raise RuntimeError("Игровое время вернулось назад")  # Прерываем запись, чтобы не смешать разные участки полёта
        if ut != last_ut:  # Пропускаем повтор той же отметки времени, например на паузе
            orbit = vessel.orbit  # Получаем текущую орбиту
            row = [ut, orbit.body.name, orbit.altitude, orbit.speed, vessel.mass, vessel.thrust]  # Собираем строку измерений в секундах, метрах, м/с, кг и ньютонах с именем тела
            if sc.active_vessel != vessel:  # Повторно проверяем аппарат после чтения параметров
                break  # Выходим без записи спорного измерения
            writer.writerow(row)  # Добавляем измерение в таблицу
            output.flush()  # Сразу передаём накопленные данные из буфера Python в файл
            last_ut = ut  # Запоминаем время записанной строки для следующей проверки
        time.sleep(0.25)  # Ждём 0,25 реальной секунды. При ускорении игры интервал в UT может быть больше


def main():  # Объявляем процедуру подключения и подготовки файла
    import krpc  # Загружаем клиент kRPC при запуске записи

    directory = Path(__file__).resolve().parents[1] / "Материалы_курсовой" / "Телеметрия"  # Находим папку телеметрии относительно корня проекта
    path = directory / datetime.now().strftime("eve-telemetry-%Y%m%d-%H%M%S.csv")  # Включаем год, месяц, день, часы, минуты и секунды в имя нового файла
    with closing(krpc.connect(name="Eve telemetry")) as client:  # Открываем соединение с игрой до конца блока
        with path.open("x", encoding="utf-8", newline="") as output:  # Режим x создаёт новый CSV и защищает существующий от перезаписи
            print(path, flush=True)  # Сразу показываем, куда сохраняется телеметрия
            try:  # Начинаем блок, в котором можно остановить запись с клавиатуры
                record(client.space_center, output)  # Передаём регистратору службу игры и файл
            except KeyboardInterrupt:  # Перехватываем остановку по Ctrl+C
                pass  # Завершаем без вывода ошибки, блоки with закроют файл и соединение


if __name__ == "__main__":  # Проверяем, что файл запущен напрямую
    main()  # Запускаем регистратор
