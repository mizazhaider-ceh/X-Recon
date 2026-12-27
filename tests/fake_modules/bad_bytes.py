import os

os.write(1, b"\xff\xfe broken \x1b[31mred\x1b[0m \x1b]0;title\x07end\n")
os.write(1, "caf\u00e9 ".encode()[:4])
os.write(1, "caf\u00e9 ok\n".encode()[4:])
