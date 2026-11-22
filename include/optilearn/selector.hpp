#pragma once

#include "llvm/Support/JSON.h"

namespace optilearn {

struct Selection {
  std::string pipeline;
  std::optional<std::string> modelVersion;
  std::optional<std::string> fallbackReason;
  std::int64_t selectorNs = 0;
  std::int64_t inferenceNs = 0;
};

Selection selectPipeline(llvm::StringRef script, llvm::StringRef model, llvm::json::Object request);

} // namespace optilearn
