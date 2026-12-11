from pathlib import Path
import sys


def apply(root):
    path = Path(root)/"EterLib/NetStream.cpp"
    raw = path.read_bytes()
    newline = b"\r\n" if b"\r\n" in raw else b"\n"
    data = raw.replace(b"\r\n",b"\n")
    if b"Metin2OriginsResolvePort" in data:
        return
    helper = b'''#include "NetStream.h"
#include <cstdlib>
#include <cstdio>

namespace {
bool Metin2OriginsGamePort(unsigned int port)
{
	return port == 17105 || port == 13088 || port == 13098 || port == 13099 ||
		(port >= 28000 && port <= 28002) || (port >= 28100 && port <= 28102) ||
		(port >= 28200 && port <= 28202) || (port >= 28300 && port <= 28302);
}

unsigned int Metin2OriginsResolvePort(unsigned int port)
{
	char name[40];
	std::snprintf(name, sizeof(name), "M2O_LOOPBACK_%u", port);
	char value[6];
	const DWORD length = GetEnvironmentVariableA(name, value, sizeof(value));
	if (!length || length >= sizeof(value))
		return port;
	for (DWORD i = 0; i < length; ++i)
		if (value[i] < '0' || value[i] > '9')
			return port;
	const unsigned long mapped = std::strtoul(value, nullptr, 10);
	return mapped > 0 && mapped <= 65535 ? static_cast<unsigned int>(mapped) : port;
}
}'''
    anchor = b'#include "NetStream.h"'
    assert data.count(anchor)==1
    data = data.replace(anchor,helper,1)
    begin = data.index(b"\t// Aervyron Mt2009 loopback bridge")
    finish = data.index(b'\t\tm_addr.Set("127.0.0.1", gamePort);',begin)+len(b'\t\tm_addr.Set("127.0.0.1", gamePort);')
    data = data[:begin] + b'''	const unsigned int gamePort = m_addr.GetPort();
	if (Metin2OriginsGamePort(gamePort))
		m_addr.Set("127.0.0.1", Metin2OriginsResolvePort(gamePort));''' + data[finish:]
    anchor = b"auto endpoints = resolver.resolve(host, std::to_string(port));"
    new = b'''const bool gamePort = Metin2OriginsGamePort(port);
		auto endpoints = resolver.resolve(gamePort ? "127.0.0.1" : host,
			std::to_string(gamePort ? Metin2OriginsResolvePort(port) : port));'''
    assert data.count(anchor)==1
    data = data.replace(anchor,new,1)
    path.write_bytes(data.replace(b"\n",newline))


if __name__=="__main__":
    apply(sys.argv[1])
