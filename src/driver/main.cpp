#include <filesystem>
#include <iostream>
#include <string_view>

int main(int argc, char **argv) {
  if (argc == 2 && std::string_view(argv[1]) == "--version") {
    std::cout << "OptiLearn 0.1.0 (scaffold)\n";
    return 0;
  }
  if (argc == 2 && std::string_view(argv[1]) == "--help") {
    std::cout << "Usage: optilearn --help | --version | compile SOURCE\n"
                 "Scaffold only: OptiLang compilation is not implemented.\n";
    return 0;
  }
  if (argc == 3 && std::string_view(argv[1]) == "compile") {
    std::error_code error;
    if (!std::filesystem::is_regular_file(argv[2], error)) {
      std::cerr << "error: source is not a readable regular file: " << argv[2] << '\n';
      return 1;
    }
    std::cerr << "error: OptiLang compilation is not implemented (T09-T18).\n";
    return 1;
  }
  std::cerr << "error: invalid arguments; use --help\n";
  return 2;
}
