"""Численная траектория в системе Кербола. Все величины в СИ."""
from math import hypot, pi, sqrt

MU = 1.1723328e18
R1 = 13599840256
R2 = 9832684544
AXIS = (R1 + R2) / 2
HALF_PERIOD = pi * sqrt(AXIS**3 / MU)


def derivative(state):
    x, y, vx, vy = state
    factor = -MU / hypot(x, y)**3
    return vx, vy, factor*x, factor*y


def advance(state, rate, dt):
    return tuple(x + dt*v for x, v in zip(state, rate))


def trajectory(steps):
    """Состояния на равномерной сетке, включая обе точки касания."""
    if steps < 1:
        raise ValueError("Число шагов должно быть положительным")
    dt = HALF_PERIOD / steps
    state = (R1, 0, 0, sqrt(MU*(2/R1 - 1/AXIS)))
    yield state
    for _ in range(steps):
        k1 = derivative(state)
        k2 = derivative(advance(state, k1, dt/2))
        k3 = derivative(advance(state, k2, dt/2))
        k4 = derivative(advance(state, k3, dt))
        state = advance(state, tuple((a+2*b+2*c+d)/6 for a,b,c,d in zip(k1,k2,k3,k4)), dt)
        yield state


def integrate(steps):
    """Конечное состояние перехода."""
    for state in trajectory(steps):
        pass
    return state


if __name__ == "__main__":
    for count in (64, 128, 256, 512):
        x, y, vx, vy = integrate(count)
        print(f"N={count:3}  dt={HALF_PERIOD/count:.1f} s  "
              f"position error={hypot(x+R2,y):.4f} m  speed={hypot(vx,vy):.4f} m/s")
