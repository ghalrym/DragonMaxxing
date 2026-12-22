#!/usr/bin/env python3
"""
Dragon - Halite II bot.
Strategy: maximize ship production by controlling planets and filling docking spots,
while attacking enemy planets/ships when advantageous.
"""
import sys
import math

def main():
    tag = int(sys.stdin.readline())
    wh = sys.stdin.readline().split()
    width = int(wh[0]); height = int(wh[1])

    sys.stdout.write("Dragon\n\n")
    sys.stdout.flush()

    while True:
        line = sys.stdin.readline()
        if not line:
            break
        tokens = line.split()
        if not tokens:
            continue
        idx = 0
        num_players = int(tokens[idx]); idx += 1
        # Parse all ships grouped by player
        # players_data[pid] = list of ship tuples
        my_ships = []
        enemy_ships = []  # (owner, x, y, hp, docked)
        for _ in range(num_players):
            pid = int(tokens[idx]); idx += 1
            num_ships = int(tokens[idx]); idx += 1
            for _ in range(num_ships):
                sid = int(tokens[idx]); idx += 1
                x = float(tokens[idx]); idx += 1
                y = float(tokens[idx]); idx += 1
                hp = int(tokens[idx]); idx += 1
                vx = float(tokens[idx]); idx += 1
                vy = float(tokens[idx]); idx += 1
                docked = int(tokens[idx]); idx += 1
                dplanet = int(tokens[idx]); idx += 1
                progress = int(tokens[idx]); idx += 1
                cooldown = int(tokens[idx]); idx += 1
                if pid == tag:
                    my_ships.append((sid, x, y, hp, docked, dplanet, progress, cooldown))
                else:
                    enemy_ships.append((pid, sid, x, y, hp, docked))
        num_planets = int(tokens[idx]); idx += 1
        planets = []
        for _ in range(num_planets):
            plid = int(tokens[idx]); idx += 1
            x = float(tokens[idx]); idx += 1
            y = float(tokens[idx]); idx += 1
            hp = int(tokens[idx]); idx += 1
            r = float(tokens[idx]); idx += 1
            docking = int(tokens[idx]); idx += 1
            current = int(tokens[idx]); idx += 1
            remaining = int(tokens[idx]); idx += 1
            owned = int(tokens[idx]); idx += 1
            owner = int(tokens[idx]); idx += 1
            ndocked = int(tokens[idx]); idx += 1
            idx += ndocked
            planets.append((plid, x, y, hp, r, docking, owned, owner, ndocked))

        commands = []
        # For each of my undocked ships, pick best target planet
        for (sid, x, y, hp, docked, dplanet, progress, cooldown) in my_ships:
            if docked != 0:
                continue  # docked/docking/undocking - leave alone
            # Find best target planet
            best = None
            best_score = -1e18
            for p in planets:
                plid, px, py, php, pr, pdock, owned, owner, ndocked = p
                dx = px - x; dy = py - y
                dist = math.hypot(dx, dy)
                # score: prefer unowned, then larger (more docking spots), then closer
                if owned == 0:
                    base = 1000.0
                elif owner == tag:
                    base = 100.0  # reinforce own planets if spots open
                else:
                    base = 500.0  # enemy planet
                # docking spots available
                spots_open = pdock - ndocked
                score = base + spots_open * 50.0 - dist
                if score > best_score:
                    best_score = score
                    best = p
            if best is None:
                continue
            plid, px, py, php, pr, pdock, owned, owner, ndocked = best
            dx = px - x; dy = py - y
            dist = math.hypot(dx, dy)
            dock_range = pr + 4.5
            if dist <= dock_range:
                commands.append("d %d %d" % (sid, plid))
            else:
                angle = math.degrees(math.atan2(dy, dx)) % 360
                commands.append("t %d 7 %d" % (sid, round(angle)))

        sys.stdout.write(" ".join(commands) + "\n")
        sys.stdout.flush()

if __name__ == "__main__":
    main()