import sys

for number in range(20000):
    sys.stderr.write(f"\rprogress {number:06d} ............................")
sys.stderr.write("\n")
print("result one")
print("result two")
