#include "optilearn/codegen.hpp"
#include "optilearn/parser.hpp"
#include "optilearn/sema.hpp"

#include "llvm/IR/LLVMContext.h"
#include "llvm/IR/Module.h"
#include "llvm/Support/FileSystem.h"
#include "llvm/Support/MemoryBuffer.h"
#include "llvm/Support/Program.h"
#include "llvm/Support/raw_ostream.h"

#include <filesystem>
#include <string_view>

namespace {

constexpr std::string_view help =
    "Usage: optilearn --help | --version\n"
    "       optilearn compile SOURCE [--pipeline O1|O2|O3]\n"
    "                         [--emit-ir PATH | --emit-exe PATH]\n"
    "Default: O2 and LLVM IR on stdout. Use --emit-ir - for stdout.\n";

struct Options {
  std::string source;
  std::string pipeline = "O2";
  std::string output = "-";
  bool executable = false;
};

bool parseOptions(int argc, char **argv, Options &options) {
  if (argc < 3 || std::string_view(argv[1]) != "compile") {
    return false;
  }
  options.source = argv[2];
  bool seenPipeline = false;
  bool seenOutput = false;
  for (int i = 3; i < argc; ++i) {
    const std::string_view flag = argv[i];
    if (flag == "--pipeline" && !seenPipeline && i + 1 < argc) {
      options.pipeline = argv[++i];
      seenPipeline = true;
    } else if ((flag == "--emit-ir" || flag == "--emit-exe") && !seenOutput && i + 1 < argc) {
      options.executable = flag == "--emit-exe";
      options.output = argv[++i];
      seenOutput = true;
    } else {
      return false;
    }
  }
  return !options.output.empty() && !(options.executable && options.output == "-");
}

int fail(const llvm::Twine &message) {
  llvm::errs() << "error: " << message << '\n';
  return 1;
}

class TemporaryFile {
public:
  llvm::SmallString<256> path;

  ~TemporaryFile() {
    if (!path.empty()) {
      llvm::sys::fs::remove(path);
    }
  }

  std::error_code publish(llvm::StringRef destination) {
    auto error = llvm::sys::fs::rename(path, destination);
    if (!error) {
      path.clear();
    }
    return error;
  }
};

std::error_code writeIR(const llvm::Module &module, int descriptor) {
  llvm::raw_fd_ostream output(descriptor, true);
  module.print(output, nullptr);
  output.close();
  const auto error = output.error();
  output.clear_error();
  return error;
}

int emit(const llvm::Module &module, const Options &options) {
  if (options.output == "-") {
    auto &output = llvm::outs();
    module.print(output, nullptr);
    output.flush();
    if (output.has_error()) {
      const auto error = output.error();
      output.clear_error();
      return fail("cannot write stdout: " + error.message());
    }
    return 0;
  }
  std::error_code equivalentError;
  if (std::filesystem::equivalent(options.source, options.output, equivalentError)) {
    return fail("output path refers to the source file");
  }
  TemporaryFile output;
  int descriptor = -1;
  if (!options.executable) {
    if (auto error =
            llvm::sys::fs::createUniqueFile(options.output + ".%%%%%%", descriptor, output.path)) {
      return fail("cannot stage output: " + error.message());
    }
    if (auto error = writeIR(module, descriptor)) {
      return fail("cannot write LLVM IR: " + error.message());
    }
  } else {
    auto clang = llvm::sys::findProgramByName("clang-18");
    if (!clang) {
      return fail("LLVM 18 backend clang-18 was not found on PATH");
    }
    TemporaryFile ir;
    if (auto error = llvm::sys::fs::createTemporaryFile("optilearn", "ll", descriptor, ir.path)) {
      return fail("cannot stage LLVM IR: " + error.message());
    }
    if (auto error = writeIR(module, descriptor)) {
      return fail("cannot write LLVM IR: " + error.message());
    }
    if (auto error = llvm::sys::fs::createUniqueFile(options.output + ".%%%%%%", output.path)) {
      return fail("cannot stage output: " + error.message());
    }
    const llvm::SmallVector<llvm::StringRef, 12> arguments = {
        *clang, "-x", "ir", "-O0", ir.path, "-o", output.path,
    };
    std::string diagnostic;
    const auto status =
        llvm::sys::ExecuteAndWait(*clang, arguments, std::nullopt, {}, 60, 0, &diagnostic);
    if (status != 0) {
      return fail("clang-18 failed with status " + llvm::Twine(status) + " " + diagnostic);
    }
  }
  if (auto error = output.publish(options.output)) {
    return fail("cannot publish output: " + error.message());
  }
  return 0;
}

int compile(const Options &options) {
  if (options.pipeline != "O1" && options.pipeline != "O2" && options.pipeline != "O3") {
    return fail("unknown pipeline '" + options.pipeline + "'");
  }
  std::error_code error;
  if (!std::filesystem::is_regular_file(options.source, error)) {
    return fail("source is not a regular file: " + options.source);
  }
  const auto source = llvm::MemoryBuffer::getFile(options.source);
  if (!source) {
    return fail("cannot read source: " + source.getError().message());
  }
  optilearn::Program program;
  std::vector<optilearn::Diagnostic> diagnostics;
  if (!optilearn::parse((*source)->getBuffer(), program, diagnostics) ||
      !optilearn::analyze(program, diagnostics)) {
    for (const auto &diagnostic : diagnostics) {
      llvm::errs() << options.source << ':' << diagnostic.range.begin.line << ':'
                   << diagnostic.range.begin.column << ": error: " << diagnostic.message << '\n';
    }
    return 1;
  }

  llvm::LLVMContext context;
  auto module = optilearn::generateIR(program, context);
  if (!optilearn::verifyIR(*module, llvm::errs())) {
    return fail("generated LLVM IR failed verification");
  }
  if (auto failure = optilearn::optimizeIR(*module, "default<" + options.pipeline + ">")) {
    return fail(llvm::toString(std::move(failure)));
  }
  if (!optilearn::verifyIR(*module, llvm::errs())) {
    return fail("optimized LLVM IR failed verification");
  }
  return emit(*module, options);
}

} // namespace

int main(int argc, char **argv) {
  if (argc == 2 && std::string_view(argv[1]) == "--version") {
    llvm::outs() << "OptiLearn 0.1.0\n";
    return 0;
  }
  if (argc == 2 && std::string_view(argv[1]) == "--help") {
    llvm::outs() << help;
    return 0;
  }
  Options options;
  if (!parseOptions(argc, argv, options)) {
    llvm::errs() << "error: invalid arguments; use --help\n";
    return 2;
  }
  try {
    return compile(options);
  } catch (const std::exception &error) {
    return fail(error.what());
  }
}
