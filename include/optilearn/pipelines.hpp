#pragma once

#include "llvm/ADT/StringMap.h"
#include "llvm/Support/Error.h"
#include "llvm/Support/JSON.h"

#include <array>

namespace llvm {
class Module;
} // namespace llvm

namespace optilearn {

inline constexpr std::array<llvm::StringLiteral, 3> candidateIds = {"O1", "O2", "O3"};
inline constexpr llvm::StringLiteral fallbackPipeline = "O2";
inline constexpr int featureSchemaVersion = 1;
inline constexpr std::array<llvm::StringLiteral, 12> featureNames = {
    "functions", "basic_blocks", "instructions", "branches", "int_add", "int_sub",
    "int_mul",   "signed_div",   "signed_rem",   "loads",    "stores",  "phis",
};

llvm::Expected<llvm::StringMap<std::string>> loadPipelines(llvm::StringRef path);
llvm::json::Object extractFeatures(const llvm::Module &verifiedModule);

} // namespace optilearn
