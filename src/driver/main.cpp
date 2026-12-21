#include "optilearn/codegen.hpp"
#include "optilearn/parser.hpp"
#include "optilearn/pipelines.hpp"
#include "optilearn/runtime.hpp"
#include "optilearn/selector.hpp"
#include "optilearn/sema.hpp"

#include "llvm/ADT/StringExtras.h"
#include "llvm/IR/LLVMContext.h"
#include "llvm/IR/Module.h"
#include "llvm/Support/FileSystem.h"
#include "llvm/Support/MemoryBuffer.h"
#include "llvm/Support/Program.h"
#include "llvm/Support/SHA256.h"
#include "llvm/Support/raw_ostream.h"

#include <chrono>
#include <filesystem>
#include <string_view>

namespace {

constexpr std::string_view help =
    "Usage: optilearn --help | --version\n"
    "       optilearn check [--format text|json] SOURCE|-\n"
    "       optilearn features SOURCE\n"
    "       optilearn compile SOURCE [--pipeline O1|O2|O3] [--config PATH]\n"
    "                         [--emit-ir PATH | --emit-exe PATH] [--report]\n"
    "                         [--ml-guided [--model PATH] [--selector PATH]]\n"
    "Default: O2 and LLVM IR on stdout. Use --emit-ir - for stdout.\n";

struct Resources {
  std::filesystem::path assets;
  std::string runtime;
};

Resources findResources(const char *argv0) {
  auto executableDirectory =
      std::filesystem::path(llvm::sys::fs::getMainExecutable(argv0, nullptr)).parent_path();
  std::error_code error;
  if (std::filesystem::equivalent(executableDirectory, OPTILEARN_BUILD_DIR, error)) {
    return {OPTILEARN_SOURCE_DIR, OPTILEARN_BUILD_RUNTIME};
  }
  return {(executableDirectory / OPTILEARN_DATA_FROM_BINDIR).lexically_normal(),
          (executableDirectory / OPTILEARN_RUNTIME_FROM_BINDIR).lexically_normal().string()};
}

struct Options {
  explicit Options(const char *argv0)
      : resources(findResources(argv0)),
        config((resources.assets / "config/pipelines.json").string()),
        model((resources.assets / "ml/models/model.json").string()),
        pythonSelector((resources.assets / "ml/selector.py").string()) {}

  const Resources resources;
  std::string source;
  std::string pipeline = "O2";
  std::string output = "-";
  std::string config;
  std::string model;
  std::string pythonSelector;
  std::optional<llvm::StringRef> selector;
  bool executable = false;
  bool mlGuided = false;
  bool report = false;
  bool featuresOnly = false;
  bool checkOnly = false;
  bool jsonDiagnostics = false;
};

bool parseCheckOptions(int argc, char **argv, Options &options) {
  options.checkOnly = true;
  bool seenFormat = false;
  for (int index = 2; index < argc; ++index) {
    const llvm::StringRef arg(argv[index]);
    if (arg == "--format" && !seenFormat && index + 1 < argc) {
      const llvm::StringRef format(argv[++index]);
      if (format != "text" && format != "json") {
        return false;
      }
      options.jsonDiagnostics = format == "json";
      seenFormat = true;
    } else if (!arg.empty() && !arg.starts_with("--") && options.source.empty()) {
      options.source = arg.str();
    } else {
      return false;
    }
  }
  return !options.source.empty();
}

bool parseOptions(int argc, char **argv, Options &options) {
  if (argc >= 2 && std::string_view(argv[1]) == "check") {
    return parseCheckOptions(argc, argv, options);
  }
  if (argc == 3 && std::string_view(argv[1]) == "features") {
    options.source = argv[2];
    options.featuresOnly = true;
    return true;
  }
  if (argc < 3 || std::string_view(argv[1]) != "compile") {
    return false;
  }
  options.source = argv[2];
  bool seenPipeline = false;
  bool seenOutput = false;
  bool seenConfig = false;
  bool seenModel = false;
  bool seenSelector = false;
  for (int i = 3; i < argc; ++i) {
    const std::string_view flag = argv[i];
    if (flag == "--pipeline" && !seenPipeline && i + 1 < argc) {
      options.pipeline = argv[++i];
      seenPipeline = true;
    } else if (flag == "--config" && !seenConfig && i + 1 < argc) {
      options.config = argv[++i];
      seenConfig = true;
    } else if (flag == "--ml-guided" && !options.mlGuided) {
      options.mlGuided = true;
    } else if (flag == "--model" && !seenModel && i + 1 < argc) {
      options.model = argv[++i];
      seenModel = true;
    } else if (flag == "--selector" && !seenSelector && i + 1 < argc) {
      options.selector = argv[++i];
      seenSelector = true;
    } else if (flag == "--report" && !options.report) {
      options.report = true;
    } else if ((flag == "--emit-ir" || flag == "--emit-exe") && !seenOutput && i + 1 < argc) {
      options.executable = flag == "--emit-exe";
      options.output = argv[++i];
      seenOutput = true;
    } else {
      return false;
    }
  }
  if ((options.mlGuided && seenPipeline) || (!options.mlGuided && (seenModel || seenSelector))) {
    return false;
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
    llvm::SmallVector<llvm::StringRef, 12> arguments = {
        *clang, "-x", "ir", "-O0", ir.path, "-o", output.path,
    };
    if (module.getFunction(optilearn::readIntSymbol) ||
        module.getFunction(optilearn::printIntSymbol) ||
        module.getFunction(optilearn::printCharSymbol)) {
      arguments.append({"-x", "none", options.resources.runtime});
    }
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

using Clock = std::chrono::steady_clock;

std::int64_t elapsed(Clock::time_point start) {
  return std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now() - start).count();
}

llvm::json::Object jsonPosition(const optilearn::SourcePosition &position) {
  return llvm::json::Object{
      {"line", position.line}, {"column", position.column}, {"offset", position.offset}};
}

void writeDiagnostics(const Options &options,
                      const std::vector<optilearn::Diagnostic> &diagnostics) {
  if (options.jsonDiagnostics) {
    llvm::json::Array entries;
    for (const auto &diagnostic : diagnostics) {
      entries.emplace_back(llvm::json::Object{
          {"severity", "error"},
          {"message", diagnostic.message},
          {"range", llvm::json::Object{{"start", jsonPosition(diagnostic.range.begin)},
                                       {"end", jsonPosition(diagnostic.range.end)}}},
      });
    }
    llvm::outs() << llvm::json::Value(llvm::json::Object{{"schema_version", 1},
                                                         {"diagnostics", std::move(entries)}})
                 << '\n';
    return;
  }
  const llvm::StringRef source(options.source);
  const auto name = options.checkOnly && source == "-" ? llvm::StringRef("<stdin>") : source;
  for (const auto &diagnostic : diagnostics) {
    llvm::errs() << name << ':' << diagnostic.range.begin.line << ':'
                 << diagnostic.range.begin.column << ": error: " << diagnostic.message << '\n';
  }
}

int run(const Options &options) {
  const auto compileStart = Clock::now();
  const bool fromStdin = options.checkOnly && options.source == "-";
  std::error_code error;
  if (!fromStdin && !std::filesystem::is_regular_file(options.source, error)) {
    return fail("source is not a regular file: " + options.source);
  }
  const auto source =
      fromStdin ? llvm::MemoryBuffer::getSTDIN() : llvm::MemoryBuffer::getFile(options.source);
  if (!source) {
    return fail("cannot read source: " + source.getError().message());
  }
  optilearn::Program program;
  std::vector<optilearn::Diagnostic> diagnostics;
  const bool valid = optilearn::parse((*source)->getBuffer(), program, diagnostics) &&
                     optilearn::analyze(program, diagnostics);
  if (!valid || options.checkOnly) {
    writeDiagnostics(options, diagnostics);
  }
  if (!valid) {
    return 1;
  }
  if (options.checkOnly) {
    return 0;
  }

  llvm::LLVMContext context;
  auto module = optilearn::generateIR(program, context);
  if (!optilearn::verifyIR(*module, llvm::errs())) {
    return fail("generated LLVM IR failed verification");
  }
  llvm::json::Object featureRecord;
  if (options.featuresOnly || options.mlGuided) {
    llvm::SHA256 digest;
    digest.update((*source)->getBuffer());
    featureRecord = llvm::json::Object{
        {"feature_schema_version", optilearn::featureSchemaVersion},
        {"program_id", llvm::toHex(digest.final(), true)},
        {"features", optilearn::extractFeatures(*module)},
    };
  }
  if (options.featuresOnly) {
    llvm::outs() << llvm::json::Value(std::move(featureRecord)) << '\n';
    return 0;
  }
  auto pipelines = optilearn::loadPipelines(options.config);
  if (!pipelines) {
    return fail(llvm::toString(pipelines.takeError()));
  }
  optilearn::Selection selection{options.pipeline, std::nullopt, std::nullopt};
  if (options.mlGuided) {
    llvm::json::Array candidates;
    for (const auto &candidate : optilearn::candidateIds) {
      candidates.emplace_back(candidate);
    }
    featureRecord["schema_version"] = 1;
    featureRecord["candidates"] = std::move(candidates);
    selection = optilearn::selectPipeline(options.model, std::move(featureRecord), options.selector,
                                          options.pythonSelector);
    if (selection.fallbackReason) {
      llvm::errs() << "warning: ML selection fell back to O2: " << *selection.fallbackReason
                   << '\n';
    }
  }
  const auto pipeline = pipelines->find(selection.pipeline);
  if (pipeline == pipelines->end()) {
    return fail("unknown pipeline '" + selection.pipeline + "'");
  }
  const auto optimizerStart = Clock::now();
  if (auto failure = optilearn::optimizeIR(*module, pipeline->second)) {
    return fail(llvm::toString(std::move(failure)));
  }
  const auto optimizerTime = elapsed(optimizerStart);
  if (!optilearn::verifyIR(*module, llvm::errs())) {
    return fail("optimized LLVM IR failed verification");
  }
  const auto status = emit(*module, options);
  if (status == 0 && options.report) {
    llvm::json::Value predictions(nullptr);
    if (selection.predictions) {
      llvm::json::Object comparison;
      for (std::size_t index = 0; index < optilearn::candidateIds.size(); ++index) {
        comparison[optilearn::candidateIds[index]] = (*selection.predictions)[index];
      }
      predictions = std::move(comparison);
    }
    llvm::errs()
        << "optilearn-report "
        << llvm::json::Value(llvm::json::Object{
               {"pipeline", selection.pipeline},
               {"compile_ns", elapsed(compileStart)},
               {"optimization_ns", optimizerTime},
               {"selector_ns", selection.selectorNs},
               {"inference_ns", selection.inferenceNs},
               {"selector_backend", selection.backend.empty()
                                        ? llvm::json::Value(nullptr)
                                        : llvm::json::Value(selection.backend)},
               {"predicted_runtime_ns", selection.predictedRuntimeNs
                                            ? llvm::json::Value(*selection.predictedRuntimeNs)
                                            : llvm::json::Value(nullptr)},
               {"predictions_ns", std::move(predictions)},
               {"predicted_gain_pct", selection.predictedGainPct
                                          ? llvm::json::Value(*selection.predictedGainPct)
                                          : llvm::json::Value(nullptr)},
               {"decision_reason", selection.decisionReason.empty()
                                       ? llvm::json::Value(nullptr)
                                       : llvm::json::Value(selection.decisionReason)},
               {"model_version",
                selection.modelVersion ? llvm::json::Value(*selection.modelVersion) : nullptr},
               {"fallback_reason",
                selection.fallbackReason ? llvm::json::Value(*selection.fallbackReason) : nullptr},
           })
        << '\n';
  }
  return status;
}

} // namespace

int main(int argc, char **argv) {
  if (argc == 2 && std::string_view(argv[1]) == "--version") {
    llvm::outs() << "OptiLearn " OPTILEARN_VERSION "\n";
    return 0;
  }
  if (argc == 2 && std::string_view(argv[1]) == "--help") {
    llvm::outs() << help;
    return 0;
  }
  Options options(argv[0]);
  if (!parseOptions(argc, argv, options)) {
    llvm::errs() << "error: invalid arguments; use --help\n";
    return 2;
  }
  try {
    return run(options);
  } catch (const std::exception &error) {
    return fail(error.what());
  }
}
