import math  # Длины векторов и квадратные корни
import unittest  # Средства автоматических тестов Python

from transfer_model import AXIS, MU, R2, integrate  # Берём параметры орбиты и численное решение
from transfer import calculate  # Подключаем расчёт манёвров


class TransferTests(unittest.TestCase):  # Объединяем проверки модели в один класс
    def test_endpoint_and_convergence(self):  # Проверяем точность конечной точки и уменьшение ошибки
        errors = []  # Готовим список ошибок для разных сеток
        for steps in (64, 128, 256, 512):  # Последовательно удваиваем число шагов
            x, y, vx, vy = integrate(steps)  # Получаем положение и скорость в конце перелёта
            errors.append(math.hypot(x + R2, y))  # Добавляем расстояние от результата до аналитической точки (−R2, 0)
        self.assertLess(errors[-1], 1)  # Требуем ошибку менее метра на последней сетке
        for coarse, fine in zip(errors, errors[1:]):  # Объединяем ошибки соседних сеток в пары
            self.assertGreater(coarse / fine, 14)  # Требуем уменьшения более чем в 14 раз, ожидаем примерно 16 для РК4
        self.assertAlmostEqual(math.hypot(vx, vy), math.sqrt(MU*(2/R2-1/AXIS)), places=4)  # Сравниваем конечную скорость с vis-viva до четырёх знаков

    def test_impulses(self):  # Проверяем оба расчётных импульса
        result = calculate()  # Используем высоты по умолчанию 100 и 150 км
        self.assertAlmostEqual(result["Отлёт от Кербина, м/с"], 1024.51, places=2)  # Сверяем разгон с 1024,51 м/с до сотых
        self.assertAlmostEqual(result["Торможение у Евы, м/с"], 1365.00, places=2)  # Сверяем торможение с 1365 м/с до сотых

    def test_invalid_parking_altitude(self):  # Проверяем реакцию на слишком низкую парковочную орбиту
        with self.assertRaises(ValueError):  # Тест должен получить исключение ValueError
            calculate(parking_km=60)  # Передаём 60 км, что ниже верхней границы атмосферы Кербина
