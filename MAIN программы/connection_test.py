"""Проверка связи с KSP без управления аппаратом."""  # Описание проверки связи с игрой
from contextlib import closing  # closing закрывает соединение при выходе из блока with

import krpc  # Подключаем библиотеку связи с KSP


def main():  # Объявляем процедуру проверки
    with closing(krpc.connect(name="Kerbin-Eve connection test")) as client:  # Открываем сеанс kRPC и называем его в списке клиентов игры
        vessel = client.space_center.active_vessel  # Получаем выбранный игроком аппарат
        print(f"KSP: {vessel.name} · {vessel.orbit.body.name}")  # Выводим имя аппарата и тело, вокруг которого он движется
        mech_jeb = getattr(client, "mech_jeb", None)  # Ищем службу MechJeb, при отсутствии получаем None
        if mech_jeb is None or not mech_jeb.available or not mech_jeb.ready:  # Проверяем наличие службы, её доступность и готовность
            raise SystemExit("MechJeb недоступен для этого аппарата")  # Завершаем проверку с сообщением о проблеме
        print("MechJeb готов")  # Подтверждаем, что служба готова


if __name__ == "__main__":  # При импорте файла проверку не запускаем
    main()  # Вызываем проверку при прямом запуске
