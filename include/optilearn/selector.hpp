#pragma once

#include "optilearn/pipelines.hpp"
#include "llvm/Support/JSON.h"

namespace optilearn {

using Predictions = std::array<double, candidateIds.size()>;

struct Selection {
  std::string pipeline;
  std::optional<std::string> modelVersion;
  std::optional<std::string> fallbackReason;
  std::int64_t selectorNs = 0;
  std::int64_t inferenceNs = 0;
  llvm::StringRef backend{};
  std::optional<double> predictedRuntimeNs = std::nullopt;
  std::optional<Predictions> predictions = std::nullopt;
  std::optional<double> predictedGainPct = std::nullopt;
  llvm::StringRef decisionReason{};
};

Selection selectPipeline(llvm::StringRef model, llvm::json::Object request,
                         std::optional<llvm::StringRef> script, llvm::StringRef pythonSelector);

} // namespace optilearn
