#!/usr/bin/env python3
"""Stress-test opponent (local only): greedy expander that fills
neutral + own docking spots and attacks weak enemy planets when
numerically superior. Uses the official Python3 hlt kit (read-only).
"""
import sys
sys.path.insert(0, "/home/andrew/.t3/projects/the-dragon-test/halite2/kit/starter-kits/Python3")
import hlt


def main():
    game = hlt.Game("Expander")
    while True:
        game_map = game.update_map()
        me = game_map.get_me()
        cmds = []
        free = [s for s in me.all_ships() if s.docking_status == s.DockingStatus.UNDOCKED]
        enemies = []
        for p in game_map.all_players():
            if p != me:
                enemies.extend(p.all_ships())
        enemy_free = [s for s in enemies if s.docking_status == s.DockingStatus.UNDOCKED]

        attackers = []
        if len(free) >= 7:
            eplanets = [pl for pl in game_map.all_planets()
                        if pl.is_owned() and pl.owner != me
                        and len(pl._docked_ship_ids) >= 1]
            if eplanets:
                target = min(eplanets,
                             key=lambda pl: (len(pl._docked_ship_ids),
                                             min((s.calculate_distance_between(pl)
                                                  for s in free), default=9999)))
                attackers = sorted(free, key=lambda s: s.calculate_distance_between(target))[:4]

        for ship in free:
            if ship in attackers:
                near = [e for e in enemy_free if e.calculate_distance_between(ship) < 20]
                if near:
                    foe = min(near, key=lambda e: e.calculate_distance_between(ship))
                    d = foe.calculate_distance_between(ship)
                    if 2.2 <= d <= 4.8:
                        continue
                    mv = ship.navigate(foe.closest_point_to(ship, min_distance=3),
                                       game_map, speed=4, ignore_ships=False)
                    if mv:
                        cmds.append(mv)
                    continue
                mv = ship.navigate(ship.closest_point_to(target), game_map,
                                   speed=6, ignore_ships=True)
                if mv:
                    cmds.append(mv)
                continue

            cands = []
            for pl in game_map.all_planets():
                if not pl.is_owned():
                    cands.append((ship.calculate_distance_between(pl) - 10.0, pl))
                elif pl.owner == me and len(pl._docked_ship_ids) < pl.num_docking_spots:
                    cands.append((ship.calculate_distance_between(pl), pl))
            if not cands:
                continue
            pl = sorted(cands, key=lambda t: t[0])[0][1]
            if ship.can_dock(pl):
                cmds.append(ship.dock(pl))
            else:
                mv = ship.navigate(ship.closest_point_to(pl), game_map, speed=6, ignore_ships=True)
                if mv:
                    cmds.append(mv)
        game.send_command_queue(cmds)


if __name__ == "__main__":
    main()
