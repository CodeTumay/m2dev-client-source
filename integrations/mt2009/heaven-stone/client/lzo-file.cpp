#include <fstream>
#include <iterator>
#include <string>
#include <vector>
#include <lzo/lzo1x.h>

int main(int argc, char** argv)
{
    if (argc != 5 || lzo_init() != LZO_E_OK)
        return 1;
    const std::string mode = argv[1];
    std::ifstream input(argv[2], std::ios::binary);
    const std::vector<unsigned char> source{
        std::istreambuf_iterator<char>(input), std::istreambuf_iterator<char>()};
    if (source.empty())
        return 2;
    const auto expected = static_cast<lzo_uint>(std::stoul(argv[4]));
    std::vector<unsigned char> destination(
        mode == "pack" ? source.size() + source.size() / 16 + 67 : expected);
    lzo_uint length = static_cast<lzo_uint>(destination.size());
    std::vector<unsigned char> memory(LZO1X_1_MEM_COMPRESS);
    const int code = mode == "pack"
        ? lzo1x_1_compress(source.data(), static_cast<lzo_uint>(source.size()),
                          destination.data(), &length, memory.data())
        : lzo1x_decompress_safe(source.data(), static_cast<lzo_uint>(source.size()),
                               destination.data(), &length, nullptr);
    if (code != LZO_E_OK || (mode != "pack" && length != expected))
        return 3;
    std::ofstream output(argv[3], std::ios::binary);
    output.write(reinterpret_cast<char*>(destination.data()), length);
    return output ? 0 : 4;
}
