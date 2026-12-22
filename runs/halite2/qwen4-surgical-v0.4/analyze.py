import sys

# Parse the first game state to understand planet radius -> docking spots
def parse_state(line):
    tokens = line.split()
    idx = 0
    num_players = int(tokens[idx]); idx += 1
    players = []
    for _ in range(num_players):
        pid = int(tokens[idx]); idx += 1
        num_ships = int(tokens[idx]); idx += 1
        ships = []
        for _ in range(num_ships):
            sid = int(tokens[idx]); idx+=1
            x = float(tokens[idx]); idx+=1
            y = float(tokens[idx]); idx+=1
            hp = int(tokens[idx]); idx+=1
            vx = float(tokens[idx]); idx+=1
            vy = float(tokens[idx]); idx+=1
            docked = int(tokens[idx]); idx+=1
            dplanet = int(tokens[idx]); idx+=1
            progress = int(tokens[idx]); idx+=1
            cooldown = int(tokens[idx]); idx+=1
            ships.append((sid,x,y,hp,vx,vy,docked,dplanet,progress,cooldown))
        players.append((pid, ships))
    num_planets = int(tokens[idx]); idx += 1
    planets = []
    for _ in range(num_planets):
        plid = int(tokens[idx]); idx+=1
        x = float(tokens[idx]); idx+=1
        y = float(tokens[idx]); idx+=1
        hp = int(tokens[idx]); idx+=1
        r = float(tokens[idx]); idx+=1
        docking = int(tokens[idx]); idx+=1
        current = int(tokens[idx]); idx+=1
        remaining = int(tokens[idx]); idx+=1
        owned = int(tokens[idx]); idx+=1
        owner = int(tokens[idx]); idx+=1
        ndocked = int(tokens[idx]); idx+=1
        docked_ids = []
        for _ in range(ndocked):
            docked_ids.append(int(tokens[idx])); idx+=1
        planets.append((plid,x,y,hp,r,docking,current,remaining,owned,owner,ndocked))
    return players, planets

with open("observe.log") as f:
    lines = f.readlines()

# Find TURN 0 line
for line in lines:
    if line.startswith("TURN 0:"):
        state = line.split("TURN 0:",1)[1].strip()
        players, planets = parse_state(state)
        print("Num players:", len(players))
        for pid, ships in players:
            print("Player", pid, "has", len(ships), "ships")
        print("Num planets:", len(planets))
        print("Planet data (id, x, y, hp, radius, docking_spots, current, remaining, owned, owner, ndocked):")
        for p in planets:
            print(p)
        break