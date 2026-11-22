#include "optilearn/pipelines.hpp"

#include "llvm/Config/llvm-config.h"
#include "llvm/IR/InstIterator.h"
#include "llvm/IR/Module.h"
#include "llvm/Support/MemoryBuffer.h"

namespace optilearn {
namespace {

llvm::Error invalidConfig(llvm::StringRef path, llvm::StringRef reason) {
  return llvm::createStringError(llvm::inconvertibleErrorCode(), "invalid pipeline config '%s': %s",
                                 path.str().c_str(), reason.str().c_str());
}

} // namespace

llvm::Expected<llvm::StringMap<std::string>> loadPipelines(llvm::StringRef path) {
  const auto file = llvm::MemoryBuffer::getFile(path, false, false);
  if (!file) {
    return invalidConfig(path, file.getError().message());
  }
  const auto contents = (*file)->getBuffer();
  if (contents.size() > 16384) {
    return invalidConfig(path, "configuration exceeds 16 KiB");
  }
  auto value = llvm::json::parse(contents);
  if (!value) {
    return invalidConfig(path, llvm::toString(value.takeError()));
  }
  const auto *config = value->getAsObject();
  if (!config || config->size() != 4 || config->getInteger("schema_version") != 1 ||
      config->getString("llvm_version") != LLVM_VERSION_STRING ||
      config->getString("fallback") != fallbackPipeline) {
    return invalidConfig(path, "expected schema 1, pinned LLVM version and O2 fallback");
  }
  const auto *candidates = config->getArray("candidates");
  if (!candidates || candidates->size() != candidateIds.size()) {
    return invalidConfig(path, "expected the O1, O2 and O3 candidates");
  }

  llvm::StringMap<std::string> pipelines;
  for (std::size_t index = 0; index < candidateIds.size(); ++index) {
    const auto id = candidateIds[index];
    const auto *candidate = (*candidates)[index].getAsObject();
    const auto expected = ("default<" + id + ">").str();
    if (!candidate || candidate->size() != 2 || candidate->getString("id") != id ||
        candidate->getString("llvm_pipeline") != expected) {
      return invalidConfig(path, "candidate IDs or LLVM pass pipelines do not match the allowlist");
    }
    pipelines.insert({id, expected});
  }
  return pipelines;
}

llvm::json::Object extractFeatures(const llvm::Module &verifiedModule) {
  const std::array<llvm::StringLiteral, 12> names = {
      "functions", "basic_blocks", "instructions", "branches", "int_add", "int_sub",
      "int_mul",   "signed_div",   "signed_rem",   "loads",    "stores",  "phis",
  };
  std::array<std::int64_t, names.size()> counts{};
  for (const auto &function : verifiedModule) {
    if (function.isDeclaration()) {
      continue;
    }
    ++counts[0];
    counts[1] += function.size();
    for (const auto &instruction : llvm::instructions(function)) {
      ++counts[2];
      switch (instruction.getOpcode()) {
      case llvm::Instruction::Br:
        ++counts[3];
        break;
      case llvm::Instruction::Add:
        ++counts[4];
        break;
      case llvm::Instruction::Sub:
        ++counts[5];
        break;
      case llvm::Instruction::Mul:
        ++counts[6];
        break;
      case llvm::Instruction::SDiv:
        ++counts[7];
        break;
      case llvm::Instruction::SRem:
        ++counts[8];
        break;
      case llvm::Instruction::Load:
        ++counts[9];
        break;
      case llvm::Instruction::Store:
        ++counts[10];
        break;
      case llvm::Instruction::PHI:
        ++counts[11];
        break;
      default:
        break;
      }
    }
  }
  llvm::json::Object features;
  for (std::size_t index = 0; index < names.size(); ++index) {
    features[names[index]] = counts[index];
  }
  return features;
}

} // namespace optilearn
