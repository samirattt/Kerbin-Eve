"""Проверка связи с KSP без управления аппаратом."""
from contextlib import closing

import krpc


def main():
    with closing(krpc.connect(name="Kerbin-Eve connection test")) as client:
        vessel = client.space_center.active_vessel
        print(f"KSP: {vessel.name} · {vessel.orbit.body.name}")
        mech_jeb = getattr(client, "mech_jeb", None)
        if mech_jeb is None or not mech_jeb.available or not mech_jeb.ready:
            raise SystemExit("MechJeb недоступен для этого аппарата")
        print("MechJeb готов")


if __name__ == "__main__":
    main()
