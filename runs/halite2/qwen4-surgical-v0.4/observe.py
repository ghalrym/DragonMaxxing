import sys

def main():
    # Read tag
    tag = sys.stdin.readline().strip()
    # Read width height
    wh = sys.stdin.readline().strip()
    # Send name (first output)
    sys.stdout.write("Observer\n")
    sys.stdout.write("\n")
    sys.stdout.flush()

    turn = 0
    with open("observe.log", "w") as f:
        f.write("TAG: %s\n" % tag)
        f.write("WH: %s\n" % wh)
        while True:
            line = sys.stdin.readline()
            if not line:
                break
            f.write("TURN %d: %s" % (turn, line))
            turn += 1
            # respond with empty command queue (just newline)
            sys.stdout.write("\n")
            sys.stdout.flush()

if __name__ == "__main__":
    main()