#include "optilearn/selector.hpp"
#include "optilearn/pipelines.hpp"

#include "llvm/ADT/ScopeExit.h"
#include "llvm/ADT/StringExtras.h"
#include "llvm/Support/FileSystem.h"
#include "llvm/Support/SHA256.h"
#include "llvm/Support/raw_ostream.h"

#include <cerrno>
#include <chrono>
#include <cmath>
#include <fcntl.h>
#include <fstream>
#include <limits>
#include <poll.h>
#include <signal.h>
#include <spawn.h>
#include <sys/wait.h>
#include <unistd.h>

extern char **environ;

namespace optilearn {
namespace {

using Clock = std::chrono::steady_clock;
constexpr auto timeLimit = std::chrono::seconds(2);
constexpr std::size_t outputLimit = 16 * 1024;
constexpr std::size_t modelLimit = 64 * 1024;
constexpr std::size_t featureCount = featureNames.size();
constexpr std::size_t modelDimensions = featureCount + candidateIds.size() * (featureCount + 1);
using Parameters = std::array<double, modelDimensions>;
constexpr double minimumGain = 0.05;

std::int64_t elapsed(Clock::time_point start) {
  return std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now() - start).count();
}

template <typename Names> bool sameNames(const llvm::json::Array *array, const Names &expected) {
  if (!array || array->size() != expected.size()) {
    return false;
  }
  for (std::size_t index = 0; index < expected.size(); ++index) {
    if ((*array)[index].getAsString() != expected[index]) {
      return false;
    }
  }
  return true;
}

std::optional<std::uint64_t> readUnsigned(const llvm::json::Object &object, llvm::StringRef key) {
  const auto *value = object.get(key);
  return value ? value->getAsUINT64() : std::nullopt;
}

bool readParameters(const llvm::json::Object &object, llvm::StringRef key, Parameters &values) {
  const auto *array = object.getArray(key);
  if (!array || array->size() != values.size()) {
    return false;
  }
  for (std::size_t index = 0; index < values.size(); ++index) {
    const auto number = (*array)[index].getAsNumber();
    if (!number || !std::isfinite(*number)) {
      return false;
    }
    values[index] = *number;
  }
  return true;
}

// Hash the original numeric spellings of the canonical model written by ml.train.
bool matchesDigest(llvm::StringRef compact, llvm::StringRef version) {
  const std::string member = (llvm::Twine(",\"model_version\":\"") + version + "\"").str();
  const auto offset = compact.find(member);
  if (offset == llvm::StringRef::npos) {
    return false;
  }
  llvm::SHA256 hash;
  hash.update(compact.take_front(offset));
  hash.update(compact.drop_front(offset + member.size()));
  return llvm::toHex(hash.final(), true) == version;
}

void applyPolicy(Selection &selection, const Predictions &predictions) {
  const auto baseline = llvm::find(candidateIds, fallbackPipeline) - candidateIds.begin();
  const auto best = std::min_element(predictions.begin(), predictions.end());
  const double gain = (predictions[baseline] - *best) / predictions[baseline];
  const auto fastest = best - predictions.begin();
  const auto chosen = gain >= minimumGain ? fastest : baseline;
  selection.pipeline = candidateIds[chosen].str();
  selection.predictedRuntimeNs = predictions[chosen];
  selection.predictions = predictions;
  selection.predictedGainPct = 100.0 * gain;
  if (chosen != baseline) {
    selection.decisionReason = "gain_meets_threshold";
  } else {
    selection.decisionReason = gain > 0 ? "gain_below_threshold" : "o2_fastest";
  }
}

std::optional<Selection> selectNative(llvm::StringRef model, const llvm::json::Object &request) {
  Selection selection{fallbackPipeline.str(), std::nullopt, "invalid or incompatible model"};
  selection.backend = "native";
  std::ifstream input(model.str(), std::ios::binary);
  std::string contents(modelLimit + 1, '\0');
  input.read(contents.data(), static_cast<std::streamsize>(contents.size()));
  if (!input.is_open() || input.bad() ||
      input.gcount() > static_cast<std::streamsize>(modelLimit)) {
    return selection;
  }
  contents.resize(static_cast<std::size_t>(input.gcount()));
  const auto compact = llvm::StringRef(contents).trim();
  auto parsed = llvm::json::parse(compact);
  if (!parsed) {
    llvm::consumeError(parsed.takeError());
    return selection;
  }
  const auto *object = parsed->getAsObject();
  if (!object || object->size() != 7 || readUnsigned(*object, "schema_version") != 1 ||
      readUnsigned(*object, "feature_schema_version") != featureSchemaVersion ||
      !sameNames(object->getArray("candidates"), candidateIds) ||
      !sameNames(object->getArray("features"), featureNames) || !object->get("training")) {
    return selection;
  }
  const auto version = object->getString("model_version");
  if (!version || version->size() != 64 ||
      version->find_first_not_of("0123456789abcdef") != llvm::StringRef::npos) {
    return selection;
  }
  if (!matchesDigest(compact, *version)) {
    // The Python validator also accepts models that have been reformatted.
    return std::nullopt;
  }

  const auto *parameters = object->getObject("parameters");
  Parameters coefficients{}, means{}, scales{};
  const auto intercept = parameters ? parameters->getNumber("intercept") : std::nullopt;
  if (!intercept || !std::isfinite(*intercept) || parameters->size() != 4 ||
      !readParameters(*parameters, "coefficients", coefficients) ||
      !readParameters(*parameters, "means", means) ||
      !readParameters(*parameters, "scales", scales) ||
      llvm::any_of(scales, [](double scale) { return scale <= 0.0; })) {
    return selection;
  }

  const auto *features = request.getObject("features");
  std::array<double, featureCount> values{};
  const auto inferenceStart = Clock::now();
  for (std::size_t index = 0; index < values.size(); ++index) {
    const auto count = features ? readUnsigned(*features, featureNames[index]) : std::nullopt;
    if (!count || *count > std::numeric_limits<std::int64_t>::max()) {
      selection.fallbackReason = "invalid selector features";
      return selection;
    }
    values[index] = std::log1p(static_cast<double>(*count));
  }
  Predictions predictions{};
  for (std::size_t candidate = 0; candidate < candidateIds.size(); ++candidate) {
    Parameters vector{};
    std::copy(values.begin(), values.end(), vector.begin());
    const auto block = featureCount + candidate * (featureCount + 1);
    vector[block] = 1.0;
    std::copy(values.begin(), values.end(), vector.begin() + block + 1);
    long double sum = 0.0L;
    for (std::size_t index = 0; index < vector.size(); ++index) {
      sum += coefficients[index] * (vector[index] - means[index]) / scales[index];
    }
    const double runtime = std::exp(*intercept + static_cast<double>(sum));
    if (!std::isfinite(runtime) || runtime <= 0.0) {
      selection.fallbackReason = "invalid predicted runtime";
      return selection;
    }
    predictions[candidate] = runtime;
  }
  applyPolicy(selection, predictions);
  selection.modelVersion = version->str();
  selection.inferenceNs = elapsed(inferenceStart);
  selection.fallbackReason.reset();
  return selection;
}

struct Reply {
  std::string output;
  std::string error;
};

Reply invoke(llvm::StringRef script, llvm::StringRef model, llvm::StringRef request) {
  int pipe[2];
  if (pipe2(pipe, O_CLOEXEC) != 0) {
    return {{}, "cannot create selector pipe"};
  }
  auto closeInput = llvm::make_scope_exit([&] { close(pipe[0]); });

  posix_spawn_file_actions_t files;
  if (posix_spawn_file_actions_init(&files) != 0) {
    close(pipe[1]);
    return {{}, "cannot initialize selector file actions"};
  }
  auto destroyFiles = llvm::make_scope_exit([&] { posix_spawn_file_actions_destroy(&files); });
  posix_spawnattr_t attributes;
  if (posix_spawnattr_init(&attributes) != 0) {
    close(pipe[1]);
    return {{}, "cannot initialize selector attributes"};
  }
  auto destroyAttributes = llvm::make_scope_exit([&] { posix_spawnattr_destroy(&attributes); });
  if (posix_spawn_file_actions_adddup2(&files, pipe[1], STDOUT_FILENO) != 0 ||
      posix_spawn_file_actions_addopen(&files, STDIN_FILENO, "/dev/null", O_RDONLY, 0) != 0 ||
      posix_spawn_file_actions_addopen(&files, STDERR_FILENO, "/dev/null", O_WRONLY, 0) != 0 ||
      posix_spawnattr_setpgroup(&attributes, 0) != 0 ||
      posix_spawnattr_setflags(&attributes, POSIX_SPAWN_SETPGROUP) != 0) {
    close(pipe[1]);
    return {{}, "cannot configure selector process"};
  }

  std::array<std::string, 6> args = {"python3",    "-E",        "-B",
                                     script.str(), model.str(), request.str()};
  std::array<char *, args.size() + 1> argv{};
  for (std::size_t index = 0; index < args.size(); ++index) {
    argv[index] = args[index].data();
  }
  pid_t pid = 0;
  const auto deadline = Clock::now() + timeLimit;
  const int spawnStatus = posix_spawnp(&pid, argv[0], &files, &attributes, argv.data(), environ);
  close(pipe[1]);
  if (spawnStatus != 0) {
    return {{}, "cannot launch Python selector"};
  }

  bool reaped = false;
  auto stopChild = llvm::make_scope_exit([&] {
    if (!reaped) {
      kill(-pid, SIGKILL);
      while (waitpid(pid, nullptr, 0) < 0 && errno == EINTR) {
      }
    }
  });
  std::string output;
  bool eof = false;
  while (Clock::now() < deadline) {
    if (eof) {
      int status = 0;
      int waited = waitpid(pid, &status, WNOHANG);
      if (waited < 0 && errno != EINTR) {
        return {{}, "cannot read selector status"};
      }
      if (waited == pid) {
        reaped = true;
        if (WIFEXITED(status) && WEXITSTATUS(status) == 0) {
          return {std::move(output), {}};
        }
        if (WIFEXITED(status) && WEXITSTATUS(status) == 3) {
          return {{}, "invalid or incompatible model"};
        }
        return {{}, "selector process failed"};
      }
      poll(nullptr, 0, 1);
      continue;
    }
    const auto wait = std::chrono::ceil<std::chrono::milliseconds>(deadline - Clock::now()).count();
    if (wait <= 0) {
      break;
    }
    pollfd ready{pipe[0], POLLIN, 0};
    const int count = poll(&ready, 1, static_cast<int>(wait));
    if (count < 0 && errno == EINTR) {
      continue;
    }
    if (count < 0) {
      return {{}, "cannot poll selector output"};
    }
    if (count == 0) {
      break;
    }
    char buffer[4096];
    const auto bytes = read(pipe[0], buffer, sizeof(buffer));
    if (bytes < 0 && errno == EINTR) {
      continue;
    }
    if (bytes < 0) {
      return {{}, "cannot read selector output"};
    }
    eof = bytes == 0;
    if (output.size() + static_cast<std::size_t>(bytes) > outputLimit) {
      return {{}, "selector response exceeds 16 KiB"};
    }
    output.append(buffer, static_cast<std::size_t>(bytes));
  }
  return {{}, "selector timed out"};
}

bool validateReply(const llvm::json::Object &reply, Selection &selection) {
  const auto *comparison = reply.getObject("predictions_ns");
  if (reply.size() != (comparison ? 8 : 7) || readUnsigned(reply, "schema_version") != 1 ||
      readUnsigned(reply, "feature_schema_version") != featureSchemaVersion ||
      !sameNames(reply.getArray("candidates"), candidateIds)) {
    return false;
  }
  const auto candidate = reply.getString("selected_pipeline");
  const auto runtime = reply.getNumber("predicted_runtime_ns");
  const auto inference = readUnsigned(reply, "inference_time_ns");
  const auto version = reply.getString("model_version");
  if (!candidate || !llvm::is_contained(candidateIds, *candidate) || !runtime ||
      !std::isfinite(*runtime) || *runtime <= 0 || !inference ||
      *inference > static_cast<std::uint64_t>(selection.selectorNs) || !version ||
      version->size() != 64 ||
      version->find_first_not_of("0123456789abcdef") != llvm::StringRef::npos) {
    return false;
  }
  if (comparison) {
    Predictions predictions{};
    if (comparison->size() != candidateIds.size() || comparison->getNumber(*candidate) != runtime) {
      return false;
    }
    for (std::size_t index = 0; index < candidateIds.size(); ++index) {
      const auto value = comparison->getNumber(candidateIds[index]);
      if (!value || !std::isfinite(*value) || *value <= 0) {
        return false;
      }
      predictions[index] = *value;
    }
    applyPolicy(selection, predictions);
  } else {
    selection.pipeline = candidate->str();
    selection.predictedRuntimeNs = *runtime;
    selection.decisionReason = "custom_selector";
  }
  selection.modelVersion = version->str();
  selection.inferenceNs = static_cast<std::int64_t>(*inference);
  return true;
}

} // namespace

Selection selectPipeline(llvm::StringRef model, llvm::json::Object request,
                         std::optional<llvm::StringRef> script, llvm::StringRef pythonSelector) {
  Selection selection{fallbackPipeline.str(), std::nullopt, "model file is missing"};
  if (!llvm::sys::fs::is_regular_file(model)) {
    return selection;
  }
  const auto start = Clock::now();
  if (!script) {
    if (auto native = selectNative(model, request)) {
      native->selectorNs = elapsed(start);
      return std::move(*native);
    }
  }
  selection.backend = "python";
  llvm::SmallString<256> path;
  int descriptor = -1;
  if (llvm::sys::fs::createTemporaryFile("optilearn-request", "json", descriptor, path)) {
    selection.fallbackReason = "cannot stage selector request";
    return selection;
  }
  auto deleteRequest = llvm::make_scope_exit([&] { llvm::sys::fs::remove(path); });
  llvm::raw_fd_ostream contents(descriptor, true);
  contents << llvm::json::Value(std::move(request)) << '\n';
  contents.close();
  if (contents.has_error()) {
    contents.clear_error();
    selection.fallbackReason = "cannot write selector request";
    return selection;
  }
  auto reply = invoke(script.value_or(pythonSelector), model, path);
  selection.selectorNs = elapsed(start);
  if (!reply.error.empty()) {
    selection.fallbackReason = std::move(reply.error);
    return selection;
  }
  auto parsed = llvm::json::parse(reply.output);
  if (!parsed) {
    llvm::consumeError(parsed.takeError());
    selection.fallbackReason = "invalid selector response";
    return selection;
  }
  const auto *object = parsed->getAsObject();
  if (!object || !validateReply(*object, selection)) {
    selection.fallbackReason = "incompatible selector response";
    return selection;
  }
  selection.fallbackReason.reset();
  return selection;
}

} // namespace optilearn
