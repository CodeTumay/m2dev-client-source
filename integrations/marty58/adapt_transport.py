import sys
from pathlib import Path

if len(sys.argv) != 2:
    raise SystemExit('Usage: adapt_transport.py <path-to-MartySama-Srcs-Client>')

stream = Path(sys.argv[1]) / 'EterLib' / 'NetStream.cpp'
data = stream.read_bytes()
old = b'\tm_addr = c_rkNetAddr;'
marker = b'// Aervyron launcher is the local TCP endpoint.'
if marker in data:
    raise SystemExit(0)
if data.count(old) != 1:
    raise RuntimeError('Unexpected NetStream.cpp layout')
newline = '\r\n' if b'\r\n' in data else '\n'
connection = [
    '\tm_addr = c_rkNetAddr;',
    '\t// Aervyron launcher is the local TCP endpoint.',
    '\tint port = m_addr.GetPort();',
    '\tswitch (port)',
    '\t{',
    '\t\tcase 30001: port = 11000; break;',
    '\t\tcase 30003: port = 11011; break;',
    '\t\tcase 30005: port = 11012; break;',
    '\t\tcase 30007: return false; // CH2 is not enabled.',
    '\t\tcase 30011: return false; // CH3 is not enabled.',
    '\t\tcase 30015: return false; // CH4 is not enabled.',
    '\t}',
    '\tif (port == 11000 || port == 11011 || port == 11012 || port == 11991)',
    '\t\tm_addr.Set("127.0.0.1", port);',
]
stream.write_bytes(data.replace(old, newline.join(connection).encode('ascii'), 1))
