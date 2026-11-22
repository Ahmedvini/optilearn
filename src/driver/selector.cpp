#include "optilearn/selector.hpp"
#include "optilearn/pipelines.hpp"

#include "llvm/ADT/ScopeExit.h"
#include "llvm/Support/FileSystem.h"
#include "llvm/Support/raw_ostream.h"

#include <cerrno>
#include <chrono>
#include <cmath>
#include <fcntl.h>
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
  const auto *candidates = reply.getArray("candidates");
  if (reply.size() != 7 || reply.getInteger("schema_version") != 1 ||
      reply.getInteger("feature_schema_version") != featureSchemaVersion || !candidates ||
      candidates->size() != candidateIds.size()) {
    return false;
  }
  for (std::size_t index = 0; index < candidateIds.size(); ++index) {
    if ((*candidates)[index].getAsString() != candidateIds[index]) {
      return false;
    }
  }
  const auto candidate = reply.getString("selected_pipeline");
  const auto runtime = reply.getNumber("predicted_runtime_ns");
  const auto inference = reply.getInteger("inference_time_ns");
  const auto version = reply.getString("model_version");
  if (!candidate || !llvm::is_contained(candidateIds, *candidate) || !runtime ||
      !std::isfinite(*runtime) || *runtime <= 0 || !inference || *inference < 0 ||
      *inference > selection.selectorNs || !version || version->size() != 64 ||
      version->find_first_not_of("0123456789abcdef") != llvm::StringRef::npos) {
    return false;
  }
  selection.pipeline = candidate->str();
  selection.modelVersion = version->str();
  selection.inferenceNs = *inference;
  return true;
}

} // namespace

Selection selectPipeline(llvm::StringRef script, llvm::StringRef model,
                         llvm::json::Object request) {
  Selection selection{fallbackPipeline.str(), std::nullopt, "model file is missing"};
  if (!llvm::sys::fs::is_regular_file(model)) {
    return selection;
  }
  const auto start = Clock::now();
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
  auto reply = invoke(script, model, path);
  selection.selectorNs =
      std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now() - start).count();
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
